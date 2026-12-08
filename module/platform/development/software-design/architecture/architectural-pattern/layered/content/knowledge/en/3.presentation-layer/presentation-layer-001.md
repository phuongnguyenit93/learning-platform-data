# The Role of Controller, View, and HTTP, GUI, or CLI Input Receivers

This lesson belongs to the **Presentation Layer** chapter of the `SOFTWARE_DESIGN_ARCHITECTURE_ARCHITECTURAL_PATTERN_LAYERED` module, in the **learning how to organize software with layered architecture** curriculum. The presentation layer is where the application interacts with the user or calling system. An interaction can arrive via HTTP, a graphical user interface (GUI), or a command-line interface (CLI); regardless of the form, this layer needs to accept input, translate it into a request the application understands, and present results appropriate to the communication channel.

In the MVC pattern, the concepts of **controller** and **view** are commonly used to describe two key responsibilities of the presentation layer. In real-world applications, there is also a channel-specific input receiver or adapter: an HTTP endpoint, a GUI event handler, or a CLI command handler. These components collaborate with one another without replacing the responsibilities of the application and domain layers.

After this lesson, you will be able to distinguish the roles of controller, view, and input receiver; describe how a request flows from HTTP, GUI, or CLI to a use case; and decide which processing belongs in the presentation layer and which should be delegated to the application or domain layer.

## 1. What Does the Presentation Layer Do?

The presentation layer handles the communication boundary between the application and an external actor. The actor can be a human user, another application, an automated script, or a device. This layer typically takes responsibility for:

- Receiving interactions according to the channel's protocol or conventions, such as an HTTP request, a button click, a terminal command, or keyboard input.
- Parsing and converting input data into parameters, commands, or queries that the application layer can use.
- Performing validation appropriate to the input format, such as required fields, data types, JSON syntax, command-line arguments, or date formats.
- Invoking the use case in the application layer and receiving the result.
- Transforming the result into a form suitable for the channel: HTTP status and JSON, HTML, GUI component updates, or text displayed in the terminal.
- Presenting errors in a way that the user or calling system can understand while avoiding exposing internal details.

The presentation layer can change when an application switches from a server-rendered UI to an SPA, adds a mobile app, or provides a CLI. Core business rules should not have to be rewritten just because a new communication channel appears. That is why the presentation layer typically acts as an adapter between external protocols and internal use cases.

## 2. Controller, View, and Input Receiver

### Controller: Orchestrating an Interaction from the Interface Side

The **controller** receives an interaction routed by the input receiver to the appropriate handler, extracts the required data, invokes the corresponding action or query in the application layer, and decides how to respond. In a web application, a controller is typically a class with endpoints such as `GET /orders/{id}` or `POST /orders`. In a GUI, a similar role may reside in an event handler or screen controller. In a CLI, that role is usually handled by a command handler.

A controller is typically responsible for:

- Reading input data already parsed by the framework or input receiver, such as path variables, query parameters, request bodies, or widget events.
- Converting interface data into the use case's input model; preventing HTTP DTOs or widget objects from becoming business models.
- Calling the application service/use case and passing caller identity or required context according to the contract.
- Selecting the presentation outcome: redirecting, returning JSON, choosing a view, updating screen state, or printing CLI output.
- Translating known results and errors into channel-appropriate responses.

A controller may contain minor orchestration logic, but it should not become the place for rules such as fee calculation, order approval conditions, or valid states of a transaction. Those rules belong in the application or domain layer according to their nature. The more a controller depends on the database, persistence framework, or business details, the harder it becomes to reuse the same use case from another channel.

### View: Presenting State and Results

The **view** is responsible for rendering data for a human or consuming system. A view can be:

- A server-side HTML template such as Thymeleaf, JSP, or another template engine.
- A browser UI component in an SPA, such as a component displaying a list of orders.
- Screens and widgets in a desktop/mobile application.
- Formatted text, tables, or JSON output for a CLI.

The view decides how to display information: labels, column ordering, date/time formatting, colors, loading states, user-friendly messages, and error presentation. The view should not decide a business rule on its own. For example, a view can hide a "Cancel order" button if permission or status data indicates the action is unavailable; however, whether cancelling the order is valid at processing time must still be checked in the application/domain layer. A UI can be outdated, modified, or bypassed, so it cannot be the sole guardian of business invariants.

In a JSON-returning API, there does not necessarily have to be a separate view template. The response DTO together with the serializer plays the role of representing the result to the client. In an SPA, the view may live entirely in the browser while the backend only provides an HTTP API. Therefore, "view" should be understood as a presentation responsibility, not merely a server-side HTML file.

### Input Receiver or Adapter: Connecting a Channel to a Controller

An **input receiver** (handler or inbound adapter) is the part that integrates with a specific channel. It knows how to receive data according to the protocol or framework, parse syntax, route, and invoke the appropriate controller/handler. Depending on the technology, the input receiver and controller may be two separate components or combined by the framework into a single class.

| Channel | Common Input Receiver | Input Form | Response Form |
|---|---|---|---|
| HTTP | Web server, servlet container, router, and endpoint adapter | Method, URL, header, body, cookie | Status, header, JSON, HTML, or redirect |
| GUI | Toolkit event loop and event listener | Click, text input, item selection, gesture | View update, notification, or navigation |
| CLI | Process entry point, command parser, and command handler | Argument, option, stdin, environment | stdout, stderr, exit code, and output file if any |

The input receiver understands the protocol or framework. The application service should receive a request that is meaningful to the use case, without needing to know whether that request came from HTTP, a button click, or a terminal command.

## 3. HTTP Flow in a Java/Spring Application

Suppose a user sends a request to create an order using `POST /api/orders`. A typical flow in Spring MVC can proceed as follows:

1. The web server or servlet container accepts the HTTP connection and passes the request into the application.
2. Filters and related infrastructure components may handle security, logging, CORS, or other cross-cutting concerns.
3. `DispatcherServlet` receives the request and finds the matching handler based on mappings.
4. `OrderController` receives the DTO bound from the request body; structural/format validation may be triggered.
5. The controller converts the data into the input of `PlaceOrderUseCase` and invokes the use case in the application layer.
6. The application/domain executes business rules and returns a defined result or error.
7. The controller or error-handling mechanism converts the result into a response DTO, HTTP status, and response payload. The message converter/serializer writes the response back to the client.
8. The browser-side view displays the result or appropriate message.

```mermaid
sequenceDiagram
    participant U as User / Browser
    participant H as HTTP receiver\nServer, filters, DispatcherServlet
    participant C as OrderController
    participant A as Application use case
    participant D as Domain
    participant V as Response view / JSON
    U->>H: POST /api/orders + JSON
    H->>H: Receive, filter, route, and bind request
    H->>C: Invoke mapped endpoint
    C->>C: Validate structure and map input
    C->>A: PlaceOrder(command)
    A->>D: Execute order rules
    D-->>A: Business result
    A-->>C: Use-case result
    C->>V: Map response DTO and status
    V-->>H: Serialize response
    H-->>U: HTTP response
```

In Spring MVC, `DispatcherServlet` is the framework's front controller: it receives requests in the servlet pipeline and dispatches them to the appropriate handler. A class annotated with `@RestController` is an application endpoint/controller. When analyzing responsibilities, you should not lump every component of the HTTP stack into a single "controller": the web server, servlet container, filters, dispatcher, and endpoint can each have distinct roles.

### Example of a Thin Controller with Spring MVC

The example below shows a controller receiving an HTTP-specific DTO, calling a use case, and returning a response DTO. The interface and use case class names merely illustrate the application-layer contract.

```java
public record CreateOrderRequest(
        @jakarta.validation.constraints.NotBlank String customerId,
        @jakarta.validation.constraints.NotEmpty
        java.util.List<@jakarta.validation.constraints.NotNull String> productIds
) {}

public record OrderResponse(String orderId, String status) {}

@RestController
@RequestMapping("/api/orders")
public class OrderController {
    private final PlaceOrderUseCase placeOrder;

    public OrderController(PlaceOrderUseCase placeOrder) {
        this.placeOrder = placeOrder;
    }

    @PostMapping
    public ResponseEntity<OrderResponse> create(
            @Valid @RequestBody CreateOrderRequest request) {
        var command = new PlaceOrderCommand(
                request.customerId(), request.productIds());
        var result = placeOrder.execute(command);
        var response = new OrderResponse(
                result.orderId(), result.status());
        return ResponseEntity.status(HttpStatus.CREATED).body(response);
    }
}
```

The example focuses on responsibility boundaries; imports, the `PlaceOrderUseCase` type, command, and result are omitted. The controller does not persist entities itself, does not calculate prices itself, and does not decide the rules for whether an order can be placed. It translates the HTTP contract into the use case contract and then translates the result back into a response.

### Input Validation and Error Handling

Not all checks belong in the same place:

- **Protocol/format validation:** Can the JSON be parsed, can the path parameter be converted to a UUID, are required fields present, are CLI options valid? This is typically the responsibility of the input receiver or presentation layer.
- **Use-case rule validation:** Does the caller have permission to perform this operation, does referenced data exist as required by the use case, can the processing step be executed in the current state? This usually belongs in the application layer.
- **Business invariants:** Non-negative quantities, an order cannot transition from shipped to an invalid new state, total amount follows calculation rules. These belong in the domain or the appropriate business component.

For example, `@NotBlank` can detect an empty `customerId` before calling the use case. However, whether that customer is allowed to order a specific category of goods is an application rule. Even if the controller validates early to improve the user experience, the application/domain must still enforce the rule when invoked from another channel or when state changes between steps.

With HTTP, input errors are typically mapped to `400 Bad Request`; missing resources can become `404 Not Found`; state conflicts can become `409 Conflict`; and successful resource creation typically uses `201 Created`. Status selection depends on the API contract. A `@ControllerAdvice` or exception handler can centralize error mapping logic so controllers do not duplicate it. Stack traces, SQL statements, tokens, or internal details should not be returned in messages to the client.

## 4. The Same Use Case via GUI and CLI

One advantage of keeping the presentation layer separate from the application layer is that the same use case can be invoked from multiple interfaces.

### GUI: User Events Become Application Requests

In a JavaFX desktop application, the user enters a customer ID and clicks the "Create Order" button. The view displays the form and status; the event handler receives the event, reads values from the form, creates a command, and calls the use case. The result is translated into UI updates.

```java
createButton.setOnAction(event -> {
    var command = new PlaceOrderCommand(
            customerIdField.getText(), selectedProductIds());

    placeOrder.execute(command)
            .whenComplete((result, error) -> Platform.runLater(() -> {
                if (error != null) {
                    messageLabel.setText(toUserMessage(error));
                    return;
                }
                messageLabel.setText("Created order " + result.orderId());
            }));
});
```

This is an illustrative flow example assuming the use case returns an asynchronous result. In a real application, you need to handle the submitting state, prevent duplicate user submissions, manage task lifecycles, and distinguish network errors from business errors. The event handler should not contain total-price calculation rules or update the database directly.

A GUI view can display the same data differently from HTTP: a table, a confirmation dialog, a loading state, or an inline message. The controller/event handler is responsible for converting the event into a command, while the view focuses on presenting and reflecting state.

### CLI: Command Handler Receives Commands and Presents Results

With a CLI, the input receiver parses the command name, options, and arguments. The command handler checks argument structure, constructs an application command, and formats the output. For example, a command might look like:

```text
orders create --customer C-104 --product P-1 --product P-7
```

The processing flow can be represented as follows:

```java
int runCreateOrder(String customerId, List<String> productIds) {
    if (customerId == null || customerId.isBlank()) {
        System.err.println("Missing customer ID (--customer)");
        return 2;
    }

    try {
        var result = placeOrder.execute(
                new PlaceOrderCommand(customerId, productIds));
        System.out.println("Created order: " + result.orderId());
        return 0;
    } catch (OrderRuleViolation ex) {
        System.err.println(toUserMessage(ex));
        return 1;
    }
}
```

Exit code `0` typically indicates success; non-zero codes signal errors according to CLI conventions. Specific exit codes should be stably defined if other scripts will invoke this command. With a CLI using a parser library, the framework handles part of parsing options and displaying help; the command handler should still focus on translating the command into a use case and presenting the result.

### Three Channels, One Application Contract

```mermaid
flowchart TB
    subgraph Channels["Presentation channels"]
        HTTP["HTTP endpoint / controller"]
        GUI["GUI event handler"]
        CLI["CLI command handler"]
    end
    UseCase["Application use case\nPlaceOrder"]
    Domain["Domain rules"]
    HTTP --> UseCase
    GUI --> UseCase
    CLI --> UseCase
    UseCase --> Domain
```

HTTP, GUI, and CLI may use different input DTOs because each channel has its own conventions. They should convert data into a consistently meaningful application contract. It is not necessary to force all three channels to share a single request class; what needs to be shared is the use case behavior and business rules.

## 5. Do View and Controller Always Have to Be Two Separate Classes?

No. MVC is a way of organizing responsibilities, not a requirement that every concept correspond to exactly one class or file. In a server-rendered application, a controller may select a template and pass a model to the view engine. In a JSON API, a response DTO together with a serializer may handle representation without a separate template. In a modern UI component, the event handler and rendering part may sit close together in the same component, though event-conversion logic should still be distinguished from presentation logic.

What must be maintained are the responsibility boundaries:

- The component receiving the interaction understands the channel's protocol or widgets.
- The component orchestrating the interaction invokes the application use case.
- The view component represents data and state to the user.
- The application/domain component decides the system's behavior and rules.

If a small application combines several roles in the same class, keep that class simple and avoid letting UI details leak into business logic. When a view/controller bloats, has many channel-specific branches, or becomes hard to test, that is a signal to separate those responsibilities clearly.

## 6. Testing the Presentation Layer

Tests should verify each channel's contract and how it forwards requests. There is no need to re-test all business rules in every controller if the application/domain already has its own tests.

| Component | What to Test | Example |
|---|---|---|
| HTTP receiver/controller | Mapping, data binding, input validation, status, headers, response DTO, and mapped errors | Sending JSON missing a required field returns `400`; a valid request calls the right use case and returns `201` |
| View/template | Data rendered, empty/loading/error states, safe content, and formatting | The order list displays the right status; user-entered content is properly escaped |
| GUI handler | Event creates the right command, locks actions while submitting, and reflects success/error | Clicking the button calls the use case once and updates the result label |
| CLI handler | Argument parsing, messages, stdout/stderr, and exit code | Missing `--customer` prints appropriate help and returns an error exit code |
| Application/domain | Protocol-independent business rules and outcomes | A shipped order cannot be cancelled under current rules |

With Spring, `@WebMvcTest` and `MockMvc` can test controllers along with MVC configuration without starting the entire system. You can mock the use case to confirm the controller passes the right input and response. Application service tests should check business behavior with appropriate collaborators. For GUI, test event handlers or components at the behavioral level; for CLI, invoke the command handler with simulated arguments and check output/exit codes. Some end-to-end flows remain useful for checking integration across parts, but they should not replace unit and contract tests at the boundaries.

## 7. Common Design Mistakes

1. **Placing business rules in the controller.** For example, the controller calculates discounts itself or allows order cancellation based on an ad-hoc condition. When adding a GUI or CLI, rules are easily duplicated and become inconsistent. Move rules into application/domain.
2. **Letting the view access repositories directly.** Views or templates querying the database couple the UI to infrastructure, make testing difficult, and easily cause uncontrolled queries. Let the use case fetch data and provide an appropriate model to the view.
3. **Passing protocol DTOs deep into business logic.** `HttpServletRequest`, `ResponseEntity`, JavaFX `TextField`, or CLI option types should not become domain parameters. Map them into an input model meaningful to the use case.
4. **Assuming UI validation protects business logic.** Clients can bypass validation, send requests directly, or use an outdated UI version. Invariants and execution permissions must be checked on the trusted side in application/domain.
5. **Letting controllers handle every error type individually.** Duplicating exception and status mapping makes endpoints inconsistent. Use a shared error-handling mechanism where appropriate while keeping the response contract clear.
6. **Creating one giant controller for all channels.** HTTP, GUI, and CLI have different lifecycles, data types, and response mechanisms. They can share a use case, but each channel's adapter should reflect its own protocol.
7. **Equating view with HTML.** JSON APIs, desktop GUIs, and CLIs all need output representation. View should be seen as a presentation responsibility, not limited to web templates.

## 8. Considerations When Designing the Presentation Layer

Clearly separating the presentation layer makes it possible to swap interfaces, support multiple channels, test input/output contracts, and keep business logic minimally dependent on frameworks. On the other hand, if every field must pass through multiple forwarding classes that add no value, the code becomes verbose and hard to follow. There is no need to create separate interfaces or classes for every simple operation when the framework and current structure are already clear enough.

A practical approach is to establish channel boundaries on the outside while keeping shared use cases on the inside. For example, `OrderController`, a CLI `CreateOrderCommandHandler`, and a GUI screen handler can all invoke `PlaceOrderUseCase`. Each adapter performs only the conversion needed for its channel. If another channel is added later, the team only needs to add the corresponding adapter and view; business rules do not have to be copied.

When evaluating whether a class belongs to the presentation layer, ask: is it handling the protocol, events, formatting, or display behavior of a specific channel? If yes, it is usually a presentation responsibility. If it coordinates a use case across multiple components, consider the application layer. If it determines what is permitted according to business rules, place the rule in the domain or application layer according to its nature. Answering these questions keeps controllers and views in their proper roles and makes a layered architecture easier to evolve.
