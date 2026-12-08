# Front Controller Pattern and Centralized Entry Point

In a web application, many requests may need to share common steps such as identifying the user, checking access permissions, logging, selecting the locale, handling errors, and preparing the response. If every page or Controller implements these steps on its own, code easily becomes duplicated and handling across endpoints can become inconsistent.

**Front Controller** is a design pattern that places a centralized entry point in front of specific request-handling features. This entry point receives requests, executes or coordinates shared processing, identifies the appropriate handler, and dispatches the request to that handler. Specialized handlers handle their respective features, while the Front Controller focuses on the shared communication flow.

In the **Model–View–Controller (MVC)** architecture on the web, the Front Controller is typically the gateway of the web layer. It does not replace the Model, the View, or the Controllers handling individual features. Its goal is to unify how requests enter the application and how results are returned, while keeping each feature's responsibilities clear.

## 1. The Problem When Every Page Handles Requests Independently

Imagine a system with features for viewing products, creating orders, viewing profiles, and managing accounts. If each Servlet or endpoint handles the entire intake process on its own, the source code might look like this:

~~~java
public class ProductServlet extends HttpServlet {
    @Override
    protected void doGet(
            HttpServletRequest request,
            HttpServletResponse response
    ) throws IOException {
        // Check login manually.
        // Log and select locale manually.
        // Handle errors manually.
        // Load products and display the page.
    }
}

public class OrderServlet extends HttpServlet {
    @Override
    protected void doPost(
            HttpServletRequest request,
            HttpServletResponse response
    ) throws IOException {
        // Repeat login check.
        // Repeat logging and locale selection.
        // Repeat error handling.
        // Create order and return response.
    }
}
~~~

As the number of endpoints grows, common issues emerge:

- The same authentication or logging steps are written in multiple places.
- Each endpoint handles errors differently.
- Changing a shared rule requires editing many classes.
- It is hard to ensure every request goes through the same security policy.
- The request flow lacks a single observable point to measure timing, attach correlation IDs, or collect diagnostic information.

Front Controller gathers shared intake into one place. Individual handlers remain responsible for their specific features.

## 2. What Is a Front Controller?

A Front Controller is a component sitting in front of the application's handlers that receives requests within its configured scope. Upon receiving a request, it typically performs these steps:

1. Create or retrieve request context such as correlation ID, user information, and locale.
2. Apply shared web-layer processing or coordinate with filters/interceptors.
3. Identify the handler based on path, HTTP method, and routing conditions.
4. Forward the request and prepared data to the handler.
5. Receive the result or error from the handler.
6. Convert the result into a View, JSON, redirect, or HTTP response.

Front Controller is a centralized entry point, not a class that must contain all application business logic. It can delegate to a router, handler mapper, error handler, view resolver, and specialized Controllers.

~~~mermaid
flowchart TD
    B[Browser / API client] --> F[Front Controller]
    F --> C[Context and shared processing]
    C --> R[Handler Mapping / Router]
    R --> H1[Product Controller]
    R --> H2[Order Controller]
    R --> H3[Profile Controller]
    H1 --> M[Model / Use case]
    H2 --> M
    H3 --> M
    M --> H1
    M --> H2
    M --> H3
    H1 --> O[Response / View]
    H2 --> O
    H3 --> O
    O --> F
    F --> B
~~~

The diagram illustrates roles at a high level. In a framework, handler mapping, adapter, and view resolver may be separate components. They do not all have to live inside a single Front Controller class.

## 3. How Front Controller Collaborates with MVC

The three MVC roles retain their distinct meanings:

| Component | Responsibility in a Web Application |
|---|---|
| **Model** | Manages business state and rules; provides data or use case results |
| **View** | Presents data as HTML or an appropriate response format |
| **Feature Controller** | Handles a specific group of endpoints or actions; invokes business logic and prepares response data |
| **Front Controller** | Receives requests centrally, coordinates routing and shared web-layer processing |

For example, a `POST /orders` request can pass through the Front Controller before being routed to `OrderController`. The Front Controller does not calculate order totals or check inventory itself. `OrderController` receives form data and invokes the create order use case; the Model or business service determines whether the order is valid.

The key takeaway is that Front Controller is a pattern for organizing the application's entry point. It can stand in front of many feature Controllers, without making those Controllers disappear.

## 4. Request Flow Through a Front Controller

Suppose a user sends a request to view order details:

1. The browser sends `GET /orders/ORD-1001`.
2. The web server or Servlet container passes the request to the application.
3. Common filters may handle CORS, correlation IDs, rate limiting, or authentication per configuration.
4. The Front Controller receives requests within the application's scope.
5. The Router or Handler Mapping locates the handler matching the path and HTTP method.
6. The handler is invoked; the Controller reads required data and calls the query service.
7. The Model or application service returns the result.
8. The Controller chooses a View or produces a JSON response.
9. The Front Controller or framework coordinates result handling and sends the response back to the client.

~~~mermaid
sequenceDiagram
    actor User as User
    participant Client as Browser
    participant Filter as Filter
    participant Front as Front Controller
    participant Map as Handler Mapping
    participant C as OrderController
    participant M as Model / Service
    participant View as View Renderer

    User->>Client: Open order detail page
    Client->>Filter: GET /orders/ORD-1001
    Filter->>Front: Forward request
    Front->>Front: Create request context
    Front->>Map: Find handler
    Map-->>Front: OrderController.detail
    Front->>C: Invoke handler
    C->>M: getOrderSummary(id)
    M-->>C: OrderSummary
    C-->>Front: View result + data
    Front->>View: Render template
    View-->>Front: HTML
    Front-->>Filter: HTTP response
    Filter-->>Client: HTTP response
    Client-->>User: Display page
~~~

This is a success flow. When no handler is found, the system can return 404; when the HTTP method is unsupported, it can return 405; when the handler throws an error, a shared error handling mechanism can convert the error into an appropriate response.

## 5. Components Commonly Surrounding a Front Controller

In a complete web application, the centralized entry point typically collaborates with several components. Specific names depend on the framework.

### 5.1. Router or Handler Mapping

The Router identifies which handler is responsible for a request. Mapping is usually based on:

- HTTP method such as `GET`, `POST`, `PUT`, `PATCH`, or `DELETE`.
- Path such as `/products/{id}`.
- Content type or `Accept` header when the application supports multiple formats.
- Additional routing conditions supported by the framework.

Do not inspect URL strings ad hoc. The Router should cleanly handle paths, parameters, HTTP methods, and cases where no route matches.

### 5.2. Handler Adapter

A Handler Adapter is a component that knows how to invoke a specific kind of handler. A framework may support multiple handler types; adapters prevent the Front Controller from needing to know invocation details for each type.

### 5.3. Interceptor

An Interceptor can run before or after a handler to handle shared MVC-level concerns, such as timing, attaching extra attributes to the display model, or checking a specific web condition. Interceptors typically have more awareness of the handler than filters do.

### 5.4. Exception Resolver or Error Handler

The error handler translates exceptions into responses. For example:

- Resource not found errors into HTTP 404.
- Validation errors into a form with error messages or HTTP 400.
- Business errors into an appropriate message or HTTP 409.
- Unexpected errors into HTTP 500 with a correlation ID for log lookup.

### 5.5. View Resolver or Response Renderer

For applications returning HTML, the View Resolver locates a template based on the View name. For APIs, the handler can return an object for the framework to serialize into JSON or another format.

### 5.6. Request Context

The Request Context holds data meaningful only for a single request, such as correlation ID, locale, principal information, or verified metadata. Request data must be managed per request lifecycle, never stored in instance variables shared across multiple requests.

## 6. How Front Controller Differs from a Filter

Filters and Front Controllers can both sit on a request's path, but their roles differ.

| Criterion | Servlet Filter | Front Controller |
|---|---|---|
| Position | Wraps the Servlet processing chain | Centralized entry point of the application or MVC layer |
| Purpose | Processes request/response before or after a Servlet | Routes requests to handlers and orchestrates responses |
| Feature awareness | Usually does not need to know the specific Controller | Typically works with routes or handler mappings |
| Examples | CORS, correlation IDs, compression, web-layer authentication | Dispatching `GET /orders/{id}` to `OrderController` |
| Ability to halt flow | Can block the request and return a response directly | Can return errors if no handler is found or dispatch fails |

A request can pass through Filters and then reach the Front Controller. Filters do not replace the Router, and the Front Controller does not need to reimplement every Filter capability.

In Spring MVC, `DispatcherServlet` is a classic example of a Front Controller. It receives mapped requests and coordinates `HandlerMapping`, `HandlerAdapter`, exception handling, and `ViewResolver`. Spring Security usually integrates through a Filter chain before requests reach `DispatcherServlet`.

## 7. Simple Example with Jakarta Servlet

A basic Front Controller can be implemented by mapping one Servlet to a URL region of the application. The example below illustrates the idea; in real projects, use a framework or well-tested router instead of building a complex custom router.

### 7.1. FrontControllerServlet Receives Requests

~~~java
@WebServlet(urlPatterns = "/app/*")
public class FrontControllerServlet extends HttpServlet {
    private Router router;
    private ViewRenderer viewRenderer;

    @Override
    public void init() throws ServletException {
        router = ApplicationConfig.createRouter();
        viewRenderer = ApplicationConfig.createViewRenderer();
    }

    @Override
    protected void doGet(
            HttpServletRequest request,
            HttpServletResponse response
    ) throws ServletException, IOException {
        dispatch(request, response);
    }

    @Override
    protected void doPost(
            HttpServletRequest request,
            HttpServletResponse response
    ) throws ServletException, IOException {
        dispatch(request, response);
    }

    private void dispatch(
            HttpServletRequest request,
            HttpServletResponse response
    ) throws ServletException, IOException {
        String path = request.getPathInfo();
        String method = request.getMethod();

        try {
            RouteMatch match = router.match(method, path);
            if (match == null) {
                response.sendError(HttpServletResponse.SC_NOT_FOUND);
                return;
            }

            HandlerResult result = match.handler().handle(
                    request,
                    match.pathVariables()
            );

            if (!response.isCommitted()) {
                viewRenderer.render(result, request, response);
            }
        } catch (MethodNotAllowedException ex) {
            response.sendError(
                    HttpServletResponse.SC_METHOD_NOT_ALLOWED
            );
        } catch (Exception ex) {
            getServletContext().log(
                    "Unhandled request error",
                    ex
            );
            if (!response.isCommitted()) {
                response.sendError(
                        HttpServletResponse.SC_INTERNAL_SERVER_ERROR
                );
            }
        }
    }
}
~~~

The Servlet is mapped to `/app/*`, so requests in that region pass through the same entry point. `dispatch()` extracts the path and HTTP method, looks up the handler, and passes the result to the renderer.

This snippet is an illustrative skeleton, not a complete router. A production implementation must accurately handle URL context paths, trailing slashes, query strings, encoding, request bodies, content negotiation, `HEAD`/`OPTIONS`, unsupported methods, and already-committed responses. It must also distinguish 404 from 405 and provide an `Allow` header when appropriate.

Servlets are typically instantiated once and handle many concurrent requests. Therefore, fields like `router` and `viewRenderer` should only hold configuration or thread-safe dependencies; never store the request, response, current user, or per-request mutable data in Servlet fields.

### 7.2. Router Maps Requests to Handlers

A simple contract might look like this:

~~~java
public interface RequestHandler {
    HandlerResult handle(
            HttpServletRequest request,
            Map<String, String> pathVariables
    ) throws Exception;
}

public record RouteMatch(
        RequestHandler handler,
        Map<String, String> pathVariables
) {}

public interface Router {
    RouteMatch match(String method, String path);
}
~~~

The Router is only responsible for finding a handler. It should not calculate order totals or query business data itself.

### 7.3. Specialized Handler Processes the Feature

~~~java
public class OrderDetailHandler implements RequestHandler {
    private final OrderQueryService orderQueryService;

    public OrderDetailHandler(OrderQueryService orderQueryService) {
        this.orderQueryService = orderQueryService;
    }

    @Override
    public HandlerResult handle(
            HttpServletRequest request,
            Map<String, String> pathVariables
    ) {
        String orderId = pathVariables.get("id");
        OrderSummary summary = orderQueryService.getSummary(orderId);

        return HandlerResult.view(
                "orders/detail",
                Map.of("order", summary)
        );
    }
}
~~~

The handler focuses on viewing order details. It calls the query service and returns a structured result. If authorization by order owner is needed, that check must be enforced on the server side in accordance with application policy.

### 7.4. Handler Result Has an Explicit Contract

~~~java
public record HandlerResult(
        String viewName,
        Map<String, Object> model,
        int status
) {
    public static HandlerResult view(
            String viewName,
            Map<String, Object> model
    ) {
        return new HandlerResult(viewName, model, 200);
    }
}
~~~

This is just one simple way to represent a View result. Applications with JSON APIs or redirects can use a result type that clearly separates cases, such as a sealed interface with `ViewResult`, `JsonResult`, `RedirectResult`, and `EmptyResult`. An explicit contract tells the renderer how to construct the response without guessing from arbitrary strings.

## 8. Routing and HTTP Method Handling

The Front Controller needs to coordinate with the router to properly honor HTTP method semantics.

| Method | Common Usage | Example |
|---|---|---|
| GET | Read a resource without intending to change state | `GET /products/42` |
| POST | Create a resource or perform an action | `POST /orders` |
| PUT | Replace the entire resource representation per API contract | `PUT /profiles/7` |
| PATCH | Partially update a resource | `PATCH /profiles/7` |
| DELETE | Request deleting a resource | `DELETE /cart/items/12` |

Do not route solely by URL while ignoring the method. For example, `GET /orders` and `POST /orders` usually serve two distinct actions. If a route exists but the method is unsupported, a 405 response is more accurate than 404; the router should know which methods are allowed.

With traditional HTML forms, browsers usually send `GET` or `POST`. Some frameworks support method overrides to express `PUT`/`PATCH`/`DELETE` via hidden fields or headers; if used, configure them carefully and protect against request forgery.

## 9. Centralized Error Handling

The Front Controller is a convenient place to coordinate a unified error handling strategy. However, not every error should be turned into the same 500 page.

| Scenario | Typically Appropriate Response |
|---|---|
| No matching route | `404 Not Found` |
| Route exists but method is unsupported | `405 Method Not Allowed` |
| Malformed request data | `400 Bad Request` or re-render form |
| Unauthenticated | `401 Unauthorized` or redirect to login page depending on app type |
| Authenticated but unauthorized | `403 Forbidden` |
| Conflict with current state | `409 Conflict` |
| Unexpected error | `500 Internal Server Error` |

Business errors should be represented by meaningful results or application exceptions. The web layer maps them to HTTP statuses, error pages, or JSON. Do not return stack traces, SQL queries, or internal details to clients. Logs should include a correlation ID so operations teams can locate the corresponding request.

## 10. Security at the Centralized Entry Point

A Front Controller can help unify some security measures, but merely having a single entry point does not guarantee the application is secure.

### 10.1. Authentication and Authorization

Filters or a security framework can authenticate requests before invoking handlers. However, access permissions can also depend on specific resources. For example, a logged-in user still cannot view another user's order. Resource-level authorization checks must be enforced on the server side at the appropriate layer.

### 10.2. CSRF and CORS

For applications using cookies/sessions for authentication, state-changing requests need CSRF protection per appropriate configuration. CORS controls whether browsers allow other origins to access resources; it does not replace authentication or authorization.

### 10.3. Input Validation

The Front Controller can coordinate request size limits, content type checks, and general rules. Handlers or DTOs still need to validate data according to each feature's specific contract. The Model must protect business invariants.

### 10.4. Do Not Trust Client-Supplied Data

Do not use prices, roles, permissions, or state sent by the client as the source of truth. Obtain identity from the verified authentication context and determine sensitive values on the server side.

### 10.5. Static Resources

Not every CSS, JavaScript, image, or font file needs to pass through the Front Controller. Static resources are usually served directly by a web server, CDN, or static resource handler to avoid unnecessary routing and processing overhead. Configure explicit static URL paths so required policies are not accidentally bypassed or static files routed into business routers.

## 11. What Should Not Be Pushed into the Front Controller

A centralized entry point easily turns into a bloated class if every responsibility is placed inside it.

Do not let the Front Controller:

- Contain pricing formulas, discount policies, or state transition rules.
- Hold a long `if/else` chain for every URL and feature.
- Directly query or update database tables.
- Generate HTML for individual pages or know specific template structures.
- Hold user or request data in shared fields.
- Become the sole location for all authentication and resource-level authorization logic.

Delegate to the Router, handler mapping, filters, interceptors, exception handlers, specialized Controllers, and business services. The Front Controller should clarify the shared flow, not absorb the responsibilities of those components.

## 12. Benefits and Costs of the Front Controller Pattern

| Benefit | Cost or Trade-off |
|---|---|
| Provides a centralized observation point for requests | The entry point becomes a critical component that must run reliably |
| Reduces duplication of shared processing steps | Requires designing extension and handler registration mechanisms |
| Consistent routing and error handling | The router or route configuration can become complex |
| Easy integration of logging, tracing, locale, and context | Excessive shared processing can add latency to every request |
| Feature Controllers stay focused on use cases | Requires understanding the ordering of Filters, Interceptors, handlers, and renderers |

Front Controller fits well when an application has many endpoints sharing an intake mechanism and needing centralized route management. For a tiny application with only a few simple pages, a custom dispatch layer may not justify its cost. Modern web frameworks usually provide this pattern out of the box, so there is no need to rebuild it if built-in mechanisms meet requirements.

## 13. Spring MVC: DispatcherServlet as Front Controller

In Spring MVC, `DispatcherServlet` is the framework's Front Controller. Requests are mapped to this servlet, and the framework coordinates the following components:

1. `HandlerMapping` finds the matching handler.
2. `HandlerAdapter` invokes the handler according to its supported type.
3. The Controller processes the feature and returns a result.
4. `HandlerExceptionResolver` can handle thrown exceptions.
5. `ViewResolver` finds a View if the handler returns a View name.
6. The View is rendered into a response; for REST controllers, data can be serialized directly to JSON.

A simple Spring MVC Controller:

~~~java
@Controller
@RequestMapping("/products")
public class ProductController {
    private final ProductQueryService productQueryService;

    public ProductController(ProductQueryService productQueryService) {
        this.productQueryService = productQueryService;
    }

    @GetMapping("/{id}")
    public String detail(
            @PathVariable String id,
            Model model
    ) {
        ProductViewData product = productQueryService.getDetail(id);
        model.addAttribute("product", product);
        return "products/detail";
    }
}
~~~

The Controller does not need to read sockets or manually locate templates. `DispatcherServlet` and Spring MVC components coordinate the infrastructure steps; the Controller focuses on viewing a product.

For an API, you can use:

~~~java
@RestController
@RequestMapping("/api/products")
public class ProductApiController {
    private final ProductQueryService productQueryService;

    public ProductApiController(ProductQueryService productQueryService) {
        this.productQueryService = productQueryService;
    }

    @GetMapping("/{id}")
    public ProductViewData detail(@PathVariable String id) {
        return productQueryService.getDetail(id);
    }
}
~~~

The same Front Controller can serve both Controllers returning HTML and Controllers returning API data. The difference lies in the handler's response contract and data conversion mechanism.

## 14. Testing the Front Controller and Routing

Tests should cover the shared entry point and specialized handlers at appropriate scopes.

### Routing Tests

- Valid paths and methods map to the right handler.
- Non-existent routes return 404.
- Unsupported methods return 405 and the list of allowed methods when needed.
- Path variables are decoded and passed to the handler properly.
- Specific routes and general routes do not conflict unexpectedly.

### Shared Processing Tests

- Correlation IDs are generated and propagated to logs.
- Locale or request context is initialized properly.
- Exceptions map to appropriate responses.
- Filters or interceptors execute in the configured order.
- Requests rejected by security policies do not proceed to the handler.

### Feature Controller Tests

- The Controller translates request data into the appropriate command or query.
- Business services are called with accurate data.
- Results translate into Views, JSON, or redirects per contract.
- Business errors produce appropriate responses without leaking internal details.

### Integration Tests

Test requests passing through the entire chain of Filters, Front Controller, handler mapping, Controller, Model, and renderer. These tests catch URL configuration mistakes, filter ordering issues, content negotiation bugs, and response handling problems that isolated unit tests may miss.

## 15. Checklist When Designing a Front Controller

- [ ] There is a clear entry point for requests within the application's scope.
- [ ] The Front Controller delegates routing to a Router or Handler Mapping.
- [ ] Specialized handlers process individual features.
- [ ] The Front Controller contains no business rules or feature-specific data queries.
- [ ] Filters, Interceptors, and the Front Controller have distinct responsibilities.
- [ ] HTTP methods and 404/405 cases are explicitly handled.
- [ ] Errors are mapped consistently without exposing internal details.
- [ ] Authentication, authorization, CSRF, and request limits are configured in the right places.
- [ ] Static resources have an appropriate serving path.
- [ ] Per-request state is not stored in shared Servlet fields.
- [ ] Tests cover routes, shared processing, handlers, and integration flows.

## Conclusion

Front Controller establishes a centralized entry point to unify routing, shared processing, and request responses in a web MVC application. It collaborates with Routers, Filters, Interceptors, feature Controllers, error handlers, and View Resolvers; each component retains its own responsibility. This pattern reduces duplicated code and makes request flows observable, though care is needed to prevent the entry point from becoming a monolithic Controller. In Spring MVC, `DispatcherServlet` is a practical implementation of Front Controller: the framework handles infrastructure orchestration, specialized Controllers handle use cases, and the Model holds business rules.
