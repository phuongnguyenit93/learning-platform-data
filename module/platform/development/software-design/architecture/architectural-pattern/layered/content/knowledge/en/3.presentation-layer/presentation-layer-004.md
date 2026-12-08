# Invoking Use Cases and Mapping Results to Responses or View Models

In layered architecture, the presentation layer is the point of contact between users or external systems and the application. A core task of this layer is to receive input data, convert it into a request suited to a use case, invoke the use case, and transform the returned result into an HTTP response or a data model for rendering in the UI.

The presentation layer is responsible for how communication happens. It needs to understand requests, responses, HTTP status codes, forms, and display data structures. It should not decide business rules itself or access the database to complete a use case. Within the **Learning How to Organize Software with Layered Architecture** module, this boundary keeps the communication layer free to change without disrupting how the application executes business logic.

## 1. Role of the Presentation Layer in a Use Case

A request flowing through the presentation layer typically involves four tasks:

1. **Receiving and validating communication data:** Reading path, query parameters, request body, authentication information, and checking basic formatting.
2. **Converting input:** Mapping external data into a command, query, or input model understood by the use case.
3. **Invoking the use case:** Delegating processing control to Application and receiving the result.
4. **Mapping output:** Converting the result into an HTTP status, response body, redirect, or view model.

For example, in an order placement feature, the presentation layer receives product and quantity details from the browser. It converts the request into an order placement command, calls the PlaceOrder use case, and then translates the result into a response for the client. Rules such as whether a product is allowed for sale or whether an order can transition to the placed state belong to business logic executed in Application/Domain.

~~~mermaid
sequenceDiagram
    actor Client as Browser / Client
    participant P as Presentation Controller
    participant A as Application Use Case
    participant D as Domain
    participant I as Infrastructure
    Client->>P: HTTP request
    P->>P: Parse and validate communication data
    P->>A: Command / Query
    A->>D: Execute business rules
    D-->>A: Business result
    A->>I: Call required ports
    I-->>A: Data / persistence result
    A-->>P: Use case output
    P->>P: Map to response or view model
    P-->>Client: HTTP response / HTML
~~~

The diagram illustrates general responsibilities. A use case may call domain objects and persistence or integration ports in various sequences. The key point is that the controller delegates work to Application and formats the result according to the external protocol.

## 2. Distinguishing Request DTOs, Commands, and Use Case Results

Data types at different boundaries serve different purposes:

| Data Type | Which Boundary Does It Belong To? | Purpose |
|---|---|---|
| Request DTO | Presentation / external protocol | Describes data sent by the client |
| Command or Query | Application | Expresses a request to perform an action or query |
| Domain object | Domain | Represents state, behavior, and business rules |
| Use case output/result | Application | Provides the result needed by the caller |
| Response DTO or View Model | Presentation | Describes data returned by the API or passed to the UI |

Not every project needs a separate class for all of the types above. The same type can be used across two boundaries when their structure and semantics truly match. However, using an HTTP DTO directly as a business command or returning a domain entity straight from an API typically couples the two boundaries tightly together.

For instance, a client might send field names **productId** and **quantity**. The use case might take **PlaceOrderCommand** with clearer semantics along with a user ID obtained from the authentication context. The use case result might contain order ID, total amount, and confirmed status. The controller decides which fields appear in the public response.

## 3. REST API Example with Spring Boot

Suppose the API provides an order placement feature. The request body can be represented by a DTO:

~~~java
public record PlaceOrderRequest(
        @NotNull UUID productId,
        @Positive int quantity
) {}
~~~

The command and result belong to the Application contract:

~~~java
public record PlaceOrderCommand(
        UUID customerId,
        UUID productId,
        int quantity
) {}

public record PlaceOrderResult(
        UUID orderId,
        BigDecimal total,
        String status
) {}

public interface PlaceOrderUseCase {
    PlaceOrderResult execute(PlaceOrderCommand command);
}
~~~

The controller converts the request, calls the use case, and maps the result to a response DTO:

~~~java
public record PlaceOrderResponse(
        UUID orderId,
        BigDecimal total,
        String status
) {}

@RestController
@RequestMapping("/api/orders")
public class OrderController {
    private final PlaceOrderUseCase placeOrder;

    public OrderController(PlaceOrderUseCase placeOrder) {
        this.placeOrder = placeOrder;
    }

    @PostMapping
    public ResponseEntity<PlaceOrderResponse> place(
            @Valid @RequestBody PlaceOrderRequest request,
            @AuthenticationPrincipal AppPrincipal principal) {

        var command = new PlaceOrderCommand(
                principal.customerId(),
                request.productId(),
                request.quantity()
        );

        var result = placeOrder.execute(command);

        var response = new PlaceOrderResponse(
                result.orderId(),
                result.total(),
                result.status()
        );

        URI location = URI.create("/api/orders/" + result.orderId());
        return ResponseEntity.created(location).body(response);
    }
}
~~~

The example above illustrates the division of labor:

- Spring MVC reads JSON and constructs **PlaceOrderRequest**.
- Bean Validation checks input conditions at the communication level, such as productId being present and quantity being positive.
- The controller obtains the customer identity from the authenticated principal and constructs **PlaceOrderCommand**.
- **PlaceOrderUseCase** executes the use case and returns **PlaceOrderResult**.
- The controller transforms the result into **PlaceOrderResponse** and returns HTTP status 201 Created along with a Location header.

The controller does not calculate prices, check inventory, decide discounts, or persist the order itself. Those decisions belong to the use case and business model. Obtaining customerId from the principal also prevents the application from having to trust an arbitrary customerId sent by the client in the body.

The **AppPrincipal**, use case, and result types in the example are illustrative contracts; real projects need to define them according to their own authentication and business models. If the application has no user identity, the command can obtain identification data from another appropriate input source.

## 4. Mapping Results to HTTP Responses

Use case results and HTTP responses do not always have a one-to-one relationship. A use case can be called from a REST API, web UI, background job, or another protocol. Each caller can present the same result in its own way.

For a REST API, the controller typically decides:

| Situation | Common Response |
|---|---|
| Resource created successfully | 201 Created, possibly with Location and response body |
| Operation succeeded, with content to return | 200 OK |
| Operation succeeded, no body needed | 204 No Content |
| Malformed request data or failed boundary validation | 400 Bad Request |
| Unauthenticated or insufficient permissions | 401 Unauthorized or 403 Forbidden |
| Resource not found | 404 Not Found |
| Conflict with current state or business condition | Usually 409 Conflict, depending on API contract |

This table shows common conventions, not a rigid mapping for every API. Status codes must reflect the published contract and the semantics of the situation. For example, a business error can be represented with 409 Conflict if the request conflicts with the current state; another error may require a specific code or error structure per the API.

Application should not depend on **ResponseEntity**, **HttpServletRequest**, or HTTP status codes. Application should return a result meaningful to the use case or raise recognizable application errors. Presentation converts those outcomes into protocol semantics. That way, the same use case can be invoked from both a REST controller and an MVC UI without knowing HTTP status codes or HTML.

## 5. Error Handling at the Presentation Boundary

A use case can fail for many reasons: invalid input, missing resource, business state disallowing the action, or a temporarily unavailable external service. The presentation layer needs to convert errors into appropriate responses without losing the error's meaning.

We can distinguish:

- **Request syntax or format errors:** Missing required fields, malformed UUID, non-positive quantity. The framework and Presentation validation can catch these before invoking the use case.
- **Business errors:** A customer cannot order a discontinued product, or an order cannot be confirmed in its current state. Application/Domain decides and returns a business-meaningful error.
- **Technical errors:** Database timeout or payment service unresponsive. Infrastructure and Application handle these via retry, timeout, or error translation policies; Presentation returns a message conforming to the API contract.

With Spring, error mapping can be centralized using **@RestControllerAdvice**:

~~~java
@RestControllerAdvice
public class ApiExceptionHandler {

    @ExceptionHandler(OrderNotFoundException.class)
    ResponseEntity<ProblemDetail> handleNotFound(
            OrderNotFoundException exception) {
        ProblemDetail problem =
                ProblemDetail.forStatus(HttpStatus.NOT_FOUND);
        problem.setTitle("Order not found");
        problem.setDetail(exception.getMessage());
        return ResponseEntity.status(HttpStatus.NOT_FOUND).body(problem);
    }

    @ExceptionHandler(OrderStateConflictException.class)
    ResponseEntity<ProblemDetail> handleConflict(
            OrderStateConflictException exception) {
        ProblemDetail problem =
                ProblemDetail.forStatus(HttpStatus.CONFLICT);
        problem.setTitle("Order state conflict");
        problem.setDetail(exception.getMessage());
        return ResponseEntity.status(HttpStatus.CONFLICT).body(problem);
    }
}
~~~

This is a simple example of mapping recognized errors to HTTP responses. In real systems, avoid putting stack traces, SQL queries, secrets, or sensitive internal messages in responses. Stable error codes, offending field names, and a correlation ID can be added for the client or operations team to look up.

Do not catch every **Exception** in a controller and return 200 OK or a generic message. That violates HTTP semantics and hides errors. Map known cases consistently; unexpected errors need to be logged and handled according to the application's global error policy.

## 6. Mapping Results to a View Model for the UI

For server-side HTML-rendering web applications, the presentation layer can convert a use case result into a View Model and pass it to a template. The View Model contains the data the page needs to display, such as order number, product name, total amount, and status label.

~~~java
public record OrderConfirmationViewModel(
        String orderNumber,
        String formattedTotal,
        String statusLabel
) {}

@Controller
public class OrderPageController {
    private final GetOrderConfirmationUseCase getConfirmation;

    public OrderPageController(
            GetOrderConfirmationUseCase getConfirmation) {
        this.getConfirmation = getConfirmation;
    }

    @GetMapping("/orders/{orderId}/confirmation")
    public String confirmation(
            @PathVariable UUID orderId,
            Model model) {

        var result = getConfirmation.execute(
                new GetOrderConfirmationQuery(orderId)
        );

        var viewModel = new OrderConfirmationViewModel(
                result.orderNumber(),
                formatCurrency(result.total()),
                toDisplayLabel(result.status())
        );

        model.addAttribute("order", viewModel);
        return "orders/confirmation";
    }

    private String formatCurrency(BigDecimal amount) {
        return NumberFormat.getCurrencyInstance(
                Locale.forLanguageTag("vi-VN")
        ).format(amount);
    }

    private String toDisplayLabel(OrderStatus status) {
        return switch (status) {
            case CONFIRMED -> "Confirmed";
            case PENDING -> "Processing";
            case CANCELLED -> "Cancelled";
        };
    }
}
~~~

In this example, the use case returns the data needed to render the order confirmation. The controller formats the monetary amount according to the locale and converts the technical status into a UI-friendly label. The **orders/confirmation** template simply reads properties of the View Model to display them.

Presentation work must be distinguished from business decisions. Converting an amount to a locale-formatted string or converting a status to a label is display work. Deciding whether an order is eligible for confirmation remains business logic. If the UI needs data from multiple sources, a query use case can aggregate the needed data or Application can provide a suitable output model; the controller should not execute a series of repository queries itself to assemble a page.

For SPA interfaces or mobile apps, a response DTO often serves a role similar to a View Model: it presents data according to the contract the client needs. However, final display formatting such as alignment, colors, or component layout typically belongs on the client.

## 7. Boundaries to Maintain When Writing Controllers

A controller easily becomes a place holding too much logic if every operation is added directly into request handler methods. Signs that responsibilities are misplaced include:

- The controller calculates prices, applies discount policies, or decides order state transitions itself.
- The controller calls repositories directly to fetch multiple tables and assembles business results itself.
- The controller manages a multi-step workflow with multiple business branches itself.
- Domain entities are returned straight as JSON, coupling API structure to storage models or object relationships.
- Application has to accept data types tied to HTTP, templates, or UI frameworks.

When you see these signs, move orchestration and rules back to Application/Domain, leaving the controller with boundary conversion. There is no need to create a separate mapper class for every DTO if the mapping only involves a few simple fields. Small mappings can sit directly in the controller, or a dedicated mapper can be used when the number of fields, formatting rules, or reuse sites is large enough that extraction pays off.

Similarly, not every use case result needs a separate response class. Separate data types when the external contract needs independent stability, when internal data must be hidden, or when different clients require different result shapes. Base this decision on change boundaries and actual needs.

## 8. Testing Use Case Invocation and Output Mapping

Controllers can be tested without starting the entire system. In Spring MVC Test, supply a mock use case to verify the controller forwards requests properly and builds the right response:

~~~java
@WebMvcTest(OrderController.class)
class OrderControllerTest {

    @Autowired
    MockMvc mockMvc;

    @MockitoBean
    PlaceOrderUseCase placeOrder;

    @Test
    void createsOrderAndMapsUseCaseResultToResponse() throws Exception {
        UUID orderId = UUID.randomUUID();
        UUID productId = UUID.randomUUID();
        UUID customerId = UUID.randomUUID();

        given(placeOrder.execute(any(PlaceOrderCommand.class)))
                .willReturn(new PlaceOrderResult(
                        orderId, new BigDecimal("125000"), "CONFIRMED"
                ));

        mockMvc.perform(post("/api/orders")
                        .contentType(MediaType.APPLICATION_JSON)
                        .content("""
                                {
                                  "productId": "%s",
                                  "quantity": 2
                                }
                                """.formatted(productId)))
                .andExpect(status().isCreated())
                .andExpect(header().string(
                        "Location", "/api/orders/" + orderId
                ))
                .andExpect(jsonPath("$.orderId").value(orderId.toString()))
                .andExpect(jsonPath("$.status").value("CONFIRMED"));

        then(placeOrder).should().execute(any(PlaceOrderCommand.class));
    }
}
~~~

Annotation names and mock setup may vary by the Spring Boot and Mockito versions in use; the example focuses on MVC test structure. Additional tests should verify that the command is constructed with the right request data and user identity, validation returns errors for invalid input, and use case errors are mapped to appropriate status codes and bodies.

Testing is divided by responsibility:

- **Presentation test:** Verifies routes, parsing, validation, converting requests to commands/queries, invoking use cases, and mapping responses or view models.
- **Application test:** Verifies the use case orchestrates flows properly and returns meaningful results.
- **Domain test:** Verifies business rules and invariants.
- **Integration test:** Verifies the wiring of real components such as Spring configuration, adapters, and database when needed.

Mocking the use case in a controller test keeps the focus on the communication contract. It does not prove order placement business logic works correctly; that must be tested in Application and Domain.

## 9. Self-Check of Presentation Layer Responsibilities

When finishing an endpoint or page, ask yourself:

1. Has the request been converted into a meaningful command/query before invoking the use case?
2. Does the controller invoke the right use case and pass required data, including authenticated identity if applicable?
3. Does the Response DTO or View Model contain only data intended for public exposure or display?
4. Are HTTP status codes, redirects, and error representations consistent with the communication contract?
5. Are business rules, persistence queries, and multi-step orchestration kept outside the controller?
6. Can request/response mapping be tested independently with a mock use case?

The presentation layer fulfills its role well when it turns external protocol data into requests Application understands, delegates to the use case, and expresses the result according to client needs. Keeping this boundary clear allows APIs, web UIs, or new communication channels to change how data is received and presented without rewriting business rules.
