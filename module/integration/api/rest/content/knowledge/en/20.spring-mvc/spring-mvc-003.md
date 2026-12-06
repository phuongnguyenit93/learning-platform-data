# @RestController, @RequestMapping, and Method-Based Mapping

## 1. One URI Does Not Mean One Handler Function

An orders REST API can share `/api/orders` while differing by HTTP method:

```http
GET    /api/orders?status=PAID
GET    /api/orders/o-123
POST   /api/orders
PUT    /api/orders/o-123
PATCH  /api/orders/o-123
DELETE /api/orders/o-123
```

In Spring MVC, **`@RestController`** indicates a controller that returns an HTTP response body; **`@RequestMapping`** and its specialized annotations select a handler by **method, path, and request conditions**. Spring **does not infer the HTTP method from the Java method name** such as `createOrder`.

This lesson belongs to the **Spring MVC** chapter of the **INTEGRATION_API_REST** module, applying resources/URIs, HTTP methods/statuses, data contracts, pagination, caching, idempotency, OpenAPI, security, errors, and Java/Spring testing; the focus is on **actual routing mechanics**, rather than repeating REST theory.

**After this lesson:** distinguish mapping from binding, design clear `@Get/Post/Put/Patch/DeleteMapping` handlers, handle `params/headers/consumes/produces`, status/headers/validation, security, and write MockMvc tests covering 400/404/405/406/415 errors.

## 2. Where Is a Request Handled?

```mermaid
sequenceDiagram
  participant C as Client
  participant F as Security Filters
  participant D as DispatcherServlet
  participant M as HandlerMapping / HandlerAdapter
  participant H as RestController
  participant S as Service
  C->>F: GET /api/orders/{id}
  F->>D: Request allowed through
  D->>M: Match method/path/conditions
  M->>H: Bind arguments, invoke
  H->>S: Read with tenant authorization
  S-->>H: OrderView
  H-->>D: ResponseEntity
  D-->>C: 200 + JSON via message converter
```

`DispatcherServlet` coordinates dispatch, `RequestMappingHandlerMapping` typically selects the annotated handler, `RequestMappingHandlerAdapter` prepares and invokes the method, and `HttpMessageConverter` converts JSON ↔ Java DTOs by media type. This is a conceptual diagram; specific cases also involve filters, exception handlers, and framework layers.

**Security filters** can reject requests before the controller; a successful mapping **does not** guarantee the caller has permission. When debugging, separate: unmatched route, bind/conversion failure, validation error, security rejection, or service error.

## 3. @RestController and @Controller

`@RestController` combines `@Controller` and `@ResponseBody`: the handler return value is treated as the **HTTP response body** rather than treating a `String` as a view name by default.

```java
@RestController
@RequestMapping("/api/health")
class HealthController {
    @GetMapping
    Map<String, String> health() {
        return Map.of("status", "UP");
    }
}
```

With Jackson/a suitable JSON converter, GET can return `200`, `Content-Type: application/json`, and `{"status":"UP"}`. **Not every return value becomes JSON**: `String`, `byte[]`, `Resource`, and `Accept`/`produces` can lead to other converters.

`@Controller` is typically used for MVC views, or paired with `@ResponseBody` selectively when returning a body. For REST APIs, prefer DTOs rather than returning JPA entities directly to avoid lazy-loading issues, circular references, and exposing internal fields.

## 4. Combining Class-Level and Method-Level @RequestMapping

`@RequestMapping` provides the following matching conditions:

| Attribute | Matches On |
|---|---|
| `path`/`value` | URI pattern |
| `method` | HTTP method (`RequestMethod.GET`, etc.) |
| `params` | Query param present, absent, or matching a value |
| `headers` | Request header |
| `consumes` | Request body `Content-Type` |
| `produces` | `Accept`/response media type |

```java
@RestController
@RequestMapping("/api/orders")
class OrderController {
    @GetMapping("/{orderId}")
    OrderView get(@PathVariable String orderId) {
        return service.findVisible(orderId);
    }

    @GetMapping
    List<OrderView> list() {
        return service.listVisible();
    }
}
```

The class level sets the `/api/orders` prefix; the method level appends `/{orderId}` and restricts to GET. **Do not place `@RequestMapping("/api/orders")` on a method named `createOrder` expecting it to pick POST automatically**: without `method`, the mapping can match multiple methods.

Attributes at the two levels have distinct combination/override rules; do not assume every attribute merges additively like paths—test actual requests.

## 5. Method-Specific Mapping Annotations

| Annotation | HTTP Method | Common Resource Purpose |
|---|---|---|
| `@GetMapping` | GET | Read resource/collection |
| `@PostMapping` | POST | Create resource/submit operation |
| `@PutMapping` | PUT | Set/replace state |
| `@PatchMapping` | PATCH | Partial update |
| `@DeleteMapping` | DELETE | Delete/revoke per contract |

```java
@GetMapping("/{id}")     // read
@PostMapping             // create
@PutMapping("/{id}")     // replace
@PatchMapping("/{id}")   // partial update
@DeleteMapping("/{id}")  // remove
```

The lines above are **only annotation examples** placed before the corresponding handler signatures, not standalone compilable code. You can use `@RequestMapping(method = RequestMethod.GET)`, though shortcuts are easier to read and reduce the chance of omitting the method.

Picking the right annotation **does not automatically provide** idempotency, authorization, or proper statuses: the service and tests remain responsible for enforcing HTTP semantics.

## 6. Spring MVC Example with Complete HTTP Status and Body

The following example illustrates two operations: **reading an order** and **creating an order**. Uses Java 17+ with Spring MVC, Jakarta Validation, and application-defined business types.

```java
import java.net.URI;
import java.util.List;
import java.util.UUID;
import jakarta.validation.Valid;
import jakarta.validation.constraints.*;
import org.springframework.http.MediaType;
import org.springframework.http.ResponseEntity;
import org.springframework.security.core.Authentication;
import org.springframework.web.bind.annotation.*;

record OrderLineRequest(@NotBlank String sku, @Min(1) int quantity) {}
record CreateOrderRequest(
    @NotBlank String customerId,
    @NotEmpty List<@Valid OrderLineRequest> items
) {}
record OrderView(UUID id, String status, long totalMinor, String currency) {}

@RestController
@RequestMapping("/api/orders")
class OrderController {
    private final OrderService orders;

    OrderController(OrderService orders) {
        this.orders = orders;
    }

    @GetMapping(path = "/{orderId}", produces = MediaType.APPLICATION_JSON_VALUE)
    ResponseEntity<OrderView> get(
            @PathVariable UUID orderId,
            Authentication principal) {
        OrderView view = orders.findVisible(principal, orderId);
        return ResponseEntity.ok(view);
    }

    @PostMapping(consumes = MediaType.APPLICATION_JSON_VALUE,
                 produces = MediaType.APPLICATION_JSON_VALUE)
    ResponseEntity<OrderView> create(
            @Valid @RequestBody CreateOrderRequest request,
            @RequestHeader("Idempotency-Key") String key,
            Authentication principal) {

        OrderView created =
            orders.createAuthorizedIdempotently(principal, key, request);

        URI uri = URI.create("/api/orders/" + created.id());
        return ResponseEntity.created(uri).body(created);
    }
}
```

`OrderService` must be defined separately: the read method must check permissions against `principal`; the create method must validate the customer is within scope and guard repeated requests by key. A `UUID` resource ID is safe to concatenate into a path in this simple manner; for IDs derived from arbitrary data, properly **encode URI segments** instead of raw string concatenation that might contain `/`, `?`, or `#`.

**Expected HTTP output:**

```http
POST /api/orders HTTP/1.1
Content-Type: application/json
Accept: application/json
Idempotency-Key: checkout-20261118-001

{"customerId":"c-12","items":[{"sku":"S-1","quantity":2}]}
```

```http
HTTP/1.1 201 Created
Location: /api/orders/4f6ac24b-398b-40be-8722-7cba57273c45
Content-Type: application/json

{"id":"4f6ac24b-398b-40be-8722-7cba57273c45",
 "status":"PENDING","totalMinor":850000,"currency":"VND"}
```

**Note:** the example response assumes the identity is authenticated, authorized to create orders, and using a valid key. In a real project, unauthorized attempts must receive 401/403 per policy and must not create an order.

### Is a Relative Location Allowed?

In HTTP, the `Location` header can hold a URI reference, including a relative reference. Behind a gateway/reverse proxy, a relative path like `/api/orders/{uuid}` avoids assembling an incorrect host from untrusted proxies. When returning an absolute URL, build it from a configured/trusted base URL and validate forwarded headers; never blindly trust client-spoofed `Host` or `X-Forwarded-Host`.

## 7. Handler Selection Conditions vs. Parameter Binding

```java
@GetMapping("/api/products")
List<ProductView> search(
        @RequestParam(required = false) String category,
        @RequestParam(defaultValue = "20") int size) {
    return service.search(category, size);
}
```

`@RequestParam` **binds** the query string into a Java parameter; it does not restrict routing to requests containing `category`.

```java
@GetMapping(path = "/api/products", params = "category")
List<ProductView> byCategory(@RequestParam String category) {
    return service.byCategory(category);
}
```

`params = "category"` is a request **matching** condition. Forms such as `params = "!q"` or `params = "mode=full"` distinguish requests missing `q` or matching a specific value. Similarly, `@RequestHeader` binds a header, whereas `headers = "X-Api-Mode=preview"` is a routing condition.

**Prefer fewer, clearer handlers** per resource+method and handle filtering in the service; split handlers by `params`/`headers` only when the contract genuinely has distinct variants.

## 8. PathVariable, RequestParam, RequestHeader, and RequestBody

| Request Part | Annotation | Example |
|---|---|---|
| URI segment | `@PathVariable` | `/{orderId}` → `UUID orderId` |
| Query | `@RequestParam` | `?page=0&size=20` |
| Header | `@RequestHeader` | `Idempotency-Key` |
| JSON body | `@RequestBody` | JSON → `CreateOrderRequest` |
| Form or query object | `@ModelAttribute` | Form fields → object |

```java
@GetMapping(path = "/api/orders", produces = "application/json")
PageView<OrderView> list(
        @RequestParam(defaultValue = "0") @Min(0) int page,
        @RequestParam(defaultValue = "20") @Min(1) @Max(100) int size,
        @RequestParam(required = false) String status,
        Authentication principal) {
    return orders.listVisible(principal, page, size, status);
}
```

`@Min`/`@Max` on method parameters require **method validation to be supported/enabled properly for your Spring and Jakarta Validation versions**; verify with HTTP tests rather than relying on annotations by sight. `@RequestBody` requires a JSON converter. Malformed bodies or missing required fields usually yield **400**, while unsupported media types usually yield **415**.

`@ModelAttribute` typically binds form/query data and **does not replace `@RequestBody` for JSON**. Declare annotations explicitly so readers know where each value comes from.

## 9. consumes and produces: Content-Type vs. Accept

Two easily confused headers:

- **Request `Content-Type`:** describes **what data the client is sending to the server**.
- **Request `Accept`:** expresses **which response representations the client accepts**.

Example handler:

```java
@PostMapping(
    path = "/api/orders",
    consumes = MediaType.APPLICATION_JSON_VALUE,
    produces = MediaType.APPLICATION_JSON_VALUE)
ResponseEntity<OrderView> create(@RequestBody CreateOrderRequest body) {
    // ...
}
```

| Request | Typical Result |
|---|---|
| `Content-Type: application/json` and `Accept: application/json` | May match handler |
| XML body and `Content-Type: application/xml`, handler only consumes JSON | **415** when request media type is unsupported |
| `Accept: application/xml`, handler only produces JSON | **406** if no matching representation exists |
| `Accept: */*` | JSON can be accepted |
| Invalid JSON syntax with valid media type | Usually **400** from message conversion |

**`consumes` and `produces` are mapping conditions** affecting handler selection; message converters and error handling still govern whether a body can actually be read or written. If supporting `application/hal+json` or other formats, publish the exact representation and test negotiation rather than treating all media types as generic JSON.

## 10. Ambiguous Mappings and Specific Handler Selection

Spring matches method/path/conditions and selects the most specific mapping per framework rules, **not by Java method declaration order**.

```java
@GetMapping("/api/orders")
List<OrderView> list() { /* ... */ }

@GetMapping("/api/orders/{id}")
OrderView read(@PathVariable UUID id) { /* ... */ }

@GetMapping("/api/orders/search")
List<OrderView> search(@RequestParam String q) { /* ... */ }
```

This is a **routing illustration**; method bodies lack real return statements. The literal pattern `/search` is typically more specific than `/{id}`; still test edge-case paths.

**Error:** two handlers `@GetMapping("/api/orders/{id}")` and `@GetMapping("/api/orders/{orderId}")` have the same shape even though path variable names differ; this can cause an **ambiguous mapping**. The `UUID` Java parameter type does not disambiguate handlers during routing.

Do not stack multiple shortcut mapping annotations on a single method expecting multiple valid routes. When multiple HTTP methods are needed, declare `@RequestMapping(method = {...})` explicitly; usually it is still better to separate handlers by intent.

## 11. Differences Among 404, 405, 406, 415, and 400

| Status | Situation |
|---|---|
| `404 Not Found` | No route matches, or resource not found/not disclosed |
| `405 Method Not Allowed` | URI pattern has a mapping, but HTTP method is unsupported |
| `406 Not Acceptable` | Cannot produce a representation matching `Accept` |
| `415 Unsupported Media Type` | Request `Content-Type` is not accepted by `consumes`/converters |
| `400 Bad Request` | Path/query conversion failure, JSON syntax error, or validation failure |

For instance, `GET /api/orders/not-a-uuid` can match `/{orderId}` and fail with **400 due to UUID conversion**, rather than 404 for a non-existent path. `GET /api/unknown` with no mapping usually gives 404; `GET /api/orders/{valid-uuid}` may match yet return a business 404 from the service.

Filters/security/gateways can reject requests before MVC, so **do not deduce the whole execution path from status alone**. Test mapping in MVC and end-to-end through the security stack to distinguish root causes.

## 12. HEAD and OPTIONS

For `@GetMapping`, Spring MVC provides built-in support for **HEAD** with GET semantics without writing a body. Spring can also handle **OPTIONS/Allow** from mapping metadata; browser CORS preflight is additionally governed by CORS/security policies.

- **HEAD** returns metadata equivalent to GET when applicable, without a body.
- **OPTIONS** supports method discovery/preflight; `Allow` does not describe a specific user's permissions.
- Security filters, gateways, and CDNs can alter results; test along the real request path.
- Never put business side effects on GET expecting to block HEAD/crawlers/prefetches for safety.

## 13. Returning Status/Headers/Body with ResponseEntity

A `@RestController` returning a DTO on success defaults to `200`, whereas POST creation typically needs `201 + Location`, and successful DELETE can return `204`:

```java
@PostMapping("/api/orders")
ResponseEntity<OrderView> create(@RequestBody CreateOrderRequest body) {
    OrderView saved = service.create(body);
    return ResponseEntity
        .created(URI.create("/api/orders/" + saved.id()))
        .body(saved);
}

@DeleteMapping("/api/orders/{id}")
ResponseEntity<Void> delete(@PathVariable UUID id) {
    service.deleteAuthorized(id);
    return ResponseEntity.noContent().build();
}
```

| Return Style | Usage |
|---|---|
| `ResponseEntity<T>` | Control status/headers/body dynamically by result |
| `@ResponseStatus` | Fixed status |
| `ResponseStatusException` | Simple HTTP errors |
| `@ExceptionHandler`/`@RestControllerAdvice` | Centralized error standardization |

`204 No Content` **has no body**. `202 Accepted` differs from `201`: it indicates processing has been accepted, not completed. Do not return 200 for all errors, as clients and gateways rely on accurate statuses.

## 14. Validation and Consistent HTTP Errors

`@Valid @RequestBody` triggers Bean Validation when the dependency and configuration are present. Invalid requests can raise `MethodArgumentNotValidException`; the API should return **400** and a safe error response.

```java
import org.springframework.http.HttpStatus;
import org.springframework.http.ProblemDetail;
import org.springframework.web.bind.MethodArgumentNotValidException;
import org.springframework.web.bind.annotation.ExceptionHandler;
import org.springframework.web.bind.annotation.RestControllerAdvice;

@RestControllerAdvice
class ApiErrors {
    @ExceptionHandler(MethodArgumentNotValidException.class)
    ProblemDetail badRequest(MethodArgumentNotValidException ex) {
        ProblemDetail p = ProblemDetail.forStatus(HttpStatus.BAD_REQUEST);
        p.setTitle("Invalid request");
        p.setDetail("One or more fields are invalid.");
        p.setProperty("code", "VALIDATION_FAILED");
        return p;
    }
}
```

`ProblemDetail` in Spring 6+/Boot 3.x supports Problem Details; **`application/problem+json` must be verified with integration tests** using real converters/configuration. `code` is an application extension. Never expose stack traces, SQL, or PII.

`@RestControllerAdvice` does not replace the entry point/access denied handlers of the **security filter chain**; 401/403 errors may occur before the controller.

## 15. Security: Routing Is Not Authorization

Example:

```java
@GetMapping("/api/orders/{id}")
OrderView get(@PathVariable UUID id) {
    return service.findById(id);
}
```

A valid mapping can still expose **IDOR/BOLA** (broken object-level authorization): user A guesses user B's order `id` and reads their data.

Design approach:

1. Use Spring Security to authenticate requests per policy.
2. Have the service resolve tenant/principal **from the authenticated identity**, never trusting a `tenantId` arbitrarily sent by the client.
3. Query resources with ownership/tenant constraints, not bare `findById`.
4. Distinguish `401`, `403`, and `404` per security policy and contract.
5. Enforce scopes/roles at the operation level and ownership at the resource level; never let a broad permission skip tenant checks.

Example method authorization if method security is enabled:

```java
@PreAuthorize("hasAuthority('SCOPE_orders:read')")
@GetMapping("/{orderId}")
ResponseEntity<OrderView> get(
        @PathVariable UUID orderId,
        Authentication principal) {
    return ResponseEntity.ok(
        orders.findVisible(principal, orderId)
    );
}
```

**`@PreAuthorize` is enforced only when method security is configured**, e.g., via `@EnableMethodSecurity` and supporting setup. Having a read scope **does not** grant access to any arbitrary `orderId`; `findVisible` must still verify ownership/tenant.

### CORS/CSRF/Rate Limiting Are Not Request Mapping

- **CORS**: `@CrossOrigin` or CORS configuration is a browser cross-origin policy; it is **not** resource authorization. With Spring Security, CORS must be wired properly into the security filter chain so preflights are not wrongly rejected.
- **CSRF**: when browsers automatically send session/cookies, evaluate appropriate CSRF protections; do not disable it merely because the API is REST. With stateless bearer authentication, CSRF considerations differ, though the actual attack surface must still be analyzed.
- **Rate limiting**: protects request quotas; mapping does not throttle traffic on its own.
- **Input validation**: blocks malformed data, but does not replace authentication/authorization.
- **Host and forwarded headers**: when generating `Location` or redirects, trust only explicitly configured proxies/headers.

## 16. OpenAPI Describes Mapping; It Does Not Replace Runtime

With `springdoc-openapi` or equivalent, `@Operation`/`@ApiResponse` document controllers:

```java
@Operation(summary = "Get order details", operationId = "getOrder")
@ApiResponse(responseCode = "200", description = "Order found")
@ApiResponse(responseCode = "404", description = "Order not visible")
@GetMapping("/{orderId}")
ResponseEntity<OrderView> get(@PathVariable UUID orderId, Authentication user) {
    return ResponseEntity.ok(orders.findVisible(user, orderId));
}
```

This fragment requires imports and controller/service definitions. `@ApiResponse(404)` **does not produce a real 404**; `@SecurityRequirement` does not activate Spring Security.

When reviewing specs, compare method/path, `params`/`headers`/`consumes`/`produces`, required/default/validation, status/headers, and security against **actual HTTP responses**. `/v3/api-docs` returning 200 does not prove the controller obeys the contract.

## 17. Testing Mappings with MockMvc: Beyond Happy Paths

`MockMvc` exercises Spring MVC test infrastructure to check routing, binding, validation, and responses. Depending on setup, the Spring Security filter chain may or may not be attached. For secured APIs, **enable/test the real filter chain** or run production-like integration tests.

The examples below assume `mockMvc`, controller/service fixtures, Security test support, and a valid ID:

```java
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.*;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.*;
import static org.springframework.security.test.web.servlet.request
    .SecurityMockMvcRequestPostProcessors.*;

String id = "4f6ac24b-398b-40be-8722-7cba57273c45";

mockMvc.perform(get("/api/orders/{id}", id)
        .with(user("alice").authorities(
            new SimpleGrantedAuthority("SCOPE_orders:read")))
        .accept("application/json"))
    .andExpect(status().isOk())
    .andExpect(content().contentTypeCompatibleWith("application/json"))
    .andExpect(jsonPath("$.id").value(id));

mockMvc.perform(post("/api/orders")
        .with(user("alice"))
        .with(csrf())
        .contentType("application/json")
        .accept("application/json")
        .header("Idempotency-Key", "checkout-20261118-002")
        .content("""
          {"customerId":"c-12",
           "items":[{"sku":"S-1","quantity":2}]}
        """))
    .andExpect(status().isCreated())
    .andExpect(header().exists("Location"));
```

`SimpleGrantedAuthority` requires importing `org.springframework.security.core.authority.SimpleGrantedAuthority`. In a JWT resource server application, JWT/claim fixtures should match security config; `user("alice")` does not simulate a real JWT token. `.with(csrf())` only illustrates cases where CSRF policy applies and does not guarantee every system shares the same configuration.

### Minimum Negative Mapping Tests

| Request | Expected Under Example Config |
|---|---|
| `GET /api/orders/{uuid}` | `200`, or `404` when unauthorized/missing |
| `POST /api/orders` valid JSON, authorized | `201 + Location` |
| `POST` body missing `items` | Usually `400` from validation |
| `POST` with `Content-Type: text/plain` | `415` if consumes is JSON only |
| `GET /api/orders/{uuid}` with `Accept: application/xml` | `406` if produces is JSON only |
| `PUT /api/orders/{uuid}` when controller has no PUT | `405` on the matching path |
| `GET /api/orders/not-a-uuid` | Usually `400` from path conversion |
| GET user B requesting user A's order | Must never return A's body |
| Missing authentication when required | `401` per security configuration |
| Valid `OPTIONS` preflight | Expected CORS headers if route/policy permits |

When writing tests, do not hardcode "always 405" if security/gateway intentionally rejects requests before MVC or another route on the same path handles that method. **Separate MVC mapping unit tests from full-chain security/integration tests** for reliable conclusions.

## 18. Common Spring MVC Anti-Patterns

| Anti-Pattern | Fix With |
|---|---|
| `@RequestMapping` omitting method, relying on Java method name | Explicit `@GetMapping`/`@PostMapping` |
| Function-name URIs `/getOrder`/`/createOrder` | Resource URI + HTTP method |
| Confusing `@RequestParam` with a mapping condition | `params` when selecting handlers |
| Serializing JPA entities | Dedicated DTOs/representations |
| Using POST for every action | Choose methods per HTTP semantics |
| Side-effecting GET | Move mutating operations to appropriate methods |
| Forgetting `@Valid` or tenant checks | Validation + authorization in service |
| Overlapping path/method mappings | Check ambiguous routes, MockMvc tests |
| Leaving `consumes`/`produces` unconstrained with multiple types | Test `Content-Type` and `Accept` |
| Returning 200 for every error | Use proper statuses and Problem Details |
| Declaring OpenAPI security only | Enforce real Spring Security |
| Building `Location` from untrusted host | Trusted proxy/base URL or relative `Location` |

**Verify mapping + security + actual body**, do not draw conclusions from annotations alone.

## 19. Lab: Fixing a Mis-Mapped REST Controller

### Source Code to Improve

```java
@RestController
@RequestMapping("/api/order")
class BadOrderController {
    @RequestMapping("/get")
    OrderEntity get(String id) { return repository.findById(id).orElse(null); }

    @RequestMapping("/create")
    OrderEntity create(OrderEntity input) { return repository.save(input); }
}
```

The code intentionally has several flaws: function-named paths, unspecified methods, unclear binding, returning JPA entities, no validation, missing authentication/authorization, and unclear statuses and Location.

### Tasks

1. Redesign endpoints `GET /api/orders/{orderId}` and `POST /api/orders`, adding `@RestController`, class-level `@RequestMapping`, and `@GetMapping`/`@PostMapping`.
2. Switch entities to `OrderView` and validated `@Valid CreateOrderRequest`. POST must return `201 Created` with `Location`; GET returns 200 or 404 per policy.
3. Add a query endpoint `GET /api/orders?status=PAID&page=0&size=20`; distinguish `@RequestParam` from the `params` condition.
4. Write two HTTP request examples: valid JSON and wrong `Content-Type`. Predict 201/415 and explain why.
5. Design 401/403/404 per **owner/tenant** rules; test that user A cannot read user B's order.
6. Write at least **six MockMvc tests**, including method mismatch, JSON validation, `Accept`/`Content-Type`, `Location`, and authorization.
7. Address duplicate order prevention on client retries: `Idempotency-Key` must be handled in the **service**, not merely bound as a header.

### Suggested Solution

```java
@RestController
@RequestMapping("/api/orders")
class OrderResource {
    @GetMapping("/{id}")
    ResponseEntity<OrderView> get(@PathVariable UUID id, Authentication user) {
        return ResponseEntity.ok(service.findVisible(user, id));
    }

    @PostMapping(consumes = "application/json", produces = "application/json")
    ResponseEntity<OrderView> create(
            @Valid @RequestBody CreateOrderRequest body,
            @RequestHeader("Idempotency-Key") String key,
            Authentication user) {
        OrderView saved = service.createAuthorizedIdempotently(user, key, body);
        return ResponseEntity.created(
            URI.create("/api/orders/" + saved.id())
        ).body(saved);
    }
}
```

This is a practice skeleton; add imports, DTOs, service, exception handling, and security configuration per project. The goal is not merely making requests "reach the controller," but upholding the **HTTP contract + access control + testability**.

## 20. Pre-Release Checklist

- [ ] `@RestController` returns DTO/body in expected media types.
- [ ] Class-level `@RequestMapping` and method mappings form clean, non-overlapping URIs.
- [ ] `@Get/Post/Put/Patch/DeleteMapping` reflect proper HTTP semantics.
- [ ] `@PathVariable`, `@RequestParam`, `@RequestHeader`, `@RequestBody` bindings are explicit and validated.
- [ ] `params`/`headers` conditions are distinguished from parameter binding; special branches tested.
- [ ] `consumes`, `produces`, converters, and content negotiation are accurate.
- [ ] Status/headers/body match 200/201+Location/204, errors 400/404/405/406/415.
- [ ] Internal entities are never returned; GET never causes side effects.
- [ ] Spring Security enforces auth/scopes/tenant ownership; A/B isolation tested.
- [ ] MockMvc and integration tests exercise security filters/CORS/CSRF where applicable.
- [ ] OpenAPI matches runtime; `Location`/forwarded headers tested behind gateway.

## 21. Conclusion

**`@RestController`** configures a Spring MVC class to return HTTP response bodies; **`@RequestMapping`** and its specialized annotations specify **which requests map to which handler**. Handler selection relies on method, path, and `params`, `headers`, `consumes`, `produces` conditions—**not** Java method names, and it **does not** automatically secure access.

To build a safely operable REST API, combine clean routing with DTOs/validation, `ResponseEntity` for status/headers, Spring Security and per-resource authorization, consistent error handling, OpenAPI contracts, and **MockMvc/integration tests**. Then Spring code does more than just "receive HTTP requests"—it expresses a trustworthy resource contract and response behavior for consumers.
