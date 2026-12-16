# Mapping HTTP Using Metadata and the Boundary with Processing Logic

In Spring Web MVC, controllers can declare HTTP endpoints using annotations such as `@RequestMapping`, `@GetMapping`, `@PostMapping`, `@PathVariable`, and `@RequestBody`. These annotations describe routes, handler selection conditions, and how HTTP data is fed into Java parameters. Spring reads that metadata to register and route requests, convert data, and invoke the matching method.

This is an example of declarative integration: the developer describes which requests belong to which method and how data is mapped; the framework handles finding the handler, binding parameters, and converting requests/responses. However, routing annotations do not define business rules themselves. Controller methods remain Java code and should delegate appropriate work to application services or the domain layer.

## 1. Declaring Endpoints with Annotations

A REST controller can describe operations on orders as follows:

```java
@RestController
@RequestMapping("/api/orders")
class OrderController {
    private final OrderApplicationService orders;

    OrderController(OrderApplicationService orders) {
        this.orders = orders;
    }

    @GetMapping("/{orderId}")
    OrderResponse get(@PathVariable UUID orderId) {
        return orders.get(orderId);
    }

    @PostMapping(consumes = MediaType.APPLICATION_JSON_VALUE)
    ResponseEntity<OrderResponse> create(
            @Valid @RequestBody CreateOrderRequest request) {
        OrderResponse created = orders.create(request);
        URI location = URI.create("/api/orders/" + created.id());
        return ResponseEntity.created(location).body(created);
    }
}
```

The types `OrderApplicationService`, `OrderResponse`, and `CreateOrderRequest` are application types in this example. Spring reads metadata at the class and method levels to learn:

- The controller handles URLs starting with `/api/orders`.
- `GET /api/orders/{orderId}` maps to `get`.
- `POST /api/orders` accepts JSON content and maps to `create`.
- The `orderId` path segment is converted to a `UUID`.
- The JSON body is converted to `CreateOrderRequest`.
- The creation result is returned with HTTP 201 and a `Location` header.

The author does not manually parse URL strings, parse JSON, or construct raw HTTP responses. The framework performs these infrastructure tasks based on metadata and registered extensions.

## 2. `@RequestMapping` Describes Handler Selection Conditions

`@RequestMapping` is the general annotation for describing request mapping conditions. It can be used at the class level, method level, or both combined.

```java
@RestController
@RequestMapping("/api/orders")
class OrderController {

    @RequestMapping(
        path = "/search",
        method = RequestMethod.GET,
        params = "status",
        produces = MediaType.APPLICATION_JSON_VALUE
    )
    List<OrderSummary> search(@RequestParam OrderStatus status) {
        // Delegate search request to the application service
        return orderQueryService.search(status);
    }
}
```

Class-level mapping provides the shared path prefix; method-level mapping adds the remaining path and specific conditions. In this example, the endpoint requires `GET /api/orders/search`, the `status` query parameter, and a JSON-compatible response.

Common `@RequestMapping` attributes:

| Attribute | Role |
|---|---|
| `path` or `value` | URL path pattern |
| `method` | HTTP method such as GET, POST, PUT, PATCH, DELETE |
| `params` | Conditions based on query parameters |
| `headers` | Conditions based on HTTP headers |
| `consumes` | Media types the handler accepts for the request body |
| `produces` | Media types the handler can produce |
| `name` | Identifier name for the mapping, useful for tooling and tracing |

`value` is an alias for `path` in the annotation. Multiple paths or condition values can be declared if a use case requires them, but mappings should remain distinct enough to avoid multiple handlers matching the same request.

## 3. Shorthand Annotations by HTTP Method

Spring provides composed annotations to express intent more clearly:

| Annotation | Corresponding Method Condition |
|---|---|
| `@GetMapping` | GET |
| `@PostMapping` | POST |
| `@PutMapping` | PUT |
| `@PatchMapping` | PATCH |
| `@DeleteMapping` | DELETE |

Example:

```java
@GetMapping("/{id}")
OrderResponse get(@PathVariable UUID id) { ... }

@PutMapping("/{id}")
OrderResponse replace(
        @PathVariable UUID id,
        @Valid @RequestBody ReplaceOrderRequest request) { ... }

@PatchMapping("/{id}/status")
OrderResponse changeStatus(
        @PathVariable UUID id,
        @Valid @RequestBody ChangeOrderStatusRequest request) { ... }

@DeleteMapping("/{id}")
ResponseEntity<Void> delete(@PathVariable UUID id) { ... }
```

These annotations are specialized forms of `@RequestMapping`, avoiding repeated `method = RequestMethod.GET` declarations. Each method should use a single clear mapping annotation; do not stack multiple different mapping annotations on the same method expecting them to accumulate.

## 4. Path, Query Parameters, and Headers Are Distinct Parts of a Request

An HTTP request contains several data regions. Spring provides dedicated annotations to bind them into Java parameters.

### Path Variables

Path variables are part of the URL path, usually identifying a resource:

```java
@GetMapping("/{orderId}")
OrderResponse get(@PathVariable UUID orderId) {
    return orders.get(orderId);
}
```

For `GET /api/orders/2f1a...`, Spring extracts the matching path segment and converts it into a `UUID`. The Java variable name can be used as the path variable name when parameter-name metadata is preserved; specifying the name explicitly when needed is clearer and more resilient:

```java
@GetMapping("/{orderId}")
OrderResponse get(@PathVariable("orderId") UUID id) {
    return orders.get(id);
}
```

### Query Parameters

Query parameters typically describe filters, pagination, or options:

```java
@GetMapping
Page<OrderSummary> list(
        @RequestParam(defaultValue = "0") int page,
        @RequestParam(defaultValue = "20") int size,
        @RequestParam(required = false) OrderStatus status) {
    return orders.list(page, size, status);
}
```

`defaultValue` is used when the parameter is missing or empty under Spring's semantics; when a default is provided, the parameter is treated as optional. For optional parameters, use wrapper or nullable types rather than primitives if you need to distinguish an absent value from a default value.

### Request Headers

Headers can carry formatting, tracing, or protocol metadata:

```java
@GetMapping("/{id}")
OrderResponse get(
        @PathVariable UUID id,
        @RequestHeader(name = "X-Request-Source", required = false)
        String source) {
    return orders.get(id, source);
}
```

Do not use custom headers as a substitute for authentication or authorization mechanisms. Identity and permissions are normally established by Spring Security or an equivalent security layer before the controller handles the request.

## 5. `consumes` and `produces` Control Media Types

`consumes` describes the request body media type accepted by the handler. `produces` describes the response media type the handler can generate.

```java
@PostMapping(
    path = "/imports",
    consumes = MediaType.MULTIPART_FORM_DATA_VALUE,
    produces = MediaType.APPLICATION_JSON_VALUE
)
ImportResult importFile(@RequestPart("file") MultipartFile file) {
    return importService.importFile(file);
}
```

Here, the request must send multipart form data; the response is described as JSON. If a request sends a media type not accepted by the mapping, Spring can return `415 Unsupported Media Type`. If the client requests a response via the `Accept` header that the handler cannot produce, content negotiation may yield `406 Not Acceptable`.

Do not use `headers = "Content-Type=..."` instead of `consumes` in normal cases. `consumes` and `produces` express media-type semantics directly while integrating with Spring's content negotiation mechanism.

## 6. Mapping Conditions via `params` and `headers`

One path and HTTP method can have multiple handlers based on request conditions:

```java
@GetMapping(path = "/reports", params = "format=summary")
ReportSummary summary() {
    return reportService.summary();
}

@GetMapping(path = "/reports", params = "format=detail")
ReportDetail detail() {
    return reportService.detail();
}
```

Spring selects a handler based on path, method, and mapping conditions. `params` syntax can express presence, absence, or values of query parameters. `headers` can express similar conditions on headers.

If multiple mappings match, Spring applies mapping specificity comparison rules. If a single best handler cannot be determined or two mappings conflict, the application can encounter an ambiguous mapping error at startup or runtime depending on the case. Do not rely on method declaration order in a file to select a handler.

## 7. Binding the Request Body with `@RequestBody`

`@RequestBody` asks Spring to read the body and convert it into a Java type. Conversion is typically performed by an `HttpMessageConverter` matching the media type and target type.

```java
public record CreateOrderRequest(
    @NotEmpty List<@Valid CreateOrderLineRequest> lines,
    @NotBlank String currency
) {}

public record CreateOrderLineRequest(
    @NotBlank String productCode,
    @Positive int quantity
) {}

@PostMapping(consumes = MediaType.APPLICATION_JSON_VALUE)
ResponseEntity<OrderResponse> create(
        @Valid @RequestBody CreateOrderRequest request) {
    OrderResponse created = orderService.create(request);
    return ResponseEntity.status(HttpStatus.CREATED).body(created);
}
```

The process can involve reading the body, choosing a converter, parsing JSON, constructing the object, and running Bean Validation when `@Valid` and an appropriate provider are present. If JSON is syntactically invalid or fails type conversion, the error occurs before the controller method is invoked. If the object is constructed but violates constraints, Spring can return a validation error according to the configured exception handling mechanism.

`@RequestBody` does not mean the request body is always JSON. Converters can support multiple formats such as JSON, XML, or plain text depending on dependencies and configuration. The `consumes` mapping restricts accepted formats.

## 8. `@ModelAttribute` and Data Binding

`@ModelAttribute` is commonly used to bind query parameters, form fields, or matching request data into an object. It can also contribute to Spring MVC's model when rendering views.

```java
public class OrderSearchForm {
    private String customer;
    private OrderStatus status;
    private Integer page;

    // getters/setters
}

@GetMapping("/search")
List<OrderSummary> search(@ModelAttribute OrderSearchForm form) {
    return orderService.search(form);
}
```

Data binding is convenient, but you must control which fields are allowed to bind. Do not bind requests directly into JPA entities or domain aggregates that have sensitive attributes. A request could attempt to send extra fields not intended to be editable, leading to mass assignment if the application updates the object too broadly.

Use dedicated request DTOs per use case, appropriate validation, and field allowlists when needed. `@InitBinder` can configure `WebDataBinder` for a controller, though narrow, explicit DTOs are usually an easier boundary to control.

## 9. `@PathVariable`, `@RequestParam`, `@RequestHeader`, and Resolvers

Spring MVC does not merely read annotations via reflection and call getters manually. The framework has an argument resolution mechanism to turn requests into method parameters.

Common annotations:

| Annotation | Data Source |
|---|---|
| `@PathVariable` | Variable inside the URL path |
| `@RequestParam` | Query parameter or form parameter |
| `@RequestHeader` | HTTP header |
| `@CookieValue` | Cookie |
| `@RequestBody` | Body read through a message converter |
| `@RequestPart` | Part of a multipart request |
| `@ModelAttribute` | Data binding into an object or model attribute |
| `@AuthenticationPrincipal` | Principal supplied by Spring Security, if integrated accordingly |

Standard resolvers handle many parameter types. Applications or libraries can add custom `HandlerMethodArgumentResolver`s to inject contextual types into controllers. Custom resolvers should have clear semantics and avoid hiding database queries or external service calls inside parameter binding.

## 10. Type Conversion and Binding Errors

When path or query parameters are bound to Java types, Spring can use a `ConversionService`, formatters, or registered converters. For example, the string `2026-12-09` can be converted to `LocalDate`; a UUID string can convert to `UUID`.

```java
@GetMapping("/by-date")
List<OrderSummary> byDate(@RequestParam LocalDate date) {
    return orderService.findCreatedOn(date);
}
```

If a value is invalid, such as `date=tomorrow-ish`, Spring cannot bind the parameter and the method may not be invoked. This is an input/binding error, distinct from a date that is valid by type yet violates a business rule.

Applications can register converters/formatters for custom domain types, but should avoid ambiguous or overly broad conversions. Converting `status=PAID` into an enum is reasonable; automatically turning a customer code into an entity by querying the database inside a converter makes boundaries between binding and business logic hard to control.

## 11. `@RestController`, `@ResponseBody`, and Response Conversion

`@RestController` is a composed annotation combining `@Controller` and `@ResponseBody`. Method return values are typically written to the response body via `HttpMessageConverter` rather than treated as view names.

```java
@RestController
class HealthController {
    @GetMapping("/health")
    Map<String, String> health() {
        return Map.of("status", "UP");
    }
}
```

With a regular `@Controller`, a method returning `String` may be interpreted as a view name unless `@ResponseBody` or an appropriate configuration is present. Choose the right stereotype for the application style.

For REST APIs, return types should reflect the response contract. You can return DTOs, `ResponseEntity<T>` when status/headers need control, or `ProblemDetail` in Spring versions supporting that type.

## 12. `ResponseEntity` Describes Status, Headers, and Body

An HTTP response has more than just a body. `ResponseEntity` lets you declare status, headers, and content explicitly:

```java
@GetMapping("/{id}")
ResponseEntity<OrderResponse> get(@PathVariable UUID id) {
    OrderResponse order = orderService.find(id);
    return ResponseEntity.ok()
        .header("X-Resource-Version", order.version().toString())
        .body(order);
}

@DeleteMapping("/{id}")
ResponseEntity<Void> delete(@PathVariable UUID id) {
    orderService.delete(id);
    return ResponseEntity.noContent().build();
}
```

Response mappings should reflect HTTP semantics: 200 for success with content, 201 when creating a resource, 204 for success with no body, 400 for bad requests, 404 when a resource is not found, and other status codes per the API contract.

Do not use status codes solely to mirror internal exception classes. Design the response contract around what it means to clients and keep it consistent across endpoints.

## 13. From Request to Controller: The Role of `DispatcherServlet`

In Spring Web MVC, `DispatcherServlet` is the front controller receiving requests and dispatching them to appropriate handlers. A conceptual flow:

```text
HTTP Request
    |
    v
Servlet Filter Chain
    |   (e.g., Spring Security, logging, CORS)
    v
DispatcherServlet
    |
    v
HandlerMapping
    |   selects handler based on mapping metadata
    v
HandlerAdapter
    |   prepares arguments and invokes method
    v
Argument Resolvers / Data Binding
    |
    v
HttpMessageConverter / Validation
    |
    v
Controller Method
    |
    v
Application Service / Domain Logic
    |
    v
Return Value Handler / Message Converter
    |
    v
HTTP Response
```

This diagram is a conceptual model; exact ordering between resolvers, binders, converters, validation, and interceptors depends on parameter types and configuration. The security filter chain typically runs before `DispatcherServlet`, so authentication/authorization should not be viewed as a responsibility of mapping annotations.

Key components:

- `HandlerMapping` finds a handler matching the request using registered metadata.
- `HandlerAdapter` knows how to invoke the corresponding handler type, such as a controller method.
- Argument resolvers and binders prepare method parameters.
- `HttpMessageConverter` reads request bodies or writes response bodies by media type.
- Return value handlers interpret method results, such as a response body, `ResponseEntity`, or view name.
- Exception resolvers handle exceptions raised during dispatch.

Separating these roles lets the framework extend routing, custom type binding, and data conversion without controllers implementing the full HTTP protocol manually.

## 14. Mapping Metadata Is Not Business Logic

A mapping annotation can decide which method receives a request, but should not contain or replace business rules.

Controllers should focus on:

- Receiving bound data.
- Checking input contracts at the boundary.
- Translating requests into appropriate commands/queries.
- Calling application services.
- Translating results into HTTP responses.

Application services orchestrate use cases: transaction boundaries, business-context authorization, invoking domain models, and calling repositories. The domain layer preserves invariants and core rules.

Example:

```java
@RestController
@RequestMapping("/api/orders")
class OrderController {
    private final PlaceOrderService placeOrder;

    OrderController(PlaceOrderService placeOrder) {
        this.placeOrder = placeOrder;
    }

    @PostMapping
    ResponseEntity<OrderResponse> place(
            @Valid @RequestBody PlaceOrderRequest request) {
        OrderResult result = placeOrder.handle(
            new PlaceOrderCommand(request.customerId(), request.lines()));

        URI location = URI.create("/api/orders/" + result.orderId());
        return ResponseEntity.created(location)
            .body(OrderResponse.from(result));
    }
}
```

The controller does not calculate inventory, lock products, compute taxes, or orchestrate payments itself. Those belong to appropriate use cases and domain/service layers. As a result, business logic can be invoked from HTTP, message consumers, scheduled jobs, or CLI without depending on Spring MVC.

## 15. DTOs Are the Boundary Between Protocol and Domain Model

Avoid defaulting to the same class for JSON requests, database entities, and domain aggregates. These classes have different lifecycles and purposes.

| Type | Purpose |
|---|---|
| Request DTO | Represents data the client is permitted to send |
| Response DTO | Represents data the API exposes |
| Domain model | Preserves business invariants and behavior |
| Persistence entity | Maps stored state for ORM or persistence layer |

If requests bind directly into an entity, a client might attempt to send internal fields such as `approved`, `ownerId`, `createdAt`, or payment status. A separate DTO explicitly limits allowed input data and avoids accidentally exposing storage layout through the API.

Mapping between DTOs and commands/domain models should be explicit. When the API contract changes, the domain model need not change; when the database schema changes, the response contract need not change either.

## 16. Validation and Input Error Handling

Spring MVC can integrate Bean Validation when parameters are marked with `@Valid` or an equivalent mechanism. Example:

```java
public record CreateCustomerRequest(
    @NotBlank String name,
    @Email @NotBlank String email,
    @PositiveOrZero int age
) {}

@PostMapping("/customers")
CustomerResponse create(
        @Valid @RequestBody CreateCustomerRequest request) {
    return customerService.create(request);
}
```

If validation fails, the controller method may not be invoked and the framework throws the corresponding validation exception. The application should map errors to a consistent response, such as which field failed and which error code is returned.

Boundary validation only checks conditions verifiable from the request itself. Conditions depending on current state—such as "does the customer have remaining credit?" or "is the product in stock?"—must be checked in the use case/domain with appropriate transactions and concurrency control.

## 17. Handling Exceptions with `@ExceptionHandler` and `@ControllerAdvice`

Do not repeat the same `try/catch` block in every controller method. Spring MVC supports declaring exception handlers on a controller or using `@ControllerAdvice` more broadly.

```java
@RestControllerAdvice
class ApiExceptionHandler {

    @ExceptionHandler(OrderNotFoundException.class)
    ResponseEntity<ProblemDetail> handleNotFound(
            OrderNotFoundException exception) {
        ProblemDetail problem = ProblemDetail.forStatusAndDetail(
            HttpStatus.NOT_FOUND,
            "The requested order was not found");
        problem.setTitle("Order not found");
        return ResponseEntity.status(HttpStatus.NOT_FOUND).body(problem);
    }
}
```

`ProblemDetail` is a response type following Problem Details supported in modern Spring Framework versions. In older versions or APIs with custom formats, an application error DTO can be used. Importantly, responses must not leak stack traces, SQL, secrets, or internal details.

Exception handlers should map defined business exceptions to HTTP semantics. Do not catch all `Exception`s and return 200 or a generic error without proper logging and observability.

## 18. Mapping Annotations Do Not Replace Security

`@GetMapping`, `@PostMapping`, and `@RequestMapping` only route requests. They do not authenticate identity, check resource ownership, or protect against CSRF.

In Spring Security applications, the filter chain typically handles authentication, URL authorization, or method security before/during controller invocation. Use cases may still need resource-level permission checks: is the user allowed to view this specific order?

For example, knowing an order's UUID does not mean the user is allowed to access it. The controller can receive the authenticated principal, while the application service/domain policy ensures appropriate authorization for the customer and order.

Do not treat hiding an endpoint from OpenAPI documentation or omitting a UI button as a security mechanism. Every request must be checked on the server.

## 19. CORS, Content Negotiation, and Protocol Layers

Several HTTP behaviors happen outside basic mapping:

- CORS decides which browser origins may access resources from another origin; it can be handled by Spring Security, MVC configuration, or a proxy.
- Content negotiation uses `Accept`, `produces`, and message converters to select response formats.
- `consumes` checks the request body's media type.
- HTTP method and path mapping determine the matching handler.
- Filters can add tracing IDs, logging, or authentication before the controller is called.

These layers collaborate, but should not be collapsed into controller logic. Configure CORS and security in the proper layer; mappings only describe routes and request conditions supported by handlers.

## 20. OpenAPI and Endpoint Documentation

Spring MVC annotations supply enough metadata for the framework to route requests, yet not all metadata describes the full API contract for clients. OpenAPI tools can read mappings alongside additional annotations or configuration to generate endpoint documentation.

For example, API documentation needs to know:

- Path, method, and path/query parameters.
- Request body schema and media type.
- Response statuses, headers, and schemas.
- Possible errors.
- Authentication/authorization requirements.
- Business semantics and payload examples.

Do not assume `@RequestMapping` alone documents all of the above. OpenAPI annotations, DTO schemas, security configuration, and extra descriptions may be needed. Generated documentation should be verified so it does not drift from actual behavior.

## 21. Testing Mappings and Processing Boundaries

Spring MVC supports testing the web layer with `MockMvc` in servlet environments and corresponding test tools for reactive stacks. With Spring WebFlux, the pipeline and handler APIs differ from MVC; do not apply `DispatcherServlet` details to WebFlux.

Useful test categories:

| Test Type | What to Verify |
|---|---|
| Mapping tests | Path and HTTP method select the right handler |
| Condition tests | `params`, `headers`, `consumes`, and `produces` work properly |
| Binding tests | Path/query/header/body convert into Java parameters with the right types |
| Validation tests | Invalid requests are rejected before invoking the use case |
| Response tests | Status, headers, media type, and body match the contract |
| Error mapping tests | Exceptions map to consistent responses |
| Security tests | Unauthenticated or unauthorized requests are blocked |
| Controller unit tests | Controller translates requests into commands and responses properly |
| Application tests | Use cases and domain rules work without the HTTP layer |

Concise `MockMvc` example:

```java
mockMvc.perform(post("/api/orders")
        .contentType(MediaType.APPLICATION_JSON)
        .content("""
            {"lines": [], "currency": "VND"}
            """))
    .andExpect(status().isBadRequest());
```

Tests must configure DTOs, the validation provider, and the controller appropriately. Do not only check that a method was called; assert the response observed by clients and verify that the use case does not run when the request violates the contract.

## 22. Common Design Mistakes

- **Putting all business logic inside controllers:** methods become hard to reuse and test independently.
- **Binding straight into entities:** risks mass assignment and leaking persistence structure.
- **Using headers to replace security:** mapping conditions do not authenticate or authorize.
- **Confusing `consumes` and `produces`:** request body and response representation are two different directions.
- **Not specifying parameter names clearly:** builds lacking parameter-name metadata can break binding; specify names explicitly when stability is needed.
- **Ambiguous mappings:** multiple methods sharing conditions prevent Spring from selecting a unique handler.
- **Treating annotations as self-executing logic:** annotations require the framework to read and execute them.
- **Handling errors ad hoc in every method:** inconsistent error responses.
- **Relying on the UI to protect endpoints:** the server must still authenticate and authorize every request.
- **Mixing Spring MVC and WebFlux pipelines:** the two stacks have different runtime models and APIs.

## 23. How to Read a Spring MVC Controller

When approaching a controller, ask in sequence:

1. What prefix does the class-level mapping set and what conditions do method mappings add?
2. Which HTTP methods, paths, and `params`/`headers` does the endpoint support?
3. How do `consumes` and `produces` restrict media types?
4. Do parameters come from path, query, header, cookie, body, or model binding?
5. Which component converts strings/bodies into Java types?
6. Does validation run before or after the method is invoked?
7. Which application service does the controller call, and is any business logic kept in the controller?
8. How are response status, headers, and body constructed?
9. Where are exceptions mapped, and do errors leak internal data?
10. At which layer are the security filter chain and resource-level authorization checked?
11. Could the mapping conflict or be ambiguous with other endpoints?
12. Are there independent tests verifying HTTP behavior and the use case?

Mapping HTTP via metadata lets Spring MVC separate routing, binding, and protocol conversion from application processing logic. Annotations describe which requests are accepted and what data enters methods; `DispatcherServlet`, `HandlerMapping`, argument resolvers, and message converters handle orchestration. Controllers should remain thin adapters between HTTP and application services, while the domain layer protects invariants. Keeping these responsibilities distinct makes endpoints easy to test, API contracts observable, and business logic reusable outside HTTP.
