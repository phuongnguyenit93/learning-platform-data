# Converting Protocol Data into Use Case Input Requests

In the **Presentation Layer** chapter, this lesson explains how to receive data from an external protocol and transform it into input that the application can understand. For the **SOFTWARE_DESIGN_ARCHITECTURE_ARCHITECTURAL_PATTERN_LAYERED** module, the goal is to organize software according to layered architecture: the presentation layer interacts with users or external systems, the application layer orchestrates use cases, business components enforce rules, and the data layer handles persistence.

An HTTP request typically contains many kinds of information: path, query parameters, headers, JSON payload, authenticated identity, and protocol context. This information is structured to suit HTTP, not necessarily the use case. The job of the presentation layer is to read and validate the shape of protocol data, convert it into a request meaningful to the application, invoke the use case, and turn the result into a protocol response.

After this lesson, you will be able to:

- Distinguish protocol data from use case input data.
- Identify the responsibilities of receiving, converting, validating data, and invoking application services within the presentation layer.
- Design appropriate DTOs and commands for a Java/Spring endpoint.
- Distinguish input format errors from business rule errors and map them to appropriate responses.
- Test boundary conversion without forcing the application layer to depend on HTTP or Spring MVC.

## 1. Why Convert at the Presentation Boundary?

A protocol describes how two parties exchange information. With HTTP, a client might send a request like this:

~~~http
POST /orders HTTP/1.1
Content-Type: application/json
Accept: application/json
Authorization: Bearer <token>
Idempotency-Key: 5a2f9c

{
  "lines": [
    { "productCode": "BOOK-101", "quantity": 2 },
    { "productCode": "PEN-202", "quantity": 3 }
  ]
}
~~~

This information contains several protocol-specific parts:

- `POST /orders` specifies the HTTP method and resource.
- `Content-Type` indicates how to interpret the request body.
- `Accept` describes the response format the client can accept.
- `Authorization` carries authentication credentials for the security layer to identify the caller.
- `Idempotency-Key` is a header the API may specify to detect duplicate requests.
- JSON describes the data structure according to the endpoint's contract.

The place-order use case should not have to know `HttpServletRequest`, how to read headers, or how to deserialize JSON. It needs a request that is meaningful in the language of the application—for example, an authenticated customer wants to order specific items and quantities, along with an idempotency key if the business logic supports that mechanism.

If the raw HTTP request is passed directly into the application service, the application layer becomes coupled to Spring MVC and HTTP. That makes the same use case difficult to invoke from a command-line interface, background job, message consumer, or another API. If the controller performs inventory checks, calculates the total amount, and saves the order itself, business rules end up in the wrong layer. The presentation boundary solves both issues with a clear conversion step.

## 2. Distinguishing Protocol Data, DTOs, and Commands

These three concepts are related but not synonymous:

| Concept | Meaning | Example |
|---|---|---|
| Protocol data | Information transmitted via protocol mechanisms | HTTP method, path, query, header, JSON body, authentication info. |
| Presentation DTO (request/response DTO) | Data structure published to the client or communicating adapter | `CreateOrderRequest` containing a list of order lines matching the endpoint's JSON. |
| Application command/query | Request expressing a use case or data-reading need | `PlaceOrderCommand` asking the application to perform order placement. |

A presentation DTO reflects the protocol contract. It can carry field names, data types, nested structures, and compatibility rules published by the API. A command reflects the intent the application needs to fulfill. The two types may look similar in a small application, but are separated when the API's needs and the use case's needs diverge.

For example, the API may accept `productCode` as a string because that is how clients identify products. The presentation layer can normalize the string or convert it into an identifier type used by the application. A command does not need `@RequestBody`, `HttpHeaders`, or Spring annotations. It only holds the data required to execute the use case.

Not every endpoint needs a separate command. If the DTO already matches the semantics and lifecycle of the use case, it can be used directly. The decision to separate types should be based on differences between the two contracts and the need for independent change, not a mechanical rule that every request must always have two data classes.

## 3. Steps to Convert a Request into Use Case Input

A typical processing flow in the presentation layer includes the following steps:

1. **Receive the request:** The framework or adapter reads the method, path, query, headers, and body according to the protocol.
2. **Decode and convert types:** JSON is converted into a DTO; values in the path or query are converted to their corresponding data types.
3. **Validate form:** Verify whether required fields, formats, size limits, and data types are valid according to the communication contract.
4. **Obtain trusted context:** Use the authenticated identity or information verified by the security system; do not implicitly trust an identifier self-declared by the client.
5. **Map to use case input:** Create a command/query using types and semantics the application understands.
6. **Invoke the use case:** Hand orchestration control to the application layer.
7. **Convert the result into a response:** Map the result or categorized errors into status codes, headers, and response body according to the protocol contract.

These steps are logical responsibilities; each step does not have to reside in a separate class. Spring MVC can automatically handle part of decoding and type conversion through argument resolvers and message converters. The controller or mapper handles the remaining conversion.

## 4. Example with Java and Spring MVC

Suppose the API provides an endpoint to create an order. The client sends a list of products and quantities. Customer identity is obtained from the authenticated principal, not from an arbitrary `customerId` field in the JSON.

### Request DTO

~~~java
import jakarta.validation.Valid;
import jakarta.validation.constraints.NotEmpty;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.Positive;
import java.util.List;

public record CreateOrderRequest(
        @NotEmpty List<@Valid OrderLineRequest> lines
) {
    public record OrderLineRequest(
            @NotBlank String productCode,
            @Positive int quantity
    ) {}
}
~~~

`CreateOrderRequest` describes the structure the endpoint accepts. Bean Validation annotations check basic input conditions: the list must have at least one element, product code must not be blank, and quantity must be greater than zero. These rules are appropriate for rejecting malformed requests before calling the use case.

### Application Command

~~~java
import java.util.List;
import java.util.UUID;

public record PlaceOrderCommand(
        UUID customerId,
        List<Line> lines,
        String idempotencyKey
) {
    public record Line(String productCode, int quantity) {}
}
~~~

The command contains no Spring or HTTP types. It expresses which customer is placing the order, the order lines to place, and an idempotency key if the application supports that behavior. `UUID` and the command's data types may differ from the public DTO sent by the client.

### Use Case Contract and Result

~~~java
public interface PlaceOrder {
    OrderReceipt handle(PlaceOrderCommand command);
}

public record OrderReceipt(String orderId, String status) {}

public record OrderResponse(String orderId, String status) {}
~~~

The `PlaceOrder` interface belongs to the application boundary. The presentation layer knows how to invoke the use case through this contract, without knowing how the application service validates ordering conditions or what technology it uses to store data.

### Controller Converting the Request

~~~java
import jakarta.validation.Valid;
import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.security.core.annotation.AuthenticationPrincipal;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestHeader;
import org.springframework.web.bind.annotation.RestController;
import java.util.stream.Collectors;

@RestController
class OrderController {
    private final PlaceOrder placeOrder;

    OrderController(PlaceOrder placeOrder) {
        this.placeOrder = placeOrder;
    }

    @PostMapping("/orders")
    ResponseEntity<OrderResponse> create(
            @Valid @RequestBody CreateOrderRequest request,
            @AuthenticationPrincipal AppPrincipal principal,
            @RequestHeader(value = "Idempotency-Key", required = false)
                    String idempotencyKey) {

        var lines = request.lines().stream()
                .map(line -> new PlaceOrderCommand.Line(
                        line.productCode(), line.quantity()))
                .collect(Collectors.toList());

        var command = new PlaceOrderCommand(
                principal.customerId(), lines, idempotencyKey);

        var receipt = placeOrder.handle(command);
        var response = new OrderResponse(
                receipt.orderId(), receipt.status());

        return ResponseEntity.status(HttpStatus.CREATED).body(response);
    }
}
~~~

`AppPrincipal` is a principal type defined by the application and provided by Spring Security after authentication. The class name and principal configuration depend on the project. This example demonstrates an important principle: if the customer is identified from a login session, the controller obtains the identifier from the verified authentication context instead of trusting a `customerId` sent by the client in the body.

The controller converts each request line to the command's line type, combines it with the authentication context and headers meaningful to the use case, and invokes `PlaceOrder`. It does not calculate the total amount, check inventory, decide whether the customer is allowed to place an order, or write directly to a repository. Those tasks belong to the application or domain according to their specific responsibilities.

The simplified example above assumes the endpoint is secured so `principal` always exists and the command supports idempotency in the application. In a real system, policies must be clearly defined for missing headers, invalid principals, or duplicate keys sent by the client; those policies must be reflected in the API and use case contracts.

## 5. Converting Path, Query, and Headers

Not all input data resides in the JSON body. For example, an endpoint for reading an order might receive the order ID on the path and a paging/detail option on the query:

~~~java
@GetMapping("/orders/{orderId}")
OrderResponse getOrder(
        @PathVariable UUID orderId,
        @RequestParam(defaultValue = "false") boolean includeLines) {

    var query = new GetOrderQuery(orderId, includeLines);
    var result = getOrder.handle(query);
    return new OrderResponse(result.orderId(), result.status());
}
~~~

Spring converts the string in the path into a `UUID`. If the value is malformed, the request can be rejected right at the type-conversion step. `includeLines` is an option of the HTTP contract and is converted into a boolean so the application query does not have to read the query string itself.

Headers also need to be selected carefully. Some headers only serve the protocol, such as `Accept` or `Content-Type`, and are usually handled by the framework. Other headers may carry meaning for the use case, such as an idempotency key or correlation ID. Pass only the information actually needed into the application command or context; avoid passing raw `HttpHeaders` or `HttpServletRequest` down to the business layer.

## 6. Validating Input at the Right Layer

Not all validation belongs in the presentation layer. Three groups can be distinguished:

| Validation Group | Question | Where Typically Handled | Example |
|---|---|---|---|
| Protocol and syntax | Does the request match the API format and structure? | Presentation framework/adapter | Malformed JSON, invalid UUID format, missing body, unsupported Content-Type. |
| Input data constraints | Do values satisfy the formal conditions of the contract? | Presentation layer, typically using Bean Validation | Non-empty name, positive quantity, string length limits. |
| Business rules | Is the request valid in the system's current state and context? | Application/business layer | Suspended customer, discontinued product, quantity exceeds inventory. |

For example, `quantity` being a positive integer is a simple input condition. However, whether that quantity is allowed to be ordered can depend on inventory, customer limits, promotion timing, or product status. The controller should not query repositories to check these conditions itself and then repeat them in the application service. The use case or business model needs to check them where sufficient data and decision authority exist.

A check may appear in multiple layers for different reasons. The presentation layer can check early to return clear errors to the client; the application layer must still protect its rules because a use case can be invoked from many different adapters. Validation in the UI or API must never be treated as the sole protective mechanism for business logic.

## 7. Mapping Errors to Protocol Responses

Errors at the presentation boundary need to be expressed according to a contract the client understands. A common categorization is:

- Malformed syntax or invalid data types in the request: respond `400 Bad Request`.
- Unauthenticated caller: respond `401 Unauthorized` according to the API's authentication scheme.
- Authenticated caller lacking permission: respond `403 Forbidden`.
- Requested resource does not exist: respond `404 Not Found`.
- State conflict or business condition violation modeled as a conflict: can respond `409 Conflict`.
- Unexpected system error: respond `500 Internal Server Error` with safe information for the client.

Specific status codes depend on the API contract and the nature of the error. Do not map every exception to `400`, and do not send stack traces, SQL statements, or internal system details in the response.

In Spring, `@RestControllerAdvice` can centralize mapping errors to responses. Illustrative example:

~~~java
import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.ExceptionHandler;
import org.springframework.web.bind.annotation.RestControllerAdvice;
import org.springframework.web.bind.MethodArgumentNotValidException;

@RestControllerAdvice
class ApiExceptionHandler {

    @ExceptionHandler(MethodArgumentNotValidException.class)
    ResponseEntity<ApiError> handleInvalidInput(
            MethodArgumentNotValidException exception) {
        var error = new ApiError(
                "INVALID_REQUEST", "Invalid request data");
        return ResponseEntity.badRequest().body(error);
    }

    @ExceptionHandler(OrderConflictException.class)
    ResponseEntity<ApiError> handleOrderConflict(
            OrderConflictException exception) {
        var error = new ApiError(
                "ORDER_CONFLICT", exception.getMessage());
        return ResponseEntity.status(HttpStatus.CONFLICT).body(error);
    }
}

record ApiError(String code, String message) {}
~~~

In a real system, business error messages must be controlled so they do not disclose sensitive data or implementation details. You can use Spring Framework's `ProblemDetail` or a consistent API error structure. The error handler also needs to handle failed type conversions and JSON deserialization failures, as those errors can occur before the controller method is invoked.

## 8. Practices That Break the Boundary

| Practice | Problem | How to Improve |
|---|---|---|
| Passing `HttpServletRequest` into the application service. | The use case becomes coupled to servlets and HTTP. | Extract needed values into a protocol-independent command or context. |
| Returning JPA entities directly to the client and using entities as request DTOs. | The API contract becomes coupled to the storage model, ORM mappings, and internal fields. | Use presentation DTOs suited to the API and map at the boundary. |
| Controller checks inventory, calculates price, and saves the order itself. | Business rules and orchestration are placed in the presentation layer. | Have the controller build a command and delegate work to the use case. |
| Using `customerId` from the body to identify the logged-in user. | The client can claim an identifier that does not belong to it. | Obtain identity from an authenticated principal or context, then apply authorization checks in the appropriate layer. |
| Putting all headers and the query string into the command. | The application contract is polluted with unnecessary protocol details. | Map only values that are meaningful to the use case. |
| Using one giant DTO for multiple unrelated endpoints. | The contract is hard to understand and changing one endpoint can affect others. | Create input types tailored to each contract's actual needs; share small types only when semantics truly match. |

A thin controller does not mean the controller is not allowed to convert data. Mapping requests to commands and results to responses is part of the presentation layer's responsibility. A controller becomes overloaded when it contains business rules, accesses data directly, or orchestrates multiple layers itself instead of the use case.

## 9. Presentation Is Not Only HTTP

HTTP and Spring MVC are common examples, but the presentation layer can receive data from many protocols or interaction styles:

- A command-line interface converts arguments and options into a command.
- A message consumer decodes a message, validates metadata, and converts the payload into an application request.
- A WebSocket adapter translates messages into use case operations.
- A gRPC API converts protobuf requests into application input types.

These adapters may have different DTOs, authentication mechanisms, validations, and error mappings. They can still invoke the same application contract if they express the same use case. This keeps business logic unaware of whether a request came from a browser, a message broker, or the command line.

Logical layers do not have to run in separate processes or servers either. Controllers, application services, business logic, and data adapters can live inside the same Spring application. Layer separation is a way of dividing responsibilities and dependencies in design; deciding to deploy into separate tiers is a different architectural choice.

## 10. Testing Boundary Conversion

Presentation-layer tests should verify the protocol contract and how it maps to the application:

| Test Type | What to Verify | Example |
|---|---|---|
| Controller test | Valid requests build the right command and respond properly | Send JSON with two order lines, verify the use case receives the right product codes and quantities; response has status and body per contract. |
| Validation test | Invalid data is rejected before calling the use case | Zero quantity or empty list returns 400; the application service is not called. |
| Endpoint security test | Caller context is extracted properly | Request from principal A creates a command with A's customer ID; unauthenticated caller is rejected per configuration. |
| Error mapping test | Application errors become appropriate protocol errors | Use case conflict error becomes HTTP 409 and response contains no internal details. |
| Integration test | Deserializers and Spring configuration work together properly | JSON, headers, validation, and error handlers behave as when running the application. |

You can use `MockMvc` to test controllers over simulated HTTP and replace the use case contract with a mock or fake. These tests help catch renamed JSON fields, changed validation rules, or mismapped headers. The application layer needs its own unit tests for use case rules; do not rely on controller tests to prove business logic works.

A useful check is to invoke the same use case from another adapter, such as a message consumer or a direct application service test. If you have to construct an `HttpServletRequest` just to invoke business logic, the application contract may contain unnecessary protocol data.

## 11. Design Self-Review

When building an endpoint or presentation adapter, ask yourself:

1. Which data comes from path, query, headers, body, and authentication context?
2. Which parts only serve the protocol, which belong to the DTO contract, and which are genuinely needed by the use case?
3. Do the application input types depend on HTTP, Spring MVC, or JSON structure?
4. Are checks in the controller limited to syntax and input constraints, or have they started duplicating business rules?
5. Do the caller's identity and permissions come from an authenticated source?
6. Are errors mapped according to the API contract without leaking internal details?
7. Can conversion be tested without starting the entire persistence system?

If the application layer has to read headers, parse JSON, or know HTTP status codes, review where conversion takes place. If the controller accesses data directly or decides domain rules, move that responsibility back to the use case or corresponding business component. The goal is for each layer to use the language and data types suited to its role.

## Conclusion

The presentation layer is the boundary that transforms protocol data into intents the application can process. It receives and decodes requests, validates form, obtains authenticated context, maps to commands/queries, invokes use cases, and translates results or errors into protocol responses. Keeping this conversion step clear keeps the application layer independent of HTTP and Spring, while allowing the API to evolve in a controlled way without leaking presentation details into business logic.
