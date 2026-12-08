# Routing and Determining the Handling Controller

In the **MODEL_VIEW_CONTROLLER** module, a web application uses Controllers to receive requests, orchestrate processing, and produce appropriate responses. Before a Controller method runs, the framework needs to determine which feature the request targets. That process is called **routing**: matching request attributes against declared rules to select a handler, typically a method inside a Controller.

Routing establishes a clear boundary between the address the client calls and the internal handling code inside the application. When routes are designed consistently, URLs are easy to understand, Controllers are easy to locate, endpoints are easy to test, and the application can change its implementation without forcing clients to know the internal class structure.

## 1. What Is Routing?

Routing is the process of determining which handler a request will be forwarded to based on one or more attributes of the request. In HTTP applications, commonly used attributes include:

- **Path:** the path portion of the URL, for example `/orders/42`.
- **HTTP method:** `GET`, `POST`, `PUT`, `PATCH`, `DELETE`, or other methods.
- **Query parameters:** data after the `?`, for example `?page=2&sort=date`.
- **Headers:** header values, sometimes used to distinguish request types.
- **Content-Type:** the format of data sent by the client, often checked via `consumes` conditions.
- **Accept:** the content type the client wants to receive, which can be checked via `produces` conditions.

For example, the same `/orders` path can serve multiple actions:

| HTTP method | Path | Common Purpose | Illustrative Handler |
| --- | --- | --- | --- |
| GET | /orders | Retrieve list of orders | listOrders |
| GET | /orders/42 | View order with ID 42 | getOrder |
| POST | /orders | Create a new order | createOrder |
| PATCH | /orders/42 | Partially update an order | updateOrder |
| DELETE | /orders/42 | Delete or request deletion of an order | deleteOrder |

Path and HTTP method are usually the primary criteria for distinguishing features. Other conditions can be added when the contract requires them. Endpoints should not be designed solely around Java method names; clients communicate via URLs and HTTP and do not need to know class or method names in the source code.

## 2. How Routes Connect URLs to Controllers

A route typically consists of a path pattern, one or more accepted HTTP methods, and optional additional conditions. When a request matches the route, the framework selects the corresponding handler and passes request data into the handler's parameters.

In Spring MVC, common annotations for declaring routes are:

- **@RequestMapping:** declares general mappings at the Controller or method level.
- **@GetMapping:** maps `GET` requests.
- **@PostMapping:** maps `POST` requests.
- **@PutMapping**, **@PatchMapping**, **@DeleteMapping:** map the corresponding methods.

Example:

~~~java
@Controller
@RequestMapping("/orders")
public class OrderController {

    @GetMapping
    public String list() {
        return "orders/list";
    }

    @GetMapping("/{id}")
    public String detail(@PathVariable long id, Model model) {
        // Fetch data by id and provide it to the View
        return "orders/detail";
    }

    @PostMapping
    public String create(@Valid @ModelAttribute OrderForm form,
                         BindingResult errors) {
        // Validate form and invoke order creation use case
        return "redirect:/orders";
    }
}
~~~

Here, `@RequestMapping("/orders")` sets a shared prefix for routes in the Controller. Method-level annotations declare the specific path segment and HTTP method. Thus, `list` handles `GET /orders`, `detail` handles `GET /orders/{id}`, and `create` handles `POST /orders`.

A route does not necessarily map one-to-one to a single Controller class. One Controller can contain multiple handlers for the same resource group; multiple Controllers can also handle different resource groups. Organizing by feature or resource group makes handlers easy for readers to find.

## 3. Parts of a URL and Extracting Data

A URL has multiple parts with distinct roles. Distinguish path variables, query parameters, and request body data to choose the appropriate declaration.

Suppose a client calls:

~~~text
GET /orders/42/items?page=2&sort=price
~~~

| Request Part | Example Value | Common Usage |
| --- | --- | --- |
| Path | /orders/42/items | Identifies the resource or feature group |
| Path variable | 42 | Identifies a specific resource |
| Query parameter | page=2 | Filtering, pagination, or query options |
| Query parameter | sort=price | Sorting order for results |
| Request body | JSON or form data | Data for creation or updates |

Spring MVC provides matching binding annotations:

~~~java
@GetMapping("/{orderId}/items")
public String items(
        @PathVariable long orderId,
        @RequestParam(defaultValue = "1") int page,
        @RequestParam(defaultValue = "createdAt") String sort,
        Model model) {
    // Query line items by order, page, and sort order
    return "orders/items";
}
~~~

**@PathVariable** extracts values from variable segments in the path. **@RequestParam** extracts query parameters or request parameters per framework binding rules. For JSON sent in the body, Spring usually uses **@RequestBody** to deserialize JSON into a DTO. For HTML forms, **@ModelAttribute** is typically used to bind form fields into an object.

Do not put all data into the path. Paths typically represent resource identity or hierarchy; query parameters suit filters and query options; the body suits payload data for creation or update operations. Consistent design keeps URLs readable and API contracts easy to consume.

## 4. How the Framework Determines the Handling Controller

At a high level, a request goes through these steps:

1. The client sends an HTTP request to the application.
2. The web server or servlet container receives the request.
3. Filters may process the request first, such as logging, CORS, or Spring Security.
4. In Spring MVC, `DispatcherServlet` receives the request and asks `HandlerMapping` to locate the matching handler.
5. `HandlerMapping` evaluates path, method, and mapping conditions to identify the handler.
6. `HandlerAdapter` invokes the matching Controller method and supports parameter binding.
7. The Controller invokes the application layer or Model, then returns a result.
8. The framework handles the return value: rendering a View via `ViewResolver`, or writing a response body via `HttpMessageConverter`.
9. The response is sent back to the client.

~~~mermaid
flowchart TD
    A[HTTP request] --> B[Web server / servlet container]
    B --> C[Filter chain]
    C --> D[DispatcherServlet]
    D --> E[HandlerMapping]
    E -->|Handler found| F[HandlerAdapter]
    F --> G[Controller method]
    G --> H[Use case / Model]
    H --> G
    G --> I{Result type}
    I -->|View name| J[ViewResolver and View]
    I -->|Response body| K[HttpMessageConverter]
    J --> L[HTTP response]
    K --> L
    E -->|No matching mapping| M[404 or routing error]
    M --> L
~~~

`DispatcherServlet` is the front controller of Spring MVC: it receives requests and dispatches them to handlers. **HandlerMapping** is responsible for locating a handler among registered mappings. **HandlerAdapter** knows how to invoke the selected handler type. This separation allows the framework to handle many handler types through a unified dispatch flow.

The diagram shows the general flow in Spring MVC. Other web frameworks have their own routers and dispatch mechanisms, but the general idea remains receiving requests, finding a matching route, invoking a handler, and producing a response.

## 5. Route Matching Rules and Specificity

An application may have multiple routes with identical or similar paths. The framework needs rules to determine which route matches. For example:

~~~java
@GetMapping("/reports/summary")
public String summary() {
    return "reports/summary";
}

@GetMapping("/reports/{reportId}")
public String detail(@PathVariable String reportId) {
    return "reports/detail";
}
~~~

The request `GET /reports/summary` matches the shape of both the static path and the path variable pattern. Frameworks like Spring MVC rank pattern specificity to select the right mapping. Nevertheless, development teams should avoid creating ambiguous mappings or relying on hard-to-predict behavior.

Design principles:

- Prefer explicit static routes for special endpoints such as `/reports/summary`.
- Use path variables for resource identifiers, such as `/reports/{reportId}`.
- Constrain variable formats when possible, for example accepting digits only for numeric IDs.
- Avoid declaring two handlers that match the same request under identical conditions.
- Use HTTP methods to distinguish actions on the same resource.
- Do not use overly broad catch-all routes if they can shadow specific endpoints or make errors hard to detect.

Spring allows declaring extra conditions such as `params`, `headers`, `consumes`, and `produces`:

~~~java
@GetMapping(path = "/reports/{id}", produces = "application/json")
public ReportResponse getJson(@PathVariable long id) {
    return reportQuery.get(id);
}

@PostMapping(path = "/reports", consumes = "application/json")
public ResponseEntity<ReportCreatedResponse> createJson(
        @RequestBody CreateReportRequest request) {
    // Create report and return response
    return ResponseEntity.accepted().build();
}
~~~

The **produces** condition describes the content type the handler can return; **consumes** describes the content type the handler accepts in the request body. If the client sends an incompatible `Content-Type` or `Accept`, the framework can reject the mapping with a media type error instead of calling the handler.

Do not add mapping conditions just to make routes more complex. Only use them when clients and the server truly have different content contracts.

## 6. Path Variables, Query Parameters, and Request Bodies

Choosing the right place for data makes routes and binding easier to understand:

| Need | Appropriate Representation | Example |
| --- | --- | --- |
| Specify a resource | Path variable | `/users/15` |
| Specify a child resource | Nested path | `/orders/42/items` |
| Filter or paginate | Query parameter | `/orders?status=PAID&page=2` |
| Create a resource | Request body | `POST /orders` with JSON |
| Partially update | Request body | `PATCH /orders/42` with changed fields |
| Choose response format | `Accept` header or separate endpoint | `Accept: application/json` |

Path variables are usually an essential part of resource identity. Query parameters usually do not change the identified resource, instead adjusting the result set or presentation. The request body carries data sent for processing.

Do not put passwords, tokens, sensitive personal information, or large payloads in the query string. URLs can appear in browser history, logs, proxies, or `Referer` headers. Sensitive data must be transmitted through appropriate mechanisms, typically the body over HTTPS or protocol-standard authentication headers.

## 7. Distinguishing Routing Errors from Handling Errors

Not every request error is a bug inside a Controller method. You need to identify at which stage the request failed.

| Scenario | Meaning | Common Response |
| --- | --- | --- |
| No route matches the path | Endpoint not found | `404 Not Found` |
| Path has a route but HTTP method is unsupported | Endpoint exists but method is inappropriate | `405 Method Not Allowed` |
| `Content-Type` not accepted by route | Request body format is inappropriate | `415 Unsupported Media Type` |
| `Accept` does not match returnable format | No matching representation | `406 Not Acceptable` |
| Route matches but parameter format is wrong | Binding or conversion failed | Usually `400 Bad Request` |
| Route and binding valid but resource missing | Business processing or query error | `404` per application contract |
| Use case rejects due to conflicting state | Syntactically valid request cannot be executed | `409 Conflict` may be appropriate |

A **404** from no matching route differs from a 404 when the Controller or application layer cannot find a resource. Both cases may use status 404, but their logs, messages, and internal handling differ. When troubleshooting, check whether the request was mapped to a handler at all.

If a route exists but the method is unsupported, HTTP `405` usually includes an `Allow` header listing supported methods. Do not turn all such cases into 404, as clients will find it hard to tell whether the endpoint exists.

## 8. Designing Clear and Consistent Routes

Routes are a public contract between client and server. Useful guidelines:

- **Use nouns for resources.** For example `/orders`, `/customers`, or `/products`; use HTTP methods to express common actions on resources.
- **Keep structure consistent.** If child resources are accessed via `/orders/{id}/items`, other child resources should follow a similar convention.
- **Keep URLs stable.** Renaming a Controller or moving packages should not change public URLs without compatibility reasons.
- **Version intentionally.** APIs can use `/api/v1/orders` or header-based versioning; choose and document one consistent convention.
- **Avoid exposing internal details in routes.** Do not expose table names, class names, or package structures in URLs.
- **Plan for pagination and filtering.** Large lists should support `page`, `size`, `sort`, or `cursor` with sensible limits.

Example route group for orders:

| Route | Purpose |
| --- | --- |
| `GET /api/v1/orders` | List orders by filter |
| `POST /api/v1/orders` | Create an order |
| `GET /api/v1/orders/{orderId}` | Retrieve order details |
| `PATCH /api/v1/orders/{orderId}` | Update allowed fields partially |
| `DELETE /api/v1/orders/{orderId}` | Request order deletion per policy |
| `GET /api/v1/orders/{orderId}/items` | List line items |

Not every system needs all of these routes. Expose only operations permitted by business logic and clearly define semantics, status codes, access permissions, and data formats.

## 9. Routing and Security

Routing determines which handler can receive a request; it does not prove the caller is allowed to execute the action. After routing, the application still needs authentication and authorization according to policy.

- **Authentication:** identifies the caller, usually executed in the filter chain or framework security mechanism.
- **Authorization:** decides whether the caller is allowed to access a specific endpoint or resource.
- **Resource-level permission checks:** an authenticated user still may not view someone else's order. The use case or security layer must verify permissions on the resource itself.
- **Input constraints:** constrain path variable formats, request sizes, and parameters to reduce invalid input.
- **Do not trust IDs from URLs:** the fact that a client knows or guesses an ID does not mean they have permission to access that resource.

In Spring Security, the filter chain can block requests before `DispatcherServlet` invokes a Controller. In addition, applications can use method security to protect operations at the application layer. Hiding a link or button in a View does not replace server-side permission checks.

## 10. Testing Routing and Controller Selection

Route tests should confirm that requests map to the right handler and invalid requests receive appropriate responses.

Cases to check:

- Valid path and HTTP method invoke the right handler.
- Path variables bind to the right types and values.
- Query parameters have proper defaults, bounds, and binding rules.
- Static and dynamic routes do not conflict.
- Unsupported methods return 405 per contract.
- Mismatched `Content-Type` and `Accept` are handled clearly.
- Protected endpoints reject unauthenticated or unauthorized users.
- Non-existent routes return 404 and do not accidentally fall into a catch-all handler.

With Spring MVC, **MockMvc** can send simulated requests through the MVC mechanism and verify status, view name, model attributes, or response body. Example:

~~~java
record OrderDetailViewModel(String orderNumber) {}

@WebMvcTest(OrderController.class)
class OrderControllerTest {
    @Autowired
    MockMvc mvc;

    @MockBean
    OrderQuery orderQuery;

    @Test
    void getOrderMapsToDetailView() throws Exception {
        given(orderQuery.getDetail("42"))
                .willReturn(new OrderDetailViewModel("ORD-42"));

        mvc.perform(get("/orders/42"))
                .andExpect(status().isOk())
                .andExpect(view().name("orders/detail"))
                .andExpect(model().attributeExists("page"));
    }
}
~~~

This example illustrates test structure; the view model constructor and test configuration must be adjusted to match actual source code. Beyond testing individual handlers, integration tests should cover critical routes to verify that security configuration, binding, and exception handlers work together properly.

## 11. Process for Adding a New Route

When adding an endpoint, follow this sequence:

1. Identify the resource or action the client needs to access.
2. Choose a path and HTTP method that accurately reflect the intent.
3. Determine which data belongs in the path, query, headers, or request body.
4. Declare the mapping and necessary conditions, avoiding ambiguous routes.
5. Identify the responsible Controller or handler and the use case to be invoked.
6. Define the success response, possible errors, and corresponding HTTP status codes.
7. Identify authentication, authorization, and input constraint requirements.
8. Write tests for valid routes, invalid routes, wrong methods, and key binding cases.
9. Update API documentation or endpoint usage guides so clients can integrate.

For example, when adding an endpoint to view an order's line items, you might choose `GET /orders/{orderId}/items`. The path variable `orderId` identifies the order; query parameters `page` and `size` control pagination. The Controller calls a query use case, verifies order access permissions, and then returns a View or JSON depending on the client type.

## Conclusion

Routing matches path, HTTP method, and request conditions to determine the handling Controller or handler. In Spring MVC, `DispatcherServlet` coordinates with `HandlerMapping` and `HandlerAdapter` to locate and invoke the matching handler. When routes are clearly structured, parameters are placed in the right locations, routing errors are distinguished from business errors, and access permissions are enforced on the server, an MVC application becomes easier to extend, test, and integrate with clients.
