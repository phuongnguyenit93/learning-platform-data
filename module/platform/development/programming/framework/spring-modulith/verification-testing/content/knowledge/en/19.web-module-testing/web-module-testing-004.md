# Verifying Responses and Input Errors

## Learning Objectives

After this lesson, you will be able to:

1. Describe the **HTTP response contract** of a web adapter: status code, `Content-Type`, headers, JSON structure, and error content.
2. Distinguish valid requests, Bean Validation violations, unreadable JSON, unsupported media types, and business rule errors.
3. Use `@ApplicationModuleTest` combined with `@AutoConfigureMockMvc` and `MockMvc` to test the controller together with the **real service inside the module**, while mocking a cross-module dependency.
4. Standardize error bodies using `ProblemDetail` and `@RestControllerAdvice`, avoiding assertions tied to Spring's default error messages.
5. Verify that invalid requests are rejected **before executing business logic** and do not invoke external module APIs.
6. Design regression tests for validation, serialization, content negotiation, security, and exception handling.
7. Combine web module tests with `ApplicationModules.verify()`, event tests, database tests, and CI quality gates.

This lesson is part of the **Web module testing** chapter in the **SPRING_MODULITH_VERIFICATION_TESTING** track. This track aims at verifying Spring Modulith architectural boundaries and practicing `@ApplicationModuleTest`, event testing, database testing, and integration testing. Specifically, this lesson focuses on a very practical capability: **HTTP responses must honor the contract, and invalid input must be blocked at the right layer**.

> **Sample code versions:** Spring Boot **3.4–3.5**, Spring Framework **6.2**, Spring Modulith **1.3–1.4**, Java **17+**, JUnit 5, Spring MVC, and Bean Validation. In Spring Boot 4, some test packages and starters have been reorganized; when applying, choose dependencies/imports matching your actual version set. `@MockitoBean` used in the examples is available since Spring Framework 6.2.

## 1. A Response Contract Is More Than an HTTP Status

Suppose the `orders` module exposes the endpoint:

```http
POST /orders
Content-Type: application/json
Accept: application/json

{"sku":"BK-42","quantity":2}
```

A valid request might receive:

```http
HTTP/1.1 201 Created
Content-Type: application/json
Location: /orders/ord-bk-42-2

{"id":"ord-bk-42-2","sku":"BK-42","quantity":2,"state":"CREATED"}
```

A test that only checks `201` will **fail to detect** if the `id` field is renamed, `quantity` is serialized improperly, or the `Location` header disappears.

To protect the external contract of the module, check the parts meaningful to clients:

| Component | Example Assertion | Issue It Can Detect |
| --- | --- | --- |
| HTTP status | `201 Created` | Controller returns 200 instead of 201 |
| `Content-Type` | Compatible with `application/json` | Response returns plain text or HTML |
| `Location` header | `/orders/ord-bk-42-2` | API omits the new resource URI |
| Key JSON fields | `id`, `sku`, `quantity`, `state` | Unexpected DTO/serializer changes |
| Error info with stable code | `INVALID_INPUT`, `OUT_OF_STOCK` | Client cannot classify errors |
| Side effects | Stock service not called on bad input | Validation skipped or runs too late |

**Not every response needs all of the fields above.** For instance, an endpoint returning `204 No Content` should not be forced to have a JSON body. Write tests according to **the API contract your team decided**, not a fixed set of matchers.

## 2. Classifying Errors Before Writing Test Code

A rejected request can fail at multiple stages:

```mermaid
flowchart TD
    R["POST /orders"] --> M{"Valid Content-Type?"}
    M -->|"No"| E415["415 Unsupported Media Type"]
    M -->|"Yes"| J{"Can read JSON and bind DTO?"}
    J -->|"No"| E400A["400: MALFORMED_JSON"]
    J -->|"Yes"| V{"Passes Bean Validation?"}
    V -->|"No"| E400B["400: INVALID_INPUT"]
    V -->|"Yes"| S["OrderService processes"]
    S --> D{"Sufficient stock?"}
    D -->|"No"| E409["409: OUT_OF_STOCK"]
    D -->|"Yes"| OK["201 Created"]
```

Scenarios to distinguish:

| Scenario | Example | Expected Status | What Is Being Tested |
| --- | --- | --- | --- |
| Success | Properly formatted SKU, valid quantity, enough stock | `201` | Controller + service + serialization |
| Bean Validation violation | Empty SKU, quantity of 0 | `400` | `@Valid`, `@NotBlank`, `@Min` |
| Unreadable JSON | Missing brace or string text for quantity | `400` | JSON parser and `HttpMessageConverter` |
| Missing required body | No request body sent | `400` | `@RequestBody` and message converter |
| Wrong `Content-Type` | Sending `text/plain` instead of JSON | `415` | `consumes` condition |
| Unacceptable response media type | `Accept: application/xml` when endpoint produces only JSON | `406` | `produces` condition |
| Business rule violation | Valid SKU but out of stock | `409` | Service and exception mapping |

`400` does not mean everything comes from Bean Validation. Syntactically invalid JSON usually never produces a DTO for the validator to run; conversely, an out-of-stock SKU is neither a syntax error nor invalid input data, but a **business condition**.

## 3. Designing the Example Around Spring Modulith Boundaries

The `com.acme.shop` application has two sibling modules:

```text
src/main/java/com/acme/shop/
├── ShopApplication.java
├── catalog/                            <- catalog module
│   └── StockAvailability.java         <- published API
└── orders/                             <- orders module
    ├── OrderSubmission.java           <- published API
    ├── PlacedOrder.java                <- business result
    ├── internal/
    │   ├── OrderSubmissionService.java
    │   └── OutOfStockException.java
    └── web/
        ├── OrderController.java
        └── OrderErrorAdvice.java

src/test/java/com/acme/shop/
├── ModuleArchitectureTests.java
└── orders/
    └── OrdersResponseContractTests.java
```

```mermaid
flowchart LR
    H["HTTP client"] --> W["orders.web<br/>OrderController"]
    subgraph O["module orders"]
        W --> S["internal<br/>OrderSubmissionService"]
        A["web<br/>OrderErrorAdvice"]
    end
    S -->|"StockAvailability"| C["module catalog<br/>API"]
```

`orders.web` is a web adapter **belonging to the `orders` module**, not an independent application module. The dependency `orders → catalog` arises because the service uses the `catalog.StockAvailability` API type.

Place the Spring Boot class at the root:

```java
// src/main/java/com/acme/shop/ShopApplication.java
package com.acme.shop;

import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;

@SpringBootApplication
public class ShopApplication {

    public static void main(String[] args) {
        SpringApplication.run(ShopApplication.class, args);
    }
}
```

Public API of the `catalog` module:

```java
// src/main/java/com/acme/shop/catalog/StockAvailability.java
package com.acme.shop.catalog;

public interface StockAvailability {
    boolean hasEnough(String sku, int quantity);
}
```

Contract and result of the `orders` module:

```java
// src/main/java/com/acme/shop/orders/OrderSubmission.java
package com.acme.shop.orders;

public interface OrderSubmission {
    PlacedOrder place(String sku, int quantity);
}
```

```java
// src/main/java/com/acme/shop/orders/PlacedOrder.java
package com.acme.shop.orders;

public record PlacedOrder(
        String id, String sku, int quantity, String state) {
}
```

In production, teams often separate web adapter response DTOs from domain models to avoid serialization coupling. The example shares `PlacedOrder` so the lesson stays focused on **responses and input errors**, rather than multi-layer DTO mapping.

## 4. Real Service and Business Error

```java
// src/main/java/com/acme/shop/orders/internal/OutOfStockException.java
package com.acme.shop.orders.internal;

public class OutOfStockException extends RuntimeException {

    public OutOfStockException(String sku) {
        super("Requested product is unavailable");
    }
}
```

```java
// src/main/java/com/acme/shop/orders/internal/OrderSubmissionService.java
package com.acme.shop.orders.internal;

import com.acme.shop.catalog.StockAvailability;
import com.acme.shop.orders.OrderSubmission;
import com.acme.shop.orders.PlacedOrder;
import java.util.Locale;
import org.springframework.stereotype.Service;

@Service
class OrderSubmissionService implements OrderSubmission {

    private final StockAvailability stock;

    OrderSubmissionService(StockAvailability stock) {
        this.stock = stock;
    }

    @Override
    public PlacedOrder place(String sku, int quantity) {
        if (!stock.hasEnough(sku, quantity)) {
            throw new OutOfStockException(sku);
        }

        String id = "ord-" + sku.toLowerCase(Locale.ROOT)
                + "-" + quantity;

        return new PlacedOrder(id, sku, quantity, "CREATED");
    }
}
```

Generating the ID from SKU and quantity is only so tests have **deterministic** data. Production applications must use real ID generation with persistence management and transaction checks. Do not use this string concatenation as a production identifier design.

In `@ApplicationModuleTest` defaulting to `STANDALONE`, Spring creates `orders`'s real service without bootstrapping the implementation in `catalog`. Therefore, the test will use `@MockitoBean StockAvailability` to determine the stock check result.

## 5. Controller: Explicitly Defining the Response Contract

```java
// src/main/java/com/acme/shop/orders/web/OrderController.java
package com.acme.shop.orders.web;

import com.acme.shop.orders.OrderSubmission;
import com.acme.shop.orders.PlacedOrder;
import jakarta.validation.Valid;
import jakarta.validation.constraints.Max;
import jakarta.validation.constraints.Min;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.NotNull;
import jakarta.validation.constraints.Pattern;
import java.net.URI;
import org.springframework.http.MediaType;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/orders")
public class OrderController {

    private final OrderSubmission orders;

    public OrderController(OrderSubmission orders) {
        this.orders = orders;
    }

    @PostMapping(
            consumes = MediaType.APPLICATION_JSON_VALUE,
            produces = MediaType.APPLICATION_JSON_VALUE
    )
    public ResponseEntity<PlacedOrder> create(
            @Valid @RequestBody CreateOrderRequest request) {

        PlacedOrder placed = orders.place(
                request.sku(), request.quantity());

        return ResponseEntity
                .created(URI.create("/orders/" + placed.id()))
                .body(placed);
    }

    public record CreateOrderRequest(
            @NotBlank(message = "sku is required")
            @Pattern(
                    regexp = "[A-Z]{2}-[0-9]{2}",
                    message = "sku has invalid format"
            )
            String sku,

            @NotNull(message = "quantity is required")
            @Min(value = 1, message = "quantity must be positive")
            @Max(value = 5, message = "quantity exceeds per-order limit")
            Integer quantity
    ) {
    }
}
```

The choices in the controller are intentional:

| Component | Meaning |
| --- | --- |
| `@RequestBody` | Converts JSON request body into `CreateOrderRequest` |
| `@Valid` | Instructs Bean Validation to check constraints on the DTO |
| `@NotBlank` + `@Pattern` | SKU must be non-blank and follow a format like `BK-42` |
| `@NotNull` + `@Min` + `@Max` | Quantity is required, between 1 and 5 |
| `consumes = application/json` | Only accepts bodies with supported media type |
| `produces = application/json` | Declares media type of the success response |
| `ResponseEntity.created(...)` | Returns `201 Created` and `Location` header |

**Why `Integer` instead of `int`?** A JSON payload missing `quantity` can bind to `null` and be caught by `@NotNull`. Using primitive `int` could let default values or deserialization behavior obscure the difference between **missing field** and **value 0**.

**Note on Bean Validation:** `@Valid` only triggers validation when a compatible validator is on the classpath, typically via `spring-boot-starter-validation`. Without the starter/provider, validation tests may not behave as expected.

## 6. Standardizing Errors with ProblemDetail

Without a consistent error contract, clients struggle to distinguish a `400` from malformed JSON from a `400` from constraint violations. Spring Framework 6 supports `ProblemDetail` per **RFC 9457**.

Example JSON when validation fails:

```json
{
  "type": "about:blank",
  "title": "Invalid request",
  "status": 400,
  "detail": "Request fields violate validation rules",
  "code": "INVALID_INPUT",
  "violations": [
    {"field": "quantity", "message": "quantity must be positive"},
    {"field": "sku", "message": "sku is required"}
  ]
}
```

The fields `type`, `title`, `status`, `detail`, and `instance` are standard problem detail members. `code` and `violations` are **application-designed extensions**, not fields every Spring Boot API automatically returns identically.

`ProblemDetail` lets you add extensions using `setProperty(...)`. When Jackson serializes it, extension properties are placed into the JSON, making it convenient for clients to handle machine-readable error codes.

### Implementing `@RestControllerAdvice`

To handle standard Spring MVC errors, extend `ResponseEntityExceptionHandler` instead of writing overlapping `@ExceptionHandler` methods for the same exception types:

```java
// src/main/java/com/acme/shop/orders/web/OrderErrorAdvice.java
package com.acme.shop.orders.web;

import com.acme.shop.orders.internal.OutOfStockException;
import java.util.Comparator;
import java.util.Map;
import org.springframework.http.HttpHeaders;
import org.springframework.http.HttpStatus;
import org.springframework.http.HttpStatusCode;
import org.springframework.http.ProblemDetail;
import org.springframework.http.ResponseEntity;
import org.springframework.http.converter.HttpMessageNotReadableException;
import org.springframework.validation.FieldError;
import org.springframework.web.HttpMediaTypeNotSupportedException;
import org.springframework.web.bind.MethodArgumentNotValidException;
import org.springframework.web.bind.annotation.ExceptionHandler;
import org.springframework.web.bind.annotation.RestControllerAdvice;
import org.springframework.web.context.request.WebRequest;
import org.springframework.web.servlet.mvc.method.annotation
        .ResponseEntityExceptionHandler;

@RestControllerAdvice
public class OrderErrorAdvice extends ResponseEntityExceptionHandler {

    @Override
    protected ResponseEntity<Object> handleMethodArgumentNotValid(
            MethodArgumentNotValidException exception,
            HttpHeaders headers,
            HttpStatusCode status,
            WebRequest request) {

        var violations = exception.getBindingResult()
                .getFieldErrors()
                .stream()
                .sorted(Comparator.comparing(FieldError::getField))
                .map(field -> Map.of(
                        "field", field.getField(),
                        "message", String.valueOf(
                                field.getDefaultMessage())))
                .toList();

        ProblemDetail problem = problem(
                HttpStatus.BAD_REQUEST,
                "Invalid request",
                "Request fields violate validation rules",
                "INVALID_INPUT");
        problem.setProperty("violations", violations);

        return handleExceptionInternal(
                exception, problem, headers, status, request);
    }

    @Override
    protected ResponseEntity<Object> handleHttpMessageNotReadable(
            HttpMessageNotReadableException exception,
            HttpHeaders headers,
            HttpStatusCode status,
            WebRequest request) {

        ProblemDetail problem = problem(
                HttpStatus.BAD_REQUEST,
                "Malformed request",
                "Request body is missing or cannot be read",
                "MALFORMED_JSON");

        return handleExceptionInternal(
                exception, problem, headers, status, request);
    }

    @Override
    protected ResponseEntity<Object> handleHttpMediaTypeNotSupported(
            HttpMediaTypeNotSupportedException exception,
            HttpHeaders headers,
            HttpStatusCode status,
            WebRequest request) {

        ProblemDetail problem = problem(
                HttpStatus.UNSUPPORTED_MEDIA_TYPE,
                "Unsupported media type",
                "Send a JSON request body",
                "UNSUPPORTED_MEDIA_TYPE");

        return handleExceptionInternal(
                exception, problem, headers, status, request);
    }

    @ExceptionHandler(OutOfStockException.class)
    public ProblemDetail handleOutOfStock(
            OutOfStockException exception) {

        return problem(
                HttpStatus.CONFLICT,
                "Product unavailable",
                "Requested quantity cannot be fulfilled",
                "OUT_OF_STOCK");
    }

    private static ProblemDetail problem(
            HttpStatus status,
            String title,
            String detail,
            String code) {

        ProblemDetail problem =
                ProblemDetail.forStatusAndDetail(status, detail);
        problem.setTitle(title);
        problem.setProperty("code", code);
        return problem;
    }
}
```

`handleMethodArgumentNotValid`, `handleHttpMessageNotReadable`, and `handleHttpMediaTypeNotSupported` are extension hooks with signatures matching **Spring Framework 6.2**. Directly adding `@ExceptionHandler(MethodArgumentNotValidException.class)` in a subclass of `ResponseEntityExceptionHandler` can create duplicate mappings with the inherited handler. Overriding as shown above avoids that issue.

### Why Not Return Raw Exception Messages?

Do not place `exception.getMessage()`, stack traces, database details, or sensitive input values directly into error JSON. A parsing error can expose Jackson technical details; a validation error can carry the **rejected value**. The public contract should return:

- An appropriate status.
- A short, stable, machine-readable `code`.
- A meaningful `detail` that does not leak sensitive data.
- For validation: field names and safe messages, when needed.

The order of validation errors should not be part of the contract unless the team has a specific reason. The example sorts by field name for readability, yet assertions should still check **the set of fields** rather than requiring order.

**Content-Type:** When Spring MVC serializes `ProblemDetail` with a JSON converter, the response usually has `application/problem+json`. Do not confuse this media type with `application/json` of success responses.

## 7. Preparing `@ApplicationModuleTest` and `MockMvc`

Gradle Groovy DSL, with compatible Spring Boot/Spring Modulith versions managed:

```groovy
dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-web'
    implementation 'org.springframework.boot:spring-boot-starter-validation'
    implementation 'org.springframework.modulith:spring-modulith-starter-core'

    testImplementation 'org.springframework.boot:spring-boot-starter-test'
    testImplementation 'org.springframework.modulith:spring-modulith-starter-test'
}
```

Place the test **under the `orders` module**, not the root application package:

```java
// src/test/java/com/acme/shop/orders/OrdersResponseContractTests.java
package com.acme.shop.orders;

import com.acme.shop.catalog.StockAvailability;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet
        .AutoConfigureMockMvc;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.test.context.bean.override.mockito.MockitoBean;
import org.springframework.test.web.servlet.MockMvc;

@ApplicationModuleTest
@AutoConfigureMockMvc
class OrdersResponseContractTests {

    @Autowired
    MockMvc mvc;

    @MockitoBean
    StockAvailability stock;

    // @Test methods in the following sections.
}
```

`@ApplicationModuleTest` defaults to **`STANDALONE`** bootstrapping and `webEnvironment = MOCK`. The test initializes `orders`'s controller, advice, and service in the Spring context without needing real beans from `catalog`.

`@AutoConfigureMockMvc` provides `MockMvc` for the Spring MVC mock web context; `@MockitoBean` provides the mock dependency at the module boundary. No real HTTP server is needed to test the response contract here.

**Difference from `@WebMvcTest`:** An MVC slice typically mocks the business service as well, whereas this `@ApplicationModuleTest` genuinely runs through the `orders` module's `OrderSubmissionService`. As a result, the response tests also verify how the web adapter communicates with the internal business contract.

## 8. Testing Success Responses: 201, JSON, Location

Add static imports to `OrdersResponseContractTests`:

```java
import static org.mockito.BDDMockito.given;
import static org.mockito.BDDMockito.then;
import static org.springframework.test.web.servlet.request
        .MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result
        .MockMvcResultMatchers.content;
import static org.springframework.test.web.servlet.result
        .MockMvcResultMatchers.header;
import static org.springframework.test.web.servlet.result
        .MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result
        .MockMvcResultMatchers.status;

import org.springframework.http.MediaType;
```

Test the success contract:

```java
@Test
void createsOrderWithExpectedResponse() throws Exception {
    given(stock.hasEnough("BK-42", 2)).willReturn(true);

    mvc.perform(post("/orders")
            .contentType(MediaType.APPLICATION_JSON)
            .accept(MediaType.APPLICATION_JSON)
            .content("""
                    {"sku":"BK-42","quantity":2}
                    """))
            .andExpect(status().isCreated())
            .andExpect(content().contentTypeCompatibleWith(
                    MediaType.APPLICATION_JSON))
            .andExpect(header().string(
                    "Location", "/orders/ord-bk-42-2"))
            .andExpect(jsonPath("$.id")
                    .value("ord-bk-42-2"))
            .andExpect(jsonPath("$.sku").value("BK-42"))
            .andExpect(jsonPath("$.quantity").value(2))
            .andExpect(jsonPath("$.state").value("CREATED"));

    then(stock).should().hasEnough("BK-42", 2);
}
```

**Why also verify Mockito?** A response could pass due to a stubbed path that never crosses the other module's contract. The `then(stock).should()` assertion confirms the flow from controller to service genuinely queried the `StockAvailability` port with the expected arguments.

`Location` in the example is a valid **relative URI** explicitly set by the controller. If your team's real API requires an absolute URL, build the proper URI in the controller and adjust the assertion; do not assume every 201 response automatically generates a `Location`.

### Should You Compare the Entire JSON as a String?

Avoid using:

```java
// Fragile when field ordering or whitespace changes.
// .andExpect(content().string(
//         "{\"id\":\"ord-bk-42-2\",...}"));
```

Jackson does not guarantee identical property ordering across all configurations. `jsonPath("$.field")` or semantic JSON comparison keeps assertions focused on contract content.

If an API officially requires that a body contain **only** specific fields and no extra fields, add a separate schema/JSON contract check. Do not casually compare whole JSON strings when ordering is not a business requirement.

## 9. Bean Validation Violations: 400 INVALID_INPUT

Now send a syntactically valid JSON DTO that **violates constraints**:

```json
{"sku":"","quantity":0}
```

`@NotBlank`, `@Pattern`, and `@Min` detect violations while processing `@Valid @RequestBody`. With the example controller, Spring MVC throws `MethodArgumentNotValidException`; `OrderErrorAdvice` turns it into `ProblemDetail`.

```java
import static org.hamcrest.Matchers.hasItems;

@Test
void rejectsFieldsThatFailValidation() throws Exception {
    mvc.perform(post("/orders")
            .contentType(MediaType.APPLICATION_JSON)
            .content("""
                    {"sku":"","quantity":0}
                    """))
            .andExpect(status().isBadRequest())
            .andExpect(content().contentTypeCompatibleWith(
                    MediaType.APPLICATION_PROBLEM_JSON))
            .andExpect(jsonPath("$.status").value(400))
            .andExpect(jsonPath("$.code").value("INVALID_INPUT"))
            .andExpect(jsonPath("$.violations[*].field",
                    hasItems("sku", "quantity")));

    then(stock).shouldHaveNoInteractions();
}
```

Here we verify **both layers**:

- The response has a stable error code and the list of invalid fields.
- `StockAvailability` **is never called**, because data failed validation.

In the example, a blank SKU can violate **both `@NotBlank` and `@Pattern`**. Therefore, the test **does not require exactly two elements** in `violations`; it only asserts that both `sku` and `quantity` have errors.

### Testing a Missing Required Field

```java
@Test
void rejectsMissingQuantity() throws Exception {
    mvc.perform(post("/orders")
            .contentType(MediaType.APPLICATION_JSON)
            .content("""
                    {"sku":"BK-42"}
                    """))
            .andExpect(status().isBadRequest())
            .andExpect(jsonPath("$.code").value("INVALID_INPUT"))
            .andExpect(jsonPath("$.violations[*].field",
                    hasItems("quantity")));

    then(stock).shouldHaveNoInteractions();
}
```

Because the DTO uses `Integer quantity`, the missing field binds as `null` and is handled by `@NotNull`. That is a **constraint error**, not necessarily unreadable JSON.

### Testing Wrong Format with Data Present

```java
@Test
void rejectsSkuWithWrongFormat() throws Exception {
    mvc.perform(post("/orders")
            .contentType(MediaType.APPLICATION_JSON)
            .content("""
                    {"sku":"bk-42","quantity":2}
                    """))
            .andExpect(status().isBadRequest())
            .andExpect(jsonPath("$.code").value("INVALID_INPUT"))
            .andExpect(jsonPath("$.violations[*].field",
                    hasItems("sku")));
}
```

`@Pattern(regexp = "[A-Z]{2}-[0-9]{2}")` specifies uppercase letters and two digits. Format constraints are **API contract decisions**; if real SKUs allow underscores, Unicode characters, or other lengths, update the regex and tests to match business rules rather than keeping the sample pattern mechanically.

## 10. Malformed JSON or Failed DTO Binding: 400 MALFORMED_JSON

Incomplete JSON:

```json
{"sku":"BK-42","quantity":
```

cannot be converted into a DTO by Jackson. In Spring MVC, this is typically `HttpMessageNotReadableException`, mapped by `OrderErrorAdvice` to `MALFORMED_JSON`.

```java
@Test
void rejectsBrokenJsonBeforeBusinessLogic() throws Exception {
    mvc.perform(post("/orders")
            .contentType(MediaType.APPLICATION_JSON)
            .content("""
                    {"sku":"BK-42","quantity":
                    """))
            .andExpect(status().isBadRequest())
            .andExpect(content().contentTypeCompatibleWith(
                    MediaType.APPLICATION_PROBLEM_JSON))
            .andExpect(jsonPath("$.code")
                    .value("MALFORMED_JSON"));

    then(stock).shouldHaveNoInteractions();
}
```

**Syntactically valid** JSON can still cause a read error when types are incompatible:

```java
@Test
void rejectsWrongJsonType() throws Exception {
    mvc.perform(post("/orders")
            .contentType(MediaType.APPLICATION_JSON)
            .content("""
                    {"sku":"BK-42","quantity":"two"}
                    """))
            .andExpect(status().isBadRequest())
            .andExpect(jsonPath("$.code")
                    .value("MALFORMED_JSON"));

    then(stock).shouldHaveNoInteractions();
}
```

**Distinguish clearly:** `"quantity":"two"` cannot be converted into `Integer`, so the failure occurs during **deserialization/binding** before `@Min`. Conversely, `"quantity":0` binds successfully and is subsequently rejected by `@Min`.

### Omitting the Request Body

```java
@Test
void rejectsMissingRequestBody() throws Exception {
    mvc.perform(post("/orders")
            .contentType(MediaType.APPLICATION_JSON))
            .andExpect(status().isBadRequest())
            .andExpect(jsonPath("$.code")
                    .value("MALFORMED_JSON"));

    then(stock).shouldHaveNoInteractions();
}
```

Because `@RequestBody` defaults to `required = true`, a missing body triggers a request-reading error. If the team wants to distinguish `EMPTY_BODY` from `MALFORMED_JSON`, build an explicit classification mechanism, rather than **assuming** Spring always returns two distinct error codes.

### Watch Out for Unknown JSON Fields

```json
{"sku":"BK-42","quantity":2,"unexpected":"value"}
```

does not automatically return 400. Behavior on unknown JSON properties depends on Jackson configuration, notably `FAIL_ON_UNKNOWN_PROPERTIES` and deserialization annotations. In common Spring Boot configurations, unknown fields may be ignored.

If the API must **reject undeclared fields**, enable the appropriate deserialization policy and add a dedicated test; do not write a 400 assertion based on assumptions about Jackson's defaults.

## 11. Wrong Content-Type: 415, Incompatible Accept: 406

Two easily confused headers:

- `Content-Type`: **which format the client is sending data in**.
- `Accept`: **which response formats the client accepts**.

The controller declared:

```java
@PostMapping(
        consumes = MediaType.APPLICATION_JSON_VALUE,
        produces = MediaType.APPLICATION_JSON_VALUE
)
```

Thus, a request sending a `text/plain` body will not satisfy `consumes`:

```java
@Test
void rejectsUnsupportedRequestMediaType() throws Exception {
    mvc.perform(post("/orders")
            .contentType(MediaType.TEXT_PLAIN)
            .content("BK-42,2"))
            .andExpect(status().isUnsupportedMediaType())
            .andExpect(jsonPath("$.code")
                    .value("UNSUPPORTED_MEDIA_TYPE"));

    then(stock).shouldHaveNoInteractions();
}
```

In the example, `handleHttpMediaTypeNotSupported` standardized this error. If an application has no custom advice, **only expect status 415 by default**, without assuming the body has a `code` like the example.

Conversely, when the client demands a response accepting only `application/xml` while the endpoint only produces JSON:

```java
@Test
void rejectsUnsupportedResponseFormat() throws Exception {
    mvc.perform(post("/orders")
            .contentType(MediaType.APPLICATION_JSON)
            .accept(MediaType.APPLICATION_XML)
            .content("""
                    {"sku":"BK-42","quantity":2}
                    """))
            .andExpect(status().isNotAcceptable());

    then(stock).shouldHaveNoInteractions();
}
```

This is **406 Not Acceptable** from content negotiation. The test only checks status, because the error body structure of 406 may vary and should be standardized explicitly if the team treats it as part of the API contract.

Another error is a client forgetting to send `Content-Type` on POST. Depending on converters and `consumes`, the request may be rejected before validation. Do not apply JSON body assertions uniformly across requests when the media type is not properly specified.

## 12. Business Error: 409 OUT_OF_STOCK

At this stage, the client sent valid JSON and the DTO passed validation. However, inventory may be insufficient:

```java
@Test
void returnsConflictWhenStockIsInsufficient() throws Exception {
    given(stock.hasEnough("BK-42", 2)).willReturn(false);

    mvc.perform(post("/orders")
            .contentType(MediaType.APPLICATION_JSON)
            .content("""
                    {"sku":"BK-42","quantity":2}
                    """))
            .andExpect(status().isConflict())
            .andExpect(content().contentTypeCompatibleWith(
                    MediaType.APPLICATION_PROBLEM_JSON))
            .andExpect(jsonPath("$.status").value(409))
            .andExpect(jsonPath("$.code")
                    .value("OUT_OF_STOCK"))
            .andExpect(jsonPath("$.title")
                    .value("Product unavailable"));

    then(stock).should().hasEnough("BK-42", 2);
}
```

Comparison with `400 INVALID_INPUT`:

| | `400 INVALID_INPUT` | `409 OUT_OF_STOCK` |
| --- | --- | --- |
| JSON parsed into DTO? | Yes | Yes |
| Bean Validation succeeded? | No | Yes |
| `OrderSubmissionService` called? | No | Yes |
| `StockAvailability` called? | No | Yes |
| What should the client do? | Fix request fields/format | Change quantity or handle inventory condition |

Choosing `409` is the **example's HTTP contract**, fitting a situation where the operation cannot proceed due to conflict with current state. Some APIs may pick another business status code under a clear convention. What matters is choosing a **consistent** rule, protecting it with tests, and documenting it for clients.

For unexpected unhandled errors, do not return `200` with `{"success":false}` and treat it as success. Return an appropriate status and log details server-side, without exposing stack traces or internal details in the public body.

## 13. Avoiding Overly Brittle or Overly Weak Assertions

When testing input errors, there are two extremes:

1. **Too weak:** only checking `400`, without knowing whether it was malformed JSON or validation.
2. **Too brittle:** comparing the entire validation message verbatim, error ordering, or raw JSON strings, causing tests to fail on locale or whitespace changes.

Recommended assertion granularity:

| Element | Lock with Assertions? | Notes |
| --- | --- | --- |
| HTTP status | Yes | Most important rule |
| Machine-readable `code` | Yes | Stable for client handling |
| List of invalid field names | Yes, when published in error contract | Check set/containment, avoid ordering |
| `status` value in `ProblemDetail` | Yes, if returning ProblemDetail | Must match HTTP status |
| Compatible `Content-Type` | Recommended | `application/json` or `application/problem+json` |
| Exact wording in `message` | Only when part of formal contract | Localization and wording change easily |
| `exception.getMessage()` text | No | May contain technical/sensitive data |
| Byte-exact full JSON string | No, unless specially required | Property order/whitespace are not JSON semantics |
| Calls to cross-module dependencies on bad input | Should assert no interactions | Protects validation → business ordering |

`ProblemDetail` also has an `instance` field that the framework may populate from the request URI. If tests do not commit to this field, do not force it to equal a fixed value.

### Table-Driven Error Tests

When multiple cases differ only in request payload and error code, you can use JUnit parameterized tests to reduce duplication:

```java
import static org.junit.jupiter.params.provider.Arguments.arguments;
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.MethodSource;
import java.util.stream.Stream;

@ParameterizedTest
@MethodSource("invalidPayloads")
void invalidPayloadsReturnExpectedCode(
        String body, String expectedCode) throws Exception {

    mvc.perform(post("/orders")
            .contentType(MediaType.APPLICATION_JSON)
            .content(body))
            .andExpect(status().isBadRequest())
            .andExpect(jsonPath("$.code").value(expectedCode));

    then(stock).shouldHaveNoInteractions();
}

static Stream<org.junit.jupiter.params.provider.Arguments>
invalidPayloads() {
    return Stream.of(
            arguments(
                    "{\"sku\":\"\",\"quantity\":0}",
                    "INVALID_INPUT"),
            arguments(
                    "{\"sku\":\"BK-42\",\"quantity\":\"wrong\"}",
                    "MALFORMED_JSON"),
            arguments(
                    "{\"sku\":\"BK-42\"}",
                    "INVALID_INPUT")
    );
}
```

These are **additional methods in `OrdersResponseContractTests`**; imports for `mvc`, `stock`, `post`, `status`, and `jsonPath` were introduced above.

Keep one or two dedicated assertion-rich tests for each important error category. Parameterized tables expand coverage, but do not lose the clarity explaining why a request was rejected.

## 14. Common Pitfalls

### A. `@Valid` Does Not Trigger

If a `quantity=0` request still reaches `OrderSubmissionService`, check:

- Is `@Valid` present on `@RequestBody CreateOrderRequest`?
- Does the DTO have the proper `@Min`/`@NotBlank`/`@NotNull` annotations?
- Is a Bean Validation provider on the classpath?
- Did the controller declare `BindingResult` immediately after the parameter, causing Spring to hand errors to the controller itself?

`@Valid` itself is not a constraint; it instructs validation to run on a DTO carrying actual constraints.

### B. Catching the Wrong Validation Exception Type

In Spring Framework 6.1+, `@Valid @RequestBody` on a DTO typically raises `MethodArgumentNotValidException`. However, if constraints are placed **directly on method parameters**, Spring MVC may use **`HandlerMethodValidationException`**.

Example:

```java
// Method illustrating a DIFFERENT constraint style:
@GetMapping("/orders/lookup")
public String byQuantity(@RequestParam @Min(1) int quantity) {
    return "ok";
}
```

If an application uses this style, the error advice must handle `HandlerMethodValidationException` (e.g., overriding the corresponding `ResponseEntityExceptionHandler` method) to keep the error contract consistent. Do not assume all validation failures always go through `handleMethodArgumentNotValid`.

### C. Wrong Status Due to Spring Security

When Spring Security is configured, POST may return **401/403** before reaching the controller due to missing authentication or CSRF token. In that state, the test has not verified the validation/response contract.

For endpoints requiring login, the test must send a matching principal and CSRF token:

```java
// Requires spring-security-test on the test classpath.
import static org.springframework.security.test.web.servlet.request
        .SecurityMockMvcRequestPostProcessors.csrf;
import static org.springframework.security.test.web.servlet.request
        .SecurityMockMvcRequestPostProcessors.user;

mvc.perform(post("/orders")
        .with(user("customer").roles("CUSTOMER"))
        .with(csrf())
        .contentType(MediaType.APPLICATION_JSON)
        .content("""
                {"sku":"BK-42","quantity":2}
                """))
        .andExpect(status().isCreated());
```

The example assumes the policy permits role `CUSTOMER` and the stock mock is configured to return true. Do not disable filters by default with `@AutoConfigureMockMvc(addFilters = false)` just to make tests pass: doing so can bypass an essential part of the security contract.

### D. Controller Advice Missing from Module Context

If an error expected to include `{"code":"INVALID_INPUT"}` returns a default body instead, verify `OrderErrorAdvice`:

- Is it annotated with `@RestControllerAdvice`?
- Is it located within the `orders` module scope bootstrapped by `@ApplicationModuleTest`?
- Is another `@ControllerAdvice` catching the same exception type and competing in ordering?
- Was there a serialization error when constructing `ProblemDetail`?

Do not relax tests to "accept any error JSON" before understanding why the advice was bypassed.

### E. Serialization Tests Pass While Transactions Remain Broken

The example uses a service without a database; `201` does not prove an order was persisted. For real applications, include integration tests for repositories, transactions, and—if events are published—tests proving events are emitted/consumed properly.

## 15. Quick Diagnostic Table

| Symptom | Likely Cause | Resolution |
| --- | --- | --- |
| HTTP 200 instead of 201 | Controller returns object directly instead of `ResponseEntity.created(...)` | Confirm contract status and fix response |
| Missing `Location` header | URI not built when returning 201 | Check `ResponseEntity.created(...)` |
| Body lacks `state` field | DTO/serializer changed | Check Java record and JSON mapping |
| `quantity=0` still returns 201 | Validator did not run or annotations missing | Check `@Valid` and validation starter |
| Broken JSON returns same error code as validation | Exception handler merges both | Separate JSON read errors from constraint errors |
| 415 instead of 400 | Request sent with wrong `Content-Type` | Check `consumes` and client headers |
| 406 instead of 201 | `Accept` incompatible with `produces` | Fix requested media type or declare supported format |
| 409 turns into 500 | `OutOfStockException` not handled by advice | Check `@ExceptionHandler` |
| POST returns 403 before assertions | Security or CSRF | Configure appropriate test user/token |
| `NoSuchBeanDefinitionException: StockAvailability` | `catalog` module not running in STANDALONE | Use `@MockitoBean` or deliberately select bootstrap mode |
| Test looks valid yet hits wrong controller | Test class placed outside target module | Place test in `com.acme.shop.orders` or declare module explicitly |
| HTTP tests pass while `verify()` fails | Invalid static cross-module dependency | Fix dependency; HTTP success does not legitimize violations |
| HTTP tests pass while events/database fail | Mocks skip real resources | Add appropriate integration/module tests |

## 16. Bringing Response Contracts Into CI

HTTP tests protect **web adapter behavior**; the architecture quality gate still needs an independent check:

```java
// src/test/java/com/acme/shop/ModuleArchitectureTests.java
package com.acme.shop;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModuleArchitectureTests {

    @Test
    void moduleDependenciesRemainValid() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
```

When `allowedDependencies` rules exist, declare them on the appropriate module package and let `verify()` check them. A web adapter returning valid JSON **does not prove** it avoids accessing internal classes of another module.

| Test Layer | What Is Protected |
| --- | --- |
| `ApplicationModules.verify()` | Static dependencies and module boundaries |
| `@ApplicationModuleTest` + MockMvc | Success responses, binding, validation, error advice, internal module wiring |
| Security tests | Authentication, authorization, CSRF per real configuration |
| Database/transaction tests | Saving, reading data, and commit/rollback boundaries |
| Event tests | Event publishing/consumption and module collaboration |
| Live-server HTTP integration tests | Container characteristics, networking, filters, and config when needed |

In a project with test dependencies installed, run via Gradle:

```bash
./gradlew test
```

Or Maven:

```bash
./mvnw test
```

For integration test groups separated into distinct tasks/profiles, CI must run **all required groups**. Do not assume the default `test` task includes Testcontainers or end-to-end tests when the build tool defines separate configurations.

**A sensible quality gate order:** first verify the module model and dependencies with `verify()`, then run response/validation contract tests, followed by the integration tests genuinely needed to verify transactions and events.

## 17. Hands-On Exercise

**Scenario:** The team is building the `orders` module with an order-creation endpoint. The integration team wants stable error codes so the UI can distinguish bad input from out-of-stock errors.

**Tasks:**

1. Create `ShopApplication` and the `orders` and `catalog` modules matching the package tree in section 3.
2. Implement `StockAvailability`, `OrderSubmission`, `PlacedOrder`, `OrderSubmissionService`, and `OutOfStockException`.
3. Implement `OrderController` with `@Valid @RequestBody` and `@NotBlank`, `@Pattern`, `@NotNull`, `@Min`, `@Max`. Set the quantity limit to 1–5.
4. Create `OrderErrorAdvice` using `ProblemDetail` and codes `INVALID_INPUT`, `MALFORMED_JSON`, `UNSUPPORTED_MEDIA_TYPE`, `OUT_OF_STOCK`.
5. Create `OrdersResponseContractTests` in package `orders`, using `@ApplicationModuleTest`, `@AutoConfigureMockMvc`, and `@MockitoBean StockAvailability`.
6. Test the success response: **201**, `Content-Type`, `Location`, and fields `id/sku/quantity/state`.
7. Test validation: blank SKU, wrong format, quantity 0, above 5, missing quantity; for each test, verify `stock` has no interactions.
8. Test malformed JSON, wrong quantity type, empty body; identify the difference between `MALFORMED_JSON` and `INVALID_INPUT`.
9. Test `415` for `text/plain`, `406` when accepting only XML, and `409` when the stock mock returns false.
10. Add `ApplicationModules.of(ShopApplication.class).verify()` and run the tests in CI.
11. If the real `orders` module uses a repository or publishes `OrderPlaced`, add database, transaction, and event tests. Do not use HTTP 201 as proof that those effects completed.

**Completion criteria:** You can distinguish 400, 406, 409, and 415 errors by origin; maintain a stable response contract with `ProblemDetail`; verify that invalid input never touches external module services; and place the tests in appropriate quality gates.

## 18. Self-Check Questions

1. Why is `status().isCreated()` alone insufficient to protect the response contract of a resource-creation endpoint?
2. What role does `@Valid` play, and why is a Bean Validation provider needed?
3. What two error categories do `quantity=0` and `quantity="two"` lead to in the example?
4. Why is `@NotNull` useful when the DTO uses `Integer` instead of `int`?
5. What is the difference between `400` from unreadable JSON, `400` from validation, and `409` from out-of-stock?
6. When does a client receive `415 Unsupported Media Type` vs. `406 Not Acceptable`?
7. Why shouldn't `exception.getMessage()` or rejected values be returned directly inside `ProblemDetail`?
8. Should you assert the exact order of validation errors in the `violations` array? When?
9. If POST returns 403, what should you check before assuming `@Valid` or the advice is wrong?
10. Which part of a module does `@ApplicationModuleTest` protect, and why are `verify()` and other integration tests still needed?

## Summary

**Verifying responses and input errors** goes beyond checking HTTP status codes. For modules with web adapters, use `@ApplicationModuleTest` + `@AutoConfigureMockMvc` to exercise the real controller and service inside the module, mock cross-module APIs with `@MockitoBean`, and assert **status, headers, Content-Type, and key JSON fields**. Distinguish `MethodArgumentNotValidException` from `HttpMessageNotReadableException`, `415` from media types, and `409` from business rules; use `ProblemDetail` with stable error codes so clients handle errors safely. Add assertions verifying **business logic is not called on invalid input**, keep `ApplicationModules.verify()` in CI, and use database/event tests for runtime effects not covered by web contract tests.

### References

- [Spring Modulith — Integration Testing Application Modules](https://docs.spring.io/spring-modulith/reference/testing.html)
- [Spring Modulith — ApplicationModuleTest API](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/test/ApplicationModuleTest.html)
- [Spring Framework — MockMvc](https://docs.spring.io/spring-framework/reference/testing/spring-mvc-test-framework.html)
- [Spring Framework 6.2 — Validation](https://docs.spring.io/spring-framework/reference/6.2/web/webmvc/mvc-controller/ann-validation.html)
- [Spring Framework 6.2 — ResponseEntityExceptionHandler API](https://docs.spring.io/spring-framework/docs/6.2.x/javadoc-api/org/springframework/web/servlet/mvc/method/annotation/ResponseEntityExceptionHandler.html)
- [Spring Framework — Error Responses and ProblemDetail](https://docs.spring.io/spring-framework/reference/web/webmvc/mvc-ann-rest-exceptions.html)
- [Spring Boot 3.5 — Testing Spring Boot Applications](https://docs.spring.io/spring-boot/3.5/reference/testing/spring-boot-applications.html)
- [Spring Modulith — Verification](https://docs.spring.io/spring-modulith/reference/verification.html)
