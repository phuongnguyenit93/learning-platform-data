# The Controller Interprets Intent from User Input

In the Model–View–Controller (MVC) architecture, the Controller is the entry point for interactions from outside the application. It receives a request or user action, identifies the corresponding use case, converts input data into a structured request, invokes the application layer, and selects an appropriate response. The Controller can be seen as a translator between the language of the communication protocol and the language of the application.

Users send data through URLs, query parameters, forms, JSON, headers, or login sessions. These data are merely external representations of intent. The Controller needs to understand whether the user wants to view information, create an order, update a profile, or cancel an operation; at the same time, it must check whether the data can be converted and is valid at the request boundary. Business rules that decide whether an action is permitted still belong to the Model and the business layer.

## 1. From Input Data to Application Intent

Suppose a user wants to order two units of product ID 42 and have them delivered to a specific address. The browser might send:

~~~http
POST /orders
Content-Type: application/json

{
  "productId": 42,
  "quantity": 2,
  "deliveryAddress": "12 Nguyen Hue, Ho Chi Minh City"
}
~~~

The request contains values supplied by the client. It is not yet a complete business command. The application still needs to determine that this is the create-order use case, who is performing it, whether the product exists and is for sale, whether the quantity satisfies ordering rules, and whether the delivery address is allowed to be used.

The Controller handles the translation at the boundary:

1. Identify the endpoint and HTTP method that the user called.
2. Read and convert data from the request into application data types.
3. Validate the structure and basic input conditions.
4. Obtain the authenticated user's identity or context.
5. Create the appropriate command or use case parameters.
6. Call the application layer and translate the result into an HTTP response or View.

The Controller should not decide rules such as final pricing, purchase limits, order ownership, or valid state transitions on its own. These rules must be enforced in the business layer so that every calling channel follows the same policy.

## 2. The Controller as a Boundary Adapter

In MVC, the Controller connects external interactions with the Model and View. For web applications, that boundary is typically HTTP:

~~~mermaid
flowchart LR
    U[User / Client] --> R[HTTP Request]
    R --> C[Controller]
    C --> I[Command or Query]
    I --> A[Application Service]
    A --> M[Model and Business Logic]
    M --> A
    A --> O[Use Case Result]
    O --> C
    C --> V[View or HTTP Response]
    V --> U
~~~

The Controller knows protocol details such as routes, HTTP methods, path variables, query parameters, headers, cookies, sessions, and response types. The application layer should receive a well-defined request such as `CreateOrderCommand` or `FindProductQuery`, rather than depending on `HttpServletRequest`, form field names, or JSON structure.

This separation allows the same use case to be invoked from multiple interfaces. For example, a website can invoke `CreateOrderCommand` via an HTML form, a mobile app can invoke it via a JSON API, and a background job can call the application service directly. The order creation rules remain shared.

## 3. Identifying Intent via Route and HTTP Method

For APIs and web applications, intent is usually expressed first by the route and HTTP method. The data inside the request provides the parameters to carry out that intent.

| Request representation | Common intent | Example |
|---|---|---|
| GET /products/42 | Read a resource | View product with ID 42 |
| GET /products?keyword=java | Search or filter | Search products by keyword |
| POST /orders | Create a resource or perform an action | Create an order |
| PUT /profiles/7 | Replace a resource representation | Update the entire profile |
| PATCH /profiles/7 | Partially modify a resource | Update the phone number |
| DELETE /cart/items/42 | Delete a resource or relationship | Remove product from cart |

These are common design conventions, not absolute inferences from URL names. The API contract must clearly define the behavior of each endpoint. The Controller maps a route and method to a specific handler; it should not try to guess the action from an arbitrary data string when the endpoint can already express the action explicitly.

HTTP methods also carry important semantics:

- GET is used for reading and should not cause intentional business state changes.
- POST is commonly used to create a resource or submit a processing command.
- PUT typically replaces the entire updatable state of a resource and is designed to be idempotent.
- PATCH updates a resource partially according to the published contract.
- DELETE requests deletion of a resource or relationship.

Designing methods properly helps browsers, proxies, caches, API clients, and maintainers understand the intent of a request.

## 4. Reading Data from Different Parts of a Request

A request can contain multiple groups of data. The Controller needs to know what each group represents and use the right binding mechanism.

| Input source | Usage | Common in Spring MVC |
|---|---|---|
| Path variable | Resource identifier or part of the route | @PathVariable |
| Query parameter | Search, filtering, sorting, pagination | @RequestParam |
| Form field | User input in a form | @ModelAttribute |
| JSON/XML request body | Payload of a command or resource | @RequestBody |
| Header | Metadata such as content type or conditional info | @RequestHeader |
| Cookie/session | Session context | Appropriate session or cookie mechanism |

Example:

~~~java
@GetMapping("/products/{id}")
public String detail(
        @PathVariable long id,
        @RequestParam(defaultValue = "false") boolean showReviews,
        Model uiModel
) {
    // Use id to fetch the product; showReviews controls extra data to load.
    return "products/detail";
}
~~~

In this example, `id` identifies the product, while `showReviews` is a query option. The Controller can use them to build a query or call a service. Whether a product is allowed to be viewed must still be checked by the layer responsible for authorization and business logic.

Not all data sent by the client is trustworthy. Product price, user role, payment status, or resource owner should not be taken as truth just because they appear in a form or JSON. Authoritative data must be determined on the server.

## 5. Input Conversion and Validation

The Controller typically participates in two layers of checks at the boundary:

- **Conversion and structural validation:** can the data be converted to the required type, are required fields present, and is the format valid?
- **Business checks:** is the action valid in the current state and for the current user?

For example, the string `abc` cannot be converted to an integer quantity; this is an input conversion error. A quantity of `-3` can be converted to an integer but violates an input constraint. A quantity of `3` may still be rejected because only one item remains in stock; this is a business rule.

Do not lump every kind of check into the Controller. The Controller can use Bean Validation to catch malformed data or missing fields; the application service and Model must protect business invariants, even when the use case is invoked from elsewhere.

## 6. Spring MVC Example: Interpreting an Order Creation Request

Suppose an API receives a request to create an order. We define a boundary DTO representing only the fields the client is allowed to send:

~~~java
import jakarta.validation.constraints.Min;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.NotNull;

public record CreateOrderRequest(
        @NotNull Long productId,
        @NotNull @Min(1) Integer quantity,
        @NotBlank String deliveryAddress
) {
}
~~~

This is the input contract of the HTTP API. It is not a persistence entity, nor is it the full `Order` object in the business domain.

The application service can accept a dedicated command:

~~~java
public record CreateOrderCommand(
        long productId,
        int quantity,
        String deliveryAddress,
        long customerId
) {
}
~~~

The Controller retrieves the authenticated user from the security context, maps the request to the command, and calls the service:

~~~java
import java.net.URI;

import jakarta.validation.Valid;
import org.springframework.http.ResponseEntity;
import org.springframework.security.core.annotation.AuthenticationPrincipal;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/orders")
public class OrderController {
    private final OrderApplicationService orderService;

    public OrderController(OrderApplicationService orderService) {
        this.orderService = orderService;
    }

    @PostMapping
    public ResponseEntity<OrderResponse> create(
            @Valid @RequestBody CreateOrderRequest request,
            @AuthenticationPrincipal CurrentUser currentUser
    ) {
        CreateOrderCommand command = new CreateOrderCommand(
                request.productId(),
                request.quantity(),
                request.deliveryAddress(),
                currentUser.id()
        );

        OrderResult result = orderService.create(command);
        URI location = URI.create("/orders/" + result.orderId());

        return ResponseEntity
                .created(location)
                .body(new OrderResponse(result.orderId(), result.status()));
    }
}
~~~

In this example, `CurrentUser`, `OrderApplicationService`, `OrderResult`, and `OrderResponse` are application types to be defined. Key points of the flow are:

1. `@RequestBody` converts JSON into `CreateOrderRequest`.
2. `@Valid` triggers validation of constraints declared on the DTO.
3. The Controller gets `customerId` from the authenticated identity, rather than accepting it from client-supplied JSON.
4. The Controller creates `CreateOrderCommand` representing the business intent.
5. The service checks authorization, product, inventory, pricing, and ordering rules before creating the order.
6. The Controller translates the result into an HTTP response, here `201 Created` with the order's URI.

If the user sends `quantity = 0`, the validation error is caught at the boundary. If the quantity is valid but the product is out of stock, the service can reject the use case, and the Controller or exception handler translates that error into an appropriate response.

## 7. Controller with HTML Forms

For server-rendered View applications, the Controller typically receives a form, returns the page on error, or redirects after successful processing. `BindingResult` must immediately follow the validated parameter so Spring MVC provides binding and validation errors to the handler.

~~~java
import jakarta.validation.Valid;
import org.springframework.stereotype.Controller;
import org.springframework.ui.Model;
import org.springframework.validation.BindingResult;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.ModelAttribute;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.servlet.mvc.support.RedirectAttributes;

@Controller
public class RegistrationController {
    private final RegistrationService registrationService;

    public RegistrationController(RegistrationService registrationService) {
        this.registrationService = registrationService;
    }

    @GetMapping("/register")
    public String showForm(Model uiModel) {
        uiModel.addAttribute("form", new RegistrationForm());
        return "registration/form";
    }

    @PostMapping("/register")
    public String register(
            @Valid @ModelAttribute("form") RegistrationForm form,
            BindingResult bindingResult,
            RedirectAttributes redirectAttributes
    ) {
        if (bindingResult.hasErrors()) {
            return "registration/form";
        }

        registrationService.register(
                new RegisterUserCommand(form.getEmail(), form.getPassword())
        );
        redirectAttributes.addFlashAttribute(
                "message", "Registration successful"
        );
        return "redirect:/login";
    }
}
~~~

`RegistrationForm` is the DTO for the form, while `RegisterUserCommand` is the request for the application layer. After binding and validation succeed, the Controller passes the allowed fields to the command. The service still has to hash the password, check whether the email already exists, and enforce registration rules.

The Post/Redirect/Get pattern causes the browser to issue a GET after a successful POST, reducing the risk of resubmitting the form when the user refreshes the result page. Flash attributes should only be used for short-lived notices during the next redirect, not for storing long-term business state.

## 8. Interpreting Intent Is Not the Same as Executing Business Logic

The Controller can recognize intent from the route and input data, but it should not decide all the conditions for carrying out that intent on its own.

For example, with an order cancellation request:

- The Controller determines that `POST /orders/42/cancel` maps to the cancel-order use case.
- The Controller extracts the order ID from the route and the user's identity from the security context.
- The Controller invokes `CancelOrderCommand(orderId, actorId)`.
- The business layer checks whether the order exists, whether the user is authorized to cancel it, and whether the current state allows cancellation.
- The result is translated into a success response or an appropriate error.

A delivered order may not be cancellable. Do not merely hide the "Cancel Order" button in the UI and assume the request is protected. Clients can call the endpoint directly; the use case must re-verify all critical conditions.

If input has ambiguous options, require the client to send an explicit value according to the contract. For instance, a status filter should accept an enum or published status code rather than inferring status from a free-text description. For intentional free-text input, the Controller still needs to convert it into an explicit request and check limits; complex semantic interpretation may belong to a specialized service.

## 9. Designing Safe Input Contracts

The Controller is a critical trust boundary. Several principles should be followed:

### Accept only the necessary fields

Do not bind a request directly to an entity that has many internal fields. If an entity has `role`, `ownerId`, `approved`, `price`, or `createdAt`, clients should not be allowed to overwrite those fields merely by adding properties to JSON.

Use a request DTO or form DTO with an explicit allowlist of fields. Then construct a command containing exactly the data the use case needs.

### Determine identity on the server side

Current user information should come from a verified authentication mechanism. If a client sends `customerId`, `accountId`, or `role`, do not blindly trust those values. For a specific resource, the business layer needs to verify that the user has permission to act on that resource.

### Validate types, bounds, and formats

Limit string lengths, request sizes, element counts, data types, and date/time formats. For pagination, enforce a maximum page size. For sort fields, use an allowlist of permitted properties instead of concatenating client strings directly into queries.

### Distinguish missing data from empty data

For partial updates, an omitted field may mean "keep unchanged", whereas a field present with an empty value may mean "clear the value". A PATCH contract must define this distinction clearly. Do not let implicit binding decide update semantics.

### Protect state-changing requests

For applications using cookies and sessions, configure CSRF protection for state-changing operations. Authorization checks must be performed on the server. Do not log tokens, passwords, or sensitive data in request logs.

## 10. Translating Errors into Appropriate Responses

The Controller and web-layer exception handlers translate boundary or use case errors into responses that the client can understand. Distinguish error categories rather than returning the same generic message:

| Situation | Common HTTP response | Meaning |
|---|---:|---|
| Malformed JSON or type binding failure | 400 Bad Request | Request cannot be parsed |
| Input fields fail validation | 400 or 422 per API contract | Data does not meet input requirements |
| Unauthenticated | 401 Unauthorized | Client needs to authenticate |
| Authenticated but insufficient permissions | 403 Forbidden | Not allowed to perform action |
| Resource not found | 404 Not Found | Resource does not exist or is inaccessible by policy |
| Business state conflict | 409 Conflict | Action is incompatible with current state |
| Unexpected error | 500 Internal Server Error | Unhandled server error |

Exact status codes depend on the API contract and security policy. Responses should have a stable structure, machine-readable error codes, and safe messages. Never return stack traces, SQL statements, internal class names, or sensitive data to the client.

In Spring MVC, `@ControllerAdvice` and `@ExceptionHandler` can be used to centralize mapping exceptions to responses or error pages. The Controller remains focused on the main use case flow.

## 11. What Should and Should Not a Controller Do?

| Appropriate responsibility | Work that belongs in another layer |
|---|---|
| Mapping routes and HTTP methods to handlers | Business state transition rules |
| Reading path, query, header, form, and body | Direct SQL queries or arbitrary repository operations |
| Type conversion and structural input validation | Protecting domain invariants |
| Obtaining identity from security context | Trusting client-supplied role or owner ID |
| Creating commands/queries and calling application service | Calculating final prices or deciding limits |
| Selecting View or structuring HTTP response | Building HTML via string concatenation or mixing business logic into templates |
| Translating errors into protocol-level responses | Hiding business errors by returning fake success |

An oversized Controller often shows signs of containing many business branches, querying data directly, computing rules, sending emails, writing business audit logs, and coordinating multiple systems itself. When this happens, move use case orchestration to an application service and rules to the Model or domain service.

There is no need to create a service for every line of code. A simple Controller can call a single application service directly. The goal is to keep boundaries clear and prevent handlers from becoming the home for all application behavior.

## 12. Testing Intent Interpretation

Controller tests should verify that requests are mapped properly and data is passed to the application layer according to contract.

Cases that should be tested:

1. **Correct route and method:** the endpoint only responds to the published methods.
2. **Binding:** path variables, query parameters, forms, or JSON are converted to the right types and fields.
3. **Validation:** missing, malformed, or out-of-bounds data is rejected before calling the use case.
4. **Identity:** the user ID is taken from the authentication context, not from a field the client can spoof.
5. **Authorization:** unauthorized users cannot execute the use case by calling the endpoint directly.
6. **Command mapping:** the application service receives the right command and normalized values.
7. **Responses:** success results, validation errors, not-found errors, and state conflicts are mapped accurately.
8. **No internal leaks:** responses do not contain fields or error details not meant for the client.

With Spring MVC, `MockMvc` supports testing routes, binding, validation, status codes, and response content without starting a browser. You can mock the application service to verify the Controller sends the right command; business logic tests for the service should be performed separately in the appropriate layer.

## 13. Checklist Before Finishing a Controller

- Do the route and HTTP method clearly express the request's intent?
- Does each input field have a clear source and meaning?
- Does the DTO contain only fields the client is allowed to provide?
- Is data converted and validated before calling the use case?
- Are identity and permissions determined on the server side?
- Does the Controller translate the request into a clear command or query?
- Are business rules enforced in the business layer?
- Are successes and errors consistently translated into a View or HTTP response?
- Do tests cover binding, validation, authorization, and response mapping?

The Controller interprets intent by mapping a concrete interaction to an application use case. When this boundary is clearly designed, the application can change its UI, protocol, or data submission format while keeping business rules stable and independently testable.
