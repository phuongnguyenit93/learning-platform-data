# Selecting the Appropriate Result, Return Data, and View

In the **MODEL_VIEW_CONTROLLER** module, the Controller receives requests, orchestrates processing, and decides the response the application sends back. After invoking a use case or application service, the Controller needs to interpret the outcome: did the operation succeed or fail, which page should the user be sent to, what data needs to be provided to the View, and what HTTP status code should the response have.

Selecting the outcome is a key part of MVC. The same business result can be presented in multiple ways: rendering an HTML page, redirecting to another URL, or returning JSON data to a client. The Controller is responsible for connecting the processing outcome to the appropriate response form, while the View focuses on presenting the prepared data.

## 1. What Does the Controller Decide After Processing?

A request typically begins with a user action, but ends with a concrete response. After calling the use case, the Controller must decide:

- **How is the processing outcome mapped?** For example, order created successfully, invalid input data, order not found, or operation denied.
- **What form does the response take?** Render a View, redirect to another URL, return JSON/XML, return a file, or return a response with no content.
- **What data needs to be sent back?** Only the fields that the page or client needs to display the outcome.
- **Which HTTP status code is appropriate?** Such as 200 when retrieving data successfully, 201 when creating a resource via API, 302/303 when redirecting, 404 when not found, or 409 on conflict.
- **Are any headers or cookies needed?** For example, `Location` for a redirect or appropriate caching information.

The Controller performs this mapping based on the application layer's result contract. It should not infer business state from a message string or rewrite business rules itself.

## 2. Distinguishing Business Results from HTTP Responses

A business result describes what happened inside the application. An HTTP response describes how the server communicates that result to the client. The two are related, not identical.

For example, a place-order use case might return:

| Business result | Meaning |
| --- | --- |
| Order placed successfully with order ID | The order has been created |
| Invalid input data | One or more input conditions were not met |
| Product out of stock | Cannot complete the operation in the current state |
| Customer does not exist | Required entity was not found |
| User not permitted to place order | Operation denied by permissions or policy |

The Controller maps those results according to client type:

| Outcome | Common HTML response | Common API response |
| --- | --- | --- |
| Success | Redirect to detail page or render result page | 201 Created or 200 OK per contract |
| Invalid data | Re-render form with errors | 400 Bad Request or 422 Unprocessable Content per API convention |
| Not found | 404 page | 404 Not Found |
| State conflict | Page explaining the conflict | 409 Conflict |
| Unauthorized / forbidden | Access denied page | 403 Forbidden |
| Unexpected error | Generic error page | 500 Internal Server Error |

HTTP status codes must reflect proper protocol semantics. For instance, `401` is typically for unauthenticated requests or missing/invalid credentials; `403` expresses that the caller is authenticated but not allowed to perform the operation. `400` and `422` can be used per a consistent API convention, but never return a success status code for a failed operation just to make client handling easier.

## 3. Selecting a View Matching the Result

In server-side MVC, the Controller typically picks a View based on the request's purpose and the processing outcome. Common options include:

- **Render the same page:** suitable when displaying results or a form with errors directly in the current response.
- **Redirect:** suitable when the operation changed state and the user should navigate to a new URL, such as the detail page after creating an order.
- **Error page:** suitable when a resource does not exist, the user lacks permission, or an error occurs that needs to be reported.
- **Response body:** suitable for APIs or asynchronous requests needing JSON data rather than an HTML page.

View names should reflect the page to display, rather than vague technical names like **successPage2**. With feature-based template structures, names like **orders/detail**, **orders/new**, or **errors/not-found** keep Controllers readable and help developers locate the right template.

Example of a Controller fetching order data and selecting a detail page:

~~~java
@Controller
@RequestMapping("/orders")
public class OrderController {
    private final OrderQuery orderQuery;

    public OrderController(OrderQuery orderQuery) {
        this.orderQuery = orderQuery;
    }

    @GetMapping("/{id}")
    public String detail(@PathVariable String id, Model model) {
        OrderDetailViewModel page = orderQuery.getDetail(id);
        model.addAttribute("page", page);
        return "orders/detail";
    }
}
~~~

In this Spring MVC example, the return value **orders/detail** is the View name. The **Model** object is used to pass the **page** attribute to the View. This is Spring's web MVC Model mechanism, not synonymous with the entire business Model layer in the architecture.

## 4. Preparing Return Data for the View

The View needs enough data to render presentation, not the application's internal objects. The Controller or application layer should provide a DTO/view model with a clear structure.

Example:

~~~java
public record OrderDetailViewModel(
        String orderNumber,
        String customerName,
        String statusLabel,
        List<OrderLineViewModel> lines,
        String totalLabel
) {}

public record OrderLineViewModel(
        String productName,
        String quantityLabel,
        String subtotalLabel
) {}
~~~

When passing data to the View, the Controller can use an attribute with a stable name:

~~~java
OrderDetailViewModel page = orderQuery.getDetail(id);
model.addAttribute("page", page);
return "orders/detail";
~~~

This data contract tells the template exactly which fields it can use. Do not pass ORM entities directly into the View if they hold sensitive data, lazy relationships, or persistence structures not meant for the UI. When the Model structure changes, DTOs help limit the impact on templates.

Attribute names must also be consistent. If the Controller provides **page** while the template reads **order**, the page can fail at render time. Reduce this risk by using explicit view model types and writing render tests for critical Views.

## 5. Re-render the Form or Redirect?

Two common responses after a user submits a form are re-rendering the same View or redirecting. Choosing the right one prevents unintended resubmissions and keeps the experience understandable.

### Re-render the form when data is invalid

When binding or validation detects errors, the Controller usually returns the form template along with the entered values and error info. The user can correct and resubmit:

~~~java
@PostMapping
public String create(@Valid @ModelAttribute("form") OrderForm form,
                     BindingResult errors,
                     Model model) {
    if (errors.hasErrors()) {
        model.addAttribute("categories", categoryQuery.listForForm());
        return "orders/new";
    }

    OrderId id = placeOrder.execute(form.toCommand());
    return "redirect:/orders/" + id.value();
}
~~~

In Spring MVC, **BindingResult** must immediately follow the bound parameter to receive its errors. If the form needs supporting data such as categories or dropdown options, the Controller must re-populate that data when rendering the form with errors.

### Redirect after a successful operation

After creating an order successfully, a redirect sends the browser to the detail URL. This is part of the **Post/Redirect/Get (PRG)** pattern:

1. The browser sends POST to create or modify data.
2. The server processes it and returns a redirect response.
3. The browser sends GET to the target URL to display the result.

PRG ensures that refreshing the result page does not re-send the prior POST. For notification data that only needs to survive across the redirect, Spring can use **RedirectAttributes** to add a flash attribute:

~~~java
OrderId id = placeOrder.execute(form.toCommand());
redirectAttributes.addFlashAttribute("notice", "Order has been created.");
return "redirect:/orders/" + id.value();
~~~

Flash attributes are stored temporarily for use in the next request and then discarded by the framework's mechanism. Do not use redirects to pass sensitive data or large objects through the URL.

## 6. Returning Data for APIs Instead of Selecting Templates

Not every Controller returns a View name. With REST APIs, Controllers usually return a response body serialized to JSON. The client then uses that data to update its own UI.

Spring REST Controller example:

~~~java
@RestController
@RequestMapping("/api/orders")
public class OrderApiController {
    private final OrderQuery orderQuery;

    public OrderApiController(OrderQuery orderQuery) {
        this.orderQuery = orderQuery;
    }

    @GetMapping("/{id}")
    public ResponseEntity<OrderResponse> detail(@PathVariable String id) {
        OrderResponse response = orderQuery.getResponse(id);
        return ResponseEntity.ok(response);
    }
}
~~~

Here **@RestController** combines the behavior of **@Controller** and **@ResponseBody**. The returned object is converted into the response body via the framework's conversion mechanism; the Controller does not select an HTML template.

When creating a resource via an API, you can return `201 Created` with a `Location` header and a response DTO:

~~~java
@PostMapping
public ResponseEntity<OrderCreatedResponse> create(
        @Valid @RequestBody CreateOrderRequest request) {
    OrderId id = placeOrder.execute(request.toCommand());
    URI location = URI.create("/api/orders/" + id.value());

    return ResponseEntity.created(location)
            .body(new OrderCreatedResponse(id.value()));
}
~~~

API contracts should stay stable and should not depend directly on persistence entities. Response DTOs define which fields are public, their names, and their meanings.

## 7. Mapping Errors into Appropriate Outcomes

Errors can arise at several stages: data binding, validation, business checks, resource access, or infrastructure. The Controller needs to map errors into consistent responses.

| Situation | Usually appropriate response | Data that can be provided |
| --- | --- | --- |
| Form missing required field | Re-render form | Field-level errors and user-entered values |
| Order does not exist | 404 or not-found View | Resource not found message |
| State disallows cancellation | 409 or conflict page | Current state and appropriate next steps |
| User lacks permission | 403 or forbidden page | Generic message without disclosing sensitive data |
| Unexpected system error | 500 or generic error page | Reference ID for troubleshooting |

Never put stack traces, SQL statements, hostnames, tokens, or raw exception messages into the response. Technical details should be logged server-side with proper access controls; users receive enough information to understand what happened and what to do next.

In Spring applications, exception mapping can be centralized with **@ControllerAdvice** and **@ExceptionHandler**. This lets multiple Controllers share response conventions and avoids duplicating error-handling blocks in every endpoint:

~~~java
@ControllerAdvice
public class WebExceptionHandler {
    @ExceptionHandler(OrderNotFoundException.class)
    public ResponseEntity<ApiError> handleNotFound(
            OrderNotFoundException exception) {
        ApiError error = new ApiError(
                "ORDER_NOT_FOUND",
                "Order not found."
        );
        return ResponseEntity.status(HttpStatus.NOT_FOUND).body(error);
    }
}
~~~

The snippet above illustrates a JSON API response. For an HTML UI, the handler can select an appropriate error page or return a response status with a View. Not every exception should be turned into a `404`; map each according to the actual meaning of the error.

## 8. Choosing the Response by Request Type

An application may serve both browsers and API clients. Controllers or dedicated endpoints need to select responses matching the contract each client expects.

| Request type | Expected result | How to respond |
| --- | --- | --- |
| Open HTML page | UI content | View name and Model data |
| Submit HTML form successfully | Target page after operation | Redirect |
| Submit invalid HTML form | Form with errors | Re-render form |
| Call API to retrieve data | Structured data | JSON response body |
| Call API to create resource | Creation result and resource address | 201 Created, Location, and DTO |
| Send successful delete request needing no body | Operation confirmation | 204 No Content if contract fits |

Do not return HTML to an endpoint where the client expects JSON, or arbitrarily return JSON to a form expecting a navigable page. If one endpoint supports multiple content types, examine the **Accept** header, content negotiation, and framework configuration. In many applications, separating HTML and API endpoints makes contracts easier to understand.

## 9. Keeping the Controller Focused on Orchestration

The Controller should select outcomes and prepare responses, not perform all of the application's work itself.

| Task | Appropriate responsibility |
| --- | --- |
| Read path, query, headers, and body | Controller / web layer |
| Check request format and binding | Controller / validation layer |
| Execute rules to create, modify, or cancel orders | Model and use case |
| Query data for the page | Query service or application layer |
| Convert business data into view model | Mapper, presenter, or application layer |
| Select View name, redirect, HTTP status, and response body | Controller |
| Build HTML and present UI state | View |

If a Controller contains heavy business calculations, queries multiple tables directly, or builds HTML via string concatenation, choosing the response becomes hard to read and hard to test. Keep the Controller at the level of receiving requests, invoking use cases, interpreting outcomes, and returning responses.

## 10. Testing Controller Response Decisions

Controller tests should verify that every important outcome is mapped to the right response:

- When a query succeeds, the Controller picks the right View and supplies all required attributes.
- When data is not found, the response has the appropriate status or not-found View.
- When a form is invalid, the Controller re-renders the form, preserving input data and required errors.
- When an operation succeeds, the Controller redirects to the right URL or returns the DTO with the proper status.
- For APIs, the response has the expected JSON structure, headers, and HTTP status code.
- When an unexpected error occurs, the response does not leak internal details.

You can use mocks or fakes for the use case to produce each outcome in a controlled way. Additional integration tests confirm that real templates render and Model attributes can be consumed by the View.

Example test cases for an order creation operation:

| Input / use case outcome | What to verify |
| --- | --- |
| Malformed form | Returns form template and per-field errors |
| Use case creates successfully | Redirects to detail page with correct order ID |
| Use case reports conflict | Returns conflict response or corresponding View |
| API creates successfully | Returns 201, Location, and response DTO |
| System error | Returns generic error without internal info |

## 11. Workflow for Selecting Result and View

When writing a Controller action, you can follow this sequence:

1. Identify whether the client expects HTML, JSON, a file, or another response type.
2. Call the appropriate use case or service and receive a structured result.
3. Classify the result into success, input error, not found, conflict, permission denied, or unexpected error.
4. Pick the HTTP status code and response form matching the contract.
5. If rendering a View, prepare a view model containing only display data and select the right template.
6. If redirecting, pick the target URL and pass only brief notices or necessary temporary data.
7. If returning an API response, use a public DTO and appropriate status/headers.
8. Test every major branch to guarantee consistent responses.

For example, when a user cancels an order, the Controller receives the cancellation request and calls the use case. If the use case confirms cancellation succeeded, the Controller redirects back to the detail page with a notice. If the order was already delivered and cannot be cancelled, the Controller can return a page explaining the conflict or status `409` for an API. The rule "a delivered order cannot be cancelled" belongs to business logic; the Controller simply turns that outcome into an appropriate response.

## Conclusion

The Controller interprets outcomes from the application layer and selects the response matching the client. For HTML, the Controller can pick a View, place a view model into the Model, or redirect to another URL. For APIs, the Controller returns a response DTO, HTTP status code, and headers per contract. When business outcomes, presentation data, and HTTP responses are clearly separated, the MVC flow becomes easier to read, test, and keep consistent.
