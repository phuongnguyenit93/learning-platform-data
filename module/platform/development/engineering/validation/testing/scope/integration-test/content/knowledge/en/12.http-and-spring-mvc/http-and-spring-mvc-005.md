# Bean Validation, Exception Handlers, and Error Message Structure

## 1. Why are HTTP errors also an integration contract?

In a Spring Boot application, an invalid request can be rejected in many places: the JSON decoder, the binding layer, Bean Validation, Spring Security, the controller, the service, transactions, or an external dependency. If each place returns a different error format, clients struggle to handle failures, logs are hard to trace, and integration tests easily miss side effects.

For example, a client calls `POST /orders` with quantity equal to 0. The expected contract is HTTP `400 Bad Request` with a stable error code identifying the violating field and **creating neither an order nor an outbox event**. If Spring MVC returns `500` on a JSON error, or the controller invokes the service before catching bad input, the problem is not limited to the API surface: it can propagate to PostgreSQL, Kafka, and external systems.

The lesson **"Bean Validation, Exception Handlers, and Error Message Structure"** belongs to the **HTTP and Spring MVC** chapter of the **VALIDATION_TESTING_SCOPE_INTEGRATION_TEST** module. The module's goal is verifying real interactions across APIs, services, databases, messaging, and external dependencies using JUnit, Spring TestContext, Testcontainers, fixtures, transactions, and data isolation to build a stable integration test suite in CI.

After this lesson, learners will be able to:

1. Identify at which step a request is rejected: JSON parsing, data binding, Bean Validation, method validation, or business logic.
2. Use Jakarta Bean Validation properly with `@Valid`, `@NotBlank`, `@NotEmpty`, `@NotNull`, `@Min`, and nested objects.
3. Write `@RestControllerAdvice` to translate errors into consistent HTTP statuses and `ProblemDetail` structures.
4. Design stable error codes, field violation lists, correlation IDs, and allowed public details.
5. Test error contracts with JUnit, `@WebMvcTest`, `MockMvc`, and Mockito.
6. Add full integration tests with PostgreSQL Testcontainers to prove failed requests do not persist data or emit unintended events.

## 2. Request processing flow and where errors can occur

A request crosses multiple boundaries before reaching the database:

~~~mermaid
flowchart TD
    A["Client sends HTTP request"] --> B["Security filters"]
    B --> C["Handler mapping + Content-Type"]
    C --> D["JSON deserialization / argument binding"]
    D --> E["Jakarta Bean Validation"]
    E --> F["Controller + service"]
    F --> G["PostgreSQL transaction / outbox"]
    G --> H["Kafka / HTTP outbound"]
    B -. "401/403 or redirect" .-> X["HTTP error response"]
    C -. "404/405/415" .-> X
    D -. "400: malformed request" .-> X
    E -. "400: field validation" .-> X
    F -. "409/422/...: business error" .-> Y["ControllerAdvice / domain mapping"]
    Y --> X
    G -. "Classified infrastructure error" .-> Y
~~~

Not every exception reaches a `@RestControllerAdvice`. For example, Spring Security can reject a request **inside the filter chain** before the controller is called. When a uniform error structure is also needed for `401`/`403`, you must configure `AuthenticationEntryPoint` and `AccessDeniedHandler` rather than writing handlers only for controllers.

| Error source | Common exception type | HTTP status per illustrative contract | What to verify |
| --- | --- | --- | --- |
| Unparseable JSON | `HttpMessageNotReadableException` | 400 | Request does not enter service |
| Missing required body | `HttpMessageNotReadableException` or another binding mechanism | 400 | Clear error without leaking parser details |
| `@Valid @RequestBody` violation | `MethodArgumentNotValidException` | 400 | Accurate field path and violation code |
| Missing required header | `MissingRequestHeaderException` | 400 | Header named clearly, secrets not echoed |
| Wrong path/query type | `MethodArgumentTypeMismatchException` | 400 | Does not return stack trace |
| Constraint violation directly on method parameter | `HandlerMethodValidationException` in modern Spring MVC under corresponding conditions | 400 for input | Do not confuse with return-value validation errors |
| Incompatible duplicate idempotency key | Domain exception | 409 | No new side effects created |
| Resource not found | Domain exception / Spring MVC resolution | 404 | Distinguish from nonexistent endpoint |
| Authentication/authorization denied | Spring Security | 401/403 or redirect per policy | Do not assume ControllerAdvice always catches it |
| Unexpected DB/broker failure | Infrastructure exception | Appropriate 5xx without exposing internals | Transaction/compensation and safe logging |

The table describes **one proposed API policy**, not a forced status for every application. `422 Unprocessable Content` can suit certain business errors per contract, yet should not automatically replace `400` for Bean Validation. Likewise, not every `DataIntegrityViolationException` should turn into `409`: you must know which constraint represents a business conflict.

## 3. Distinguishing parsing, binding, and validation

Three steps are easily lumped together as "request validation" even though they rely on different mechanisms:

### 3.1. JSON parsing

Client sends syntactically invalid JSON:

~~~http
POST /orders HTTP/1.1
Content-Type: application/json

{"customerId": "C-101", "items": [}
~~~

Jackson cannot deserialize the body into a DTO. With `@RequestBody` in Spring MVC, this usually produces `HttpMessageNotReadableException`. There is no `BindingResult` listing `@Min` or `@NotBlank` errors because the DTO was never constructed. The handler should return a code such as `MALFORMED_JSON` without copying raw parser messages back to the client.

### 3.2. Data binding and conversion

The JSON is syntactically valid, but a type cannot be converted—for example, sending `"quantity": "abc"` when the DTO expects `Integer`. This is a conversion/deserialization failure, distinct from an `Integer` value of 0 violating `@Min(1)`. For input types such as query or path parameters, Spring can raise `MethodArgumentTypeMismatchException`.

### 3.3. Bean Validation

The DTO is constructed, yet values fail constraints:

~~~json
{
  "customerId": " ",
  "items": [
    {"sku": "BOOK-1", "quantity": 0}
  ]
}
~~~

`@NotBlank` and `@Min(1)` catch the invalid values. For `@Valid @RequestBody` with nested objects, Spring MVC typically throws `MethodArgumentNotValidException` when validation fails and no `BindingResult` parameter immediately follows the argument in the controller.

**Point to remember:** `@Valid` itself defines no rules; it triggers validation against attached constraints. The Spring Boot project must include the Jakarta Validation API and a corresponding provider (e.g. `spring-boot-starter-validation`); otherwise tests may not enforce constraints as expected.

## 4. Designing DTOs and constraints around the business contract

Suppose the order-creation API has the contract:

- `customerId` is required and cannot be whitespace-only.
- `items` must contain at least one element.
- Each `sku` must not be blank.
- Each `quantity` is required and >= 1.
- Header `Idempotency-Key` is required.
- On success, return `201 Created` with `orderId` and `Location`.

Illustrative DTO code using Java records and Jakarta Validation:

~~~java
import jakarta.validation.Valid;
import jakarta.validation.constraints.Min;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.NotEmpty;
import jakarta.validation.constraints.NotNull;
import java.util.List;

public record CreateOrderRequest(
    @NotBlank String customerId,
    @NotEmpty List<@Valid OrderItemRequest> items
) {}

public record OrderItemRequest(
    @NotBlank String sku,
    @NotNull @Min(1) Integer quantity
) {}

public record OrderCreatedResponse(
    String orderId,
    String status
) {}
~~~

Why choose `Integer` over `int` for `quantity`: `null` and `0` are two semantically different cases. `@NotNull` catches a missing value, whereas `@Min(1)` catches numbers below 1. With primitive `int`, some deserializer settings can turn null or missing into default `0`, preventing tests from distinguishing the root cause accurately.

Notes on nested validation:

- `@NotEmpty` on `List` checks that the list is non-null and non-empty; it does not replace validation of each item.
- `List<@Valid OrderItemRequest>` instructs Jakarta Validation to traverse into the elements.
- `@NotBlank` is for character strings; use `@NotNull` for general objects and `@Min`/`@Positive` for numbers per rule.
- Constraints should express only conditions decidable at the web boundary. For instance, "customer is suspended" must be checked with business logic and real data, not via `@NotBlank`.
- If relationships across multiple fields must be validated (such as start date not after end date), use a class-level custom constraint or validate in the service; tests must cover the corresponding path.

In real application tests, records must live in valid Java files in appropriate packages, or nested class structures must be defined clearly. The DTOs and route here represent an **illustrative contract**, not built-in Spring Boot APIs.

## 5. Controller: checking the web boundary before handing off to the service

The example controller accepts the DTO and header, while transactions and database work live in the service:

~~~java
import jakarta.validation.Valid;
import java.net.URI;
import org.springframework.http.MediaType;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestHeader;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/orders")
public class OrderController {

    private final OrderApplicationService service;

    public OrderController(OrderApplicationService service) {
        this.service = service;
    }

    @PostMapping(
        consumes = MediaType.APPLICATION_JSON_VALUE,
        produces = MediaType.APPLICATION_JSON_VALUE
    )
    public ResponseEntity<OrderCreatedResponse> create(
            @RequestHeader("Idempotency-Key") String idempotencyKey,
            @Valid @RequestBody CreateOrderRequest request) {

        OrderCreatedResponse created =
            service.create(idempotencyKey, request);

        return ResponseEntity
            .created(URI.create("/orders/" + created.orderId()))
            .body(created);
    }
}

interface OrderApplicationService {
    OrderCreatedResponse create(
        String idempotencyKey,
        CreateOrderRequest request
    );
}
~~~

When `@Valid` detects errors in the request body, the controller is typically **not invoked** because Spring MVC intercepts it beforehand. `@RequestHeader` is required by default; omitting the header can raise a binding exception at the MVC layer.

A header that is present yet contains an empty string is **different** from a missing header. If the contract forbids blank headers, add a constraint like `@NotBlank` and test method parameter validation per Spring version, or standardize validation at the service boundary. Do not assume `required=true` implies valid header content.

**Do not catch all exceptions directly inside the controller** to return a generic `400`: doing so obscures client errors, business conflicts, and server failures. Centralize exception translation in controller advice or an appropriate HTTP error handler.

## 6. Designing a consistent error structure with ProblemDetail

Modern Spring Framework provides `org.springframework.http.ProblemDetail` to represent HTTP errors following the Problem Details standard (RFC 9457). In Spring MVC, `ResponseEntityExceptionHandler` allows customizing framework-raised exceptions.

An example response when `quantity=0`:

~~~json
{
  "type": "about:blank",
  "title": "Bad Request",
  "status": 400,
  "detail": "Request fields are invalid.",
  "instance": "/orders",
  "code": "VALIDATION_FAILED",
  "violations": [
    {
      "field": "items[0].quantity",
      "rule": "Min"
    }
  ]
}
~~~

Core Problem Details fields:

| Field | Meaning | Usage rule |
| --- | --- | --- |
| `type` | URI identifying the problem type; defaults to `about:blank` | Use stable URIs if documenting each error type |
| `title` | Short name of the error type | Stable, contains no user data |
| `status` | Associated HTTP status | Matches HTTP response status |
| `detail` | Client-appropriate description | Never leaks SQL, stack traces, or secrets |
| `instance` | URI identifying the request/problem instance | May be populated by the framework; not required in every response |
| `code` | Application-defined extension field | Stable for client-side handling logic |
| `violations` | List of violating fields | Field path and constraint code; does not need rejected value |

In Spring MVC with properly configured Jackson ProblemDetail support, extension properties set via `setProperty(...)` serialize as top-level extension fields, such as `code` and `violations`. Because `instance` is optional and may be added by the framework, tests should not assert it rigidly unless it belongs to the API contract.

A system may also use a custom JSON envelope, e.g., `{"error": {"code": "...", "fields": [...]}}`. Pick one format suited to clients and apply it **consistently**; never mix ProblemDetail, plain text strings, and HTML error pages arbitrarily.

### 6.1. Should `rejectedValue` be returned?

Usually **no**. Rejected fields may contain emails, card numbers, access tokens, addresses, or private data. Error lists should contain the field name, rule code, and—when needed—controlled messages. Do not return `FieldError.getRejectedValue()` or the entire request object directly.

### 6.2. Stable error codes over default messages

Clients should rely on `VALIDATION_FAILED` or `ORDER_CONFLICT` rather than matching strings like `must not be blank` because messages vary by locale and provider. If you want field-level codes that stay stable across framework upgrades, define a mapping table from constraint codes to official API codes; do not force clients to depend on internal exception names.

## 7. A `@RestControllerAdvice` handling MVC and business errors

Extending `ResponseEntityExceptionHandler` unifies exception groups handled by Spring MVC. The pattern below targets Spring Framework 6.x/Spring Boot 3.x with `ProblemDetail`, returning sorted violation lists so tests never depend on arbitrary iteration order.

~~~java
import java.util.Comparator;
import java.util.List;

import org.springframework.http.HttpHeaders;
import org.springframework.http.HttpStatus;
import org.springframework.http.HttpStatusCode;
import org.springframework.http.ProblemDetail;
import org.springframework.http.ResponseEntity;
import org.springframework.http.converter.HttpMessageNotReadableException;
import org.springframework.web.bind.MethodArgumentNotValidException;
import org.springframework.web.bind.ServletRequestBindingException;
import org.springframework.web.bind.annotation.ExceptionHandler;
import org.springframework.web.bind.annotation.RestControllerAdvice;
import org.springframework.web.context.request.WebRequest;
import org.springframework.web.servlet.mvc.method.annotation.ResponseEntityExceptionHandler;

record FieldViolation(String field, String rule) {}

@RestControllerAdvice
public class ApiErrorAdvice extends ResponseEntityExceptionHandler {

    private static ProblemDetail problem(
            HttpStatus status, String code, String detail) {

        ProblemDetail result =
            ProblemDetail.forStatusAndDetail(status, detail);
        result.setProperty("code", code);
        return result;
    }

    @Override
    protected ResponseEntity<Object> handleMethodArgumentNotValid(
            MethodArgumentNotValidException exception,
            HttpHeaders headers,
            HttpStatusCode status,
            WebRequest request) {

        List<FieldViolation> violations =
            exception.getBindingResult()
                .getFieldErrors()
                .stream()
                .map(error -> new FieldViolation(
                    error.getField(),
                    error.getCode() == null
                        ? "Invalid"
                        : error.getCode()
                ))
                .distinct()
                .sorted(
                    Comparator.comparing(FieldViolation::field)
                        .thenComparing(FieldViolation::rule)
                )
                .toList();

        ProblemDetail body = problem(
            HttpStatus.BAD_REQUEST,
            "VALIDATION_FAILED",
            "Request fields are invalid."
        );
        body.setProperty("violations", violations);

        return handleExceptionInternal(
            exception, body, headers, HttpStatus.BAD_REQUEST, request
        );
    }

    @Override
    protected ResponseEntity<Object> handleHttpMessageNotReadable(
            HttpMessageNotReadableException exception,
            HttpHeaders headers,
            HttpStatusCode status,
            WebRequest request) {

        ProblemDetail body = problem(
            HttpStatus.BAD_REQUEST,
            "MALFORMED_JSON",
            "Request body could not be read."
        );

        return handleExceptionInternal(
            exception, body, headers, HttpStatus.BAD_REQUEST, request
        );
    }

    @Override
    protected ResponseEntity<Object> handleServletRequestBindingException(
            ServletRequestBindingException exception,
            HttpHeaders headers,
            HttpStatusCode status,
            WebRequest request) {

        ProblemDetail body = problem(
            HttpStatus.BAD_REQUEST,
            "REQUEST_BINDING_FAILED",
            "Required request component is missing or invalid."
        );

        return handleExceptionInternal(
            exception, body, headers, HttpStatus.BAD_REQUEST, request
        );
    }

    @ExceptionHandler(DuplicateOrderException.class)
    ResponseEntity<ProblemDetail> duplicateOrder(
            DuplicateOrderException exception) {

        ProblemDetail body = problem(
            HttpStatus.CONFLICT,
            "ORDER_CONFLICT",
            "Order creation request conflicts with current data."
        );
        return ResponseEntity.status(HttpStatus.CONFLICT).body(body);
    }
}
~~~

Illustrative domain exception:

~~~java
public class DuplicateOrderException extends RuntimeException {
    public DuplicateOrderException(String message) {
        super(message);
    }
}
~~~

### What the handler pattern does and does not cover

- **Handled:** bodies with field validation errors, undeserializable bodies, servlet binding errors such as missing required headers, and one specific business error.
- **Not automatically standardized with the same extension code:** other MVC exceptions such as path/query type mismatches, method validation, unsupported media types, or framework-generated statuses. `ResponseEntityExceptionHandler` provides general handling for many cases, yet not every response carries an app-defined `code` in this example. If the contract mandates `code` on every error, override/centralize the remaining exception paths and test them.
- **Not handled in advice:** `401/403` blocked by Spring Security filters before the controller, external network failures not passing through Spring MVC, or failures in asynchronous tasks after the HTTP request has finished.
- **Does nothing to transactions:** advice only converts exceptions to responses. Rollbacks must be guaranteed by the service/transaction manager; never conclude that HTTP `409` automatically means data rolled back.

Why override `handleMethodArgumentNotValid` instead of declaring `@ExceptionHandler(MethodArgumentNotValidException.class)` in this subclass: `ResponseEntityExceptionHandler` already defines `@ExceptionHandler` methods for supported MVC exceptions. Adding a duplicate handler in the same class hierarchy can cause ambiguous mapping conflicts. For a `@RestControllerAdvice` that **does not** extend that class, the annotation-handler strategy may differ.

**Version constraint:** protected handler signatures and exception types change across Spring Framework generations. This code relies on corresponding Spring Framework 6.x APIs and must be adjusted to actual dependencies; do not copy it into Spring 5/Boot 2 expecting Jakarta/`HttpStatusCode` imports to work. `FieldViolation.rule` uses framework codes like `Min`/`NotBlank` to teach testing; a public API needing a contract stable across versions should map those to dedicated rule codes.

## 8. `@WebMvcTest`: from invalid request to ProblemDetail

In the web slice, the controller, argument binding, validation, and advice are real; `OrderApplicationService` is replaced by a mock to avoid the DB and broker. The example uses `@MockitoBean` (Spring Framework 6.2+/Spring Boot 3.4+). On older Boot versions, use the corresponding mock bean mechanism.

The example assumes no Spring Security filter blocks the endpoint, or security is configured appropriately for the test. If the project enables security, section 11 shows how to supply authentication/CSRF; do not disable filters just to pass tests.

~~~java
import static org.assertj.core.api.Assertions.assertThat;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.ArgumentMatchers.eq;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.verifyNoInteractions;
import static org.mockito.Mockito.when;
import static org.springframework.http.MediaType.APPLICATION_JSON;
import static org.springframework.http.MediaType.APPLICATION_PROBLEM_JSON;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.content;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.header;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import org.junit.jupiter.api.Test;
import org.mockito.ArgumentCaptor;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.WebMvcTest;
import org.springframework.context.annotation.Import;
import org.springframework.test.context.bean.override.mockito.MockitoBean;
import org.springframework.test.web.servlet.MockMvc;

@WebMvcTest(controllers = OrderController.class)
@Import(ApiErrorAdvice.class)
class OrderApiErrorWebTest {

    @Autowired MockMvc mvc;

    @MockitoBean OrderApplicationService service;

    @Test
    void validRequest_returns201AndCallsService() throws Exception {
        when(service.create(eq("it-key-1"), any(CreateOrderRequest.class)))
            .thenReturn(new OrderCreatedResponse("ORD-123", "CREATED"));

        mvc.perform(post("/orders")
                .header("Idempotency-Key", "it-key-1")
                .contentType(APPLICATION_JSON)
                .content("""
                    {
                      "customerId": "C-101",
                      "items": [{"sku": "BOOK-1", "quantity": 2}]
                    }
                    """))
            .andExpect(status().isCreated())
            .andExpect(header().string("Location", "/orders/ORD-123"))
            .andExpect(jsonPath("$.orderId").value("ORD-123"))
            .andExpect(jsonPath("$.status").value("CREATED"));

        ArgumentCaptor<CreateOrderRequest> request =
            ArgumentCaptor.forClass(CreateOrderRequest.class);
        verify(service).create(eq("it-key-1"), request.capture());

        assertThat(request.getValue().customerId()).isEqualTo("C-101");
        assertThat(request.getValue().items().get(0).quantity())
            .isEqualTo(2);
    }

    @Test
    void invalidQuantity_returnsFieldViolation() throws Exception {
        mvc.perform(post("/orders")
                .header("Idempotency-Key", "it-key-2")
                .contentType(APPLICATION_JSON)
                .content("""
                    {
                      "customerId": "C-101",
                      "items": [{"sku": "BOOK-1", "quantity": 0}]
                    }
                    """))
            .andExpect(status().isBadRequest())
            .andExpect(content().contentTypeCompatibleWith(
                APPLICATION_PROBLEM_JSON))
            .andExpect(jsonPath("$.status").value(400))
            .andExpect(jsonPath("$.code").value("VALIDATION_FAILED"))
            .andExpect(jsonPath("$.violations[0].field")
                .value("items[0].quantity"))
            .andExpect(jsonPath("$.violations[0].rule")
                .value("Min"));

        verifyNoInteractions(service);
    }

    @Test
    void malformedJson_returns400WithoutParserDetails()
            throws Exception {

        mvc.perform(post("/orders")
                .header("Idempotency-Key", "it-key-3")
                .contentType(APPLICATION_JSON)
                .content("""
                    {"customerId":"C-101", "items":[}
                    """))
            .andExpect(status().isBadRequest())
            .andExpect(jsonPath("$.code").value("MALFORMED_JSON"));

        verifyNoInteractions(service);
    }

    @Test
    void missingHeader_returnsBindingError() throws Exception {
        mvc.perform(post("/orders")
                .contentType(APPLICATION_JSON)
                .content("""
                    {
                      "customerId":"C-101",
                      "items":[{"sku":"BOOK-1","quantity":1}]
                    }
                    """))
            .andExpect(status().isBadRequest())
            .andExpect(jsonPath("$.code")
                .value("REQUEST_BINDING_FAILED"));

        verifyNoInteractions(service);
    }

    @Test
    void duplicateOrder_returnsConflictCode() throws Exception {
        when(service.create(eq("it-key-4"), any(CreateOrderRequest.class)))
            .thenThrow(new DuplicateOrderException("internal detail"));

        mvc.perform(post("/orders")
                .header("Idempotency-Key", "it-key-4")
                .contentType(APPLICATION_JSON)
                .content("""
                    {
                      "customerId":"C-101",
                      "items":[{"sku":"BOOK-1","quantity":1}]
                    }
                    """))
            .andExpect(status().isConflict())
            .andExpect(jsonPath("$.status").value(409))
            .andExpect(jsonPath("$.code").value("ORDER_CONFLICT"))
            .andExpect(jsonPath("$.detail").value(
                "Order creation request conflicts with current data."));

        verify(service).create(eq("it-key-4"),
            any(CreateOrderRequest.class));
    }
}
~~~

### Which contracts do the assertions protect?

| Assertion | Contract verified | Not yet proved |
| --- | --- | --- |
| `status().isBadRequest()` | Validation/binding rejects request | No side effects in DB |
| `$.violations[0].field` | Violating field identified clearly, including nested lists | Business rules inside service |
| `$.code` | Client receives stable classification code | Audit/log record written properly |
| `verifyNoInteractions(service)` | Controller does not invoke mock service on invalid request | Background workers did not run |
| HTTP `409` and `ORDER_CONFLICT` | Advice translates domain exception properly | Real transaction rolled back |
| `Location`, `orderId` | Controller HTTP response is right | Real Order ID generated by PostgreSQL |

`@WebMvcTest` does not load application services/repositories by default. `@MockitoBean` here **creates a mock bean** for the missing service in the slice; do not use `enforceOverride=true` when there is no real service bean to override. `@Import(ApiErrorAdvice.class)` ensures the advice actually participates in the web context; in some Spring Boot setups, advice may already be component-scanned.

## 9. Method validation differs from `@RequestBody` validation

`@Valid @RequestBody` typically produces `MethodArgumentNotValidException` if the body DTO is invalid. However, constraints placed **directly** on method parameters—such as `@Min` on `@RequestParam`—or return-value validation follow a different handling path depending on Spring version, proxies, and method-validation configuration.

Example:

~~~java
@GetMapping("/orders/search")
List<OrderSummary> search(
        @RequestParam @Min(1) int page,
        @RequestParam @Min(1) int size) {
    return service.search(page, size);
}
~~~

In Spring MVC with built-in method validation support, method parameter errors may be represented as `HandlerMethodValidationException` rather than `MethodArgumentNotValidException`. If `@Validated` triggers AOP method validation under another configuration, the exception type may differ yet again. Do not test one branch and assume every constraint case hits the same handler.

To standardize the API:

1. List all input forms: JSON body, query, path, header, and method parameter constraints.
2. Add handling for `HandlerMethodValidationException` or the Spring-version equivalent; separate input errors from return-value errors.
3. For type mismatches (e.g., `page=abc`), verify `MethodArgumentTypeMismatchException` / the conversion path.
4. Write real tests for each failure mode, asserting HTTP status, error code, and appropriate field path.
5. Avoid turning **server return-value constraint violations** into HTTP `400` as if the client sent bad input.

When extending `ResponseEntityExceptionHandler`, check the protected method for method validation in your version and override the exact signature; do not add a duplicate `@ExceptionHandler` for an already handled path.

## 10. Business exceptions and data atomicity

Bean Validation only checks whether the request has valid structure and values per constraints. It does not know if the customer is active, the SKU has stock, or the request key was already used for another payload.

Suppose `POST /orders` receives valid data yet reuses `Idempotency-Key` with a different order's content. The service may throw `DuplicateOrderException`, and advice returns HTTP `409`. To assert zero side effects, you must verify real transactions and a real database.

### Success and failure flows

~~~mermaid
sequenceDiagram
    actor C as Client/Test
    participant MVC as Spring MVC
    participant S as OrderService
    participant DB as PostgreSQL
    participant O as Outbox
    C->>MVC: POST /orders
    alt Bean Validation fails
        MVC-->>C: 400 + VALIDATION_FAILED
        Note over S,DB: Service not called, no DB write
    else Data is valid
        MVC->>S: create(request)
        S->>DB: Check stock, idempotency
        alt Business conflict
            S-->>MVC: DuplicateOrderException
            MVC-->>C: 409 + ORDER_CONFLICT
        else Success
            S->>DB: INSERT orders + UPDATE stock
            S->>O: INSERT outbox in transaction
            DB-->>S: Commit
            S-->>MVC: OrderCreated
            MVC-->>C: 201 + Location
        end
    end
~~~

HTTP `400` or `409` is a **manifestation at the web boundary**. To conclude the transaction neither created orders/outbox rows nor deducted stock, you need an integration test with real service/repository beans and PostgreSQL Testcontainers. With asynchronous processing, also verify no unintended event was published once that branch finishes.

**Trap:** a test using `@MockitoBean OrderApplicationService` and `verifyNoInteractions(service)` can prove validation at the MVC layer, yet **does not** prove transactions, SQL, outbox, Kafka, or email.

## 11. Deeper integration test: verifying no data is written on invalid requests

This architectural example illustrates a real HTTP test using `@SpringBootTest(RANDOM_PORT)`, PostgreSQL Testcontainers, and `JdbcTemplate`. To run, the project needs the Spring Boot app, migrations creating the assumed tables, and the `POST /orders` endpoint from earlier; this is not a standalone program to copy and run directly.

Assume `products(sku, stock, unit_price)`, `orders(id, request_key, ...)`, and `outbox_events(id, request_key, ...)`. The test uses unique request keys/SKUs so it does not depend on other tests' data.

~~~java
import static org.assertj.core.api.Assertions.assertThat;

import java.math.BigDecimal;
import java.util.List;
import java.util.Map;
import java.util.UUID;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.web.client.TestRestTemplate;
import org.springframework.http.HttpEntity;
import org.springframework.http.HttpHeaders;
import org.springframework.http.HttpMethod;
import org.springframework.http.HttpStatus;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.test.annotation.DirtiesContext;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

@Testcontainers
@DirtiesContext(classMode = DirtiesContext.ClassMode.AFTER_CLASS)
@SpringBootTest(
    webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT
)
class OrderInvalidRequestIT {

    @Container
    static final PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16-alpine");

    @DynamicPropertySource
    static void postgresProperties(DynamicPropertyRegistry registry) {
        registry.add("spring.datasource.url", postgres::getJdbcUrl);
        registry.add("spring.datasource.username", postgres::getUsername);
        registry.add("spring.datasource.password", postgres::getPassword);
    }

    @Autowired TestRestTemplate http;
    @Autowired JdbcTemplate jdbc;

    @Test
    void zeroQuantity_doesNotCreateOrderOrOutbox() {
        String sku = "SKU-" + UUID.randomUUID();
        String requestKey = "it-" + UUID.randomUUID();

        jdbc.update(
            "INSERT INTO products(sku, stock, unit_price) VALUES (?, ?, ?)",
            sku, 7, new BigDecimal("100.00")
        );

        HttpHeaders headers = new HttpHeaders();
        headers.set("Idempotency-Key", requestKey);

        Map<String, Object> payload = Map.of(
            "customerId", "C-TEST",
            "items", List.of(
                Map.of("sku", sku, "quantity", 0)
            )
        );

        var response = http.exchange(
            "/orders", HttpMethod.POST,
            new HttpEntity<>(payload, headers), String.class
        );

        assertThat(response.getStatusCode())
            .isEqualTo(HttpStatus.BAD_REQUEST);

        Long orders = jdbc.queryForObject(
            "SELECT COUNT(*) FROM orders WHERE request_key = ?",
            Long.class, requestKey
        );
        Long outbox = jdbc.queryForObject(
            "SELECT COUNT(*) FROM outbox_events WHERE request_key = ?",
            Long.class, requestKey
        );
        Integer stock = jdbc.queryForObject(
            "SELECT stock FROM products WHERE sku = ?",
            Integer.class, sku
        );

        assertThat(orders).isZero();
        assertThat(outbox).isZero();
        assertThat(stock).isEqualTo(7);
    }
}
~~~

**Scope proved:** the request traverses the embedded HTTP server and Spring MVC, then the test queries real PostgreSQL to verify no order/outbox exists for the request key and stock remains unchanged. Choose appropriate transaction semantics: the fixture is inserted and committed via `JdbcTemplate` before the HTTP server thread processes the request; `@Transactional` on the JUnit method cannot roll back server-thread transactions under `RANDOM_PORT`.

**Limitation:** this test verifies invalid input blocked at the web boundary; it does not yet prove rollback between two writes when the outbox write fails. Another test must induce a failure **after** the service has performed part of its writes in the same transaction and then verify rollback. If the app has async consumers/schedulers, control them or isolate the environment when asserting no messages were emitted. `@DirtiesContext(AFTER_CLASS)` prevents a cached Spring context from pointing at a stopped class-scoped container; it does not replace cleanup inside classes with multiple methods.

If a database container is created exclusively for the class and stopped afterward, deleting rows individually before container teardown is not always necessary. With suites sharing a DB or having multiple methods, clean up by request key/SKU or use separate schemas; never `TRUNCATE` whole tables during parallel runs.

## 12. Security, 401/403, and exception handler boundaries

Security typically handles requests **before** Spring MVC controllers. When a request lacks a token or role, ordinary controller advice may not be called. Therefore:

- Use `AuthenticationEntryPoint` to standardize `401` authentication errors in the Security filter chain.
- Use `AccessDeniedHandler` to standardize `403` when permissions are insufficient.
- Keep the same error structure or error code at the client contract level while avoiding exposing internal details about the authentication provider.
- In `@WebMvcTest` with Spring Security, prepare `@WithMockUser` and `csrf()` if needed. Never disable filters and claim authorization was tested.
- `@WithMockUser` does not verify JWT signatures or real IdP integration; write separate security adapter/filter tests when that is the goal.

Illustrative setup for a POST test with CSRF protection:

~~~java
@Test
@WithMockUser(roles = "CUSTOMER")
void invalidRequestWithSecurityStillReturns400() throws Exception {
    mvc.perform(post("/orders")
            .with(csrf())
            .header("Idempotency-Key", "it-valid-security")
            .contentType(APPLICATION_JSON)
            .content("""
                {
                  "customerId":"C-101",
                  "items":[{"sku":"BOOK-1","quantity":0}]
                }
                """))
        .andExpect(status().isBadRequest());
}
~~~

You must import `@WithMockUser` and static `csrf()` from Spring Security Test, and the actual security policy must accept the constructed user/role. Stateless JWT setups typically have a different CSRF policy; do not add or remove CSRF as a trick to make tests green.

## 13. Designing a stable and safe error contract

### 13.1. Sorting, deduplicating, and identifying violating fields

Bean Validation does not guarantee a fixed ordering of field violations. If a test asserts `violations[0]` when a request has **two** invalid fields, the test can be flaky if the handler preserves provider order. One strategy is normalizing by:

1. Extracting field path and rule code.
2. Deduplicating entries if required by the contract.
3. Sorting by field path, then rule code.
4. Serializing into a consistent list.

The handler pattern in section 7 sorts entries. For requests violating a single field, testing `violations[0]` is simple; for multiple fields, assert the set of fields/rules or rely on an explicitly normalized ordering.

### 13.2. Localization should not alter error codes

Display messages may be localized via `MessageSource` and `Accept-Language`. Codes like `VALIDATION_FAILED`/`ORDER_CONFLICT` and field paths must still stay stable. Do not hardcode exact English sentences in tests if the application supports Vietnamese, unless the test is intentionally verifying localization.

### 13.3. Avoiding leaking infrastructure details

Avoid putting the following into error responses:

- Stack traces, internal Java classes/packages, SQL queries, sensitive DB constraint names.
- JDBC URLs/usernames/passwords, tokens, cookies, real emails, or Kafka record contents with PII.
- Raw exception messages from external providers.
- `rejectedValue` of fields that may contain private information.

For `5xx` errors, clients should receive a generic code and message; server logs may record the correlation ID and necessary exceptions per organizational security policy. Some systems add `traceId` to `ProblemDetail` for operators to look up logs, yet never use `traceId` as a secret or personally identifiable information.

### 13.4. Consistent status and headers

Beyond the JSON body, tests should check:

- HTTP status matches the `status` field in `ProblemDetail`.
- `Content-Type` is `application/problem+json` if `ProblemDetail` is chosen.
- `Location` is present on `201 Created` with a valid URL per contract.
- `Retry-After` if the API defines an explicit retry/rate-limit policy.
- Security and CORS headers remain the responsibility of the right layer; do not confuse CORS preflight failures with controller validation errors.

For a `POST` endpoint protected by CSRF/authorization, tests must traverse that security policy before expecting validation handlers to run.

## 14. Recommended HTTP error test matrix

| Scenario | Proposed HTTP contract | Web slice check | Deep integration check |
| --- | --- | --- | --- |
| Valid JSON, all fields valid | 201 + JSON + Location | Controller calls service with right input | Order/stock/outbox committed |
| `customerId` empty or blank | 400 + VALIDATION_FAILED | Field `customerId`, service not called | No DB write |
| `items=[]` | 400 + VALIDATION_FAILED | Field `items`, service not called | No order/outbox |
| `quantity=0` | 400 + VALIDATION_FAILED | Field `items[0].quantity` | Stock unchanged |
| `quantity=null` | 400 + VALIDATION_FAILED | Rule `NotNull` | Zero side effects |
| Syntactically invalid JSON | 400 + MALFORMED_JSON | No parser details leaked | No DB write |
| Valid JSON with wrong type | 400 + MALFORMED_JSON or defined binding code | Test binding/converter path | Does not enter business logic |
| Missing `Idempotency-Key` | 400 + REQUEST_BINDING_FAILED | Service not called | No order created |
| Header has blank value | Per header validation contract | Separate test; `required` is insufficient | Does not use bad key causing collisions |
| Duplicate/idempotency conflict | 409 + ORDER_CONFLICT | Advice maps exception properly | No unauthorized order/event created |
| Resource does not exist | 404 + business code | Advice mapping if from service | DB unchanged |
| Wrong Content-Type | 415 per routing/consumes | MVC response | Service not called |
| Wrong HTTP method | 405 per method mapping | MVC response | No DB write |
| Missing permission/CSRF | 401/403/redirect per security policy | Filter/security response | Does not enter service |
| DB temporarily unavailable | 5xx/503 per contract | Error mapping if simulated | Consistent timeouts, retries, and transactions |

This is not a mandate to run everything in one layer. **Web slices** should cover many input variants quickly and deterministically. **Full integration tests** pick critical paths to prove real transactions, databases, outbox, Kafka, and dependencies.

## 15. Common mistakes and fixes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Adding `@Valid` without a provider | Constraints do not execute as expected | Configure validation starter/provider and write negative tests |
| Using `@NotNull` for strings that must not be blank | `"   "` still passes | Use `@NotBlank` where appropriate |
| Using `int` while wanting to distinguish missing/null/0 | Easy to lose input distinction | Use `Integer` + `@NotNull` + `@Min` |
| Not validating nested items | Invalid quantities slip through | Use `List<@Valid Item>` and constraints inside items |
| Catching all exceptions and returning 400 | Server errors disguised as client errors | Classify exceptions and contract statuses |
| Returning `exception.getMessage()` directly | Leaks parser/DB/provider internals | Use controlled public codes and messages |
| Returning `rejectedValue` in errors | Can expose sensitive data | Return only field path and rule |
| Duplicate handler alongside `ResponseEntityExceptionHandler` | Ambiguous exception mapping | Override the right protected handler |
| Handling only `MethodArgumentNotValidException` | Misses headers, queries, method validation, JSON parsing | Map out all exception paths and test each |
| Assuming advice catches all 401/403 | Security filters can block before controller | Configure entry point / access denied handler |
| Asserting uncontrolled violation ordering | Flaky tests | Sort/deduplicate or assert order-independently |
| Using `@WebMvcTest` with mock service and concluding DB stayed clean | Does not verify transactions | Full integration test with PostgreSQL |
| Asserting only HTTP error status | Data/side effects might still change | Assert DB, outbox, and Kafka in appropriate tests |
| Swallowing cleanup errors or fake rollbacks | False-green suite, leftover data | Test real transactions and clean up by owner |
| Tests hitting production services outside CI | Flaky, unintended side effects | Testcontainers/HTTP stubs and isolated endpoints |
| Relying on localized messages to identify errors | Clients/tests break on language change | Use stable machine-readable `code` |

## 16. Applied exercise: payment errors and side effects

A system has `POST /payments` with a request containing `invoiceId`, `amount`, and `Idempotency-Key`. The application uses PostgreSQL tables `invoices`, `payments`, and `outbox_events`; a publisher emits `PaymentCaptured` to Kafka and a consumer calls a Ledger API.

**Requirements:**

1. Design the DTO with Jakarta Validation: `invoiceId` required; `amount` positive and non-null; idempotency header required. Explain where you check that an invoice actually exists.
2. Define `ProblemDetail` for three errors: invalid amount (`400`), invoice already paid (`409`), Ledger API temporarily unavailable (could be `503` per contract if an immediate response is required, or handled asynchronously if the workflow already accepted the request).
3. Write a `@WebMvcTest` verifying `amount = 0` returns `VALIDATION_FAILED` and does not call the service.
4. Write a full integration test via HTTP + PostgreSQL Testcontainers: invoice is `OPEN`, send an invalid request, verify no payment/outbox exists and the invoice is unchanged.
5. Write another test forcing an outbox write failure **after** the service has written the payment, proving the entire transaction rolls back.
6. When testing Kafka and the Ledger HTTP stub, describe the readiness wait condition and how to confirm no unintended requests were sent.

### Answer hints

| Part | Boundary-accurate design |
| --- | --- |
| DTO | `@NotBlank invoiceId`, `@NotNull @DecimalMin("0.01") amount` or appropriate currency rule |
| Invoice existence | Real service/repository, not trying to solve via simple string annotations |
| MVC validation | `MockMvc` + mock service, assert 400 and field `amount`, service not called |
| Duplicate payment | Domain exception mapped to 409, expected stable code |
| Rollback | Real service transaction, real DB and outbox; controlled fault injection |
| Kafka/Ledger | Kafka Testcontainers + HTTP stub, correlation ID, deadline, and exact side-effect checks |
| Cleanup | Fixtures by unique ID or fresh test DB/container; never delete other tests' data |

**Reasoning question:** if `@WebMvcTest` returns 400 and `verifyNoInteractions(paymentService)` passes, can you conclude that no production transaction or Kafka consumer will create side effects? **No.** That conclusion requires evidence from real running boundaries and cannot be inferred from a web slice.

## 17. Review checklist and completion criteria

- [ ] Clear boundary between JSON parsing, data binding, Bean Validation, and business validation.
- [ ] DTOs use the right constraints for null, blank, empty, range, and nested objects.
- [ ] Header/query/path inputs have dedicated tests, not only request body tests.
- [ ] `@RestControllerAdvice`/`ResponseEntityExceptionHandler` does not declare duplicate handlers.
- [ ] Error API responses have consistent HTTP status, `ProblemDetail`/envelope, and `code` per contract.
- [ ] Error codes and field paths are stable; messages can be localized without breaking clients.
- [ ] No parser details, SQL, stack traces, rejected values, or sensitive tokens are returned.
- [ ] Violation lists are sorted or tests do not depend on nondeterministic ordering.
- [ ] Tests cover valid requests, invalid bodies, malformed JSON, missing headers, and domain conflicts.
- [ ] `@WebMvcTest` verifies the service is not called when web validation blocks a request.
- [ ] Spring Security `401/403` are handled at the right filter boundary when required.
- [ ] Full integration tests verify the database remains unchanged after critical invalid requests.
- [ ] Transaction commit/rollback and outbox are verified against real PostgreSQL when in scope.
- [ ] Kafka/outbound HTTP have dedicated tests with Testcontainers or appropriate stubs when needed.
- [ ] Fixtures, correlation IDs, and cleanup are isolated enough for single runs and full CI suites.
- [ ] Test results do not rely solely on HTTP status; both allowed and forbidden side effects are checked.

**Conclusion:** Bean Validation catches malformed data at the HTTP boundary; exception handlers translate failures into consistent, actionable, and safe error payloads for clients. Still, a correct HTTP response is only one layer of evidence. Trustworthy integration tests clearly distinguish what the web slice proved from whether real transactions, PostgreSQL, Kafka, and external dependencies behaved properly or avoided unintended side effects.
