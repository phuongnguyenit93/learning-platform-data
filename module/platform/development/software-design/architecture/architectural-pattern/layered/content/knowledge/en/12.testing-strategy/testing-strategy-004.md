# Testing the Presentation Layer for Inputs, Response Contracts, and Error Mapping

> Chapter: **Testing Strategy**

In the **SOFTWARE_DESIGN_ARCHITECTURE_ARCHITECTURAL_PATTERN_LAYERED** module, we learn how to organize software using a layered architecture. This lesson focuses on how to test the Presentation layer: verifying that requests are accepted and validated properly, data is translated into appropriate Application calls, responses conform to the API contract, and errors map to consistent responses.

The Presentation layer typically consists of controllers, request/response DTOs, data mappers, protocol configurations, and HTTP-boundary error handlers. Tests at this layer help catch integration issues between Spring MVC, validation, Jackson, and the API contract. They do not replace business-rule or persistence testing; the goal is to verify what clients observe when interacting with the application.

## 1. What must the Presentation layer guarantee?

Consider the `POST /orders` API. The client sends JSON containing product ID, quantity, and shipping address. The controller receives the request, checks input structure, converts the data into a command, and calls the use case. Then the controller maps the result to JSON, returns an HTTP status, and may add a `Location` header.

Presentation tests should address these questions:

- Are properly formatted requests routed to the right use case with accurate data?
- Are requests with missing fields, wrong types, or validation violations rejected before calling Application?
- Do responses have the published HTTP status, content type, headers, and JSON structure?
- Are business errors such as an unsellable product translated into stable API error codes?
- Do technical failures avoid leaking stack traces, SQL, or internal details externally?
- Could changes in DTOs, Jackson, or Spring configuration accidentally break the API contract?

These are boundary behaviors. For example, Presentation can verify that `quantity` is positive because that is an input condition of the endpoint. Whether a product is currently on sale or a customer is allowed to buy it belongs to business rules and should be tested in Domain/Application.

## 2. Distinguishing controller tests from full-system tests

In Spring, several testing approaches fit different scopes:

| Testing approach | Scope | When to use |
|---|---|---|
| Plain controller unit test | Calls Java methods directly without running the Spring MVC pipeline | Very small conversion logic that does not rely on binding/validation/serialization |
| `@WebMvcTest` with MockMvc | Loads the web slice, running routing, binding, validation, controller advice, and relevant serialization | Fast testing of a controller's HTTP contract |
| `MockMvcBuilders.standaloneSetup(...)` | Builds a minimal MVC pipeline around selected controllers | Focused testing when a Spring application context is not needed |
| `@SpringBootTest` with MockMvc or HTTP client | Loads broader application, possibly including security, configuration, and real beans | Integration testing of web configuration and multiple collaborating components |

For the purposes of this lesson, `@WebMvcTest` and MockMvc are usually a balanced choice. Requests flow through Spring MVC just as in production, while Application services can be mocked to control outcomes. This keeps tests focused on Presentation behavior rather than depending on a database or external services.

Do not use plain unit tests calling `controller.create(request)` directly to conclude that `@Valid` works. When calling a Java method directly, Spring MVC does not perform request binding, Bean Validation, exception resolution, or JSON serialization. Those behaviors must be tested through the MVC pipeline.

## 3. Building an example API and data contract

Suppose an order-creation API accepts a request like:

```json
{
  "productId": "a4b1c4c0-2c9d-4a2d-8c9a-8e3b5a8a1001",
  "quantity": 2,
  "shippingAddress": "12 Nguyen Hue, District 1"
}
```

The request DTO represents the input contract:

The application requires a Jakarta Bean Validation implementation on the classpath, commonly added via `spring-boot-starter-validation` in Spring Boot projects.

```java
public record CreateOrderRequest(
    @NotNull UUID productId,
    @NotNull @Positive Integer quantity,
    @NotBlank @Size(max = 300) String shippingAddress
) {}
```

The response DTO represents the exposed data:

```java
public record OrderResponse(
    UUID id,
    BigDecimal total,
    String status
) {}
```

The controller converts requests into commands and results into responses:

```java
@RestController
@RequestMapping("/orders")
public class OrderController {
    private final CreateOrderUseCase createOrder;

    public OrderController(CreateOrderUseCase createOrder) {
        this.createOrder = createOrder;
    }

    @PostMapping
    ResponseEntity<OrderResponse> create(
            @Valid @RequestBody CreateOrderRequest request) {
        var command = new CreateOrderCommand(
            request.productId(), request.quantity(),
            request.shippingAddress());
        var result = createOrder.execute(command);
        var response = new OrderResponse(
            result.orderId(), result.total(), result.status());

        URI location = URI.create("/orders/" + result.orderId());
        return ResponseEntity.created(location).body(response);
    }
}
```

Package declarations, imports, and command/result definitions are omitted for brevity. The controller does not decide order-creation rules itself; it only translates between the HTTP contract and the Application API.

## 4. Testing valid requests and data mapping

With `@WebMvcTest`, you can load only the controller and mock the use case:

```java
@WebMvcTest(OrderController.class)
@Import(ApiExceptionHandler.class)
class OrderControllerWebTest {
    @Autowired
    MockMvc mockMvc;

    @MockBean
    CreateOrderUseCase createOrder;

    @Test
    void createsOrderAndReturnsHttpContract() throws Exception {
        UUID productId = UUID.fromString(
            "a4b1c4c0-2c9d-4a2d-8c9a-8e3b5a8a1001");
        UUID orderId = UUID.fromString(
            "b5c2d5d1-3d0e-5b3e-9d0b-9f4c6b9b2002");

        given(createOrder.execute(any(CreateOrderCommand.class)))
            .willReturn(new CreateOrderResult(
                orderId, new BigDecimal("125000.00"), "PENDING"));

        mockMvc.perform(post("/orders")
                .contentType(MediaType.APPLICATION_JSON)
                .accept(MediaType.APPLICATION_JSON)
                .content("""
                    {
                      "productId": "%s",
                      "quantity": 2,
                      "shippingAddress": "12 Nguyen Hue"
                    }
                    """.formatted(productId)))
            .andExpect(status().isCreated())
            .andExpect(content().contentTypeCompatibleWith(
                MediaType.APPLICATION_JSON))
            .andExpect(header().string("Location", "/orders/" + orderId))
            .andExpect(jsonPath("$.id").value(orderId.toString()))
            .andExpect(jsonPath("$.total").value(125000.0))
            .andExpect(jsonPath("$.status").value("PENDING"));

        then(createOrder).should().execute(argThat(command ->
            command.productId().equals(productId)
                && command.quantity() == 2
                && command.shippingAddress().equals("12 Nguyen Hue")));
    }
}
```

The snippet illustrates Mockito BDD and MockMvc; `CreateOrderUseCase`, `CreateOrderCommand`, and `CreateOrderResult` belong to Application. The test verifies both sides of the boundary:

- **Incoming request:** JSON is bound into the DTO, and fields are mapped accurately into the command.
- **Outgoing response:** the controller returns `201 Created`, JSON content type, the `Location` header, and the expected response fields.

Checking only `status().isCreated()` is not enough. A controller could return the right status with the wrong body, missing headers, or renamed JSON fields. Verify the parts of the contract that clients actually rely on.

## 5. Testing validation and malformed requests

With `@Valid`, Spring MVC validates before invoking the controller method. You can test an invalid field:

```java
@Test
void rejectsNonPositiveQuantityBeforeCallingUseCase() throws Exception {
    mockMvc.perform(post("/orders")
            .contentType(MediaType.APPLICATION_JSON)
            .content("""
                {
                  "productId": "a4b1c4c0-2c9d-4a2d-8c9a-8e3b5a8a1001",
                  "quantity": 0,
                  "shippingAddress": "12 Nguyen Hue"
                }
                """))
        .andExpect(status().isBadRequest())
        .andExpect(jsonPath("$.code").value("INVALID_REQUEST"))
        .andExpect(jsonPath("$.violations[0].field").value("quantity"));

    verifyNoInteractions(createOrder);
}
```

This test proves the request is rejected before calling Application. You should also add cases for missing `productId`, missing `quantity`, blank addresses, or overly long addresses according to the contract. You do not need a separate test for every possible value; select important boundaries such as null, empty, min/max, and wrong types.

Syntactically invalid JSON or payloads that cannot deserialize into the DTO also need testing:

```java
@Test
void rejectsMalformedJson() throws Exception {
    mockMvc.perform(post("/orders")
            .contentType(MediaType.APPLICATION_JSON)
            .content("{\"productId\":"))
        .andExpect(status().isBadRequest())
        .andExpect(jsonPath("$.code").value("MALFORMED_JSON"));

    verifyNoInteractions(createOrder);
}
```

Validation errors and JSON parse errors can both return HTTP 400, yet internal error codes help clients distinguish invalid field values from unreadable bodies. If the API does not need to distinguish them, a shared code may be used; what matters is that behavior is stable and documented in the contract.

In addition, consider testing unsupported `Content-Type` (typically 415), incompatible `Accept` headers if the API uses content negotiation, and missing required headers. Only add cases relevant to the endpoint's actual protocol.

## 6. Standardizing error responses with Controller Advice

Each controller should not invent its own error structure. `@RestControllerAdvice` lets you map exceptions into consistent responses at the web boundary.

Example error structure:

```java
public record FieldViolation(String field, String message) {}

public record ApiError(
    String code,
    List<FieldViolation> violations
) {}
```

A handler can process validation errors, malformed JSON, and business errors:

```java
@RestControllerAdvice
public class ApiExceptionHandler {
    @ExceptionHandler(MethodArgumentNotValidException.class)
    ResponseEntity<ApiError> invalidRequest(
            MethodArgumentNotValidException exception) {
        var violations = exception.getBindingResult().getFieldErrors()
            .stream()
            .map(error -> new FieldViolation(
                error.getField(), error.getDefaultMessage()))
            .toList();

        return ResponseEntity.badRequest()
            .body(new ApiError("INVALID_REQUEST", violations));
    }

    @ExceptionHandler(HttpMessageNotReadableException.class)
    ResponseEntity<ApiError> malformedJson(
            HttpMessageNotReadableException exception) {
        return ResponseEntity.badRequest()
            .body(new ApiError("MALFORMED_JSON", List.of()));
    }

    @ExceptionHandler(ProductNotSellableException.class)
    ResponseEntity<ApiError> productNotSellable(
            ProductNotSellableException exception) {
        return ResponseEntity.status(HttpStatus.CONFLICT)
            .body(new ApiError("PRODUCT_NOT_SELLABLE", List.of()));
    }
}
```

In this example, `ProductNotSellableException` is a business error propagated by Application to the web boundary. HTTP 409 is chosen because the product's current state conflicts with placing an order; another API might choose a different status based on its semantics and published contract. There is no single mandatory mapping for every system.

When handling validation, prefer stable error codes and field names. Message strings can be localized or change across library versions; clients should not have to parse message text to drive control logic.

## 7. Testing error mapping from Application to HTTP

To test business errors, mock the use case to throw an exception and assert the response:

```java
@Test
void mapsBusinessConflictToStableApiError() throws Exception {
    given(createOrder.execute(any(CreateOrderCommand.class)))
        .willThrow(new ProductNotSellableException());

    mockMvc.perform(post("/orders")
            .contentType(MediaType.APPLICATION_JSON)
            .content("""
                {
                  "productId": "a4b1c4c0-2c9d-4a2d-8c9a-8e3b5a8a1001",
                  "quantity": 2,
                  "shippingAddress": "12 Nguyen Hue"
                }
                """))
        .andExpect(status().isConflict())
        .andExpect(jsonPath("$.code").value("PRODUCT_NOT_SELLABLE"))
        .andExpect(jsonPath("$.violations").isEmpty());
}
```

This test requires no database. It verifies that when Application signals a known business error, Presentation translates it into the right HTTP status and payload. Tests should cover key errors such as resource not found, state conflict, unauthorized/forbidden, and validation failures.

Do not map every exception indiscriminately to 400 or 500. For example:

| Scenario | Common HTTP status | What to check |
|---|---:|---|
| Malformed JSON or invalid DTO | 400 | Appropriate error code and field info |
| Resource not found | 404 | Does not expose queries or stack traces |
| Current state conflicts with operation | 409 | Stable error code, actionable payload |
| Caller not authenticated | 401 | Challenge behavior and relevant headers if applicable |
| Caller lacks permission | 403 | Does not return sensitive data |
| Unexpected error | 500 | Generic response without leaking internal details |

These are common guidelines, not a rigid mapping table for every API. Base choices on HTTP semantics, the existing contract, and client requirements.

## 8. Checking the response contract more thoroughly

A response contract is more than parseable JSON. It also includes status, headers, data types, null/optional rules, and field semantics.

When testing responses, consider:

- **Status code:** `201 Created` when creating a resource, `200 OK` for reads or successful operations per contract, `204 No Content` when there is no body.
- **Content type:** `application/json` or a versioned media type if the API uses one.
- **Headers:** `Location` when creating resources, `ETag`, `Cache-Control`, pagination headers, or correlation IDs if published.
- **Body:** field names, data types, date/time formatting, decimals, enums, and nested structures.
- **Nulls and optional fields:** whether fields are omitted or returned as `null`, and what defaults apply.
- **No internal leaks:** responses must not contain JPA entities, lazy proxies, stack traces, SQL, table names, or secrets.

For monetary amounts, define whether the API uses JSON numbers or strings and clarify rounding/currency rules. For timestamps, define the timezone and format, typically ISO-8601. These details need tests because Jackson configuration changes can alter payloads without touching the controller.

If responses are large or consumed by multiple clients, you can add contract tests based on OpenAPI or consumer-driven contracts. Contract tests help catch breaking changes like removed fields, type changes, or altered status codes. Still, they do not replace testing actual controller and exception handler behavior.

## 9. Testing security and related web components

If an endpoint requires authentication or authorization, Presentation tests should also verify the security boundary:

- Unauthenticated requests receive an appropriate response, typically 401.
- Authenticated users without permission receive 403.
- Authorized users reach the controller and Application.
- User identity is taken from the security context or trusted principal, never trusting an arbitrary `customerId` sent by the client if the API disallows it.

In Spring Security, you can use test annotations like `@WithMockUser` or request post-processors to supply a principal. When a test slice loads the security filter chain, configure test users and CSRF tokens accurately for the endpoint; do not disable all filters just to make tests pass if your goal is verifying security.

If a test is solely intended to check validation and response mapping, you can configure test security appropriately to reduce noise, provided a separate test suite verifies authentication/authorization. Never mistake a security-bypassed controller test for proof that a production endpoint is properly protected.

## 10. Testing serialization and binding configuration

Jackson and Spring MVC participate in converting JSON to DTOs and DTOs to responses. Changes such as property renaming, enum serialization, date formats, unknown field handling, or null settings can break clients.

Tests should cover published rules:

- Malformed UUIDs are rejected with the defined error response.
- Unsupported enum values produce a stable error response.
- Dates and times serialize in the expected format and timezone.
- Optional fields behave properly when omitted or set to `null`.
- Responses do not accidentally serialize extra internal entity properties.

You do not need to test all default Jackson behaviors. Focus on points clients depend on or custom configurations that risk altering the contract.

## 11. Keeping Presentation tests independent of business logic and database

In `@WebMvcTest`, Application use cases are typically mocked. This is intentional: the test aims to verify that the controller invokes the right contract and renders the right response, without verifying order-creation logic or SQL queries.

Responsibilities should be divided as follows:

| Test | What it verifies |
|---|---|
| Presentation/Web slice | Routing, binding, validation, DTO mapping, HTTP status, headers, JSON, and error mapping |
| Application unit test | Use case orchestration, repository/port calls, application error translation |
| Domain unit test | Business rules and invariants |
| Persistence integration test | Queries, mapping, transactions, and database constraints |
| End-to-end/integration test | A few critical flows spanning multiple layers in a production-like setup |

When mocking use cases, tests do not prove real business rules execute. Using a real database in every controller test makes tests slow and harder to isolate. Keep most Presentation tests fast with web slices, complemented by selective integration tests verifying the layers work together properly.

## 12. Common pitfalls in controller tests

- **Calling controller methods directly:** bypasses binding, validation, filters, exception handlers, and serialization.
- **Checking only status codes:** misses incorrect bodies or headers.
- **Mocking too many internal details:** couples tests to implementation instead of observable contracts.
- **Not verifying the use case was not called on invalid requests:** validation might be misconfigured while generic status checks still pass.
- **Asserting raw message strings instead of stable error codes:** makes tests brittle when language or validator versions change.
- **Returning JPA entities directly in responses:** risks exposing storage structure or triggering lazy loading.
- **Disabling security filters in all tests:** leaves a key part of the endpoint contract untested.
- **Using `@SpringBootTest` for every case:** increases runtime and complicates diagnosis when only the MVC slice needs testing.

## 13. Presentation test suite checklist

For each important endpoint, verify:

1. Valid requests are bound and converted into the right command.
2. Required fields, value ranges, and invalid formats are rejected.
3. Malformed JSON or unsupported media types are handled according to the contract.
4. The use case is not called when the request is rejected at Presentation.
5. Responses have the right status, content type, headers, and body.
6. Key business errors map to stable statuses and error codes.
7. Unexpected errors do not leak stack traces, SQL, or sensitive info.
8. Authentication and authorization are tested if the endpoint requires security.
9. Changes to DTOs or serialization do not silently break the client contract.

You do not need a separate test for every possible input combination. Prioritize success cases, valid/invalid boundaries, common errors, and parts of the contract with major client impact.

## Takeaways

- Presentation tests verify the HTTP contract: request binding, validation, DTO conversion, status codes, headers, response bodies, and error mapping.
- Use MockMvc with `@WebMvcTest` to exercise the Spring MVC pipeline while mocking Application use cases.
- Direct controller method calls do not test `@Valid`, JSON binding, serialization, or `@RestControllerAdvice`.
- Test both success and error responses; prefer stable error codes over brittle message string assertions.
- Keep Presentation tests separate from Domain and persistence so tests remain fast and easy to isolate; add integration tests for critical cross-layer flows.
- Security, serialization, and headers are also part of the endpoint contract whenever clients depend on them.
