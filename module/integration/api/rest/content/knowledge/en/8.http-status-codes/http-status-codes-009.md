# HTTP 405 Method Not Allowed, the Allow Header, and Unsupported Methods

## 1. Context: HTTP Methods Are Part of the REST API Contract

In a REST API, the **URI** identifies a resource, while the **HTTP method** expresses the operation the client wants to perform on that resource. The same URI may support certain methods while not supporting others.

For example, an orders system provides:

| Request | Intended Meaning | Supported by API? |
| --- | --- | --- |
| `GET /api/orders` | Retrieve list of orders | Yes |
| `POST /api/orders` | Create an order | Yes |
| `GET /api/orders/ord-001` | View one order | Yes |
| `DELETE /api/orders/ord-001` | Delete an order | No, if contract only allows cancellation via a business action |
| `PUT /api/orders` | Replace the entire collection | No |

If a client sends `PUT /api/orders` when the `/api/orders` collection resource exists yet **does not allow PUT**, the server should respond with **405 Method Not Allowed** and advertise currently supported methods via the **`Allow`** header.

This lesson belongs to the **Status Codes** chapter of the **INTEGRATION_API_REST** module. Knowledge of 405 connects directly to resource/URI design, GET–POST–PUT–PATCH–DELETE semantics, OpenAPI contracts, error handling, authn/authz, caching, idempotency, and API testing on Java/Spring or equivalent stacks.

### Learning Outcomes

After this lesson, you will be able to:

1. Explain the meaning of **405** and the mandatory role of the **`Allow`** header.
2. Distinguish **405** from **404, 401, 403, 415, 501**, and commonly confused CORS failures.
3. Design allowed method lists **per resource**, avoiding accidentally exposing destructive or semantically wrong actions.
4. Implement and customize 405 responses in **Spring MVC** while preserving the `Allow` header.
5. Use `curl` and MockMvc to verify status, headers, body, authentication, and cross-route behavior.

## 2. What Does 405 Mean?

**405 Method Not Allowed** means: the server recognizes the received HTTP method, yet **the target resource does not support that method**.

Analyze this exchange:

```http
PUT /api/orders HTTP/1.1
Host: api.example.test
Content-Type: application/json

{"id":"ord-001","status":"CONFIRMED"}
```

```http
HTTP/1.1 405 Method Not Allowed
Allow: GET, HEAD, POST, OPTIONS
Content-Type: application/problem+json

{
  "type": "about:blank",
  "title": "Method Not Allowed",
  "status": 405,
  "detail": "PUT is not supported on /api/orders",
  "instance": "/api/orders"
}
```

This response illustrates an endpoint supporting GET, POST, HEAD, and OPTIONS. **The actual list must come from the methods the resource currently supports**, never copied blindly from this example.

There are three independent pieces of information to read:

- **Status `405`**: the request's method is not allowed on the target resource.
- **`Allow` header**: the HTTP methods **currently supported by that resource**.
- **Error body**: helpful details for API consumers. The body can use Problem Details (`application/problem+json`), yet **does not replace the `Allow` header**.

**Per HTTP:** Origin servers **MUST** generate an `Allow` header field in a **405** response containing a list of the target resource's currently supported methods. Method tokens in the list are comma-separated; listing order carries no priority.

HTTP header **names** are case-insensitive (`Allow`, `allow`); however, **HTTP method names are case-sensitive tokens**. Standard API contracts use uppercase tokens `GET`, `POST`, `PUT`, `PATCH`, `DELETE`, `HEAD`, `OPTIONS`.

### 2.1. Conditions for Returning 405

Example: route `/api/orders` exists; the controller handles GET and POST; the request sends PUT. The server recognizes PUT, yet that endpoint has no PUT operation. This is the classic case for 405.

Conversely:

- If **the URI/resource does not exist** or no route matches, usually use **404**.
- If **the server does not recognize or cannot support that method for any resource**, use **501 Not Implemented**.
- If **the method is supported yet the client lacks permission to invoke it**, consider **401** or **403** depending on authentication state.

Execution order across authentication, gateways, routers, and request parsing can make observed results differ. You cannot conclude "must be 405" from the method alone without knowing whether the request reached the target resource.

### 2.2. Not a "Server Does Not Support REST" Error

405 does not mean the server is broken or the API violates REST. It is a **contractually accurate response** when a resource deliberately restricts operations.

For instance:

- An orders collection allows `GET` and `POST`, not `DELETE` of the whole collection.
- An issued invoice supports only `GET`; arbitrary edits or deletions are disallowed.
- Resource `/users/{id}` may support `GET` and `PATCH`, while disallowing `PUT` if the API only permits controlled partial updates.

Do not implement "accept every method and return 200" just to avoid 405 errors. Doing so hides contract violations and can let the API execute unintended actions.

## 3. The Allow Header: Meaning, Format, and Boundaries

### 3.1. Syntax and Examples

Valid responses can look like:

```http
HTTP/1.1 405 Method Not Allowed
Allow: GET, HEAD
```

```http
HTTP/1.1 405 Method Not Allowed
Allow: GET, HEAD, POST, OPTIONS
```

`Allow` is a **list of methods for the target resource**. When returning 405, the server must provide this header; a response with only JSON `{"allowedMethods":["GET","POST"]}` and **no `Allow` header** lacks information mandated by HTTP.

Under HTTP, the special case `Allow:` with an empty value can indicate that the resource currently allows no methods (e.g., temporarily disabled by configuration). That differs from **forgetting to send the header**. In ordinary REST APIs, explicitly model locked/paused states and consider business-appropriate error codes instead of arbitrarily returning an empty 405.

### 3.2. The Allowed Method List Can Change

Suppose a resource allows reading and editing in `DRAFT` state, yet disallows edits after publishing:

| Resource or State | Operations per Contract | Handling Suggestion |
| --- | --- | --- |
| `/documents/42` in `DRAFT` | `GET`, `PATCH` | Allow editing if authorized |
| `/documents/42` in `PUBLISHED` | Possibly `GET` only | If the method is genuinely no longer supported on this resource, `405` with current `Allow` can fit |
| `/documents/42` where caller lacks edit rights | `PATCH` exists, missing permission | `403` or `401` depending on auth; never use 405 to express missing permissions |
| `/documents/42` with `PATCH` yet conflicting document version | `PATCH` valid, precondition fails | Consider `412 Precondition Failed` with `If-Match`, or `409 Conflict` by context |

**Distinction:** "The server has no PATCH operation for this resource" and "the PATCH operation exists yet current state forbids it under business rules" are not always the same situation. If the contract still supports PATCH and the action is rejected due to state rules, **409** can be clearer than **405**. The policy must be consistent, documented, and tested.

### 3.3. `Allow` Is Not a Per-User Permission List

`Allow` describes **methods supported by the resource**. It does not prove the caller is authorized to execute all of those methods.

Examples:

- A resource may support `DELETE`, yet only administrators may call it. A logged-in user lacking permission who sends `DELETE` can receive **403**.
- An unauthenticated caller can receive **401** with `WWW-Authenticate` when authentication is required.
- For security reasons, an API can intentionally return 404 to avoid disclosing the existence of someone else's resource per designed policy.

Never build authorization by having clients inspect `Allow`. **The server must authenticate and authorize every request**, regardless of whether the UI hides a delete button.

### 3.4. `Allow` Can Appear Outside 405

The `Allow` header can be sent in other responses, such as responses to certain `OPTIONS` requests, to advertise supported methods. However, **requiring `Allow` is especially critical on 405**.

When building custom controllers or error middleware, avoid returning `405` while accidentally stripping or omitting this header.

## 4. Distinguishing 405 from Easily Confused Codes

| Code | Meaning in Related Scenarios | Example with `/api/orders` |
| --- | --- | --- |
| **400 Bad Request** | Invalid request syntax or request data unparseable per rules | Malformed JSON on a supported POST |
| **401 Unauthorized** | Request lacks valid authentication; misleading name, used for authentication | POST requires a bearer token yet client omits it |
| **403 Forbidden** | Server understands request yet refuses, typically missing permissions | Logged-in user is not allowed to delete an order |
| **404 Not Found** | Target resource not found or server declines to disclose existence | GET on a non-existent orderId |
| **405 Method Not Allowed** | Method is recognized, yet target resource does not support it | PUT to a collection supporting only GET/POST |
| **406 Not Acceptable** | Cannot supply representation matching `Accept` under content negotiation | Client only accepts a format the endpoint cannot emit |
| **409 Conflict** | Valid request conflicts with current resource state | Cancelling an already-delivered order against business rules |
| **412 Precondition Failed** | Request precondition (`If-Match` or equivalent) evaluated false | Editing order with stale ETag |
| **415 Unsupported Media Type** | Uploaded content format unsupported by endpoint | POST accepting only JSON receives XML |
| **501 Not Implemented** | Server does not support functionality required to fulfill request; may be a method unrecognized/unsupported server-wide | Sending an unimplemented extension method |

### 4.1. 405 or 404?

If a client sends `PUT /api/orders` and route `/api/orders` supports GET and POST, **405** is usually right. If a client sends `PUT /api/unknown-path` and **no matching resource/route exists**, **404** usually fits better.

However, for `PUT /api/orders/does-not-exist`, whether the server checks **method** first or **actual resource** depends on routing and contract. Never teach a mechanical rule that "every wrong `PUT` must be 405" or "every missing ID must always be 404 first."

### 4.2. 405 or 501?

**405**: the server understands `PATCH`, yet `/api/orders` does not allow PATCH.

**501**: the server lacks the capability to support the received method for any resource, such as a completely unimplemented extension method.

Servers or gateways may block a method earlier at the protocol, policy, or security layer and emit a different code. Therefore, when testing, inspect the returned status along the **actual request path**, including reverse proxies/API gateways.

### 4.3. 405 or 403 When Deleting?

Suppose `/api/orders/{id}` **has no DELETE operation** by design, because orders can only be **cancelled via a business endpoint**. Calling DELETE naturally returns 405.

By contrast, if `/api/orders/{id}` exposes DELETE for admins yet regular users cannot call it, **403** fits better after authentication. Returning 405 for all authorization errors misleads clients into thinking the method does not exist.

## 5. Designing Methods per Resource

When designing REST APIs, define **resources first, methods second**:

| Resource | GET | POST | PUT | PATCH | DELETE |
| --- | --- | --- | --- | --- | --- |
| `/api/orders` | List | Create new | Usually not used to replace entire collection | Usually unsupported | Usually unsupported |
| `/api/orders/{id}` | View details | Usually not supported to recreate at same URI | Can support full replacement if business allows | Can support partial update | Can support if contract permits deletion |
| `/api/orders/{id}/cancellation` | Can fetch cancellation request status | Can submit cancellation request | Depends on resource model | Depends on resource model | Usually unsupported |

Each cell in this table is a **design choice**, not a rigid template for every API. Define operation boundaries from business behavior and HTTP semantics.

### 5.1. Recap of Method Semantics

- **GET:** retrieves a resource representation; safe under HTTP semantics; does not intentionally mutate business state.
- **HEAD:** identical to GET for metadata retrieval, yet response **has no body**. Many frameworks automatically support HEAD for GET endpoints.
- **POST:** requests the target resource to process the enclosed representation per its own rules; often used to create resources or execute business commands.
- **PUT:** creates/replaces the target resource's state at the target URI per PUT semantics; **idempotent** by protocol definition.
- **PATCH:** requests applying a set of changes; **not idempotent by default**, depending on patch format and implementation.
- **DELETE:** requests removing the association between the target URI and its resource; **idempotent** in intended effect per HTTP semantics.
- **OPTIONS:** queries communication options for a resource; may relate to CORS preflight, though not identical.

Idempotent does not mean **every call returns the same status code**: a first DELETE can return 204 and the next return 404, provided repeated intended effects do not alter state beyond what already occurred.

### 5.2. Do Not "Fix" 405 by Arbitrarily Switching Methods

When encountering 405, check API docs, method, and URI first. Never blindly swap `POST` for `GET` or `PUT` for `POST` when the operation has side effects; doing so changes semantics, caching, and idempotency.

If a client wants to **retry an order-creation POST** after a timeout, design explicit idempotency (e.g., server-enforced `Idempotency-Key`). Switching to PUT merely to "avoid duplicates" does not magically create idempotency if the URI and server logic do not satisfy PUT semantics.

## 6. OPTIONS, HEAD, and CORS: Three Sources of Confusion

### 6.1. OPTIONS Is Not Always a CORS Preflight

A regular OPTIONS request:

```http
OPTIONS /api/orders HTTP/1.1
Host: api.example.test
```

The server can respond:

```http
HTTP/1.1 204 No Content
Allow: GET, HEAD, POST, OPTIONS
```

The exact response depends on the server and API. `OPTIONS` is an independent HTTP method; it can inspect resource capabilities even with no browser or CORS involved.

### 6.2. CORS Preflight Uses Different Headers

When a browser plans a cross-origin request requiring preflight, it can send:

```http
OPTIONS /api/orders HTTP/1.1
Host: api.example.test
Origin: https://app.example.test
Access-Control-Request-Method: POST
Access-Control-Request-Headers: content-type, authorization
```

If CORS policy permits the request from that origin, the response can include:

```http
HTTP/1.1 204 No Content
Access-Control-Allow-Origin: https://app.example.test
Access-Control-Allow-Methods: GET, POST
Access-Control-Allow-Headers: content-type, authorization
Vary: Origin
```

**`Access-Control-Allow-Methods` differs from `Allow`:**

| Header | Purpose | Where Typically Seen |
| --- | --- | --- |
| `Allow` | Methods supported by the target resource per HTTP | Mandatory in 405; may appear in OPTIONS |
| `Access-Control-Allow-Methods` | Methods permitted by CORS policy in cross-origin contexts | Preflight responses to browsers |

CORS policy also depends on `Origin`, credentials, and requested headers. You cannot conclude from `Access-Control-Allow-Methods` that **every caller** may use those methods, nor replace the mandatory `Allow` header on 405 with CORS headers.

If a CORS preflight is rejected, the browser may surface a CORS error before sending the actual request. **Never infer that a failed preflight is a 405 on the main method.** Use DevTools and inspect preflight vs. actual requests separately, as well as the API gateway or reverse proxy.

### 6.3. HEAD Needs Separate Testing

Suppose an endpoint has GET and the framework auto-supports HEAD. A HEAD response must **have no response body**, while representation headers correspond to GET per HEAD semantics. A test suite checking only GET while skipping HEAD can miss metadata query behavior or middleware unexpectedly writing a body.

Do not assume every server or gateway implements HEAD/OPTIONS identically. The `Allow` list must reflect what the server actually accepts along the request path.

## 7. Implementing 405 with Java and Spring MVC

Examples below use **Java 17+ and Spring Boot 3 / Spring MVC 6**. Snippets only illustrate method contracts; real projects need authentication, payload validation, persistence, logging, and business rules.

### 7.1. Controller Declaring Only Supported Methods

```java
package example.api;

import java.net.URI;
import java.util.List;

import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/api/orders")
public class OrderController {

    @GetMapping
    public List<OrderView> listOrders() {
        return List.of(new OrderView("ord-001"));
    }

    @PostMapping
    public ResponseEntity<OrderView> createOrder(
            @RequestBody CreateOrderRequest request) {
        // Illustrative: real apps need validation, DB persistence, and idempotency.
        OrderView order = new OrderView("ord-002");
        return ResponseEntity
                .created(URI.create("/api/orders/" + order.id()))
                .body(order);
    }

    public record CreateOrderRequest(String productId) {}
    public record OrderView(String id) {}
}
```

Result:

- `GET /api/orders` maps to `listOrders`.
- `POST /api/orders` maps to `createOrder` (illustrative success returns 201 Created).
- `PUT /api/orders` **has no handler** for this method; Spring MVC normally returns **405** and a corresponding `Allow` header.

In Spring MVC, a standard GET mapping can serve HEAD; OPTIONS can be handled automatically by the framework. Thus `Allow` may include `HEAD` and `OPTIONS` even when the controller declares only `@GetMapping` and `@PostMapping`. **Test actual framework/version output** instead of hardcoding expected lists.

### 7.2. When Should You Customize the Response?

In many apps, Spring MVC's default response already handles 405. If the system standardizes error formatting on **Problem Details**, you can configure `@RestControllerAdvice`. Be especially careful to preserve **`Allow`**.

```java
package example.api;

import java.util.Set;

import org.springframework.http.HttpHeaders;
import org.springframework.http.HttpMethod;
import org.springframework.http.HttpStatus;
import org.springframework.http.ProblemDetail;
import org.springframework.http.ResponseEntity;
import org.springframework.web.HttpRequestMethodNotSupportedException;
import org.springframework.web.bind.annotation.ExceptionHandler;
import org.springframework.web.bind.annotation.RestControllerAdvice;

@RestControllerAdvice
public class ApiExceptionHandler {

    @ExceptionHandler(HttpRequestMethodNotSupportedException.class)
    public ResponseEntity<ProblemDetail> handleMethodNotAllowed(
            HttpRequestMethodNotSupportedException ex) {

        Set<HttpMethod> supported = ex.getSupportedHttpMethods();

        HttpHeaders headers = new HttpHeaders();
        headers.setAllow(supported != null ? supported : Set.of());

        ProblemDetail problem = ProblemDetail.forStatus(
                HttpStatus.METHOD_NOT_ALLOWED);
        problem.setTitle("Method Not Allowed");
        problem.setDetail(
                "HTTP method " + ex.getMethod()
                + " is not supported for this resource");

        return ResponseEntity
                .status(HttpStatus.METHOD_NOT_ALLOWED)
                .headers(headers)
                .body(problem);
    }
}
```

Explanation:

1. Spring throws `HttpRequestMethodNotSupportedException` when the matched route does not accept the method.
2. `getSupportedHttpMethods()` provides the supported method set determined by the framework.
3. `headers.setAllow(...)` generates the `Allow` header; **do not replace it with a value guessed from the client**.
4. `ProblemDetail` standardizes the body structure while the status remains 405.
5. This handler catches errors dispatched by **Spring MVC**; if a request is blocked earlier in Spring Security, reverse proxy, or API gateway, this handler may not run. Those layers need their own policies/responses.

The snippet writes title/detail in English to match standard HTTP tokens; production apps may localize messages. In real systems, never expose internal route details or stack traces in public responses.

**Compatibility note:** Framework APIs and default behavior may vary across Spring versions/configurations. If the app already extends `ResponseEntityExceptionHandler`, customize the right hook rather than registering two competing handlers.

### 7.3. Common Pitfalls in Spring Security or Gateways

An unauthenticated `PUT /api/orders` request can receive **401** from security filters before Spring MVC checks the method. This does not prove the endpoint supports PUT. To test 405, send valid authentication credentials, proper CSRF configuration, and route the request to the controller.

If a gateway forwards only GET/POST or blocks PUT by policy, clients may receive a status from the **gateway** (e.g., 403/405/404 depending on config) differing from what the backend would emit. Inspect response headers, access logs, and correlation IDs to identify which layer responded.

Avoid global rules like "any method other than GET/POST returns 405" at the gateway if backend resources use PATCH/DELETE. Method policies must align with route contracts and stay synchronized across API version updates.

## 8. Self-Verification with curl

Assume the app runs at `http://localhost:8080` and `/api/orders` requires no authentication in a local learning setup.

### 8.1. Send an Unsupported Method

```bash
curl -i -X PUT http://localhost:8080/api/orders \
  -H "Content-Type: application/json" \
  -d '{"productId":"p-001"}'
```

Expected result: **405** and **`Allow`** header; body depends on framework or exception handler. Do not assert exact token ordering in `Allow`; assert presence/absence of key methods per contract.

### 8.2. Verify Valid GET and POST

```bash
curl -i http://localhost:8080/api/orders

curl -i -X POST http://localhost:8080/api/orders \
  -H "Content-Type: application/json" \
  -d '{"productId":"p-001"}'
```

Per the sample controller, GET returns **200 OK** and POST returns **201 Created** with `Location`. Add auth and validation tests in real applications.

### 8.3. Verify OPTIONS and HEAD

```bash
curl -i -X OPTIONS http://localhost:8080/api/orders

curl -I http://localhost:8080/api/orders
```

`curl -I` sends **HEAD**. A HEAD response has no body even when carrying representation headers. For OPTIONS, inspect actual status and headers; with CORS enabled, an OPTIONS request carrying `Origin` and `Access-Control-Request-Method` may be handled differently.

### 8.4. Verify CORS Preflight Separately

```bash
curl -i -X OPTIONS http://localhost:8080/api/orders \
  -H "Origin: https://app.example.test" \
  -H "Access-Control-Request-Method: PUT"
```

If CORS policy **disallows PUT** from this origin, the preflight may be rejected or lack required CORS headers. This **does not replace** testing an actual PUT to confirm 405. For CORS, test origin, credentials, allowed headers, and methods per policy.

## 9. Automated 405 Testing in Spring

The goal of testing is not only status 405. It must protect **the contract**: which methods a resource actually accepts and that responses include proper headers.

Integration example using **Spring Boot Test, Spring MVC Test (MockMvc), and JUnit 5**:

```java
package example.api;

import static org.hamcrest.Matchers.containsString;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.put;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.header;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.http.HttpHeaders;
import org.springframework.http.MediaType;
import org.springframework.test.web.servlet.MockMvc;

@SpringBootTest
@AutoConfigureMockMvc
class OrderMethodContractTest {

    @Autowired
    MockMvc mockMvc;

    @Test
    void putCollectionIsNotAllowedAndHasAllowHeader() throws Exception {
        mockMvc.perform(put("/api/orders")
                .contentType(MediaType.APPLICATION_JSON)
                .content("{\"productId\":\"p-001\"}"))
            .andExpect(status().isMethodNotAllowed())
            .andExpect(header().string(
                    HttpHeaders.ALLOW, containsString("GET")))
            .andExpect(header().string(
                    HttpHeaders.ALLOW, containsString("POST")));
    }

    @Test
    void supportedMethodsStillWork() throws Exception {
        mockMvc.perform(get("/api/orders"))
            .andExpect(status().isOk());

        mockMvc.perform(post("/api/orders")
                .contentType(MediaType.APPLICATION_JSON)
                .content("{\"productId\":\"p-001\"}"))
            .andExpect(status().isCreated());
    }
}
```

In this example, the two `Allow` assertions only check that `GET` and `POST` appear in the header; a full contract test suite should **parse the token list and compare against the exact expected method set**, especially when modifying routes. If auth or CSRF is enabled, configure mock identities and CSRF tokens properly; never disable production security just to turn a 405 test green.

### 9.1. Scenario Matrix to Test

| Scenario | Test Request | Assertions to Verify |
| --- | --- | --- |
| Unsupported method on collection | `PUT /api/orders` when only GET/POST exist | 405 + accurate `Allow` |
| Normally supported method | `GET /api/orders` | 200 or success code per contract |
| Resource creation | Valid `POST /api/orders` | 201 and `Location` when creating per model |
| Non-existent URI | `GET /api/nonexistent` | Usually 404 |
| Missing authentication | Request to protected API without token | 401 per security contract, verify `WWW-Authenticate` when applicable |
| Insufficient permission | Method exists yet role is blocked | 403 or intentional resource-hiding policy |
| Wrong media type | POST XML to JSON endpoint | 415 when method is allowed and content type unsupported |
| HEAD | HEAD on GET endpoint | Response has no body |
| Plain OPTIONS | OPTIONS without Origin | Verify framework/contract behavior |
| CORS preflight | OPTIONS with Origin and Access-Control-Request-Method | CORS outcome matches policy; do not equate with Allow |
| Request via gateway | PUT through reverse proxy/gateway | Same route policy; no wrong status injected by intermediary |
| Contract change | Add PATCH to resource | PATCH works if designed; Allow and OpenAPI updated together |

### 9.2. Negative Tests Must Use Valid Preconditions

If a `PATCH` endpoint exists yet receives an invalid payload, the request can return **400** or **422** per contract; that is **not** a valid test for 405. To test unsupported methods, use an existing URI with valid authentication so other failure causes do not mask routing.

Similarly, testing `DELETE` on an already-delivered order may return **409 Conflict**, because DELETE is supported yet business state forbids it. That test differs from **having no DELETE mapping**.

## 10. OpenAPI and Public API Contracts

OpenAPI documents operations by **HTTP method and path**. If `/api/orders` only has GET and POST, the specification must not advertise PUT or DELETE on the collection.

Minimal OpenAPI 3.1 example:

```yaml
openapi: 3.1.0
info:
  title: Orders API
  version: 1.0.0
paths:
  /api/orders:
    get:
      operationId: listOrders
      responses:
        '200':
          description: List orders
    post:
      operationId: createOrder
      requestBody:
        required: true
        content:
          application/json:
            schema:
              type: object
              required: [productId]
              properties:
                productId:
                  type: string
      responses:
        '201':
          description: Order created
          headers:
            Location:
              description: URI of the created order
              schema:
                type: string
  # Do not declare put or delete for this collection.
```

**Point to get right:** OpenAPI describes operations that exist; it **does not automatically make** the server emit 405/`Allow` for undeclared methods. Runtime behavior must be tested separately. Add shared error descriptions, response headers, and contract tests so clients know how to handle them.

### 10.1. When Changing Supported Methods

Suppose the team adds `PATCH /api/orders/{id}`. Minimum change workflow:

1. Define payload, update preconditions, permissions, and idempotency.
2. Add controller mapping, validation, and authorization.
3. Update OpenAPI for the exact path/method.
4. Update contract tests covering supported methods, 405, and `Allow`.
5. Check whether gateways, WAFs, CORS, caching, and SDKs/clients permit PATCH.
6. Deploy compatibly with existing clients; monitor 405 rates post-release to catch misconfigurations.

Never just enable PATCH in CORS and think the backend supports PATCH. Nor add `@PatchMapping` while forgetting gateway policies or permissions.

## 11. Useful and Safe Error Handling

### 11.1. What Information Should Be Sent?

A helpful 405 response includes at minimum:

- HTTP status **405**.
- **`Allow`** header listing supported methods.
- Consistent error body per contract (optionally `application/problem+json`).
- Request/correlation ID in headers or logs for tracing.
- Concise message indicating the sent method is unsuitable for the resource, without leaking stack traces or internal implementation details.

Example:

```http
HTTP/1.1 405 Method Not Allowed
Allow: GET, HEAD, POST, OPTIONS
Content-Type: application/problem+json
X-Request-Id: req-8c2d

{
  "type": "about:blank",
  "title": "Method Not Allowed",
  "status": 405,
  "detail": "PUT is not supported on this resource",
  "instance": "/api/orders"
}
```

If clients can self-correct, documentation should point to the **valid method and resource to achieve the business goal**, e.g., use POST to create orders and GET to look them up. Discourage clients from probing every method with side-effecting requests in production.

### 11.2. Caching and Observability

Under HTTP semantics, **405 is heuristically cacheable** if cache conditions and policy allow. When updating route contracts, a stale 405 in an intermediate cache can cause confusion. For APIs requiring errors not to be cached, consider `Cache-Control: no-store` or a cache strategy matching the data type.

Monitor:

- 405 rate by **path template** and method (avoid labeling metrics with dynamic IDs).
- 405 by API version, client version, deployment, and emitting layer (gateway/backend).
- Spikes in 405 after releases: clients sending wrong methods, changed routes, missing gateway/WAF config, or confused preflights.
- Alongside 401, 403, 404, and 415 to separate contract, permission, and content errors.

**Never log secrets or sensitive data** from request bodies solely to investigate 405 codes. Method, route template, status, and correlation ID usually suffice to isolate the issue.

## 12. Common Implementation Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Returning `405` without `Allow` | Violates 405 header requirement; hard for clients to discover contract | Let framework emit or preserve `Allow` in custom handlers |
| Returning `404` for all method errors | Clients cannot tell wrong URI from wrong method | Map resource/method cleanly, test 405 cases |
| Returning `501` for every unmapped controller method | Confuses missing server capability with resource disallowing method | Use 405 when server recognizes method yet resource rejects it |
| Using `405` to express missing permissions | Masks authorization errors and misleads contract | Use 401/403 per semantics and security policy |
| Allowing every method to avoid errors | Exposes uncontracted, potentially unsafe operations | Declare only business-valid methods |
| Hardcoding `Allow: GET, POST` API-wide | Wrong header on resources with PATCH/DELETE/HEAD | Derive from actual route/resource; test after changes |
| Confusing `Access-Control-Allow-Methods` with `Allow` | CORS passes while 405 still lacks mandatory header | Separate method support from cross-origin policy |
| Testing only controllers, bypassing gateways | Misses proxy or security layer rejections | Add end-to-end tests along actual request paths |
| Arbitrarily changing PUT to POST to "fix errors" | Breaks semantics and client idempotency | Read resource contract, fix design or request properly |
| Not managing OpenAPI versions | Generated clients call removed methods | Put contract tests and compatibility checks in CI |

## 13. Practice Exercise and Self-Assessment Questions

### 13.1. Practical Scenario

Design an invoice management API with these rules:

- `GET /api/invoices/{id}`: view an invoice; authorized callers only.
- `POST /api/invoices`: issue a new invoice.
- No edit or deletion operations exist on issued invoices; business adjustments are handled via a separate resource.
- CORS only permits the app at `https://billing.example.test` to call GET/POST with required headers.

Answer:

1. A client sends `DELETE /api/invoices/inv-100` to a resource confirmed to have a GET route. With no DELETE mapping, which response fits? Which header must be present?
2. An unauthenticated client sends GET on the protected API. Why can 401 appear before the router checks the method?
3. A client sends `POST /api/invoices` with `Content-Type: application/xml` when the API only accepts JSON. Which code fits better than 405?
4. A browser wants to send `DELETE` from the origin above. Which method and headers does the preflight send? Under which policy does it fail?
5. If the API has `/api/invoices/{id}/adjustments` using POST to adjust invoices, why should you not open `PUT /api/invoices/{id}` just for "ease of calling"?
6. If a new client gets 405 after deploy, in what order should you inspect OpenAPI, gateway, security, and routing?

### 13.2. Suggested Answers

1. **405 Method Not Allowed** when the method is recognized yet the target resource disallows DELETE; must include `Allow` describing currently supported methods, e.g., `GET, HEAD, OPTIONS` if the server truly supports all three.
2. Security filters can block unauthenticated requests before reaching the controller. **401** reflects missing authentication, saying nothing about whether GET is mapped.
3. **415 Unsupported Media Type** when POST is valid yet the uploaded content format is unsupported.
4. The browser sends **OPTIONS** with `Origin` and `Access-Control-Request-Method: DELETE`; CORS policy disallows DELETE so preflight is rejected. That is a **cross-origin** rule, distinct from `Allow` on 405.
5. Issued invoices carry accounting history that must stay immutable; an adjustment resource explicitly models the business change instead of mutating/overwriting records. Methods must reflect the contract and data invariants.
6. Inspect the actual request (URI, method, headers), OpenAPI contract, `Allow` response, identity/security config, and gateway and backend logs, then compare against the newly deployed version. Verify which layer generated the response.

### 13.3. Completion Checklist

- [ ] Accurately distinguished 405 from 404, 401/403, 415, and 501.
- [ ] Every system-generated 405 response includes an `Allow` header.
- [ ] `Allow` reflects methods of the specific resource rather than an app-wide hardcoded list.
- [ ] CORS policies are designed and tested separately from resource method lists.
- [ ] GET/HEAD/OPTIONS and side-effecting methods are handled per HTTP semantics.
- [ ] Spring endpoints are tested with valid identity, route, and content type requests.
- [ ] Custom Problem Details error responses preserve `Allow`.
- [ ] OpenAPI, gateway, server, and contract tests describe the exact same API.
- [ ] Method changes are rolled out with versioning, monitoring, and client guidance.

## 14. Conclusion

**405 Method Not Allowed** is the standard response when the server recognizes an HTTP method yet **the target resource does not support that method**. The **`Allow`** header is mandatory in a 405 response, informing clients of available methods. This differs from **501** (server lacks implementation of the capability/method), **404** (resource not found), **401/403** (authentication or authorization issues), and **415** (unsupported media type).

In a REST API with a clear contract, handling 405 starts from **resources, URIs, and method semantics**, then checking routing, security, CORS, gateways, and error handling. When implementing in Spring MVC, you can rely on defaults or customize bodies with Problem Details, while always **preserving the `Allow` header and testing along real request paths**.
