# 301, 302, 303, 307, 308 and Preserving Methods During Redirection

## 1. Why Does HTTP Redirection Matter in REST APIs?

In a REST API, resources are identified by URIs, operations are expressed through HTTP methods, and outcomes are conveyed via status codes. The **3xx (redirection)** class lets the server direct the client to another URI or to a resource representing the result of an operation. However, **not all 3xx codes preserve the HTTP method**.

Suppose an ordering app has an old endpoint:

~~~http
POST /v1/orders HTTP/1.1
Host: api.example.test
Content-Type: application/json
Idempotency-Key: req-demo-001

{"sku":"BOOK-01","quantity":2}
~~~

When the API moves to a new path /v2/orders, the question is not only which URL to return. The client must know **whether to continue sending POST or switch to GET**, whether to resend the body, whether credentials can be forwarded, and whether the redirect destination should be cached.

- If the client changes POST to GET, the order creation request may fail to execute at the new endpoint.
- If the client keeps POST but resends unintentionally, the business logic must not create duplicate orders.
- If the new URI is on another host, authorization headers and cookies may not be forwarded automatically for security reasons.
- If the redirect is cached for a long time, reverting back to the old endpoint may not take effect immediately for all clients.

**Lesson goal:** choose accurately among **301, 302, 303, 307, and 308** based on redirect intent, duration, and method/body preservation; design clear REST contracts; write and test redirect responses in Java/Spring or equivalent technologies.

> **Mnemonic rule:** 301/302 have a historical exception for POST; 303 directs to a retrieval request (usually GET); 307/308 are designed not to change the method. The 301/308 pair carries permanent relocation semantics, while 302/307 carries temporary semantics.

## 2. What Does a Redirect Response Contain?

A typical redirect response includes:

~~~http
HTTP/1.1 307 Temporary Redirect
Location: /v2/orders
Cache-Control: no-store
Content-Length: 0
~~~

Components:

| Component | Role | API Design Notes |
|---|---|---|
| **3xx Status** | Indicates the redirect type and next-step semantics | Must be chosen by method, intent, and duration |
| **Location** | URI reference the client can use for the next request | Can be an absolute URI or relative reference; the client resolves it against the previous request's URI |
| **Cache-Control** | Directives on cacheability and lifetime of the response | Especially important with 301/308, which are easily remembered |
| **Response body** | May describe the redirect for human readers or non-following clients | Not a vehicle for forwarding the old request body |
| **Security headers** | Cache policies, cookies, CORS, etc. | Never assume credentials are always forwarded to a new host |

The server **sends the 3xx response back to the client**, and the client decides whether to make a new request to the URI in Location. Redirection is not internal proxying: if the client does not support, disallow, or automatically follow redirects, the flow stops at the 3xx response.

### 2.1. Distinguishing Method, Request Body, and Redirect

- **Method:** GET, HEAD, POST, PUT, PATCH, DELETE... defines the operation's semantics.
- **Body:** the request payload, such as order-creation JSON. Preserving the method does not automatically guarantee the client can replay the body if it was streamed once.
- **Target URI:** the URI of the next request, which may differ in host, path, or query.
- **Follow redirect:** client behavior of issuing an additional request, not a server action performed on the client's behalf.

These details must be documented in the API contract; never simply write "returns a redirect when the endpoint changes."

## 3. Comparison Table of the Five Status Codes

| Code | Common Name | Meaning of Target URI | After POST, What Can/Does the Client Mainly Do? | Method Preserved? | Typical Use Case |
|---|---|---|---|---|---|
| **301** | Moved Permanently | Resource address moved permanently | Historically, clients **may** switch POST to GET when following | **Not guaranteed** for POST | Old GET URI replaced with permanent canonical URI |
| **302** | Found | Resource temporarily accessed at another URI | Historically, clients **may** switch POST to GET when following | **Not guaranteed** for POST | Temporary redirect for GET during maintenance or routing |
| **303** | See Other | Result or related resource needs to be **retrieved** | Perform a retrieval request, **usually GET** (may be HEAD) | **Does not** keep write method | After POST, direct to result page/resource |
| **307** | Temporary Redirect | Temporary alternate URI | Keeps POST when auto-following | **Yes: client must not change method** | Temporarily move POST/PUT/PATCH endpoint while preserving operation semantics |
| **308** | Permanent Redirect | Permanent alternate URI | Keeps POST when auto-following | **Yes: client must not change method** | Permanently move write endpoint to new path |

**HTTP standard note:** the 301/302 exception is specifically defined to allow clients to **change POST to GET** for historical compatibility. It does not mean the server "forces" every client to change POST to GET, nor arbitrarily changes every method to GET. Meanwhile, 307/308 have an explicit rule: clients **MUST NOT change the request method** when automatically redirecting. That is why they are usually better suited for write operations that must move to another endpoint.

**303 is not a "temporary relocation" equivalent to 302.** It tells the client that the response to the current operation can be found via a retrieval request to another URI, typically a result page/resource. It is especially useful for the POST/Redirect/GET pattern.

### 3.1. Four Questions to Pick a Code Quickly

1. **Do you want the client to fetch a result resource via GET/HEAD after a write operation?** Choose **303** when the contract wants this behavior.
2. **Must the original method—including POST/PUT/PATCH/DELETE—be preserved?** Choose **307** if temporary or **308** if permanent.
3. **Is this a permanent URI change for a resource only queried via GET/HEAD?** **301** usually fits; **308** can also be used if explicit method-preservation semantics are desired.
4. **Is this a temporary relocation of a GET/HEAD read operation?** **302** may suffice; if strict method-preservation rules matter, choose **307**.

Picking the right code only solves HTTP semantics. The API still must evaluate real clients, authentication, redirect support, caching, and transactions with side effects.

## 4. What Happens When a POST Encounters a Redirect?

### 4.1. POST + 301 or 302: Historical Uncertainty

~~~http
POST /v1/orders HTTP/1.1
Host: api.example.test
Content-Type: application/json

{"sku":"BOOK-01","quantity":2}

HTTP/1.1 302 Found
Location: /v2/orders
~~~

Some clients following the redirect **may** send the next request as:

~~~http
GET /v2/orders HTTP/1.1
Host: api.example.test
~~~

Then the order-creation body does not accompany the GET. Other clients may keep POST depending on their implementation and configuration. Therefore, you cannot design a POST contract assuming that 301 or 302 will always preserve the original request.

**Failure scenario:** an old API returns 302 from POST /v1/orders to /v2/orders, but /v2/orders only accepts POST; the client switches to GET and gets 405 Method Not Allowed or unexpected data. The fix here is changing to a code whose semantics match the goal, such as 307/308, along with client testing.

### 4.2. POST + 303: Retrieving the Result via GET

~~~http
POST /checkout HTTP/1.1
Host: api.example.test
Content-Type: application/json

{"cartId":"cart-42"}

HTTP/1.1 303 See Other
Location: /orders/ord-42
~~~

The follow-up request is typically:

~~~http
GET /orders/ord-42 HTTP/1.1
Host: api.example.test

HTTP/1.1 200 OK
Content-Type: application/json

{"id":"ord-42","status":"PENDING_PAYMENT"}
~~~

The key point is **do not replay POST /checkout** at the new URI. The client retrieves a resource representing the result of the executed operation. For HEAD requests, HTTP permits using HEAD as the retrieval request when handling 303; do not claim every 303 must turn into GET in every situation.

### 4.3. POST + 307 or 308: Preserving the Method

~~~http
POST /v1/orders HTTP/1.1
Host: api.example.test
Content-Type: application/json
Idempotency-Key: req-demo-001

{"sku":"BOOK-01","quantity":2}

HTTP/1.1 308 Permanent Redirect
Location: /v2/orders
~~~

When the client supports and chooses to follow the redirect, the request at the target still uses POST:

~~~http
POST /v2/orders HTTP/1.1
Host: api.example.test
Content-Type: application/json
Idempotency-Key: req-demo-001

{"sku":"BOOK-01","quantity":2}
~~~

**307 and 308 prohibit clients from changing POST to GET** when auto-following redirects. The body and relevant headers are normally resent by the client to preserve operation semantics, though some clients cannot replay streaming bodies, block redirects, or strip sensitive headers across origins. Thus, you must test **body replay capability** and authentication behavior on supported clients.

### 4.4. Visual Comparison of the Two Behaviors

~~~mermaid
flowchart TB
    A[Client sends POST /old] --> B{Response from server}
    B -->|303 See Other| C[Client retrieves /result with GET or HEAD]
    B -->|307 Temporary Redirect| D[Client resends POST to /new]
    B -->|308 Permanent Redirect| E[Client resends POST to /new permanently]
    B -->|301/302| F[POST may be changed to GET by client]
    C --> G[Read result representation]
    D --> H[New endpoint processes POST operation]
    E --> H
    F --> I[Must verify each client's behavior]
~~~

## 5. Choosing Codes for Real REST Scenarios

| Scenario | Suggested Code | Reason and Conditions |
|---|---|---|
| GET /articles/old-slug permanently moved to canonical /articles/new-slug | **301** | Announces permanent canonical location; fits read resources |
| GET /catalog temporarily routed to /catalog-preview | **302** | Temporary routing for GET; configure caching appropriately |
| POST /checkout succeeded, want user to view /orders/42 via GET | **303** | POST/Redirect/GET, prevents browser from replaying POST on result page refresh |
| POST /v1/orders temporarily moved to /v2/orders while still creating orders via POST | **307** | Preserves method for write request; target must implement same semantics |
| PUT /v1/users/42 permanently replaced by /v2/users/42 | **308** | Preserves PUT and body when client follows redirect |
| PATCH /v1/orders/42 temporarily moved to equivalent endpoint | **307** | Does not auto-convert PATCH to GET |
| DELETE /v1/items/42 permanently moved to /v2/items/42 | **308**, if policy allows | Must preserve DELETE and verify permissions/deletion event at target |
| POST creates resource and immediately returns result to API client | **201 Created** usually fits better than redirect | 201 can include Location of new resource, **not** a 3xx |
| Async job newly accepted, not yet completed | **202 Accepted**, with progress-tracking contract | 202 does not prove completion; can use status URI |

The codes in the table are intent-based guidelines. An API contract letting clients manually handle Location may also fit better than automatic redirects. Align clearly on **which clients will call the API, redirect-following capabilities, desired experience, and consequences if not followed**.

### 5.1. GET and HEAD When Relocating

For GET, 301/302/307/308 all typically lead to **GET at the target**; the main differences are permanence and cacheability. With HEAD, the client continues querying metadata without requesting a response body. 303 also allows a retrieval request via GET or HEAD; do not use 303 to indicate resending a write request.

If the old URI is only a long-lived alias for a read resource, 301 is a familiar choice with broad compatibility. Choose 308 when you want explicit method-preservation rules or the route also handles unsafe operations.

### 5.2. PUT, PATCH, and DELETE

PUT is defined as idempotent at the HTTP semantics level: repeating the same valid PUT aims to produce the same target resource state (though auxiliary logging/side effects may occur). DELETE also has idempotent semantics. **PATCH is not inherently idempotent**; a PATCH like "increment quantity by 1" can multiply its effect if resent. POST is likewise not inherently idempotent.

Thus, 307/308 preserve the method but **do not make an operation idempotent**. When clients or proxies retry requests, you still need idempotency keys, unique constraints, versions/ETags, If-Match preconditions, or appropriate business controls. Do not change a write operation's HTTP method just to "pass through redirects more easily."

## 6. When to Use 303: The POST/Redirect/GET Pattern

The **Post/Redirect/Get (PRG)** pattern is common in forms or navigable web apps:

~~~mermaid
sequenceDiagram
    participant U as Browser
    participant API as REST API
    participant DB as Database
    U->>API: POST /checkout
    API->>DB: Record order once
    DB-->>API: orderId=42
    API-->>U: 303 See Other, Location: /orders/42
    U->>API: GET /orders/42
    API-->>U: 200 OK, order representation
    Note over U,API: Refreshing the result page repeats GET, not the initial POST
~~~

Benefits:

- Separates the state-changing operation from the read-only result page request.
- Allows the result page URL to be bookmarked or shared within access permissions.
- Reduces the risk of browser refresh resubmitting the POST form right after receiving 303.
- Helps identify the resource representing the command's outcome.

**Limitations:** PRG is not a complete business deduplication mechanism. Users can click submit twice before receiving 303; networks can time out before the client receives the response. The server must still enforce idempotency and prevent duplicate writes when appropriate.

For REST APIs consumed by mobile apps or service-to-service callers, **201 Created + Location** is sometimes more direct and easier to consume than 303. Choose 303 when you want the client to actively issue a retrieval request to the result URI per documented contract.

### 6.1. 201 Created Has Location, Not a Redirect

~~~http
HTTP/1.1 201 Created
Location: /orders/42
Content-Type: application/json

{"id":"42","status":"CREATED"}
~~~

This response **does not require the client to automatically follow Location**, because the status is 201. Location merely identifies the newly created resource (per its corresponding semantics). If you want the client to automatically retrieve a result URI with GET or HEAD, design 303 for the appropriate case.

### 6.2. 202 Accepted and Asynchronous Outcomes

If order creation is processed via a queue, the initial response can be 202 with a progress URI:

~~~http
HTTP/1.1 202 Accepted
Location: /operations/op-42
Retry-After: 3
Content-Type: application/json

{"operationId":"op-42","status":"PENDING"}
~~~

The client needs a contract to query/poll status. Once the operation completes, the status endpoint can return 303 to the result resource if the API chooses that approach. A prerequisite is that completion is reliably confirmed; never use 303 as a substitute for queue or transaction tracking.

## 7. Temporary vs. Permanent Endpoint Relocation

### 7.1. Temporary Relocation with 302 or 307?

Ask: **Must the request at the target carry the original method?**

- A catalog GET resource temporarily served at a standby endpoint: 302 is usually easy to use.
- POST or PATCH temporarily routed to another endpoint with the same semantics: 307 fits better because the method must not change.
- If you only want the client to view a confirmation page after a command was processed, 303 expresses that more accurately than 307.

Avoid using 307 as a generic failover solution before ensuring the target endpoint has matching authorization, data ownership, rate limits, and side-effect handling. Redirects can change origins and lose credentials or violate network policies.

### 7.2. Permanent Relocation with 301 or 308?

- **301:** very common for GET/HEAD when changing slugs, restructuring URIs, or establishing canonical URIs.
- **308:** explicitly declares permanent relocation **without changing the method**. Useful when the old route accepted POST/PUT/PATCH/DELETE and the target API shares the same contract.

**Do not rush into permanent redirects** during experimentation: clients, proxies, or caches may remember the new URI, making rollback harder. While migration is still stabilizing, use 307 with bounded caching, then switch to 308 after verifying compatibility.

### 7.3. A Plan for Migrating v1 to v2

1. **Identify contract changes:** does the v2 endpoint keep the same method, schema, authorization, business outcomes, and error conditions?
2. **Test real clients:** do browsers, CLIs, SDKs, mobile apps, server-to-server callers, and proxies/API gateways auto-follow 307/308 and replay bodies?
3. **Bring up the target first:** the new endpoint is live, has sufficient capacity, telemetry, and verified correctness and idempotency.
4. **Controlled routing:** consider 307 during the transition phase when method preservation is needed; use 308 once the new path is stable and intended to be permanent.
5. **Monitor the old flow:** 3xx rate, clients failing to follow, 401/403/405 errors at the target, redirect loops, and added latency.
6. **Update contracts:** OpenAPI, SDKs, docs, examples, and deprecation notices; encourage clients to call the new URI directly.
7. **Retire the old path on schedule:** once the compatibility window ends, return the designed result (such as 410 Gone for retired resources) if it fits the contract, instead of leaving unowned redirects forever.

**One redirect adds at least one extra HTTP round trip** when the client follows it. For low-latency or high-volume APIs, migrating clients directly to the new URI is usually better than treating redirects as a permanent primary transport path.

## 8. Caching and Lifetimes of Redirects

"Permanent" semantics and cacheability are related, but **not completely synonymous**:

| Code | Typical Cacheability | Design Action |
|---|---|---|
| **301** | Belongs to responses eligible for heuristic freshness if cache rules match | Be cautious with permanent URI moves; set intentional cache policies |
| **308** | Similar to 301 in permanent semantics and eligible for heuristic caching | Consider rollback impact, especially when clients remember the new location |
| **302** | Should not be assumed to stay cached long by default without explicit freshness | Set Cache-Control per temporary requirements |
| **303** | Cached only when applicable conditions are met, usually needing explicit freshness | Do not treat PRG redirects as stable resources to cache arbitrarily |
| **307** | Should not be assumed to stay cached long by default without explicit freshness | Set a cache policy suited to the redirect duration |

Cacheability **also depends on the request method, Cache-Control, HTTP caching rules, and client behavior**. Never assume a 308 after POST is cached identically by every proxy/browser as a 308 after GET.

Example wanting clients to re-check a temporary redirect path on every access:

~~~http
HTTP/1.1 307 Temporary Redirect
Location: /v2/orders
Cache-Control: no-store
~~~

Example permanently moving a GET URI with an explicit freshness policy:

~~~http
HTTP/1.1 301 Moved Permanently
Location: /articles/new-slug
Cache-Control: public, max-age=3600
~~~

The max-age value in the example is illustrative, not a universal optimum. For authenticated endpoints or private responses, never blindly use public; cache policies must match the data and security model.

## 9. Location and Correctness of the Target URI

### 9.1. Relative and Absolute URIs

Both can be valid when the target resolves properly:

~~~http
Location: /v2/orders
~~~

~~~http
Location: https://api.example.test/v2/orders
~~~

Relative URIs are convenient within the same origin, avoiding hard-coding hosts across environments. Absolute URIs state the target host explicitly and are necessary when switching origins, though you must validate proxy headers, HTTPS scheme, port, and any user-supplied URLs.

**Warning:** If a backend behind a reverse proxy builds redirects from untrusted Host or X-Forwarded-* headers, wrong schemes/hosts or open redirects can occur. Only trust forwarded headers from trusted proxies and enforce allowlists of allowed hosts/targets when generating Location.

### 9.2. Path, Query, and Resource Semantics

A redirect should not drop parameters affecting business logic or expose sensitive information:

- Moving GET /search?q=java&page=2 to a new endpoint needs to preserve query semantics if still supported by the contract.
- Moving POST /v1/orders to /v2/orders must verify whether the target schema and headers are compatible.
- Never place access tokens, API keys, or sensitive data into Location/query strings.
- If request bodies are signed against the path, changing the path can invalidate signatures; the signing contract must be updated.
- Never redirect a DELETE to another endpoint if it implies deleting a different resource type; redirects must preserve the published operation semantics.

API documentation should provide **sample 3xx responses, Location, client behavior, and the sunset date of the old URI**. If clients are expected not to follow redirects automatically, specify how the application reads Location and constructs the next request.

## 10. Security During Redirects in REST APIs

### 10.1. Cross-Origin Redirects

If redirecting from api.example.test to api-new.example.test, clients may not automatically forward Authorization or Cookies. This protects sensitive credentials, not a bug to fix by unconditionally forwarding every credential.

- For **Bearer tokens**, verify audience, issuer, scopes, and policies permitting the token at the target.
- For **Cookies**, domain, SameSite, Secure, and browser policies govern whether cookies are sent.
- For **browser CORS**, redirects, preflights, and cross-origin requests have specific constraints; test against actual browsers and production policies.
- For **mTLS or request signatures**, changing host/path may alter authentication mechanisms, certificates, and signed payloads.

**Copying Authorization headers to untrusted origins is discouraged** just to make 307/308 succeed.

### 10.2. HTTPS and Insecure Redirects

If an API receives sensitive data, clients should call HTTPS directly. Redirecting HTTP to HTTPS does not replace transport security when the initial request already sent a sensitive body over HTTP. Redirecting HTTPS to HTTP creates a downgrade risk and many clients refuse to follow it.

For browser-based websites, HSTS helps browsers enforce HTTPS on policy-enabled hosts, though it cannot be assumed as a guarantee for all REST clients. Certificate management, base URLs, and proxy configuration are part of the design.

### 10.3. Open Redirects and SSRF

Never let clients freely pick any target URI via parameters like nextUrl and return:

~~~http
HTTP/1.1 302 Found
Location: https://untrusted.example/collect
~~~

If redirect parameters are uncontrolled, attackers can lure users or automated clients to spoofed hosts, leaking data via URLs or creating SSRF risks when clients/backends follow redirects. Enforce host/scheme allowlists, validate URLs after normalization, and prefer internal path references when appropriate.

### 10.4. Retries, Body Replay, and Side Effects

307/308 can cause clients to replay the request body to the new endpoint. If the old endpoint **already executed business logic before returning the redirect**, the action could run twice. For order creation or payment POSTs:

1. Decide on redirection before executing side effects if the goal is merely changing URIs.
2. Ensure the target endpoint checks permissions, idempotency keys, and business invariants.
3. Use unique constraints/transactions and proper deduplication; never assume clients are perfect.
4. Test client timeouts, reconnects, proxy retries, and duplicate callbacks.
5. Record a correlation ID to reconcile requests before and after redirection.

Even when a redirect preserves the method, **business-level exactly-once execution is the application design's responsibility**, not an automatic property of HTTP redirects.

## 11. Example Implementation in Java/Spring

### 11.1. Returning 308 When Moving a POST Endpoint

Code illustrates Spring Web; the target URI must actually support POST with an equivalent contract:

~~~java
import java.net.URI;
import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
class LegacyOrderRedirectController {

    @PostMapping("/v1/orders")
    public ResponseEntity<Void> movedPermanently() {
        return ResponseEntity
                .status(HttpStatus.PERMANENT_REDIRECT) // 308
                .location(URI.create("/v2/orders"))
                .build();
    }
}
~~~

The server does not copy the body from the old request to the new request. It returns 308 and Location; **the client** is responsible for creating the new POST request when opting to follow the redirect. Hence, the backend at /v1/orders must not save an order before redirecting.

If the move is temporary, change the status to HttpStatus.TEMPORARY_REDIRECT (307) and set an appropriate cache policy:

~~~java
return ResponseEntity
        .status(HttpStatus.TEMPORARY_REDIRECT)
        .location(URI.create("/v2/orders"))
        .header("Cache-Control", "no-store")
        .build();
~~~

This is a response fragment inside a controller method, not standalone code compilable outside a method.

### 11.2. Using 303 for POST/Redirect/GET

In the next example, OrderService is assumed to provide an idempotent order-creation method. This is part of the business contract that must be implemented and tested separately:

~~~java
import java.net.URI;
import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.*;

@RestController
class CheckoutController {
    private final OrderService orderService;

    CheckoutController(OrderService orderService) {
        this.orderService = orderService;
    }

    @PostMapping("/checkout")
    public ResponseEntity<Void> checkout(
            @RequestBody CheckoutRequest request,
            @RequestHeader("Idempotency-Key") String key) {

        String orderId = orderService.createOnce(request, key);

        return ResponseEntity
                .status(HttpStatus.SEE_OTHER) // 303
                .location(URI.create("/orders/" + orderId))
                .build();
    }

    @GetMapping("/orders/{id}")
    public ResponseEntity<OrderView> findOrder(
            @PathVariable String id) {
        return ResponseEntity.ok(orderService.getView(id));
    }
}
~~~

OrderService, CheckoutRequest, and OrderView are illustrative application models. **createOnce** must enforce server-side idempotency and validate input; the method name does not automatically guarantee it. The GET /orders/{id} endpoint must also verify that the caller is authorized to view that order.

### 11.3. 301/302 for GET

~~~java
import java.net.URI;
import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
class CatalogRedirectController {

    @GetMapping("/old-catalog")
    public ResponseEntity<Void> permanentGetRedirect() {
        return ResponseEntity
                .status(HttpStatus.MOVED_PERMANENTLY) // 301
                .location(URI.create("/catalog"))
                .build();
    }

    @GetMapping("/preview")
    public ResponseEntity<Void> temporaryGetRedirect() {
        return ResponseEntity
                .status(HttpStatus.FOUND) // 302
                .location(URI.create("/catalog-preview"))
                .header("Cache-Control", "no-store")
                .build();
    }
}
~~~

Configure routes to avoid loops: /catalog must never redirect back to /old-catalog. If paths contain IDs or complex queries, build URIs with proper URI encoding tools instead of concatenating raw user strings.

## 12. Testing Redirects at Two Levels

### 12.1. Testing the Response Contract with MockMvc

MockMvc verifies that the controller returns the right status and Location, yet **does not inherently prove real clients will follow the redirect and preserve the method/body**.

~~~java
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.header;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.WebMvcTest;
import org.springframework.test.web.servlet.MockMvc;

@WebMvcTest(LegacyOrderRedirectController.class)
class LegacyOrderRedirectControllerTest {

    @Autowired
    private MockMvc mvc;

    @Test
    void redirectsPostPermanentlyToNewEndpoint() throws Exception {
        mvc.perform(post("/v1/orders")
                .contentType("application/json")
                .content("{\"sku\":\"BOOK-01\",\"quantity\":2}"))
            .andExpect(status().is(308))
            .andExpect(header().string("Location", "/v2/orders"));
    }
}
~~~

To conclude that the method is preserved when **following** a redirect, you need an **integration/end-to-end test** running through a real HTTP client and a target endpoint recording the method, body, content type, idempotency key, and business result.

### 12.2. Manual Verification with curl

Send a request to observe the 3xx response without auto-following:

~~~bash
curl -i \
  -H 'Content-Type: application/json' \
  --data '{"sku":"BOOK-01","quantity":2}' \
  http://localhost:8080/v1/orders
~~~

Add --location (-L) so curl attempts to follow the redirect:

~~~bash
curl --location --verbose \
  -H 'Content-Type: application/json' \
  --data '{"sku":"BOOK-01","quantity":2}' \
  http://localhost:8080/v1/orders
~~~

In this example, **--data automatically selects POST**, so adding --request POST or -X POST is unnecessary. Forcing the method with -X while testing redirects can mislead because curl keeps that method override across scenarios. With 307/308, confirm the target endpoint receives POST and the payload; with 303, verify the redirected request is GET (or HEAD as applicable).

**Security note:** --verbose can print URLs, headers, and sensitive data. Only test against permitted environments and dummy data; never share logs containing Authorization, Cookies, or personal data.

### 12.3. Required Test Matrix

| Test | Initial Request | Returned Code | Expected Outcome to Verify |
|---|---|---|---|
| Canonical URI | GET /old | 301 | Client reaches GET /new; appropriate caching |
| Temporary GET reroute | GET /old | 302 | GET /new; cache does not persist too long |
| PRG | POST /checkout | 303 | GET /orders/{id}; no repeated POST on refreshing result page |
| Temporary POST move | POST /v1/orders | 307 | POST /v2/orders; correct body and business data |
| Permanent PUT move | PUT /v1/item/1 | 308 | PUT /v2/item/1; content and preconditions preserved |
| PATCH/DELETE | PATCH or DELETE /v1/... | 307/308 | Method unchanged; no unintended duplicate effects |
| HEAD | HEAD /old | 301/302/307/308 | Verify method and no-body retrieval behavior |
| Cross-origin | POST to another host | 307/308 | Credentials, TLS, CORS, signatures, and redirect policy controlled |
| Loop | GET A -> B -> A | Any 3xx | Client does not hang forever, alerts and route fix applied |
| Non-following client | Any | Any 3xx | SDK/app handles Location or reports clear message |
| Streaming/non-replayable body | POST stream | 307/308 | Client handles or errors cleanly; no data loss |

### 12.4. Test Business Outcomes Too

For order-creation endpoints, also verify:

- Total created orders match **idempotency keys** and valid requests.
- Both old and new endpoints enforce authentication, authorization, replay protection, and validation.
- Request timeouts followed by retries do not create extra orders or double-charge.
- Callback/payment states reconcile after retries, including partner failures and timeouts.
- CORS, gateway, WAF, rate limits, trace IDs, and metrics still work on the new URI.
- No 3xx loops, wrong-origin Locations, or token leaks in URLs/logs.

This is what proves safe redirection for write operations, rather than merely seeing the right status code.

## 13. OpenAPI and Redirect Contract Documentation

For REST APIs using OpenAPI, explicitly document responses with Location, their meaning, and how clients must handle them. Example illustrating a permanently moved endpoint:

~~~yaml
paths:
  /v1/orders:
    post:
      summary: Old endpoint for creating orders
      description: >
        Use /v2/orders. A client following 308 must preserve
        the POST method and applicable request content.
      responses:
        '308':
          description: Permanent redirect to the new order endpoint
          headers:
            Location:
              description: New endpoint URI
              schema:
                type: string
                format: uri-reference
        '401':
          description: Authentication required or invalid
        '403':
          description: Not authorized
~~~

This is only **part** of an OpenAPI definition; in real implementations you must document requestBody, security schemes, success responses, validation, and contract examples for `/v2/orders`. Depending on OpenAPI version and tooling, some code generators or HTTP clients **do not automatically follow 308**. Never assume declaring a 308 response makes SDKs handle it properly.

Migration documentation should record:

1. Old URI and new URI; whether the host changes.
2. Method, body, Content-Type, Accept, auth scope, idempotency key, and preconditions to preserve.
3. Exact 3xx status, Location, and caching policy.
4. Redirect start date, old API sunset window, and handling for non-following clients.
5. Typical error cases: 401, 403, 405, redirect loops, invalid Location, non-replayable body.
6. When clients should update their base URL to **call the new endpoint directly**, avoiding an extra hop.

## 14. Common Design Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Using 302 for POST when method/body must be kept | Client may switch to GET | Use 307/308 and test with real clients |
| Using 307 to point to a result page after POST | Client replays POST to a GET-only URI | Use 303 for PRG or 201 for resource creation |
| Assuming 301 always preserves POST | Wrong due to historical exception | Do not use 301 when POST must be preserved |
| Treating 303 as synonymous with 302 | Confuses "view result" with "temporary relocation" | Decide based on the next request's intent |
| Omitting Location or building wrong URI | Client cannot determine destination | Verify scheme, host, path, and encoding |
| Redirecting from old endpoint after executing side effects | Can duplicate effects when client follows redirect | Redirect before processing, enforce idempotency |
| Using 308 too early and later rolling back the path | Caches/clients still remember new URI | Use 307 with controlled caching during trials |
| Forwarding Authorization to untrusted hosts | Credential leakage | Enforce trust policies and separate auth at target |
| Redirecting HTTPS to HTTP | Data exposure risk or client refusal | Use HTTPS end-to-end, verify proxy settings |
| Assuming every SDK follows 3xx | Client fails or drops body | Contract-test across supported clients |
| Using redirects as a transaction retry mechanism | Duplicate orders/payments | Idempotency, state machines, reconciliation |
| Checking only MockMvc responses | Unknown which method real clients send at target | Run end-to-end redirect integration tests |

## 15. Practical Exercises

### Exercise 1: Choose the Appropriate Code

Pick a code and explain:

1. API GET /products/old-id has a new permanent canonical URI /products/new-id.
2. API POST /orders temporarily moves to a new service while still requiring POST to create orders.
3. After POST /checkout creates an order, the browser needs to open /orders/42 using GET.
4. API PUT /v1/profiles/42 permanently moves to /v2/profiles/42 and must preserve the body.
5. GET /news temporarily redirects to /news-preview during a maintenance window.

**Suggested answers:** (1) 301, or consider 308; (2) 307; (3) 303; (4) 308; (5) 302 or 307 if emphasizing method preservation. Answers must include assumptions about caching, clients, and the target URI contract.

### Exercise 2: Spot the Contract Bug

The old API returns:

~~~http
HTTP/1.1 302 Found
Location: /v2/orders
~~~

The client calls POST /v1/orders with JSON; after auto-following 302, the v2 endpoint returns 405 Method Not Allowed.

**Question:** What likely happened? Does changing the status to 307 solve the whole problem?

**Hint:** The client may have switched POST to GET. 307 preserves the method when clients follow it, yet you still must check body replay, authentication, idempotency, schema, and the target route. Test in practice to confirm.

### Exercise 3: Temporarily Relocating a Payment API

A POST /payments API runs behind a gateway and needs to be temporarily moved to another host. The new host does not accept the old host's token, and mobile clients cannot replay streaming bodies.

**Question:** Should you immediately return 307 to all clients?

**Hint:** Not yet. Semantically 307 fits preserving POST, but the architecture does not yet satisfy auth and body replay. Redesign the contract, update clients, keep the gateway/proxy at a trusted origin when suitable, or provide compatible migration. Never blindly forward tokens to another host.

### Exercise 4: Write Tests

Write a test proving POST /v1/orders returns 308 and Location /v2/orders, followed by an integration test confirming /v2/orders receives the right POST, JSON, and idempotency key. Simulate a client refusing to follow redirects and a client exceeding max redirects to verify error observability.

**Hint:** MockMvc only proves the 308 response and Location. Verifying method/body preservation requires a real HTTP client; use a mock target endpoint that logs the incoming request. Do not use live payment transactions in tests.

## 16. Pre-Release Redirection Checklist

- [ ] Clearly identified whether this is a **URI move**, a **temporary reroute**, or **result retrieval after a write**?
- [ ] Selected 301/302/303/307/308 accurately for the duration and desired method?
- [ ] If POST/PUT/PATCH/DELETE must be preserved, used 307/308 and tested method/body?
- [ ] If using PRG, do clients follow 303 with GET/HEAD and does the result cause no new side effects?
- [ ] Distinguished 201 Created + Location and 202 Accepted from 3xx redirect responses?
- [ ] Location is valid, properly encoded, with no spoofed host or loop?
- [ ] Appropriate Cache-Control selected, especially for permanent redirects?
- [ ] Target preserves business contract, validation, content type, auth, and authorization?
- [ ] No tokens/sensitive data in URIs; no credential forwarding across untrusted origins?
- [ ] Tested actual supported clients, including SDKs, browsers, CLIs, and non-replayable bodies?
- [ ] Old endpoint executes no side effects before redirecting; target enforces deduplication/safe retries?
- [ ] Updated OpenAPI, deprecation docs, SDKs, monitoring, and old-URI retirement plan?

## 17. Conclusion

**301 and 302** express permanent and temporary URI moves respectively, yet for historical compatibility, clients **may convert POST to GET**. **303** directs the client to another URI to retrieve a result representation, commonly used for **POST/Redirect/GET**. **307 and 308** represent temporary and permanent moves respectively with the rule that clients **must not change the method** when auto-following redirects.

In REST APIs, picking the right status is only the first step. A reliable redirection design must preserve **business intent, request payloads when needed, access control, caching policies, idempotency, and client compatibility**. Test both the 3xx response and the actual request arriving at the target so changing URIs does not silently alter HTTP semantics or introduce subtle integration bugs.
