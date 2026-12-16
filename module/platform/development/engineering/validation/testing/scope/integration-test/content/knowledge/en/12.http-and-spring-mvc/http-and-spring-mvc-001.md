# Testing Routing, Binding, and Request Conversion into Controllers

An API can return HTTP `200` or `201` and still process a request incorrectly: the URL accidentally matches another handler, the `quantity` value is lost when mapping JSON into a DTO, `customerId` is read from the query instead of the path, or a date string is parsed with an unexpected format. If an integration test only calls the controller method directly in Java, these bugs may never surface.

**Testing routing, binding, and request conversion into controllers** verifies *the path from how an HTTP request is actually interpreted by Spring MVC* to the controller method and its arguments, before continuing to observe the underlying business logic. The test must answer: does the request reach the right handler, are values from the URL/headers/query/body extracted and converted to the right types, are input errors blocked at the right layer, and does the HTTP result match the contract?

This lesson belongs to the **HTTP and Spring MVC** chapter of the `VALIDATION_TESTING_SCOPE_INTEGRATION_TEST` module. The scope of the module is designing integration tests for APIs, services, databases, messaging, and external dependencies; practicing with JUnit, Spring TestContext, Testcontainers, fixtures, transactions, and data isolation to build a stable test suite in CI. In this lesson, the focus is on **requests entering the controller through Spring MVC**, before deciding when to extend verification down to the database or broker.

## 1. What steps does a request go through before the controller?

In Spring MVC on the servlet stack, the high-level processing path is as follows:

```mermaid
flowchart TD
    A["HTTP request: method, path, query, headers, body"] --> B["Servlet filters / Spring Security if present"]
    B --> C["DispatcherServlet"]
    C --> D["HandlerMapping selects handler"]
    D --> E{"Route conditions met?"}
    E -- "No" --> X["HTTP error: 404 / 405 / 415 / 406 ..."]
    E -- "Yes" --> F["HandlerAdapter invokes method"]
    F --> G["Argument resolvers and data binding"]
    G --> H["Type conversion / HttpMessageConverter"]
    H --> I["Bean Validation if enabled"]
    I --> J{"Arguments valid?"}
    J -- "No" --> K["Exception resolver / @ControllerAdvice"]
    J -- "Yes" --> L["Controller method"]
    L --> M["Service / Repository / dependencies"]
    M --> N["Return value handling / response conversion"]
    N --> O["HTTP status, headers, and body"]
```

The diagram only shows the main responsibilities; the exact order among argument resolvers, converters, validators, and exception handling varies depending on parameter types and framework configuration. A request can be rejected **before the controller is called**, for example because the HTTP method does not match or the JSON cannot be deserialized.

### 1.1. Boundaries to verify with assertions

| Processing layer | Example bug to catch | Meaningful assertion |
|---|---|---|
| Routing | `GET` accidentally matches an endpoint meant for `POST` | HTTP method/path selects the right controller or returns 405 |
| Path variable | `/orders/abc` is converted into a wrong ID | ID is parsed as a valid UUID; invalid ID is rejected |
| Query parameter | `page` is ignored or uses the wrong default | Service receives the right converted value |
| Headers | Missing tenant, correlation, or content type | Header is read properly; missing header returns an error per contract |
| Request body | JSON mapping drops a field or mismatches types | DTO receives the right data; invalid payload does not reach the service |
| Bean Validation | `quantity = 0` still reaches business logic | HTTP 400 and service is not called when a constraint is violated |
| Content negotiation | `Accept: application/xml` returns JSON violating the contract | Correct `Content-Type` or not-acceptable status |
| Response conversion | Returns a body not matching the JSON schema | Check status, headers, and JSON fields |
| Downstream integration | Controller receives right data but persists to DB wrongly | Add API → service → PostgreSQL test |

**False-positive warning:** `new OrderController(fakeService).create(dto)` only tests a Java method; it bypasses `DispatcherServlet`, `HandlerMapping`, HTTP message converters, binding, and Spring MVC validation.

## 2. Mapping: What conditions does Spring use to select a handler?

Spring MVC does not rely solely on the Java method name. `@RequestMapping` and shorthand annotations such as `@GetMapping`, `@PostMapping`, `@PutMapping`, `@PatchMapping`, and `@DeleteMapping` define the conditions for selecting a handler.

A route can depend simultaneously on:

- **URL path:** `/api/v1/orders/{id}`, a path pattern, or a path prefix.
- **HTTP method:** `GET`, `POST`, `PUT`, `PATCH`, `DELETE`…
- **Query parameters:** conditions like `params = "mode=fast"` or `params = "customerId"`.
- **Headers:** conditions like `headers = "X-API-Version=2"`.
- **Request body media type:** `consumes = "application/json"`.
- **Response media type accepted by the client:** `produces = "application/json"`.

Example:

```java
@RestController
@RequestMapping(
    path = "/api/v1/orders",
    produces = MediaType.APPLICATION_JSON_VALUE
)
class OrderController {

    @PostMapping(consumes = MediaType.APPLICATION_JSON_VALUE)
    ResponseEntity<OrderResponse> create(
            @Valid @RequestBody CreateOrderRequest request) {
        // ...
    }

    @GetMapping("/{id}")
    OrderResponse get(@PathVariable UUID id) {
        // ...
    }

    @GetMapping(
        path = "/search",
        params = "customerId"
    )
    List<OrderResponse> search(
            @RequestParam String customerId) {
        // ...
    }
}
```

This is an example of routes sharing the same base path while differing in method, path, and query conditions. If `/search` has a static route, Spring evaluates pattern specificity when choosing the handler; do not write tests relying on a vague expectation that the handler declared earlier will take precedence.

### 2.1. Paths, trailing slashes, and URL encoding

Spring Framework configurations and versions can differ in trailing-slash handling, path pattern matching, and how encoded characters are processed. For example, `/api/v1/orders` and `/api/v1/orders/` should not be assumed always equivalent without verifying the contract.

A basic routing matrix:

| Request | Illustrative expectation |
|---|---|
| `POST /api/v1/orders` with valid JSON | Selects create handler |
| `GET /api/v1/orders/{uuid}` | Selects get handler |
| `GET /api/v1/orders/search?customerId=c1` | Selects search handler |
| `PUT /api/v1/orders` with no matching mapping | Usually 405 if the path has a handler but the method is not allowed |
| `GET /api/v2/orders` when undefined | Usually 404 |
| `GET /api/v1/orders/invalid-id` | `String → UUID` conversion error, usually 400 |
| `POST /api/v1/orders/` | Must assert according to the API's actual trailing-slash rule |

For `GET /search` **without** `customerId`, the result depends on other route mappings and framework policy. If only a mapping requiring `params = "customerId"` exists, a parameter condition mismatch error can occur; do not assume 404 or 400 without checking the project configuration.

### 2.2. Mapping error HTTP codes should not be guessed from a single cause

In a standard Spring MVC configuration, you commonly see:

| Issue | Common response | What else to check |
|---|---|---|
| No matching handler found | 404 | Is there static resource handling, fallback routing, or a custom exception handler? |
| Path matches but HTTP method is wrong | 405 | `Allow` header, exception translation |
| Request content type not accepted by handler | 415 | `consumes`, request `Content-Type` |
| Cannot produce representation matching `Accept` | 406 | `produces` and available converters |
| Missing required query/header or wrong type conversion | 400 | Exception handler and error response |
| Malformed or undeserializable JSON body | 400 | Jackson configuration, exposed error type |
| Bean Validation fails | 400 under common defaults | Does `@ControllerAdvice` change status/body? |

These codes are guidelines, **not a guarantee that every project returns the same error JSON**, because Spring Security, controller advice, converter configuration, and framework versions can alter the handling path.

## 3. Binding: Where does a value come from?

**Binding** is the process of populating HTTP data into Java parameters/objects. In Spring MVC, the following annotations have distinct semantics.

| Annotation | Data source | Example | Notes |
|---|---|---|---|
| `@PathVariable` | Segment in the URL path | `/orders/{id}` → `UUID id` | Includes `String → UUID` conversion |
| `@RequestParam` | Query parameter or form parameter depending on context | `?page=2` → `int page` | Has `required` and `defaultValue` |
| `@RequestHeader` | HTTP header | `X-Correlation-ID` | Header may be missing or multi-valued |
| `@CookieValue` | Cookie | `SESSION=...` | Does not automatically validate cookie origin |
| `@RequestBody` | HTTP entity body | JSON → Java DTO | Via an appropriate `HttpMessageConverter` |
| `@ModelAttribute` | Request parameters into an object/model | Form/query → filter DTO | Not synonymous with JSON deserialization |
| `@RequestPart` | Part of a multipart request | JSON part or file part | Depends on each part's Content-Type |
| `@RequestAttribute` | Attribute already set on the request | Middleware → controller | Not a value taken directly from query/body |

Example:

```java
@GetMapping("/api/v1/orders/{id}")
ResponseEntity<OrderResponse> find(
    @PathVariable("id") UUID orderId,
    @RequestParam(defaultValue = "false") boolean includeItems,
    @RequestHeader(name = "X-Correlation-ID", required = false)
        String correlationId
) {
    // ...
}
```

In this example, tests must distinguish:

- `orderId` comes from the path and has been converted to `UUID`.
- `includeItems` comes from the query and defaults to `false` when omitted.
- `correlationId` comes from the header; when missing, its value can be `null` because `required = false`.

Do not test this by calling `find(uuid, false, null)` directly, because doing so **does not verify** HTTP extraction/conversion.

### 3.1. Empty string, missing parameter, and default are different cases

With `@RequestParam(required = true)`, the cases `?page=2`, `?page=`, and omitting `page` can be handled differently. `defaultValue` can also substitute a value when a parameter is missing or empty according to Spring's mechanism.

Test design should include at least:

1. Valid parameter.
2. Missing parameter.
3. Empty parameter.
4. Parameter with an unconvertible value.
5. Repeated parameter if the endpoint supports lists.
6. Default and boundary values.

If `page` has a minimum rule of 0 or 1, validation must be configured and that rule asserted; `String → int` conversion alone does not reject negative numbers.

### 3.2. Binding an object from query/form via `@ModelAttribute`

A search endpoint might use:

```java
public record SearchOrderFilter(
    String customerId,
    Integer page,
    String status
) {}

@GetMapping("/api/v1/orders")
List<OrderResponse> search(@ModelAttribute SearchOrderFilter filter) {
    // ...
}
```

How `@ModelAttribute` instantiates and populates the DTO depends on record/constructor/setter binding capabilities and the Spring version. With records, ensure the project actually supports binding via the expected constructor. Otherwise, use a bean DTO with an appropriate constructor/properties or explicit query parameters.

**Do not use `@RequestBody` expecting Spring to automatically map `?page=2` into a JSON DTO.** `@RequestBody` targets the body through a message converter, whereas `@ModelAttribute` targets binding from request parameters.

## 4. Type conversion: requests start as strings, DTOs are strongly typed

Many values from URLs, headers, and query parameters are initially represented as text. Spring uses the conversion service, property editors, formatters, and argument resolvers to convert them into appropriate Java types.

Example:

```java
@GetMapping("/api/v1/reports/{day}")
ReportResponse report(
    @PathVariable
    @DateTimeFormat(iso = DateTimeFormat.ISO.DATE)
    LocalDate day,
    @RequestParam(defaultValue = "0") int page,
    @RequestParam(required = false) OrderStatus status
) {
    // ...
}
```

To test conversion, do not only test `day = "2026-12-12"`; also test `day = "12/12/2026"`, nonexistent dates, negative numbers, wrong-case enums, and empty query values according to the contract.

### 4.1. Converters, Formatters, and Jackson have different roles

| Case | Primary component | Example |
|---|---|---|
| `@PathVariable UUID` | ConversionService / argument resolver | `"8fae..."` → `UUID` |
| `@RequestParam LocalDate` with `@DateTimeFormat` | Formatter/ConversionService | `"2026-12-12"` → `LocalDate` |
| `@RequestParam OrderStatus` | Appropriate enum converter | `"CREATED"` → `OrderStatus.CREATED` |
| `@RequestBody CreateOrderRequest` from JSON | `HttpMessageConverter` and Jackson if configured | JSON object → record/class |
| JSON response from controller | Return value handler / `HttpMessageConverter` | Record/class → JSON |

If the system needs to accept `status=created` while the enum constant is `CREATED`, decide whether that is a valid value under the contract. A custom converter can be registered; **do not assume enum conversion is always case-insensitive**.

### 4.2. Pitfalls with numbers and booleans

`quantity` has important cases:

- JSON number `2`.
- JSON string `"2"`.
- JSON decimal `2.5`.
- JSON negative `-1`.
- JSON null.
- Missing field.
- Number too large for `Integer`.

Jackson may perform coercion depending on `ObjectMapper` configuration and version. If the API **must reject** strings for integers, you cannot rely on a normal happy-path test and assume every default configuration is strict; you must configure coercion explicitly and test `"quantity":"2"`.

With query `@RequestParam boolean enabled`, conversion may accept certain text forms other than just `true`/`false` depending on the conversion service. If the contract requires only a specific representation, intentional validators/converters and negative tests are needed.

## 5. JSON body: `@RequestBody`, Jackson, and Bean Validation

An order-creation DTO might look like:

```java
import jakarta.validation.constraints.Min;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.NotNull;

public record CreateOrderRequest(
    @NotBlank String customerId,
    @NotBlank String sku,
    @NotNull @Min(1) Integer quantity
) {}
```

This example uses the `jakarta.validation` namespace suitable for Spring Boot 3.x. Spring Boot 2.x projects typically use `javax.validation`; choose dependencies and imports matching the actual version.

Suppose the controller declares:

```java
@PostMapping(consumes = MediaType.APPLICATION_JSON_VALUE)
ResponseEntity<OrderResponse> create(
    @Valid @RequestBody CreateOrderRequest request
) {
    // ...
}
```

Phases to check:

1. `Content-Type` indicates the body is sent in a format the route can consume.
2. `HttpMessageConverter` is selected to deserialize the body; for JSON, typically the Jackson converter.
3. JSON is mapped to the DTO; missing fields may become `null` for reference types.
4. `@Valid` triggers Bean Validation on the argument object when support is configured.
5. If validation fails, the controller may not be invoked.
6. If valid, the controller receives the DTO with converted values.

**`@Valid` is not a mechanism against all mistyped JSON.** Unparseable JSON can fail **before the Bean Validation step**; meanwhile, parseable JSON with `quantity = 0` can be rejected by `@Min(1)` afterward. These two failures need to be distinguished in tests when the API contract specifies distinct error codes or bodies.

### 5.1. Body matrix to include

| Body | Step that may fail | Expected per example contract |
|---|---|---|
| `{"customerId":"c1","sku":"b1","quantity":2}` | None | Reaches service |
| `{"customerId":"","sku":"b1","quantity":2}` | Bean Validation | 400 |
| `{"customerId":"c1","sku":"b1","quantity":0}` | Bean Validation | 400 |
| `{"customerId":"c1","sku":"b1"}` | Bean Validation because `quantity == null` | 400 |
| `{"customerId":"c1","sku":"b1","quantity":null}` | Bean Validation because of `@NotNull` | 400 |
| `{"customerId":"c1","sku":"b1","quantity":"oops"}` | JSON deserialization | 400 |
| `{"customerId":"c1",` | JSON parsing | 400 |
| Empty body even though `@RequestBody` is required | Request body resolution | 400 |
| JSON with unknown field | Depends on Jackson unknown-property policy | Define contract then test |

The response code **400** reflects a common policy in Spring MVC. If the application has a `@RestControllerAdvice` returning 422 for Bean Validation or a custom error schema, tests must follow the **application's contract**, not treat the table as an absolute rulebook.

### 5.2. Asserting error responses accurately without brittleness

Do not assert only status 400 if the system has a public error contract. You can check stable attributes such as:

```json
{
  "code": "INVALID_REQUEST",
  "message": "Request contains invalid fields",
  "fields": [
    {"name": "quantity", "reason": "must be greater than or equal to 1"}
  ]
}
```

This is an **illustrative schema**, not the default error format for every Spring Boot version. Avoid asserting verbatim messages from the validation provider if the text depends on locale, version, or wording, unless that wording is genuinely part of the contract to preserve.

A good test also verifies that the service/repository **receives no order creation command** once the controller rejects the body, preventing cases where an invalid request still causes side effects.

## 6. Choosing the test level: direct controller call, MockMvc, or real HTTP server?

| Testing approach | Passes through Spring MVC routing/binding? | Tests real HTTP socket? | Use when |
|---|---|---|---|
| Direct Java method call | No | No | Unit testing logic inside the controller |
| `MockMvcBuilders.standaloneSetup(controller)` | Yes, a manually assembled subset of MVC infrastructure | No | Testing controller and explicitly configured resolvers |
| `@WebMvcTest` + `MockMvc` | Yes, MVC slice per Spring Boot configuration | No | Routing, binding, validation, error mapping |
| `@SpringBootTest` + `@AutoConfigureMockMvc` | Yes, MVC through loaded application context | No | API → service → repository/DB in JVM |
| `@SpringBootTest(RANDOM_PORT)` + HTTP client | Yes, and passes through embedded HTTP server | Yes (loopback) | HTTP stack, server threads, filters, serialization |
| Tests against deployed system | Per actual deployment | Yes, including configured ingress layers | TLS/proxy/routing/network between services |

`MockMvc` is a very good fit for routing/binding topics because it runs through Spring MVC infrastructure **without opening a TCP port**. However, if the goal involves HTTP/2, TLS termination, reverse proxies, container networking, or web server behavior, add tests at the corresponding layer.

### 6.1. Avoiding misconceptions about `@WebMvcTest`

`@WebMvcTest(OrderController.class)` typically initializes MVC infrastructure and the selected controller, along with appropriate web components such as controller advice, JSON converters, and configured filters. It **does not automatically load all services, repositories, or message brokers**.

If the controller requires `OrderApplicationService`, you must supply a valid collaborator to the slice, such as a mock/fake or an intentionally imported bean. When testing **binding**, a mock service is suitable for checking which DTO the controller receives. When testing **API → database**, you must not mock the repository and then claim PostgreSQL was tested.

### 6.2. Security runs before the controller

If the application uses Spring Security, a request may be rejected by the filter chain before reaching mapping or the controller. For instance, `POST` may require authentication and a CSRF token under the current security policy.

Do not use `@AutoConfigureMockMvc(addFilters = false)` by default just to make a test green: that bypasses a boundary that may be part of the API contract. For tests intentionally targeting MVC binding without security, separate the configuration deliberately; for API security tests, send requests with appropriate authentication/CSRF and assert the right status.

The test snippets below **assume no security filter blocks the request**, or that security is configured to allow test requests. If a project uses Spring Security, add `spring-security-test` and use request post-processors such as `with(csrf())`, or configure a mock user according to the actual policy.

## 7. Example controller with a clear contract

Assume a Spring Boot 3.x controller handling orders. To keep the MVC example self-contained, we use a service interface; the real implementation belongs in application code.

Request and response:

```java
import java.util.UUID;
import jakarta.validation.constraints.Min;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.NotNull;

public record CreateOrderRequest(
    @NotBlank String customerId,
    @NotBlank String sku,
    @NotNull @Min(1) Integer quantity
) {}

public record OrderResponse(
    UUID id,
    String customerId,
    String sku,
    int quantity
) {}

public interface OrderApplicationService {
    OrderResponse create(CreateOrderRequest request);
    OrderResponse find(UUID id);
}
```

Controller:

```java
import java.net.URI;
import java.util.UUID;

import jakarta.validation.Valid;
import org.springframework.http.MediaType;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.*;

@RestController
@RequestMapping(
    path = "/api/v1/orders",
    produces = MediaType.APPLICATION_JSON_VALUE
)
public class OrderController {

    private final OrderApplicationService service;

    public OrderController(OrderApplicationService service) {
        this.service = service;
    }

    @PostMapping(consumes = MediaType.APPLICATION_JSON_VALUE)
    public ResponseEntity<OrderResponse> create(
            @Valid @RequestBody CreateOrderRequest body) {

        OrderResponse created = service.create(body);

        return ResponseEntity
            .created(URI.create("/api/v1/orders/" + created.id()))
            .body(created);
    }

    @GetMapping("/{id}")
    public ResponseEntity<OrderResponse> get(
            @PathVariable UUID id) {
        return ResponseEntity.ok(service.find(id));
    }
}
```

**Path to prove for POST:**

```text
POST /api/v1/orders
    Content-Type: application/json
    Accept: application/json
    body: {"customerId":"...","sku":"...","quantity":2}
       |
       v
@RequestMapping + @PostMapping
       |
       v
Jackson: JSON -> CreateOrderRequest
       |
       v
Bean Validation: @NotBlank, @NotNull, @Min
       |
       v
OrderController.create(body)
       |
       v
OrderApplicationService.create(body)
       |
       v
HTTP 201 + Location + JSON OrderResponse
```

Returning `201 Created` and `Location` is an illustrative contract choice. Not every REST API must return the same body as the example; check against the project specification.

### 7.1. Why use `Integer` instead of `int` in the request DTO?

With `int`, the primitive type cannot represent `null`, so a missing field or JSON null may be coerced into a default or fail depending on deserialization configuration. Using `Integer` together with `@NotNull` expresses a **required field** more clearly in Bean Validation. That does not replace testing missing, null, and mistyped cases.

### 7.2. Why must `Location` be asserted?

A test that only checks HTTP 201 can miss resource URL construction bugs:

- Concatenating the wrong API version.
- Returning a `Location` pointing to the wrong ID.
- Missing the header when required by the public contract.
- Having a response body while the new resource cannot be fetched via GET.

In APIs that return a resource location, checking both the ID in the body and `Location` ensures consistent response conversion and semantics.

## 8. JUnit + `@WebMvcTest` example testing routing, binding, and validation

To decouple MVC from the database, the example uses `@WebMvcTest` for `OrderController` and declares the service mock as a bean in a test configuration. This avoids depending on mock-bean annotations whose names differ across Spring Boot lines; Mockito is provided by the corresponding `spring-boot-starter-test`.

```java
import static org.assertj.core.api.Assertions.assertThat;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.Mockito.*;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.*;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.*;

import java.util.UUID;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.mockito.ArgumentCaptor;
import org.mockito.Mockito;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.WebMvcTest;
import org.springframework.boot.test.context.TestConfiguration;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Import;
import org.springframework.http.MediaType;
import org.springframework.test.web.servlet.MockMvc;

@WebMvcTest(controllers = OrderController.class)
@Import(OrderControllerMvcIT.TestBeans.class)
class OrderControllerMvcIT {

    private static final UUID ORDER_ID =
        UUID.fromString("c5a3579e-b64f-448b-bbd7-2e7894f3d31a");

    @Autowired
    MockMvc mvc;

    @Autowired
    OrderApplicationService service;

    @BeforeEach
    void resetMockBetweenTestMethods() {
        Mockito.reset(service);
    }

    @Test
    void postRouteBindsJsonAndReturnsCreatedResource() throws Exception {
        when(service.create(any(CreateOrderRequest.class)))
            .thenReturn(new OrderResponse(
                ORDER_ID, "it-customer-1", "book-01", 2));

        String json = """
            {
              "customerId":"it-customer-1",
              "sku":"book-01",
              "quantity":2
            }
            """;

        mvc.perform(post("/api/v1/orders")
                    .contentType(MediaType.APPLICATION_JSON)
                    .accept(MediaType.APPLICATION_JSON)
                    .content(json))
            .andExpect(status().isCreated())
            .andExpect(header().string(
                "Location", "/api/v1/orders/" + ORDER_ID))
            .andExpect(content().contentTypeCompatibleWith(
                MediaType.APPLICATION_JSON))
            .andExpect(jsonPath("$.id").value(ORDER_ID.toString()))
            .andExpect(jsonPath("$.customerId").value("it-customer-1"))
            .andExpect(jsonPath("$.quantity").value(2));

        ArgumentCaptor<CreateOrderRequest> captured =
            ArgumentCaptor.forClass(CreateOrderRequest.class);

        verify(service).create(captured.capture());

        assertThat(captured.getValue().customerId())
            .isEqualTo("it-customer-1");
        assertThat(captured.getValue().sku())
            .isEqualTo("book-01");
        assertThat(captured.getValue().quantity())
            .isEqualTo(2);
    }

    @Test
    void invalidQuantityIsRejectedBeforeService() throws Exception {
        String json = """
            {
              "customerId":"it-customer-2",
              "sku":"book-01",
              "quantity":0
            }
            """;

        mvc.perform(post("/api/v1/orders")
                    .contentType(MediaType.APPLICATION_JSON)
                    .content(json))
            .andExpect(status().isBadRequest());

        verifyNoInteractions(service);
    }

    @Test
    void getConvertsUuidPathVariable() throws Exception {
        when(service.find(ORDER_ID))
            .thenReturn(new OrderResponse(
                ORDER_ID, "it-customer-1", "book-01", 2));

        mvc.perform(get("/api/v1/orders/{id}", ORDER_ID)
                    .accept(MediaType.APPLICATION_JSON))
            .andExpect(status().isOk())
            .andExpect(jsonPath("$.id").value(ORDER_ID.toString()));

        verify(service).find(ORDER_ID);
    }

    @Test
    void malformedUuidIsRejectedBeforeService() throws Exception {
        mvc.perform(get("/api/v1/orders/not-a-uuid"))
            .andExpect(status().isBadRequest());

        verifyNoInteractions(service);
    }

    @Test
    void unsupportedMethodIsRejected() throws Exception {
        mvc.perform(put("/api/v1/orders")
                    .contentType(MediaType.APPLICATION_JSON)
                    .content("{}"))
            .andExpect(status().isMethodNotAllowed());

        verifyNoInteractions(service);
    }

    @Test
    void wrongContentTypeIsRejected() throws Exception {
        mvc.perform(post("/api/v1/orders")
                    .contentType(MediaType.APPLICATION_FORM_URLENCODED)
                    .content("customerId=c1&sku=b1&quantity=2"))
            .andExpect(status().isUnsupportedMediaType());

        verifyNoInteractions(service);
    }

    @Test
    void unacceptableResponseTypeIsRejected() throws Exception {
        mvc.perform(post("/api/v1/orders")
                    .contentType(MediaType.APPLICATION_JSON)
                    .accept(MediaType.APPLICATION_XML)
                    .content("""
                        {"customerId":"c1","sku":"b1","quantity":2}
                        """))
            .andExpect(status().isNotAcceptable());

        verifyNoInteractions(service);
    }

    @TestConfiguration(proxyBeanMethods = false)
    static class TestBeans {

        @Bean
        OrderApplicationService orderApplicationService() {
            return Mockito.mock(OrderApplicationService.class);
        }
    }
}
```

**Conditions for the example to be meaningful:** the source code has the DTO/controller/interface in section 7, along with Spring Boot MVC Test, JUnit Jupiter, Mockito, and Jakarta Bean Validation dependencies (typically from `spring-boot-starter-validation` if declared by the project). Without a Bean Validation provider, the `quantity = 0` case no longer proves the rule as expected. The examples use Spring Boot 3.x; when a project uses Boot 4 or changed APIs, check the corresponding packages/artifacts. If security filters block requests, set up security according to the contract before testing routing/binding.

### 8.1. Why capture the DTO passed to the service?

Asserting HTTP 201 alone is not enough because a mock service can return a "correct" response even if the controller drops a field. `ArgumentCaptor` helps prove **what values the controller passes to the service after JSON binding**.

Valuable assertions:

- `customerId` matches the source JSON, not trimmed or lowercased unless required by the contract.
- `sku` is preserved in the exact format.
- `quantity` is converted to the integer `2`.
- After a validation/conversion error, the service **receives no call at all**.

However, this captor does not prove the database persisted anything. If the goal is the real API → repository path, add the `@SpringBootTest` test in the next section.

### 8.2. Why reset Mockito between tests?

`@WebMvcTest` uses Spring TestContext and may reuse the context across test methods. A mock bean manually created via `@TestConfiguration` is a singleton scoped to the context lifecycle; it can retain stubbing and interactions from the previous method. `@BeforeEach Mockito.reset(service)` isolates test methods in this example.

If using bean override annotations provided by Spring Boot/Spring Framework (such as `@MockBean` or `@MockitoBean` in the corresponding versions), the framework has its own management/reset mechanism according to configuration. Do not assume the reset rules of a manually created mock carry over identically to every other API.

### 8.3. The 406 response case depends on the `produces` mapping

In the example, the controller declares `produces = application/json`. Therefore, an `Accept: application/xml` request does not match a route with a suitable representation and typically receives 406 at the MVC layer. If the application has a converter or controller advice that produces XML, or the actual route omits `produces`, the expectation must be reconsidered.

Do not enforce a status in cases where the contract permits multiple response types.

## 9. Negative tests should combine status with verifying the handler did not run

Some tests only check `status().isBadRequest()` without knowing which layer raised the error. Pair appropriate assertions.

| Scenario | First assertion | Second assertion |
|---|---|---|
| Syntactically invalid JSON | HTTP 400 | Service received no command |
| Invalid path UUID | HTTP 400 | Service find method was not called |
| Quantity violates `@Min` | Error HTTP status per contract | No order/side effect created |
| Wrong HTTP method | 405 | Service did not run |
| Wrong `Content-Type` | 415 | Service did not run |
| Incompatible `Accept` | 406 | Service did not run |
| Valid request | 201, correct header/JSON | Captor proves field binding is accurate |
| Missing required header | 400 or policy-specific | Business logic not called before header validation |
| Unauthenticated user | 401/403 per policy | Do not confuse security errors with binding errors |

When adding `@ControllerAdvice`, the error response schema must also be verified. However, avoid coupling too tightly to internal Spring/Jackson exception messages whose wording easily changes across versions.

**Negative-test trap:** if the mock service is never called because the request was blocked upfront by Spring Security, a validation test can pass falsely if it only asserts `4xx`. Therefore, assert **the specific status code**, the contract error code, and valid security conditions to distinguish boundaries.

## 10. Extending verification to API → service → PostgreSQL with Testcontainers

`@WebMvcTest` is great for controller binding but does not prove data is persisted. When you need to protect the path **HTTP request → MVC → service → repository → PostgreSQL**, use an integration test with a Spring context and a real database.

```mermaid
sequenceDiagram
    participant T as JUnit + MockMvc
    participant MVC as Spring MVC
    participant S as OrderService
    participant DB as PostgreSQL Testcontainer
    T->>MVC: POST /api/v1/orders with valid JSON
    MVC->>MVC: Route / bind / validate
    MVC->>S: create(CreateOrderRequest)
    S->>DB: INSERT order in transaction
    S->>DB: COMMIT
    S-->>MVC: OrderResponse
    MVC-->>T: 201 + Location + JSON
    T->>DB: Read saved order by ID
    DB-->>T: Customer/SKU/quantity
```

The example below **assumes** the application has `CheckoutApplication`, `OrderController`, a real `OrderApplicationService` implementation, `OrderRepository`, and PostgreSQL schema/migrations. Those names are domain examples; the system's source code must implement the corresponding contract.

```java
import static org.assertj.core.api.Assertions.assertThat;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.*;

import java.util.UUID;

import com.jayway.jsonpath.JsonPath;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.http.MediaType;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.springframework.test.web.servlet.MockMvc;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

@SpringBootTest(
    classes = CheckoutApplication.class,
    webEnvironment = SpringBootTest.WebEnvironment.MOCK
)
@AutoConfigureMockMvc
@Testcontainers
class OrderApiPostgresIT {

    @Container
    static final PostgreSQLContainer<?> db =
        new PostgreSQLContainer<>("postgres:16-alpine")
            .withDatabaseName("orders_it");

    @DynamicPropertySource
    static void databaseProperties(DynamicPropertyRegistry props) {
        props.add("spring.datasource.url", db::getJdbcUrl);
        props.add("spring.datasource.username", db::getUsername);
        props.add("spring.datasource.password", db::getPassword);
    }

    @Autowired
    MockMvc mvc;

    @Autowired
    OrderRepository orders;

    @Test
    void bindsAndPersistsQuantityOnRealPostgres() throws Exception {
        String customerId = "it-" + UUID.randomUUID();

        String json = """
            {
              "customerId":"%s",
              "sku":"book-01",
              "quantity":2
            }
            """.formatted(customerId);

        var result = mvc.perform(post("/api/v1/orders")
                    .contentType(MediaType.APPLICATION_JSON)
                    .accept(MediaType.APPLICATION_JSON)
                    .content(json))
            .andExpect(status().isCreated())
            .andExpect(jsonPath("$.quantity").value(2))
            .andReturn();

        String idText = JsonPath.read(
            result.getResponse().getContentAsString(), "$.id");
        UUID id = UUID.fromString(idText);

        var persisted = orders.findById(id);

        assertThat(persisted).isPresent();
        assertThat(persisted.orElseThrow().getCustomerId())
            .isEqualTo(customerId);
        assertThat(persisted.orElseThrow().getQuantity())
            .isEqualTo(2);
    }
}
```

The example requires the Spring Boot Test starter, PostgreSQL JDBC driver, Testcontainers JUnit/PostgreSQL modules, and the project's migration or schema setup. Testcontainers artifact/package coordinates can differ across major versions; pick one consistent set of dependency versions managed by the project.

### 10.1. Additional bugs this combined test can catch

- The DTO mapped properly, but the service passed `quantity` wrongly to the entity.
- Repository mapping omitted a field.
- Incompatible database constraint or SQL dialect.
- Migration missing a column.
- Transaction did not commit as expected.
- API returned an ID that does not match the actual stored ID.

In return, the broader test incurs the cost of initializing the application context, PostgreSQL container, and migrations. You do not need to run it for every mistyped JSON variant; maintain both narrow MVC tests and key API → DB integration tests.

### 10.2. Note on test transactions

If `@Transactional` is placed on the test method, a synchronous `MockMvc` request may join the test-managed transaction, causing repository assertions to see uncommitted data within the same transaction and eventually roll back. That **does not prove** database state after commit.

To verify committed state as in the example:

- Do not wrap the test method in an outer transaction unless there is a specific reason.
- Call the service through its Spring proxy with real transaction boundaries.
- Re-read data after request processing completes, in an appropriate transaction.
- Use a separate query/transaction or clear the persistence context when needed to avoid first-level cache.
- Clean up by test ID or use a dedicated database/container with a clear lifecycle.

With `RANDOM_PORT`, the request runs on the embedded server thread, so rolling back the test method does not automatically clean up server-side transactions.

## 11. Header, query, path, and body: placing tests by data source

An endpoint can use the same logical name from multiple sources. Example:

```java
@GetMapping("/api/v1/tenants/{tenantId}/orders/{orderId}")
ResponseEntity<OrderResponse> get(
    @PathVariable UUID tenantId,
    @PathVariable UUID orderId,
    @RequestHeader("X-Correlation-ID") String correlationId,
    @RequestParam(defaultValue = "false") boolean includeItems
) {
    // ...
}
```

Scenarios to verify:

| Test case | Input | What to verify |
|---|---|---|
| Path values | Two distinct UUIDs | Correct `tenantId`/`orderId`, not swapped |
| Header present | `X-Correlation-ID: trace-123` | Handler receives the exact string |
| Header missing | No correlation header | Required-parameter error, usually 400 |
| Query absent | No `includeItems` | Default `false` |
| Query valid | `?includeItems=true` | Boolean `true` |
| Query invalid | `?includeItems=perhaps` | Conversion error per contract |
| Header with unexpected input | Very long/invalid header | Validation policy and limits |

You can use a captor on a service method receiving a command object built from the extracted values. If the handler only forwards them, the captor clarifies whether annotations and parameter names are correct.

### 11.1. When must names be specified in annotations?

`@PathVariable UUID id` and `@RequestParam String sort` may rely on Java/Spring parameter name metadata. If the build does not preserve parameter names or argument names do not match path placeholders, binding can fail. To reduce reliance on metadata when needed, declare names explicitly:

```java
@PathVariable("orderId") UUID id
@RequestParam(name = "page", defaultValue = "0") int page
@RequestHeader("X-Correlation-ID") String correlation
```

A real HTTP test catches such name-mapping errors; calling the Java method directly will not.

### 11.2. Repeated values and collection binding

An endpoint supporting `?status=CREATED&status=PAID` can bind to `List<OrderStatus>` or an array if declared appropriately. Check:

- Order, if the contract considers ordering meaningful.
- Empty elements.
- One element with an invalid enum value.
- Very long lists or values exceeding thresholds.
- When the param is absent: null, empty, or default per API?

Do not assume supplying a comma-separated string is equivalent to multiple query parameters; verify the actual converter behavior supported by the application.

## 12. Multipart, file upload, and form binding

An upload API typically uses `multipart/form-data` and may include both metadata and files.

```java
@PostMapping(
    path = "/api/v1/documents",
    consumes = MediaType.MULTIPART_FORM_DATA_VALUE
)
ResponseEntity<Void> upload(
    @RequestPart("file") MultipartFile file,
    @RequestParam("category") String category
) {
    // ...
    return ResponseEntity.accepted().build();
}
```

Test using `MockMvcRequestBuilders.multipart(...)`:

```java
MockMultipartFile file = new MockMultipartFile(
    "file",
    "invoice.txt",
    MediaType.TEXT_PLAIN_VALUE,
    "invoice-data".getBytes(StandardCharsets.UTF_8)
);

mvc.perform(multipart("/api/v1/documents")
        .file(file)
        .param("category", "invoice"))
    .andExpect(status().isAccepted());
```

The example assumes a suitable controller/service in context and requires importing `MockMultipartFile` and `StandardCharsets`. For multipart tests, add cases for missing parts, disallowed MIME types, empty files, oversized payloads, filenames with special characters, and ensure files are not written outside test-scoped storage.

**Limitation:** MockMvc multipart does not fully prove reverse proxy behavior, upload streaming, or actual deployment size limits. File size rules may be enforced by the servlet container or ingress; add server/deployment tests when needed.

## 13. Testing response conversion and content negotiation

Routing/binding does not end when the controller is called. The HTTP response also includes:

- **Status:** 200, 201, 204, 400, 404...
- **Headers:** `Content-Type`, `Location`, `ETag`, cache-control, correlation ID...
- **Body:** JSON fields, data types, nulls/defaults, lists, or error schemas.
- **Media type:** client `Accept` and handler `produces`.
- **Encoding:** Unicode, UTF-8, special characters.

Assertion example:

```java
mvc.perform(get("/api/v1/orders/{id}", ORDER_ID)
        .accept(MediaType.APPLICATION_JSON))
    .andExpect(status().isOk())
    .andExpect(content().contentTypeCompatibleWith(
        MediaType.APPLICATION_JSON))
    .andExpect(jsonPath("$.id").value(ORDER_ID.toString()))
    .andExpect(jsonPath("$.quantity").value(2));
```

If testing an endpoint returning `204 No Content`, do not simultaneously expect a JSON body. If `Location` is present, check relative/absolute format per contract. `Content-Type` may include charset; use a compatible matcher when the goal is media type compatibility rather than unnecessary exact matching.

### 13.1. Unicode and normalization

User data containing Vietnamese characters such as `"Nguyễn Văn An"` or SKUs with special characters helps uncover encoding, serializer, and database collation bugs.

```json
{
  "customerId": "khach-viet-001",
  "sku": "sach-tieng-viet",
  "quantity": 2,
  "displayName": "Sách tiếng Việt"
}
```

If the DTO/controller has `displayName`, tests should verify the field survives JSON round-trip and database persistence when that is the goal. However, **do not assume byte-for-byte Unicode string equality** if the system applies a formal normalization rule; that rule must be defined explicitly.

## 14. Exception handling: distinguishing binding errors from business errors

Both types of errors can return HTTP 400 yet originate from different sources:

1. **Input errors:** malformed JSON, wrong type, missing required param, Bean Validation failure.
2. **Business errors:** `OrderService` rejects the order due to insufficient stock or invalid state.

If the public API contract defines distinct error codes, verify them starting from the MVC slice or appropriate integration context.

Controller advice example:

```java
@RestControllerAdvice
class ApiErrorHandler {

    @ExceptionHandler(MethodArgumentNotValidException.class)
    ResponseEntity<ApiError> invalidBody(
            MethodArgumentNotValidException exception) {

        return ResponseEntity.badRequest()
            .body(new ApiError(
                "INVALID_REQUEST",
                "Input fields are invalid"
            ));
    }
}

record ApiError(String code, String message) {}
```

This is a simplified example; production applications may require a list of field errors, localized messages, trace IDs, `ProblemDetail` structures, or other error contracts. Only design an error schema around genuinely stable components.

### 14.1. Which exceptions should be tested?

| Case | Common error source | How to verify |
|---|---|---|
| Syntactically invalid JSON | `HttpMessageNotReadableException` | 400 + error code, service not called |
| `@Valid @RequestBody` fails | `MethodArgumentNotValidException` in many cases | 400 + field error if contract requires |
| `@RequestParam int` unconvertible | Type mismatch/conversion error | 400 and parameter name |
| Invalid path UUID | Type mismatch | 400, does not enter service |
| No matching route | MVC no-handler/resource handling | 404 per contract |
| Business key conflict | Service/DB constraint conflict translated | 409 if defined by API |
| Entity not found | Business exception → handler | 404 (not confused with missing route) |
| Unauthenticated client | Security filters | 401 per policy |
| Unauthorized client | Security filters | 403 per policy |

Do not write a single `@ExceptionHandler(Exception.class)` returning HTTP 200 or 400 for all errors; that hides server bugs, causes false-green tests, and breaks HTTP semantics. If a catch-all handler exists, it must still classify errors per contract.

### 14.2. Error descriptions must avoid leaking information

Error bodies should not expose internal SQL, stack traces, credentials, or sensitive data. Integration tests can verify the error response carries a correlation ID and appropriate code while **not** revealing persistence/network exception details for routine input errors.

## 15. Diagnosing routing and binding failures when tests fail

Common symptoms:

| Symptom | Likely cause | How to investigate |
|---|---|---|
| 404 despite `@GetMapping` declared | Different base path, controller not scanned, different path pattern | Inspect `RequestMappingHandlerMapping` and test URL |
| 405 on POST | Only a GET mapping exists at that path | Check HTTP method/`Allow` |
| 415 when sending JSON | Wrong `Content-Type` or mismatched `consumes` | Check request headers and message converters |
| 406 when client sends `Accept` | Mismatched `produces` | Check controller media types and converters |
| 400 with a valid UUID | Mismatched `@PathVariable` name, argument resolver, or validation | Inspect resolved exception |
| 400 when quantity is `"2"` | Jackson coercion configured strictly | Compare against intended JSON contract |
| Valid request but service never runs | Blocked by security/filter or validation error | Check response status, security, resolved exception |
| `@WebMvcTest` fails to start | Missing service collaborator or wrong configuration import | Provide mock/fake bean in proper scope |
| Green with mocks, wrong in DB | Only MVC tested, persistence unchecked | Add API → service → PostgreSQL test |
| Green in isolation, red in suite | Shared mock/fixture/context cache state | Reset by lifecycle; scope IDs uniquely |
| POST unexpectedly returns 403 | CSRF/authorization | Use Spring Security Test and proper policy |
| DB integration fails in CI | Port/driver/schema/container readiness | Use dynamic Testcontainers properties, check logs |

`MockMvc` supports printing the request/result for diagnosis:

```java
mvc.perform(post("/api/v1/orders")
        .contentType(MediaType.APPLICATION_JSON)
        .content(json))
    .andDo(print())
    .andExpect(status().isCreated());
```

`print()` is useful during development, but note that logs may contain sensitive request/response data. Do not enable full body/token printing in production-like CI; redact or print only on failure per project policy.

### 15.1. Checking which handler was actually selected

When multiple routes look similar, besides HTTP status you can verify the matched handler name with Spring MVC Test matchers:

```java
mvc.perform(get("/api/v1/orders/{id}", ORDER_ID))
    .andExpect(handler().handlerType(OrderController.class))
    .andExpect(handler().methodName("get"))
    .andExpect(status().isOk());
```

The example only runs if the service in the test is configured to return a valid result. Handler matchers are useful for confirming actual routing, especially when bugs could be masked by multiple endpoints returning HTTP 200. Do not overuse this matcher in every test when the goal is purely the external contract; method names are implementation details subject to refactoring.

## 16. Fixtures, transactions, and CI parallelism at the HTTP layer

Even MVC-focused tests require isolation if they mutate state, share a cached Spring context, or run across multiple workers.

### 16.1. Separating data at the right boundary

Example of isolated request IDs:

```java
String customerId = "it-" + UUID.randomUUID();
String idempotencyKey = "idem-" + UUID.randomUUID();
String correlationId = UUID.randomUUID().toString();
```

For retry tests, keep the **same `idempotencyKey`** across retries of the same logical request. Across unrelated tests or workers, use distinct keys.

| Shared state | Risk | How to isolate |
|---|---|---|
| Singleton Mockito mock in context | Stubbing and interactions leak into next test | Reset or use framework-managed mock lifecycle |
| PostgreSQL database | Collisions on unique keys, transactions, and cleanup | Unique UUIDs, ownership-scoped queries, separate schema/container when needed |
| Redis/cache | Keys and TTLs overwritten | Prefix by test run/invocation |
| Kafka/RabbitMQ | Shared messages, topics, consumer groups | Appropriate event/correlation IDs and resource scoping |
| HTTP stub request journal | Assertions count requests from other tests | Reset per test or use separate instance |
| File upload directory | Colliding filenames, accidental cleanup | Unique prefixes and scoped cleanup |

### 16.2. Choosing transactions by test goal

- `@WebMvcTest` with a mock service typically needs no database transaction.
- `@SpringBootTest` + `MockMvc` calling a real service may use transactions, but if the test method has `@Transactional`, synchronous steps can share that transaction and roll back at the end of the test.
- `@SpringBootTest(RANDOM_PORT)` puts requests onto a separate server thread/transaction; test-method rollback does not clean up server-side state.
- To prove committed data, avoid asserting solely on a JPA managed entity sitting in the persistence context; use an appropriate read transaction after the request.
- If there is an outbox/post-commit event, tests must wait for the commit point and observe downstream effects separately.

Do not use `@DirtiesContext` to "clean the database": it evicts the Spring context from cache without deleting committed orders or already-sent messages.

### 16.3. Which groups should CI run?

| Group | Tools | Infrastructure | Suggested frequency |
|---|---|---|---|
| Routing/binding/validation | `@WebMvcTest` + MockMvc | JVM | Every PR |
| Custom conversion/config | MVC slice with custom converters/advice | JVM | Every PR touching API |
| API → DB | `@SpringBootTest` + MockMvc + PostgreSQL Testcontainers | Container runtime | Every PR for critical flows |
| Real-server HTTP | `RANDOM_PORT` + client | Embedded server, DB if needed | Per API scope |
| Post-API messaging | Testcontainers broker + consumer | DB and broker | Relevant PRs or integration pipeline |
| Deployment edge | Deployed system | Ingress/proxy/TLS/service discovery | Post-deploy or pre-release |

When running multiple workers, avoid fixed host ports and provision only the dependencies actually required. If Testcontainers starts containers per test class, ensure container lifecycles are compatible with Spring context caching. Measure startup time, flaky rate, test retries, and failure causes before lowering the fidelity of critical tests.

## 17. Capstone exercise: protecting an order-creation API

**Context:** the team replaces the old `POST /orders` endpoint with `POST /api/v1/orders`. The new contract requires:

- JSON body containing `customerId`, `sku`, `quantity`.
- `quantity` is an integer >= 1; missing or null must be rejected.
- Success response `201` contains JSON `id` and `Location` header.
- `GET /api/v1/orders/{id}` accepts a UUID.
- Requests with wrong `Content-Type` or `Accept` must be handled consistently per media-type contract.
- The service writes to PostgreSQL and (in another test) publishes `OrderCreated` after commit.

Build the test matrix:

| Code | Request | Goal | Required assertions |
|---|---|---|---|
| H01 | POST valid JSON | Route + body binding | 201, Location, captor DTO accurate |
| H02 | POST missing `quantity` | Bean Validation | 400, service does not run |
| H03 | POST `quantity = 0` | Numeric constraint | 400, service does not run |
| H04 | POST `quantity = "oops"` | JSON type conversion | 400, service does not run |
| H05 | POST malformed JSON | JSON parser | 400, service does not run |
| H06 | POST form-urlencoded | Consumes condition | 415 |
| H07 | POST with `Accept: application/xml` | Produces condition | 406 |
| H08 | PUT base path | Method condition | 405 |
| H09 | GET valid path UUID | Path conversion | 200, service receives right UUID |
| H10 | GET invalid path UUID | Path conversion error | 400, service not called |
| H11 | POST valid → DB | Full application path | PostgreSQL record committed accurately |
| H12 | Two POSTs on different workers | Fixture isolation | No business key collision |
| H13 | Retry same idempotency key | Application idempotency | Does not create two orders per contract |
| H14 | POST → outbox/broker | Post-commit messaging | Event and consumer state per contract |

**Splitting the tests:**

- H01–H10: primarily in `@WebMvcTest`, fast and easy to diagnose.
- H11–H13: `@SpringBootTest` with a real database.
- H14: integration test with real broker/consumer, awaiting final outcome via bounded polling.

### 17.1. Analyzing a specific bug

Suppose a developer changes the DTO from:

```java
record CreateOrderRequest(
    String customerId,
    String sku,
    Integer quantity
) {}
```

to:

```java
record CreateOrderRequest(
    String customerId,
    String sku,
    Integer count
) {}
```

Yet the client still sends `quantity`. Answer the following:

1. If Jackson ignores unknown JSON fields and `count` is nullable, what value does the controller receive?
2. Can Bean Validation block it if `count` is missing `@NotNull`?
3. What will test H01 with `ArgumentCaptor` catch if the controller forwards `count` to the service?
4. If the mock service always returns a valid ID regardless of arguments, does checking only 201 catch the bug?
5. If the repository applies a default value for quantity, can an API → DB test catch the mismatch between the body and the stored row?
6. If the system's converter rejects unknown fields, is the error path tested separately?

Key takeaway: **a successful HTTP status is not enough to prove every field passed binding and persistence properly.** Choose assertions at distinct observation boundaries.

## 18. Checklist before trusting a Spring MVC test

- [ ] HTTP method, path, and `params`, `headers`, `consumes`, `produces` conditions are properly defined.
- [ ] Requests are sent through `MockMvc` or a real HTTP client, not by calling controller methods directly.
- [ ] Both valid and invalid routes are tested, including 404/405 where appropriate.
- [ ] Path variables, query parameters, required headers, and defaults are tested.
- [ ] UUID, enum, date, boolean, and numeric conversions are tested on endpoints using them.
- [ ] Valid JSON, missing fields, null, wrong types, malformed JSON, and validation are tested.
- [ ] Jackson coercion/unknown-field policies are not assumed unless configured and tested.
- [ ] `@Valid` and a validation provider are configured so constraints actually execute.
- [ ] Valid-body tests capture or explicitly check the DTO passed to the service.
- [ ] Negative tests ensure services/side effects do not run when required by the contract.
- [ ] Security filters are handled deliberately, not disabled to mask unrelated bugs.
- [ ] Responses are checked for status, headers/media type, and key JSON fields.
- [ ] `@ControllerAdvice` and the error schema are verified against the application's contract.
- [ ] Web slice tests are not mislabeled as API → database integration tests.
- [ ] Critical API → DB paths have tests with a real repository and real PostgreSQL.
- [ ] When checking commits, tests do not read only managed entities or uncommitted data.
- [ ] Fixtures and mock interactions are isolated per invocation/worker.
- [ ] Container, port, Spring context cache, and CI runner lifecycles are compatible.
- [ ] On failure, logs/traces distinguish routing, binding, validation, business logic, and persistence.
- [ ] Limitations of `MockMvc` compared to a real HTTP server/deployment are documented.

## Conclusion

**Routing, binding, and request conversion** are the first integration boundaries of a Spring MVC API. Proper testing sends HTTP requests through the framework, verifies the handler is chosen by method/path/media type, confirms URL/query/header/body data is converted into accurate Java arguments, and ensures validation rejects invalid requests before creating side effects. `@WebMvcTest` with `MockMvc` catches most controller bugs quickly and clearly; `@SpringBootTest` with PostgreSQL Testcontainers adds proof that data traveled accurately from the API through the service to a real database. Pairing these assertions with isolated fixtures, properly scoped transactions, and CI layering protects the HTTP contract without confusing controller tests for full-system verification.
