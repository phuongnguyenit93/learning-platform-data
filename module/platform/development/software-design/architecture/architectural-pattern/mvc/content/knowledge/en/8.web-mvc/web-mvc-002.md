# HTTP Request and Response Lifecycle

## 1. Overview of the HTTP Lifecycle in Web MVC

In a Web MVC application, the browser sends an **HTTP request** asking the server to read data or perform an operation. The application receives the request, identifies the appropriate Controller, processes business logic through the Model or application services, and generates an **HTTP response** returned to the client.

This lifecycle connects the three MVC components to the web protocol:

- **Controller** is the entry point for requests, translating protocol data into application calls and choosing how to respond.
- **Model** or business layer handles application data and rules.
- **View** presents the result as HTML. For APIs, the Controller can return JSON or another format instead of an HTML template.

A request does not necessarily always follow the exact same set of steps. A request may be rejected at the security layer, fail to match a route, fail during data binding, or throw an exception while business logic runs. Therefore, Web MVC design must account for both the happy path and early termination points.

## 2. What Does an HTTP Request Consist Of?

HTTP is a request/response exchange protocol. A request typically has the following parts:

| Part | Meaning | Example |
|---|---|---|
| Method | Intended operation on the resource | `GET`, `POST`, `PUT`, `PATCH`, `DELETE` |
| Request target | Path and query string | `/products?keyword=book&page=2` |
| Headers | Metadata about content, client, authentication, and request conditions | `Accept`, `Content-Type`, `Authorization`, `Cookie` |
| Body | Payload sent when needed | JSON, form fields, file upload |

Example of an HTTP request:

```http
POST /orders/42/cancel HTTP/1.1
Host: shop.example.test
Content-Type: application/x-www-form-urlencoded
Accept: text/html
Cookie: SESSION=...

reason=Changed+my+mind
```

The request above asks to cancel order number `42`, sends the reason as a form, and indicates that the client expects to receive HTML. The cookie may carry a login session identifier; the server uses that identifier to look up stored session state.

### 2.1. Methods and Semantics

The HTTP method expresses the client's intent:

- `GET` retrieves a representation of a resource and is designed to be safe, requiring no business state change.
- `POST` submits data for processing, creating a resource, or performing an action.
- `PUT` typically replaces the entire representation of a resource at the target URI and has idempotent semantics.
- `PATCH` applies partial modifications according to a format defined by the API.
- `DELETE` requests deleting a resource; this method also has idempotent semantics in HTTP even though responses across calls may differ.

Do not use `GET` for state-changing actions such as payment, order cancellation, or account deletion. Browsers, proxies, or crawlers may automatically access GET URLs, triggering unintended operations.

### 2.2. Headers and Content Negotiation

Headers tell the server how to interpret the request and how the client wants to receive the response:

- `Content-Type` describes the format of the request body, such as `application/json` or `application/x-www-form-urlencoded`.
- `Accept` describes which response formats the client accepts, such as `text/html` or `application/json`.
- `Authorization` carries authentication credentials according to the mechanism supported by the application.
- `Cookie` sends cookies previously stored by the browser for the matching origin.
- `If-None-Match` or `If-Modified-Since` enables conditional requests to reuse caches.

When supporting multiple client types, an application can select HTML or JSON via separate routes, or use content negotiation. Response contracts must be explicit so a client does not mistakenly receive an HTML error page when expecting JSON.

## 3. What Does an HTTP Response Consist Of?

A response is the message the server sends back to the client. It typically consists of:

| Part | Meaning | Example |
|---|---|---|
| Status code | Processing outcome at the HTTP level | `200 OK`, `201 Created`, `302 Found`, `400 Bad Request`, `404 Not Found`, `500 Internal Server Error` |
| Headers | Metadata about the response and caching | `Content-Type`, `Location`, `Cache-Control`, `Set-Cookie` |
| Body | Returned content if present | HTML, JSON, file, or error content |

Example of an HTML response:

```http
HTTP/1.1 200 OK
Content-Type: text/html; charset=UTF-8
Cache-Control: no-store

<!doctype html>
<html lang="en">
  <head><title>Order Details</title></head>
  <body><h1>Order #42</h1></body>
</html>
```

Example of an API response:

```http
HTTP/1.1 201 Created
Content-Type: application/json
Location: /api/orders/43

{"id":43,"status":"PENDING"}
```

The status code and headers are part of the HTTP contract. Clients should rely on them to decide the next step rather than only inspecting the body content.

## 4. Steps from Browser to Controller

In a Spring MVC implementation on the Servlet stack, a request typically passes through the following layers. Exact names and ordering may differ in other frameworks or deployment architectures.

```mermaid
flowchart TD
    A[Browser / HTTP client] --> B[DNS, TCP connection, and TLS]
    B --> C[Reverse proxy / Web server]
    C --> D[Servlet container]
    D --> E[Servlet Filters]
    E --> F[DispatcherServlet]
    F --> G[HandlerMapping selects handler]
    G --> H[HandlerInterceptor]
    H --> I[Argument Resolver and Data Binding]
    I --> J[Controller]
    J --> K[Application Service / Model]
    K --> J
    J --> L[View or Response Body]
    L --> M[HTTP response]
    M --> A
```

### 4.1. Client Establishes Connection and Sends Request

The browser resolves the domain name, establishes a connection to the server, and negotiates TLS if using HTTPS. In real-world environments, a request may pass through a CDN, load balancer, reverse proxy, or API gateway before reaching the application.

Infrastructure layers may handle TLS termination, request size limits, rate limiting, compression, header forwarding, or routing to an application instance. The application must be configured to trust proxies accurately; it should not blindly trust arbitrary `X-Forwarded-*` headers from clients.

### 4.2. Servlet Container and Filters

A servlet container such as Tomcat receives the request and forwards it to the appropriate servlet. In Spring MVC, `DispatcherServlet` is the front controller that receives requests and dispatches them to handlers.

Before `DispatcherServlet`, servlet filters can handle cross-cutting concerns such as:

- Authentication and security context integration.
- CORS and header validation.
- CSRF protection under the appropriate security configuration.
- Logging, correlation IDs, and tracing.
- Response compression or request limits.

Filters operate at the Servlet API level and can wrap both requests and responses. A security filter can block a request before the Controller is ever invoked.

### 4.3. DispatcherServlet Selects the Controller

`DispatcherServlet` receives the request and uses `HandlerMapping` instances to find the matching handler based on route, HTTP method, header conditions, and other mapping configurations.

For example:

```java
@Controller
@RequestMapping("/products")
public class ProductController {

    @GetMapping("/{id}")
    public String detail(@PathVariable long id, Model model) {
        // Prepare data and select View
        return "products/detail";
    }
}
```

A `GET /products/42` request can be mapped to the `detail` method. If no matching handler exists, the application usually returns `404 Not Found` or a configured fallback response.

### 4.4. Interceptors and Argument Preparation

Spring MVC can invoke `HandlerInterceptor` around handler execution. Interceptors are typically suitable for logging, timing, or checking common conditions at the MVC layer. Critical security controls should reside in Spring Security or an authoritative authorization layer rather than relying on ad-hoc interceptors to protect business logic.

`HandlerMethodArgumentResolver`s, message converters, and data binders help convert request data into Controller method parameters:

- `@PathVariable` reads values from the path.
- `@RequestParam` reads query parameters or form parameters.
- `@RequestHeader` reads headers.
- `@CookieValue` reads cookies.
- `@ModelAttribute` binds form data into an object.
- `@RequestBody` uses a message converter to read the body, usually JSON, into a Java object.

If type conversion or binding fails, the Controller may not be called; the framework routes the error to the appropriate error handling mechanism.

## 5. Controller Invokes the Model or Application Service

After the request is bound, the Controller performs validation at the input boundary and then invokes business logic. For simple operations, the Controller might invoke Model behavior. For use cases involving multiple steps or components, the Controller usually invokes an Application Service.

Example of creating a product:

```java
public record CreateProductRequest(
        @NotBlank @Size(max = 120) String name,
        @NotNull @PositiveOrZero BigDecimal price) {}

@Controller
@RequestMapping("/products")
public class ProductController {
    private final ProductApplicationService productService;

    public ProductController(ProductApplicationService productService) {
        this.productService = productService;
    }

    @PostMapping
    public String create(
            @Valid @ModelAttribute("form") CreateProductRequest form,
            BindingResult errors,
            RedirectAttributes redirectAttributes) {
        if (errors.hasErrors()) {
            return "products/new";
        }

        long id = productService.create(form.name(), form.price());
        redirectAttributes.addFlashAttribute("message", "Product created.");
        return "redirect:/products/" + id;
    }
}
```

In this example:

1. Spring binds form fields into `CreateProductRequest`.
2. `@Valid` triggers validation based on declared annotations.
3. `BindingResult` holds errors so the Controller can return the form when data is invalid.
4. When valid, the Controller invokes `ProductApplicationService`.
5. The application service applies business rules and persists the product.
6. The Controller redirects to the detail page upon success.

Browser-side validation can improve user experience, but it never replaces server-side validation. The Domain Model or business service still needs to protect invariants such as unique names or valid price rules across every invocation path.

## 6. Generating an HTML Response: View Resolution and Rendering

When the Controller returns a View name or `ModelAndView`, Spring MVC can use a `ViewResolver` to locate the matching template. The framework passes data in the Model to the View; the View engine combines that data with the template to produce HTML.

```mermaid
flowchart LR
    A[Controller returns View name + Model] --> B[ViewResolver]
    B --> C[Template Engine]
    C --> D[HTML]
    D --> E[HTTP response]
```

Controller example:

```java
@GetMapping("/{id}")
public String detail(@PathVariable long id, Model model) {
    ProductDetailPage page = productQueryService.getDetail(id);
    model.addAttribute("page", page);
    return "products/detail";
}
```

The string `products/detail` is a logical view name. Application configuration determines the corresponding template file. The View should only receive data prepared for presentation, not query repositories directly or execute business rules.

After rendering, the response usually has `Content-Type: text/html; charset=UTF-8`. The servlet container writes the response to the client. Once the response has been committed, changing the status or headers afterward is no longer possible.

## 7. Generating a JSON Response: REST Controller

For APIs, the Controller can return Java objects for the framework to serialize into JSON via an `HttpMessageConverter` such as Jackson.

```java
public record ProductResponse(
        long id,
        String name,
        BigDecimal price) {}

@RestController
@RequestMapping("/api/products")
public class ProductApiController {
    private final ProductQueryService queryService;

    public ProductApiController(ProductQueryService queryService) {
        this.queryService = queryService;
    }

    @GetMapping("/{id}")
    public ResponseEntity<ProductResponse> detail(@PathVariable long id) {
        ProductResponse response = queryService.getResponse(id);
        return ResponseEntity.ok(response);
    }
}
```

`@RestController` combines `@Controller` and `@ResponseBody`, so the return value is written directly to the response body instead of being interpreted as a template name. `ResponseEntity` can be used to control status, headers, and body.

HTML Controllers and REST Controllers can invoke the same Application Service or query service. They differ only in the adapter and how the response is represented.

## 8. Status Codes and Common Response Types

Status codes describe the outcome at the HTTP level. Common groups include:

| Group / Code | Meaning | Common Scenarios |
|---|---|---|
| `2xx` | Request processed successfully | `200 OK`, `201 Created`, `202 Accepted`, `204 No Content` |
| `3xx` | Client needs to redirect or use cache | `301`, `302`, `303`, `304`, `307`, `308` |
| `400` | Invalid request | Malformed body or input data failing the contract |
| `401` | Missing or invalid authentication | Login session expired |
| `403` | Authenticated but not permitted | User lacks permission for the action |
| `404` | Resource or route not found | ID does not exist |
| `409` | Conflict with current state | Order already shipped and cannot be canceled |
| `422` | Request content syntactically valid but semantically unprocessable | Data fails API-defined semantic rules |
| `500` | Unexpected server error | Programming bug or abnormal system state |
| `503` | Service temporarily unavailable | Overload or dependency under maintenance |

Do not pick status codes arbitrarily. Base them on HTTP semantics and the application's contract. For APIs, define a stable error structure; for HTML, render an error page or redirect with an appropriate notice.

## 9. Post/Redirect/Get and Form Handling

For HTML forms that modify data, the **Post/Redirect/Get (PRG)** pattern is commonly used:

1. The browser sends a POST to perform the action.
2. The server processes the request and saves the result.
3. The server returns a redirect, typically `303 See Other` or an appropriate redirect mechanism.
4. The browser sends a GET to the result page.

PRG ensures that when the user refreshes the result page, the browser reloads the GET rather than resubmitting the POST just executed. It reduces duplicate submissions from normal refreshes, though it does not replace idempotency or duplicate controls for critical business operations.

Example:

```java
@PostMapping
public String create(@Valid @ModelAttribute("form") CreateProductRequest form,
                     BindingResult errors,
                     RedirectAttributes attributes) {
    if (errors.hasErrors()) {
        return "products/new";
    }

    long id = productService.create(form.name(), form.price());
    attributes.addFlashAttribute("message", "Product created.");
    return "redirect:/products/" + id;
}
```

Flash attributes are retained for the next request to display a one-time message. When validation fails, the Controller usually returns the View immediately to preserve entered data and display field-level errors.

Note: the `redirect:` prefix in Spring MVC indicates a redirect; the exact status code depends on `RedirectView` configuration and framework version. If the contract explicitly requires `303 See Other`, configure that status explicitly rather than assuming every redirect automatically returns `303`.

## 10. Sessions, Cookies, and HTTP Statelessness

HTTP is designed around a stateless model: each request can be handled independently and the protocol does not automatically remember previous requests. Nevertheless, web applications often need to maintain login state, shopping carts, or user preferences across requests.

A common approach is to use sessions:

1. The server creates a session and stores session state server-side.
2. The server sends a cookie containing the session identifier to the browser via `Set-Cookie`.
3. The browser sends that cookie in matching subsequent requests.
4. The server looks up the session to restore user context.

Session cookies should be configured with `Secure`, `HttpOnly`, and `SameSite` appropriate to the application flow. `Secure` requires transmission over HTTPS; `HttpOnly` prevents JavaScript from reading the cookie; `SameSite` helps reduce certain cross-site cookie-sending risks but does not fully replace CSRF protection.

Sessions do not make HTTP stateful at the protocol level; they are an application mechanism using an identifier to link multiple requests. If using tokens instead of session cookies, you must define where tokens are stored, their lifecycle, revocation, and how to protect them from leaks.

## 11. Security in the Request/Response Lifecycle

Different layers can enforce security controls, but no single layer replaces necessary business checks:

- **HTTPS:** protects confidentiality and integrity of data in transit.
- **Authentication:** identifies who sent the request.
- **Authorization:** checks whether that identity has permission on the specific resource and action.
- **CSRF protection:** protects state-changing requests when using automatically sent credentials like cookies.
- **Input validation:** checks types, sizes, formats, and input constraints.
- **Output encoding:** contextually escapes dynamic data to reduce XSS risk.
- **Security headers:** configures appropriate headers such as Content-Security-Policy, X-Content-Type-Options, and Referrer-Policy.
- **Rate limiting and body limits:** reduces abuse of endpoints or overly large requests.
- **Error handling:** never exposes stack traces, connection details, or sensitive data.

In particular, do not treat hiding a button in the View as authorization. Clients can send requests directly; the Controller, security layer, or Application Service must enforce permissions on the server side.

## 12. Caching and Conditional Responses

Not every response needs to be regenerated from scratch. HTTP supports caching to reduce load and improve speed:

- `Cache-Control` specifies whether a response can be cached and for how long.
- `ETag` provides a validator for a specific version of a representation.
- `Last-Modified` indicates when the content was last updated.
- `If-None-Match` and `If-Modified-Since` allow clients to ask whether content has changed.
- `304 Not Modified` tells the client it can reuse its existing cached copy.

For example, a public catalog page may be cached briefly. Pages containing personal data or account information require stricter cache policies, typically `private` or `no-store` depending on requirements. Do not enable public caching on responses containing private data just because they were generated by an HTML View.

## 13. Exception Handling in Spring MVC

Exceptions can occur during data binding, Controller execution, business logic, or View rendering. Spring MVC provides the `HandlerExceptionResolver` mechanism; applications can also use `@ControllerAdvice` and `@ExceptionHandler` for centralized error mapping.

Example:

```java
@ControllerAdvice
public class WebExceptionHandler {

    @ExceptionHandler(ProductNotFoundException.class)
    public ResponseEntity<ProblemDetail> handleNotFound(
            ProductNotFoundException exception) {
        ProblemDetail problem = ProblemDetail.forStatusAndDetail(
                HttpStatus.NOT_FOUND,
                "Product not found.");
        problem.setTitle("Resource not found");
        return ResponseEntity.status(HttpStatus.NOT_FOUND).body(problem);
    }
}
```

In HTML applications, handlers can return an error page name or `ModelAndView`; in APIs, they can return Problem Details or an error DTO. Keep client-facing messages safe while logging details server-side with a correlation ID for investigation.

Not every exception should be mapped to the same status. Validation errors, business rejections, missing permissions, missing resources, and infrastructure failures carry different semantics.

## 14. Early Termination Points for a Request

A request can terminate before the Controller finishes:

| Point of Origin | Example | Common Response |
|---|---|---|
| Reverse proxy / gateway | Request too large, rate limit, upstream unavailable | `413`, `429`, `502`, `503` |
| Security filter | Unauthenticated or invalid CSRF token | `401`, login redirect, or `403` per configuration |
| Handler mapping | No matching route | `404` |
| Method mapping | Route exists but HTTP method is unsupported | `405 Method Not Allowed` |
| Data binding | Data type cannot be converted | `400` or validation error page per application |
| Application Service / Model | Business rejection or resource not found | `409`, `422`, `404`, or contracted status |
| Infrastructure | Database or external service failure | `500`, `502`, `503`, or appropriate response |
| View rendering | Template error or invalid render data | Typically a server error if response is uncommitted |

Once the response is committed, the application may no longer be able to change the status code or replace the body with a different error page. Therefore, error handling should happen before writing the response whenever possible; logs must record errors that occur while streaming a response.

## 15. Testing the HTTP Lifecycle

Web MVC tests should verify inputs, dispatching, and responses:

| Scope | What to Test | Tools or Approach |
|---|---|---|
| Routing | Routes, methods, and path variables map accurately | Spring MockMvc / WebMvcTest |
| Binding | Query, form, JSON, and headers are read accurately | MockMvc with sample requests |
| Validation | Invalid data does not invoke business logic and errors return properly | Controller tests |
| Security | Authentication, authorization, CSRF, and CORS per configuration | Spring Security test support |
| Application Service | Use case success, rejection, and dependency failures | Unit tests and integration tests |
| View rendering | Templates, data, empty states, and errors display properly | View/template tests |
| HTTP response | Status, headers, content type, redirects, and body are correct | MockMvc or API integration tests |
| End-to-end | Browser completes user flow from request to response | Browser tests |

A basic test suite for product creation should include: GET form returns `200`; POST valid data creates the product and redirects; POST invalid data returns the form with errors; unauthenticated users are asked to authenticate; and unexpected errors do not leak stack traces.

## 16. Conclusion

The HTTP lifecycle in Web MVC begins when the client sends a request and ends when the server sends a response. The request flows through web infrastructure, filters, and the router; the Controller receives bound data and invokes the Model or application service; the result is rendered as HTML or serialized as JSON. Security layers, error handling, sessions, and caching influence the flow at various points.

Understanding methods, headers, bodies, status codes, View Resolution, response serialization, and early termination points helps design Controllers with clear responsibilities. Combined with server-side validation, authorization, CSRF, output encoding, consistent error handling, and HTTP contract testing, a Web MVC application achieves a more predictable and reliable interaction flow.
