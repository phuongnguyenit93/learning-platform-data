# Distinguishing HTML-Returning Applications and Data-Returning Applications in the Same Platform

A web platform can serve both users interacting with HTML pages and clients needing structured data such as JSON. For instance, the same order management system can return a detail page to a browser while providing an API for a mobile app or a JavaScript UI to fetch order information. The two response types differ in form, yet they can share the same business Model, application services, repositories, transactions, and security policies.

In MVC, the Controller receives requests and selects how to respond. For HTML flows, the Controller prepares a View Model and selects a template for the server to render into HTML. For data flows, the Controller invokes the same use case but returns a DTO for the framework to serialize into JSON or another published API format. Separating the two flows at the web boundary prevents mixing markup, serialization, and business rules into a single class.

## 1. Two Response Styles in the Same Application

### 1.1. HTML-Returning Applications

An HTML flow typically serves browsers in a request/response model:

1. The browser sends a request to the page URL.
2. The Controller calls an application service or query service.
3. Data is mapped to a View Model suited to the screen.
4. The Controller places the View Model into Spring MVC's Model and selects a template name.
5. The view resolver and template engine render HTML.
6. The server returns a response with `Content-Type: text/html`.

The browser receives a complete document, then loads CSS, JavaScript, images, and related resources. When submitting forms, applications typically use Post/Redirect/Get to avoid re-submitting operations when users refresh.

### 1.2. Data-Returning Applications

An API flow returns structured data rather than a UI page:

1. The client sends a request to an API endpoint.
2. The Controller calls an application service or query service.
3. The result is mapped into a DTO belonging to the API contract.
4. The framework serializes the DTO into JSON or a supported format.
5. The server returns status, headers, and body per the API contract.

The client can be an SPA, a mobile app, a partner system, or another service. The client decides how to present the data.

### 1.3. Same Platform, Two Presentation Adapters

```mermaid
flowchart TD
    H[Browser HTML request] --> HC[Page Controller]
    J[SPA / Mobile / API client] --> AC[API Controller]
    HC --> S[Shared Application Service]
    AC --> S
    S --> D[Domain Model]
    S --> R[Repository]
    R --> DB[(Database)]
    S --> VM[HTML View Model]
    S --> DTO[API DTO]
    VM --> T[Template Engine]
    T --> HR[HTML response]
    DTO --> JS[JSON serializer]
    JS --> JR[JSON response]
```

Page Controller and API Controller are two adapters on the same platform. They can share use cases while maintaining different output contracts. HTML needs data for layout, labels, display state, and navigation; APIs need stable fields meaningful to clients and independent of templates.

## 2. Distinguishing View-Returning Controllers and Body-Returning Controllers

In Spring MVC, annotations and return types tell the framework whether to render a View or write data into the response body.

| Syntax | Typical Meaning | Outcome |
|---|---|---|
| `@Controller` returning `String` | Logical View name | View resolver locates template and renders |
| `@Controller` returning `ModelAndView` | View along with Model data | Renders selected View with corresponding Model |
| `@Controller` with `@ResponseBody` | Return value is the response body | HttpMessageConverter serializes data |
| `@RestController` | Combines `@Controller` and `@ResponseBody` | Return value is written to the body |
| `ResponseEntity<T>` | Body with explicit status and headers | Explicitly controlled HTTP response |

A common mistake is using `@RestController` and returning `"orders/detail"` expecting a template to render. Because `@RestController` includes `@ResponseBody`, that string is written directly to the response body instead of being treated as a View name. Conversely, a `@Controller` returning a DTO without `@ResponseBody` may cause Spring to interpret the DTO as a View name or fail View resolution.

### 2.1. Controller Returning HTML

```java
@Controller
@RequestMapping("/orders")
public class OrderPageController {
    private final OrderQueryService orders;

    public OrderPageController(OrderQueryService orders) {
        this.orders = orders;
    }

    @GetMapping("/{orderId}")
    public String detail(
            @PathVariable long orderId,
            Model model) {

        OrderPageViewModel page = orders.getPage(orderId);
        model.addAttribute("order", page);
        return "orders/detail";
    }
}
```

The method returns the logical View name `orders/detail`. `Model` in the Spring MVC signature is where attributes are passed to the template; it is not a Domain Model holding business rules. `OrderPageViewModel` should contain only the data needed to present the page.

### 2.2. Controller Returning JSON

```java
@RestController
@RequestMapping("/api/orders")
public class OrderApiController {
    private final OrderQueryService orders;

    public OrderApiController(OrderQueryService orders) {
        this.orders = orders;
    }

    @GetMapping("/{orderId}")
    public OrderResponse detail(@PathVariable long orderId) {
        return orders.getResponse(orderId);
    }
}
```

With `@RestController`, Spring writes the returned object to the response body using an appropriate `HttpMessageConverter`—commonly Jackson for JSON serialization in standard Spring Boot setups. `OrderResponse` is an API DTO and should not use an ORM entity directly by default.

### 2.3. When Status and Headers Need Control

APIs often need to return explicit statuses and headers. `ResponseEntity` can be used:

```java
@PostMapping
public ResponseEntity<OrderResponse> create(
        @Valid @RequestBody CreateOrderRequest request) {

    OrderResponse created = orders.create(toCommand(request));
    URI location = URI.create("/api/orders/" + created.id());

    return ResponseEntity.created(location).body(created);
}
```

This example illustrates a resource-creation endpoint: the response is typically `201 Created`, with a `Location` header pointing to the newly created resource and a body containing the representation if the contract requires it. For operations without a body, `204 No Content` can be returned where appropriate.

## 3. Two Ways to Organize URLs

There are two common options: using separate paths for the API, or using content negotiation so the same resource can return multiple representations.

### 3.1. Separating HTML and API Routes

Example:

| Purpose | URL | Representation |
|---|---|---|
| Order detail page | `GET /orders/42` | HTML |
| Fetch order data | `GET /api/orders/42` | JSON |
| Create order via form | `POST /orders` | Form data, then redirect |
| Create order via API | `POST /api/orders` | JSON request/response |

Advantages of separate routes:

- Easy to read and recognize whether an endpoint is for users or data clients.
- Allows separate error handlers, cache policies, and API documentation.
- Reduces dependence on how clients send `Accept`.
- Easier to observe HTML and API traffic separately by route template.

The trade-off is additional endpoints and potential duplication of some request/response mapping. Do not duplicate business logic; both Controllers should call the same application service.

### 3.2. Using Content Negotiation

HTTP allows clients to state their desired representation via the `Accept` header. For example:

```http
GET /orders/42 HTTP/1.1
Accept: text/html
```

or:

```http
GET /orders/42 HTTP/1.1
Accept: application/json
```

Spring MVC can select handlers based on `produces` conditions. Two Controllers can share a path while declaring different representations:

```java
@Controller
@RequestMapping("/orders")
class OrderHtmlController {
    @GetMapping(value = "/{id}", produces = MediaType.TEXT_HTML_VALUE)
    String detail(@PathVariable long id, Model model) {
        model.addAttribute("order", orderQueries.getPage(id));
        return "orders/detail";
    }
}

@RestController
@RequestMapping("/orders")
class OrderJsonController {
    @GetMapping(value = "/{id}", produces = MediaType.APPLICATION_JSON_VALUE)
    OrderResponse detail(@PathVariable long id) {
        return orderQueries.getResponse(id);
    }
}
```

When a request carries `Accept: text/html`, the HTML handler matches; when `Accept: application/json`, the JSON handler matches. This approach requires testing mappings and ensuring request conditions are unambiguous. If the client does not accept any representation the server supports, the server may return `406 Not Acceptable`.

### 3.3. Choosing Separate Routes vs. Content Negotiation?

| Criterion | Separate Routes | Content Negotiation |
|---|---|---|
| Identifiability | URL indicates endpoint type | Client must send proper `Accept` |
| Docs and tooling | Usually simpler for APIs | Must clearly document multiple representations |
| Caching | Cache keys by URL are easy to distinguish | Must consider `Vary: Accept` |
| Sharing resources | Separate routes can still share use cases | Single URI has multiple representations |
| Mapping complexity | Fewer selection conditions | Needs `produces` config and negotiation tests |

For platforms with public APIs or diverse clients, `/api/...` routes are usually clearer and easier to operate. Content negotiation fits when the exact same URI genuinely represents one resource and its representations have matching semantics. Avoid using arbitrary query parameters or file extensions as substitutes for an undefined negotiation policy.

## 4. Sharing Business Logic, Separating Output Contracts

HTML and JSON can use the same application service while typically needing two distinct View Models/DTOs.

Example:

```java
public record OrderPageViewModel(
    String orderNumber,
    String customerDisplayName,
    String statusLabel,
    String formattedTotal,
    boolean showCancelButton
) {}

public record OrderResponse(
    long id,
    String orderNumber,
    OrderStatus status,
    MoneyResponse total
) {}

public record MoneyResponse(
    BigDecimal amount,
    String currency
) {}
```

`OrderPageViewModel` serves presentation: translated status labels, formatted currency, and action-display flags. `OrderResponse` serves the API contract: stable status codes, numeric money values, and structured currency. Do not make an API depend on localized label strings or formatting tied to a single template.

### 4.1. Do Not Return ORM Entities Directly

Entities may contain lazy relationships, internal fields, audit data, or persistence structures. Serializing entities directly can cause:

- Circular references and serialization errors.
- Unexpected lazy queries.
- Exposure of fields outside the API contract.
- Breaking client contracts whenever schema or ORM mapping changes.

Map to explicit DTOs. Nor should a View Model be an entity; it may hold formatted fields, display copy, or page-specific state.

### 4.2. Do Not Put Business Logic into Controllers or Serializers

Controllers only coordinate. Price calculations, cancellation permission checks, state transition decisions, or invariant enforcement belong in application services and the Model. Serializers only transform DTOs into wire format; they should not call repositories or make business decisions.

### 4.3. Avoid Duplicating Use Cases Between HTML and API

If HTML and API Controllers separately implement permission checks, order updates, and notifications, the two flows can drift after a change. Have both invoke the same use case—for example, `CancelOrderService`—and let each adapter map the result to an HTML redirect or an API response.

## 5. GET, POST, and How Responses Are Returned

The two response styles usually handle post-mutation responses differently.

### 5.1. HTML Forms and Post/Redirect/Get

After receiving a valid form, an HTML Controller typically calls the use case and redirects to a result page:

```java
@Controller
@RequestMapping("/orders")
class OrderFormController {
    private final CreateOrderService createOrders;

    @PostMapping
    String create(
            @Valid @ModelAttribute("form") CreateOrderForm form,
            BindingResult errors,
            RedirectAttributes redirect) {

        if (errors.hasErrors()) {
            return "orders/new";
        }

        long id = createOrders.execute(toCommand(form));
        redirect.addFlashAttribute("notice", "Order has been created.");
        return "redirect:/orders/" + id;
    }
}
```

If validation fails, the Controller re-renders the form with errors and appropriate data. If successful, the redirect ensures the next request is a GET, preventing browser refreshes from re-sending the initial POST. Never place sensitive data in flash attributes or URLs.

### 5.2. APIs Returning Status and Representation

APIs usually return the result immediately in the response body:

```java
@RestController
@RequestMapping("/api/orders")
class OrderCommandController {
    private final CreateOrderService createOrders;

    @PostMapping
    ResponseEntity<OrderResponse> create(
            @Valid @RequestBody CreateOrderRequest request) {

        OrderResponse created = createOrders.execute(toCommand(request));
        return ResponseEntity
            .created(URI.create("/api/orders/" + created.id()))
            .body(created);
    }
}
```

The API client decides how to update its UI or navigate. For asynchronous operations, the response may be `202 Accepted` with a status URL or operation ID per contract. Do not return `200 OK` for every outcome when specific statuses carry meaning for clients.

## 6. Validation and Error Handling by Representation

Validation rules and business errors should be shared, while error presentation depends on HTML versus JSON.

### 6.1. HTML Form Errors

For HTML forms, `BindingResult` can hold field-bound errors. The Controller returns the template, and the View renders messages near inputs while retaining non-sensitive values.

```html
<label for="email">Email</label>
<input id="email" name="email"
       th:value="${form.email}"
       th:classappend="${#fields.hasErrors('email')} ? ' invalid'">
<p class="field-error"
   th:if="${#fields.hasErrors('email')}"
   th:errors="*{email}"></p>
```

Illustrative template snippet; the form object must be placed under the matching model name and selection expressions must align with the form's `th:object`. Never re-populate passwords, tokens, or secret fields back into HTML when validation fails.

### 6.2. Structured API Errors

APIs should return a stable error code along with field errors if clients need to map them to forms:

```json
{
  "code": "VALIDATION_FAILED",
  "message": "Please check your information.",
  "fieldErrors": [
    {
      "field": "email",
      "code": "VALIDATION_EMAIL_INVALID",
      "message": "Email address format is invalid."
    }
  ]
}
```

Clients should rely on `code` for programmatic handling and use `message` for display. If an API prefers not to localize on the server, it can return safe codes and parameters so clients can use a message catalog. Locale policies should be documented in the contract.

### 6.3. Two Error Handlers, One Set of Business Rules

An application can have `@ControllerAdvice` for HTML and `@RestControllerAdvice` for APIs, or a shared advice with handlers scoped by request type. Either way, both should map from the same domain error codes or exceptions.

| Error Type | HTML | JSON API |
|---|---|---|
| Validation | Re-render form and attach field errors | `400` or `422` with error body |
| Unauthenticated | Redirect to login page or access page | `401 Unauthorized` per contract |
| Insufficient permission | 403 page or not-found page per policy | `403` or `404` per resource policy |
| Not found | 404 template | JSON error `404` |
| Business conflict | Notice page or form with global error | `409 Conflict` with stable error code |
| System error | Safe error page with reference ID | `500`/`503` with safe error code |

Do not return stack traces, SQL, or connection details in either response type. Internal logs can contain controlled details; responses should contain only information users need.

## 7. Content Negotiation and Content-Type

`Accept` describes the response type the client wants; `Content-Type` describes the data format of the request body or response body being sent.

Examples:

| Header | Meaning |
|---|---|
| `Accept: text/html` | Client wants HTML |
| `Accept: application/json` | Client wants JSON |
| `Content-Type: application/json` | Request body is sent as JSON |
| `Content-Type: application/x-www-form-urlencoded` | URL-encoded form body |
| `Content-Type: multipart/form-data` | Form with files or multiple data parts |

If the server does not support the response type requested in `Accept`, it may return `406 Not Acceptable`. If the request body carries a `Content-Type` unsupported by the endpoint, it may return `415 Unsupported Media Type`. These two errors differ and should be tested separately.

Do not rely on the request's `Content-Type` to decide the response representation. A client may send JSON yet want HTML back, or send form data yet want JSON back; `Accept` is what expresses the desired response format. Specific contracts can still fix the format per endpoint.

### 7.1. Quality Values and Multiple Accept Values

The `Accept` header can contain multiple media types and quality values, for example:

```http
Accept: application/json;q=0.9, text/html;q=0.8, */*;q=0.1
```

The framework can select the appropriate representation according to mappings and negotiation rules. If an endpoint needs a fixed representation, separate routes or explicit `produces` conditions are usually easier to understand. Do not assume all clients send exact `Accept` headers; browsers often send multiple media types.

### 7.2. Do Not Use User-Agent as the Primary Representation Selector

User-Agent can be spoofed, modified by proxies, or fail to reflect client intent. Choosing HTML vs. JSON based on User-Agent makes behavior hard to test and caching hard to get right. Use explicit routes or `Accept` per contract.

## 8. Security in a Platform Serving Both HTML and APIs

Two response styles do not mean two different trust levels. Every state-changing request must be authenticated and authorized on the server.

### 8.1. Authentication and Sessions

HTML pages often use session cookies; APIs may use session cookies or bearer tokens depending on architecture. The same platform can support multiple mechanisms, but authentication requirements must be explicitly defined per route without accidentally leaving API endpoints anonymously accessible.

### 8.2. CSRF and CORS

With cookie-based authentication, state-changing requests must be protected against CSRF per application configuration, including JSON-returning endpoints. Merely returning JSON does not eliminate CSRF risk if browsers automatically attach cookies.

CORS controls whether JavaScript from another origin can read responses; it does not replace authentication, authorization, or CSRF protection. Allow only necessary origins and never use wildcards with credentials improperly.

### 8.3. Output Encoding and Serialization

Template engines must escape data for HTML contexts. JSON serializers handle JSON encoding, yet clients must still render data safely when inserting it into the DOM. Do not render raw HTML from an API without reliable sanitization.

### 8.4. Authorization in Use Cases

A Page Controller can hide a "Cancel Order" button if the user lacks permission, yet the API Controller must also call a use case that enforces permissions. Never rely on the UI or a client-sent DTO to determine resource ownership.

## 9. Shared Transactions and Side Effects

If an HTML form and a JSON API both call the same application service, the transaction boundary should reside in the use case rather than in each Controller. That ensures both adapters share the same commit/rollback policy.

For example, both the `/orders/{id}/cancel` form and `/api/orders/{id}/cancel` API call `CancelOrderService`. The service checks state, updates the order, and releases inventory within one transaction. The HTML Controller redirects on success; the API Controller returns JSON/status. The two response types do not change business rules.

If a use case sends emails or publishes events, do not dispatch non-rollbackable side effects before the transaction commits. Use after-commit hooks or a Transactional Outbox when durable delivery is required. This applies equally whether the request comes from HTML or an API.

## 10. Caching and Representations

When the same URI can return HTML or JSON, caches must distinguish representations. With content negotiation, responses typically require `Vary: Accept` so intermediate caches do not serve HTML to a client wanting JSON or vice versa.

Example:

```http
Vary: Accept
Cache-Control: public, max-age=60
```

Only use public caching if the data is genuinely public. Personalized responses or those tied to session, permissions, or tenants normally require `private` or `no-store` as needed. If content depends on locale, `Vary: Accept-Language` or corresponding cookie/URL caching policies may be necessary.

With separate HTML and API routes, URLs already split representations, yet authorization, user-specific data, and tenant isolation must still be considered. URL-based cache keys alone do not guarantee private responses stay safe.

## 11. Observing and Operating Both Flows

A platform serving HTML and APIs should distinguish traffic by route template and response type when investigating performance and errors.

Useful metrics:

- Request count and latency by route template, method, and status class.
- Error rates for HTML and APIs.
- Latency of shared queries/services.
- Sizes of HTML responses and JSON responses.
- Rates of `406`, `415`, `401`, `403`, `409`, and `5xx`.

Do not use full URLs, user IDs, or order IDs as metric labels due to high cardinality. Logs can include request IDs/trace IDs and controlled error codes to trace a specific operation. Traces help determine whether HTML and APIs are simultaneously slowed by a shared application service or database dependency.

## 12. Testing Both Response Types

Testing must verify routing, representations, and shared behavior.

### 12.1. Testing HTML Responses

```java
mockMvc.perform(get("/orders/42")
        .accept(MediaType.TEXT_HTML))
    .andExpect(status().isOk())
    .andExpect(view().name("orders/detail"))
    .andExpect(model().attributeExists("order"));
```

When real template verification is needed, use integration tests with the View resolver and template engine to inspect rendered HTML rather than checking only the View name.

### 12.2. Testing JSON Responses

```java
mockMvc.perform(get("/api/orders/42")
        .accept(MediaType.APPLICATION_JSON))
    .andExpect(status().isOk())
    .andExpect(content().contentTypeCompatibleWith(
        MediaType.APPLICATION_JSON
    ))
    .andExpect(jsonPath("$.orderNumber").value("ORD-1042"));
```

API tests should assert schema/key fields, status, and Content-Type. You do not need to compare entire JSON strings if field ordering or non-contract fields may vary.

### 12.3. Testing Content Negotiation

For a path with multiple `produces` mappings, hit the same URL with different `Accept` headers and verify the right handler/representation is chosen. Add cases with unsupported media types to verify `406`. If an endpoint specifies `consumes`, send a request body with an incompatible `Content-Type` to verify `415`.

### 12.4. Testing Errors and Security

- HTML validation errors return the expected template and field errors.
- API validation errors return the error DTO and status per contract.
- Business errors share the same error code yet produce different presentations.
- Unauthorized users are rejected on both HTML and APIs.
- State-changing requests are CSRF-protected when using cookie authentication.
- Responses contain no stack traces or sensitive data.
- Caches do not mix HTML/JSON, locales, or data across users.

### 12.5. Testing Shared Use Cases

Unit/integration tests for application services should verify invariants and transactions independently of adapters. Avoid writing identical business test suites for both HTML and API Controllers when they call the same service; each adapter tests its own mapping, while the use case is tested at the application layer.

## 13. Organizing Source Code and Contract Documentation

Web adapters can be split by representation:

```text
orders/
├── application/
│   ├── CreateOrderService.java
│   └── OrderQueryService.java
├── domain/
│   └── Order.java
├── persistence/
│   └── OrderRepository.java
└── web/
    ├── html/
    │   ├── OrderPageController.java
    │   └── OrderFormController.java
    ├── api/
    │   ├── OrderApiController.java
    │   ├── OrderResponse.java
    │   └── CreateOrderRequest.java
    └── mapping/
        ├── OrderPageMapper.java
        └── OrderApiMapper.java
```

This is a reference layout; small projects may not need as many packages. What matters is that HTML and API adapters can evolve independently while use cases and the Model remain shared.

Public APIs should document:

- URLs, HTTP methods, and media types.
- Request DTOs, response DTOs, and validation.
- Status codes and error codes.
- Authentication, authorization, and CSRF/CORS if applicable.
- Pagination, sorting, filtering, and versioning.
- Idempotency and retries for write operations where needed.

HTML templates are typically controlled alongside the application; an internal View Model contract is still needed so Controllers and templates do not implicitly depend on entities or session state.

## 14. Common Mistakes

**Using `@RestController` while expecting Spring to render a template.** `@RestController` writes the return value into the response body. Use `@Controller` for Views or `@ResponseBody` only when actually returning data.

**Using `@Controller` to return a DTO without marking it as a response body.** Spring may interpret the value as a View name. Use `@RestController`, `@ResponseBody`, or `ResponseEntity`.

**Mixing HTML and JSON inside a single confusing method.** Multiple `if` branches on headers make Controllers hard to test. Split adapters or use explicit `produces` mappings.

**Duplicating business logic across two Controllers.** HTML and APIs can drift on rules. Move the use case into a shared application service.

**Sharing one object across entities, View Models, and API DTOs.** Presentation changes can break APIs or expose persistence. Separate contracts by purpose.

**Relying on User-Agent to choose the response.** Behavior is unstable and hard to cache. Use separate URLs or `Accept`.

**Ignoring `406` and `415`.** Content negotiation and request media types are distinct conditions. Test both when endpoints support negotiation.

**Returning HTML errors to API clients or JSON errors to browser forms without a contract.** Each adapter needs appropriate error mapping while sharing error codes and business rules.

**Assuming APIs do not need CSRF because they return JSON.** Cookies can still be sent automatically by browsers. Align authentication and CSRF with your threat model.

**Caching responses solely by URL while ignoring representation or permissions.** This can serve the wrong HTML/JSON or private data. Use `Vary` and proper cache policies.

## 15. Checklist for Designing a Platform Serving Both HTML and Data

When adding a new response flow, ask:

1. Does the request serve an HTML page or structured data?
2. Are separate routes or content negotiation used, and why?
3. Does the Controller use `@Controller`, `@RestController`, `@ResponseBody`, and return types properly?
4. Do the HTML View Model and API DTO reflect their own distinct contracts?
5. Do both adapters call the same application service instead of duplicating business logic?
6. Are validation, authorization, and invariants enforced on the server?
7. Do HTML forms use PRG when appropriate, and do APIs return status, Location, and body with proper semantics?
8. Does error mapping keep error codes stable while returning the right representation?
9. Are `Accept`, `Content-Type`, `produces`, `consumes`, 406, and 415 handled clearly?
10. Are CSRF, CORS, output encoding, and sensitive data protected?
11. Does caching distinguish representations, locales, users, and tenants where needed?
12. Do metrics, logs, and traces distinguish HTML/API traffic without high cardinality?
13. Are there dedicated tests for HTML, JSON, negotiation, errors, and shared use cases?

## Conclusion

An MVC platform can serve both HTML and structured data by separating the two response styles at the web adapter layer while sharing application services and business Models. HTML Controllers prepare View Models and choose templates; API Controllers return DTOs via response bodies and serializers. Separate routes are typically easy to identify, whereas content negotiation via `Accept` fits when a single URI has multiple well-defined representations. Both flows require error mapping, cache policies, security, and tests tailored to their representations. By keeping View Models separate from API DTOs and avoiding business logic duplication in Controllers, a platform can serve browsers, SPAs, mobile apps, and integration clients from a single consistent source of business rules.
