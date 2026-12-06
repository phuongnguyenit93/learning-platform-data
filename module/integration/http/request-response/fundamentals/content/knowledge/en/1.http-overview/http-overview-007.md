# Stateless HTTP and Its Meaning at the Protocol Level

## 1. The Big Picture: Why Is HTTP Called Stateless?

Suppose a customer opens a product page, signs in, adds two notebooks to their cart, and then views their orders. The application continuously exchanges data with the server using HTTP. Learners often ask: **If HTTP is a stateless protocol, how does the server remember the signed-in account and the newly created cart?**

The answer lies at the boundary between the **protocol** and the **application**:

> **HTTP is stateless at the protocol level:** each request is an independent request message with a corresponding response; HTTP itself does not require the server to maintain an "application conversation" across requests in order to know what the next request means. **The application can still—and usually must—store state**, such as account data, login sessions, carts, or orders.

HTTP provides a shared communication language: the **URL** identifies the destination, the **method** describes the desired action, **headers** carry context and conditions, the **body** contains data when needed, and the **status code** along with the response indicates the result. The protocol mechanism does not inherently decide whether the user "signed in during the previous step" or "is on the checkout page"; those meanings are expressed by the application using information in the request or data on the server.

In the **INTEGRATION_HTTP_REQUEST_RESPONSE_FUNDAMENTALS** module, understanding statelessness helps avoid three mistakes: treating the same connection as the same login session; assuming HTTP cannot use cookies/sessions; and believing that resending a request after a timeout is always safe.

## 2. Two Protocol-Independent Requests Can Be Closely Related in Business Logic

Consider two resource reads:

```http
GET /v1/products/P-42 HTTP/1.1
Host: api.shop.example
Accept: application/json

```

```http
HTTP/1.1 200 OK
Content-Type: application/json

{"id":"P-42","price":120000,"available":5}
```

Then the client sends another request:

```http
GET /v1/products/P-42 HTTP/1.1
Host: api.shop.example
Accept: application/json

```

```http
HTTP/1.1 200 OK
Content-Type: application/json

{"id":"P-42","price":125000,"available":4}
```

The two requests share the same method and URL, yet the representation differs because the product resource may have changed. HTTP does not require the server to remember history like "the client just received price 120,000 VND" in order to answer the second request. The server processes the call based on the request information, endpoint semantics, and **current resource state**.

The HTTP/1.1 message examples in this lesson are abbreviated to focus on the meaning of method, status, headers, and body; real messages must also obey content-framing rules and may use `Content-Length`, `Transfer-Encoding`, or connection close in valid contexts.

Conversely, two different requests can still belong to **one business workflow**: `POST /v1/orders` creates an order, followed by `GET /v1/orders/O-501` querying payment status. The link comes from the order URI/ID and application rules, **not from the HTTP protocol automatically remembering a prior step**.

```mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant S as Server
    C->>S: GET /v1/products/P-42
    S-->>C: 200 + current price, stock
    Note over S: Resource may be updated
    C->>S: GET /v1/products/P-42
    S-->>C: 200 + new representation
    Note over C,S: Each turn has its own request and response
```

**Stateless does not mean "every response is identical"**. Nor does it mean "the server cannot use a database", "there are no logged-in users", or "connections must close after one request".

## 3. Categorizing State to Avoid Confusing Concepts

The word "state" appears at many different layers. Separating the layers helps locate where it is stored and who is responsible:

| Kind of state | Example | Where it lives or who manages it | Conflicts with stateless HTTP? |
|---|---|---|---|
| **Resource state** | Product price, inventory, order `O-501` awaiting payment | Database/cache/business service | **No**. The server reads/writes resource state through individual requests. |
| **Client-side application state** | Current page viewed, selected products, unsent form input | Browser/mobile app | **No**. This is the client's context. |
| **Session state** | User `U-7` signed in, temporary cart, active permissions | May live in a server session store or be represented in a token/cookie | **No**. Application mechanisms attach context to requests. |
| **Connection/transport state** | TCP connection, TLS session, QUIC connection, HTTP/2 stream | OS, transport protocol, HTTP stack | **No**. Connections can be reused without creating a "business session". |
| **Cache state** | `GET` body, `ETag`, freshness lifetime | Browser, proxy, CDN, or app cache | **No**. Caches store representations per HTTP rules. |
| **Long-running job state** | Running report, incomplete payment | Job store or business system | **No**. A new request can look up status by job ID. |

The key point is that **a request does not automatically carry the entire history of what happened**. If the application needs to know which user is calling, which cart, or which data version is being updated, it must design how that context is expressed and how that state is looked up.

A system can use stateless HTTP while using server-side sessions; conversely, using an access token containing many claims **does not guarantee the entire system becomes stateless** if it still depends on business state, token revocation mechanisms, or external data.

## 4. A Request Needs Sufficient Context for the Server to Interpret It

An API has an endpoint to read an order:

```http
GET /v1/orders/O-501 HTTP/1.1
Host: api.shop.example
Accept: application/json
Authorization: Bearer <access-token>

```

The request conveys:

1. **Target**: order resource `O-501`.
2. **Method**: `GET` requests reading a representation.
3. **Format expectation**: `Accept: application/json`.
4. **Authentication context**: credentials in `Authorization` so the server can identify the caller and decide permission to read this order.

The server must verify credentials **in the context of the current request** and authorize access to `O-501`. Simply knowing the order ID is not enough to view someone else's order.

A valid result could be:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store

{"id":"O-501","ownerId":"U-7","status":"pending_payment"}
```

If credentials are invalid or missing, the API may return `401 Unauthorized`; if the user is authenticated but not allowed to read the resource, it may return `403 Forbidden` (some APIs choose `404` to avoid disclosing the resource's existence). The exact rule belongs to the contract and security policy.

**Do not interpret "sufficient context" as "everything must sit inside the body".** A request has a URI, method, and headers; the server still has the right to query resource data, a session store, or an authorization service to make a decision.

## 5. Cookies and Sessions: HTTP Does Not Remember on Its Own, Applications Can Build Memory

On traditional websites, the server often stores a session and sends the browser a **session ID** via the `Set-Cookie` header.

### Step 1 — Successful Login

Illustrative request with sensitive authentication details stripped:

```http
POST /login HTTP/1.1
Host: shop.example
Content-Type: application/json

{"username":"user@example.test","password":"<password>"}
```

Hypothetical response:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store
Set-Cookie: sid=<opaque-random-session-id>; Path=/; Secure; HttpOnly; SameSite=Lax

{"message":"Signed in"}
```

The server can store a session record (e.g., `sid → userId=U-7`) in a session store; the browser stores the cookie according to the attributes sent. An `HttpOnly` cookie cannot be read directly by ordinary JavaScript; `Secure` requires sending over a corresponding secure channel; `SameSite` affects how the browser sends cookies in cross-site contexts. They help reduce risk, and do not automatically replace authentication, authorization, or CSRF protection.

### Step 2 — Subsequent Request Resends the Cookie

```http
GET /account/orders HTTP/1.1
Host: shop.example
Cookie: sid=<opaque-random-session-id>
Accept: application/json

```

In the second request, HTTP does not secretly recognize the user from the previous request. **The browser resends the cookie**, and the server uses `sid` to look up the session and decide whether to return the order list. If the cookie is missing, the session expired, or permissions do not match, the server may ask for re-authentication.

```mermaid
sequenceDiagram
    autonumber
    participant B as Browser
    participant A as App server
    participant DB as Session store
    B->>A: POST /login
    A->>DB: Create sid → U-7
    A-->>B: 200 + Set-Cookie: sid=...
    Note over B: Browser stores cookie
    B->>A: GET /account/orders + Cookie: sid=...
    A->>DB: Look up session by sid
    DB-->>A: userId=U-7
    A-->>B: 200 + U-7's order list
```

**Stateless at the HTTP level and stateful at the application level coexist.** HTTP merely transfers headers per call; the cookie/session mechanism is coordinated by the application, browser, and session store.

### Why Should a Server Not "Remember Users by TCP Connection"?

The same browser can open multiple connections; HTTP/2 can multiplex multiple requests onto one connection; proxies and load balancers can distribute requests across different instances. A connection can also be reused for multiple requests that do not share the same business state. Tying identity to "the second request on the same socket" is error-prone and hard to scale.

The right design is usually to include the **appropriate session ID or credentials in each request**, and always verify permissions based on that request's context.

## 6. Bearer Tokens and Session Cookies: Two Ways to Carry Context

In addition to session cookies, APIs often accept Bearer tokens:

```http
GET /v1/orders/O-501 HTTP/1.1
Host: api.shop.example
Authorization: Bearer <access-token>
Accept: application/json

```

Comparing several characteristics:

| Mechanism | What does the client send on the next request? | What does the server do? | Notes |
|---|---|---|---|
| **Session cookie with session store** | `Cookie: sid=...`; browsers may attach cookies automatically per rules | Looks up session, checks expiration and permissions | Stores sessions server-side; needs expiration, logout, CSRF policies, and session sharing across multiple instances |
| **Opaque Bearer access token** | `Authorization: Bearer ...` | May introspect or look up token in the auth system | The token does not carry readable claims on its own without server lookup |
| **Self-contained Bearer token, e.g., JWT** | `Authorization: Bearer ...` | Verifies signature, issuer, audience, expiration; may also check permissions/revocation | "Self-contained token" does not mean no database is needed, nor does it replace per-resource authorization |

Each mechanism has its own trade-offs. An application using JWT may still need a token revocation list, current authorization data, or session limits. A system using cookies can still expose independent, self-descriptive HTTP endpoints per contract.

**A Bearer token is sensitive information**: anyone holding the token may have authority to use it within the token's allowed scope. Protect the transport with HTTPS, limit scope/lifetime, and avoid putting tokens in URLs, logs, or error messages.

## 7. How Does Stateless HTTP Differ from the Stateless Constraint in REST?

HTTP and REST frequently appear together, yet **are not the same concept**.

- **HTTP** is an application protocol with requests, responses, methods, statuses, headers, and mechanisms like caching or redirects. HTTP does not build a mandatory application session between requests.
- **REST (Representational State Transfer)** is an architectural style. The *stateless interaction* constraint in REST emphasizes that each request from client to server carries enough information for the server to understand and process it, and **the server does not store client session context across requests** in a way that makes requests depend on conversational history.

Therefore, an API using HTTP that requires the server to keep a set of session state to interpret the next request can function normally in HTTP terms, yet **does not fully satisfy REST's stateless constraint** if client session context is stored on the server. Conversely, **storing resource state** such as orders in a database is completely normal in REST: the stateless constraint does not forbid the server from owning business data.

Comparative examples:

| Design | Property to recognize |
|---|---|
| `GET /orders/O-501` with token and target info; server checks permissions itself | Can align with REST's stateless interaction even though the server reads a database |
| Sending `POST /wizard/next`, where server remembers user is on step 2 from previous session and request does not identify step/ID | HTTP still handles it; the flow relies on server session state and does not satisfy REST statelessness strictly |
| `POST /jobs` returns job ID; `GET /jobs/J-11` reads status | Job state exists on the server, yet requests explicitly identify resources |

Evaluating whether an API is "RESTful" requires examining several other architectural constraints; using HTTP methods and JSON **does not automatically prove** an API is REST.

## 8. The Same Client Interaction Can Cross Multiple Connections and Servers

Stateless at the protocol level is easily confused with the statement "HTTP must close the connection immediately after every response". In practice:

| Version | Connection/transport | Relation to statelessness |
|---|---|---|
| **HTTP/1.1** | Usually over TCP; HTTPS adds TLS; supports persistent connections | Multiple requests reuse one TCP connection yet remain separate HTTP interactions |
| **HTTP/2** | Binary frames and multiple streams multiplexed on the same TCP connection; usually uses TLS on the web | Requests can run concurrently on different streams; does not create a business session just by sharing a connection |
| **HTTP/3** | Runs over QUIC via UDP, built-in TLS 1.3, multiplexed streams | QUIC has connection state and connection migration; HTTP still does not auto-remember application business flows |

Intermediaries like reverse proxies, API gateways, and load balancers can keep connection pools, forward requests, or pick a different instance for each call.

**TLS session resumption** and keeping **TCP/QUIC connections** alive are transport optimization mechanisms, **different from a login session**. A request connecting faster after TLS reuse does not mean the application automatically knows who that user is.

### How Does "Stateless" Help Scale Servers?

If every request carries or references the required context, a load balancer can route requests to different instances. However, **load-balancing capability is not gained automatically** if session state is kept exclusively in the RAM of one instance. When using server-side sessions, the system needs a session distribution mechanism (such as a shared session store) or an appropriate routing strategy.

Thus, **stateless HTTP supports request-isolated communication design**, yet whether the application scales well still depends on how state and data are managed.

## 9. Caching: Keeping Representations Does Not Make HTTP Stateful

Suppose a client reads a product:

```http
GET /v1/products/P-42 HTTP/1.1
Host: api.shop.example
Accept: application/json

```

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: private, max-age=60
ETag: "p42-json-v7"

{"id":"P-42","price":120000,"available":5}
```

A cache can store **representations and metadata** per policy; when needing to revalidate the stored copy, the client/cache sends:

```http
GET /v1/products/P-42 HTTP/1.1
Host: api.shop.example
Accept: application/json
If-None-Match: "p42-json-v7"

```

If the matching representation has not changed, the server may return:

```http
HTTP/1.1 304 Not Modified
ETag: "p42-json-v7"
Cache-Control: private, max-age=60

```

`304` carries no response body; the client/cache reuses the stored body. **Caching stores data for reuse**, yet does not create a mandatory "conversation" in the protocol. The `If-None-Match` header states the condition in the current request itself; the server can compare it against the current representation's validator.

Distinguish:

- `Cache-Control: no-store` instructs caches not to store the response.
- `Cache-Control: no-cache` allows storing, yet requires revalidation before use.
- `private` allows only private caches to store, preventing shared caches from keeping that response.
- `Vary: Accept-Language` helps caches distinguish representations chosen by request language.

Resources change over time; **caching does not guarantee inventory is still accurate at order-creation time**. Order-creation requests must re-verify business conditions.

## 10. Redirects and Content Negotiation Do Not Break Statelessness

A URL can be moved to another address. Example:

```http
HTTP/1.1 307 Temporary Redirect
Location: https://api.shop.example/v2/products/P-42

```

The client can issue a **new** request to the URI in `Location`. `307` preserves method and body when following the redirect; `308` also preserves method/body while indicating a permanent move. With `303 See Other`, the client usually uses `GET` (or `HEAD`) to fetch the pointed-to resource. `304 Not Modified` is **not** a redirect to another URL.

An HTTP library may follow redirects automatically. That is client behavior based on the current response, **not the server remembering the user's step-by-step sequence**. For requests carrying credentials, check the target origin before allowing sensitive info to be forwarded.

Similarly, **content negotiation** lets the same URI return different representations:

```http
GET /v1/products/P-42 HTTP/1.1
Host: api.shop.example
Accept: application/json
Accept-Language: vi

```

The server can pick Vietnamese JSON and return `Content-Type: application/json`, `Content-Language: vi`. With a different `Accept`, the server might choose HTML or return `406 Not Acceptable` depending on capabilities and policy. **Selection info lives inside the current request**, requiring no hidden session saved from a prior request.

`Content-Type` describes the body being sent, whereas `Accept` describes the response media type the client wants. If the client sends a body type the server does not support, `415 Unsupported Media Type` is the common case.

## 11. Stateless HTTP Does Not Guarantee Retries Are Safe

A dangerous misconception is: "Requests are independent, so resending a failed request is also independent and must be fine." Stateless HTTP **does not guarantee** a request is executed only once.

Suppose a client places an order:

```http
POST /v1/orders HTTP/1.1
Host: api.shop.example
Content-Type: application/json
Idempotency-Key: order-intent-501

{"sku":"P-42","quantity":2}
```

The server creates the order successfully, but the response is lost:

```mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant S as Order server
    C->>S: POST /v1/orders, Idempotency-Key: order-intent-501
    Note over S: Created order O-501 successfully
    S--xC: 201 Created lost
    Note over C: Timeout: outcome unknown
    C->>S: Query status / resend safely per contract
    S-->>C: Return existing order O-501 result
```

If the server **lacks deduplication support**, resending `POST` could create **two orders**. The `Idempotency-Key` header only works when the server actually implements recording the key, matching payloads, and storing the result for a validity window per contract. Needing to store data for deduplication is completely compatible with statelessness at the HTTP level.

| Concept | Which question does it answer? | What must not be inferred? |
|---|---|---|
| **Stateless HTTP** | Does the protocol itself require remembering application sessions between requests? | Does not mean the server cannot store state. |
| **Safe method** | Does the client intentionally ask the server to change business state? | Does not mean requests on the network have zero side effects like logging. |
| **Idempotent method** | Does repeating the same request have an intended effect equivalent to once? | Does not mean every call returns the same status/body. |
| **Idempotency key** | Can the API recognize and deduplicate repeated requests for the same intent? | Does not work automatically if the server does not implement it. |
| **Business exactly-once** | Is an important effect guaranteed to be recorded exactly once? | HTTP alone does not provide this guarantee. |

`GET`, `HEAD`, `PUT`, and `DELETE` have idempotent semantics per HTTP, while `POST` and `PATCH` **are not guaranteed idempotent by default**. For example, the first `DELETE` may return `204` and the next may return `404`, while the resource remains in a deleted state.

DNS errors, TLS failures, dropped connections, and client-side timeouts may **have no HTTP response**. Do not confuse "client waited too long" with `504 Gateway Timeout` — code `504` exists only when a gateway **actually sent an HTTP response**. After a `POST` timeout, the business outcome may remain unclear.

## 12. Asynchronous Tasks: Job State Lives in a Resource, Not an HTTP Session

Suppose a report takes three minutes to generate. The server does not need to hold one request open for three minutes:

```http
POST /v1/reports HTTP/1.1
Host: api.shop.example
Content-Type: application/json

{"month":"2026-11"}
```

```http
HTTP/1.1 202 Accepted
Content-Type: application/json
Location: /v1/jobs/J-11

{"jobId":"J-11","status":"queued"}
```

Then the client queries:

```http
GET /v1/jobs/J-11 HTTP/1.1
Host: api.shop.example
Accept: application/json

```

```http
HTTP/1.1 200 OK
Content-Type: application/json

{"jobId":"J-11","status":"running"}
```

Once finished, the same URI can return `status: completed` and a report download URI. **`202 Accepted` does not guarantee eventual processing success**. The server stores job state in the business system; subsequent requests use the job ID to retrieve the result. There is no requirement that they pass over the same TCP connection or the same server instance.

This is an example of a system with persistent business state where the HTTP exchanges between queries remain semantically independent.

## 13. Case Study: How Does a Cart Persist Across Multiple Requests?

Consider buying two notebooks with two valid implementation approaches:

### Option A — Server-Side Session

1. The user logs in; the server creates `sid` and returns `Set-Cookie`.
2. The browser sends `Cookie: sid=...` when calling `POST /cart/items`.
3. The server looks up `sid → U-7` and the user's cart, adding two notebooks.
4. When the browser calls `GET /cart`, the server again looks up the session and cart to return the current representation.

Diagram:

```mermaid
sequenceDiagram
    autonumber
    participant B as Browser
    participant A as Cart API
    participant S as Session / Cart store
    B->>A: POST /cart/items + Cookie: sid=...
    A->>S: Look up sid and update cart
    S-->>A: Updated cart
    A-->>B: 200 OK + cart JSON
    B->>A: GET /cart + Cookie: sid=...
    A->>S: Look up sid and read cart
    S-->>A: Current cart state
    A-->>B: 200 OK + cart JSON
```

### Option B — Token and Explicit Resource URI

1. The client sends a valid Bearer token and `POST /v1/carts/C-17/items` with a body describing product/quantity.
2. The server identifies the user from the token, checks permission to operate on cart `C-17`, and updates the database.
3. The client calls `GET /v1/carts/C-17` with the token to read the current state.

Both options use **HTTP request–response** and have cart state in the system. Option B can reduce reliance on hidden conversational sessions, yet still needs authentication, authorization, and cart data. Option A can be implemented effectively, yet must manage a session store when distributed across multiple instances.

**Never base cart or order ownership solely on a guessable ID in the URL.** Both cookies and tokens require permission checks on every operation.

## 14. Java Code: Two Requests Use the Same HttpClient Without Sharing an Application Session

In Java 11+, `java.net.http.HttpClient` manages connections, can reuse TCP/TLS, and negotiates HTTP versions. Yet the same `HttpClient` object **does not mean** all requests are automatically treated by the server as the same user.

Example sending two GET requests with a token, each request declaring its own URI and headers:

```java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;

public class StatelessHttpExample {
    public static void main(String[] args) throws Exception {
        String accessToken = "<access-token>"; // Placeholder; obtain securely in real apps.

        HttpClient client = HttpClient.newBuilder()
            .connectTimeout(Duration.ofSeconds(3))
            .build();

        HttpRequest productRequest = HttpRequest.newBuilder()
            .uri(URI.create("https://api.shop.example/v1/products/P-42"))
            .timeout(Duration.ofSeconds(5))
            .header("Accept", "application/json")
            .GET()
            .build();

        HttpRequest orderRequest = HttpRequest.newBuilder()
            .uri(URI.create("https://api.shop.example/v1/orders/O-501"))
            .timeout(Duration.ofSeconds(5))
            .header("Accept", "application/json")
            .header("Authorization", "Bearer " + accessToken)
            .GET()
            .build();

        HttpResponse<String> product = client.send(
            productRequest, HttpResponse.BodyHandlers.ofString());
        HttpResponse<String> order = client.send(
            orderRequest, HttpResponse.BodyHandlers.ofString());

        System.out.println("Product HTTP status = " + product.statusCode());
        System.out.println("Order HTTP status = " + order.statusCode());
    }
}
```

In the example, the server may return `200` for the public product, yet `401` for the order if credentials are invalid. An HTTP `401` response is still returned as an `HttpResponse`; meanwhile DNS/TLS/connection errors may throw exceptions.

If an app needs automatic cookies, `HttpClient` can be configured with an appropriate `CookieHandler` (such as `CookieManager`). That is **client-side state management** added on top; the stateless nature of HTTP request–response semantics does not change.

The sample code focuses on protocol semantics and does not include production token management, JSON parsing/validation, custom timeout/retry policies, logging, or full exception handling. The `api.shop.example` domain is an illustrative address, not a live API.

## 15. Observing with curl and DevTools

To check whether an API requires session context, read the **actual messages** rather than relying on "the browser still remembers me". The following commands use hypothetical endpoints:

**Request identifying only a resource:**

```bash
curl -i 'https://api.shop.example/v1/products/P-42' \
  -H 'Accept: application/json'
```

**Request sending Bearer token context:**

```bash
curl -i 'https://api.shop.example/v1/orders/O-501' \
  -H 'Accept: application/json' \
  -H 'Authorization: Bearer <access-token>'
```

**Request sending a hypothetical session cookie:**

```bash
curl -i 'https://shop.example/account/orders' \
  -H 'Cookie: sid=<opaque-random-session-id>'
```

`curl` does not guess user identity from a previous request. If you want to persist cookies across calls, you can use `curl`'s cookie jar feature, yet you must protect the cookie file like a credential.

In the browser, open **Developer Tools → Network** and then:

1. Inspect the login request and `Set-Cookie` response header (if the system uses cookies).
2. Inspect whether subsequent requests include `Cookie`/`Authorization`; avoid sharing secret values.
3. Compare two requests to the same endpoint: status, response body, `Cache-Control`, `ETag`, `Vary` headers.
4. If you encounter `401` or `403`, check auth/permission context; if you encounter `304`, inspect existing cached data.
5. If a request drops without a status, distinguish DNS, TLS, and client timeout errors from HTTP `503`/`504` sent by the server/gateway.

**CORS is not a session or authentication mechanism.** CORS is a browser policy controlling whether JavaScript can read responses from another origin; an `OPTIONS` preflight may appear before the main request. The server must still authenticate and authorize independently; a request whose response is blocked from reading by the browser may still have reached the server.

## 16. Common Misconceptions

| Statement | True or false? | Reason |
|---|---|---|
| "HTTP is stateless so the server cannot store orders." | **False** | Resource state is the application/database's job, not an automatic HTTP session. |
| "Logging in with cookies makes HTTP a stateful protocol." | **False** | Cookies carry context per request; the app may keep a server-side session. |
| "On the same TCP connection, the next request inherits the previous request's permissions." | **False** | Connections and business sessions are two distinct concepts. |
| "JWT definitely makes the entire system stateless." | **False** | Systems still have business state and may need to look up permissions and token revocations. |
| "Resending POST after a timeout is always safe because HTTP is stateless." | **False** | HTTP does not prevent duplicates; the first request's result may already have been written. |
| "Same URL and method always return the same body." | **False** | Resource changes, caching, and content negotiation can alter representations. |
| "Caching data means HTTP is not stateless." | **False** | Caching optimizes reusing representations and does not create mandatory conversational sessions. |
| "An HTTP API with a session store can still work normally." | **True** | HTTP allows applications to design their own session mechanisms. |
| "Statelessness in REST is usually a stricter constraint than HTTP merely lacking mandatory sessions." | **True** | REST emphasizes self-contained interaction context per request, avoiding storing client sessions on the server. |

## 17. Exercises to Test Stateless Thinking

### Scenario 1 — Login

After login, the browser sends `Cookie: sid=abc...` when reading `/account`. The server finds the user ID in the session store. Is HTTP remembering identity from the prior request on its own?

**Answer hint:** No. The browser passes the cookie in the current request; the application uses the cookie to look up stored session context. HTTP only provides the header-exchange mechanism.

### Scenario 2 — Load Balancer

The first request hits instance A, and the second request hits instance B. Both need to know who is logged in. Is it mandatory for both requests to run on the same connection or instance?

**Answer hint:** Not mandatory. Use request context and a shared authentication/session store if needed. If the server only keeps sessions in instance A's RAM, the system must fix session distribution or routing architecture so it does not depend accidentally on one instance.

### Scenario 3 — Retry

The client sends `POST /orders`, the server creates the order successfully, but the `201` response is lost. Can the client conclude no order exists simply because no status was received?

**Answer hint:** No. Look up the outcome or use a server-implemented idempotency key when resending the same intent.

### Scenario 4 — Changing Data

Two consecutive `GET /products/P-42` requests return prices 120,000 and 125,000 VND respectively. Does this violate stateless HTTP?

**Answer hint:** No. Resource state can change independently; stateless does not mean responses are constant.

### Scenario 5 — Background Task

The server receives `POST /reports` and returns `202` with `jobId=J-11`. The client then sends `GET /jobs/J-11`. The server holds job state; does this contradict HTTP?

**Answer hint:** No. The job is a stateful business resource; the second request uses the ID to identify the resource to read.

### Scenario 6 — HTTP/2

Two HTTP/2 calls share the same TCP connection. May the server infer they belong to a single login session?

**Answer hint:** No. One connection carries many streams/requests; authentication and permissions must rely on the appropriate context of each request.

### Scenario 7 — Caching

The client sends `If-None-Match: "v1"` and receives `304`. Is the server "remembering the client already read version v1"?

**Answer hint:** Not necessarily. The client/cache itself sends the validator in the current request; the server compares against the representation and decides whether to return `304` or `200`.

## 18. Checklist for Applying Stateless HTTP to Integration Design

1. **Identify resources clearly:** do URL/path/query and method describe the request's intent?
2. **Provide enough context per call:** do URI, headers, token/cookie, resource ID, and body match the contract?
3. **Authorize independently:** does the server verify the caller is allowed to access the exact resource on every request?
4. **Separate session and resource state:** where are business data and login state stored, how do they expire, and how are they synchronized?
5. **Avoid socket dependence:** if the server switches instances or the HTTP client reuses connections, do calls still work correctly?
6. **Interpret representations:** are `Accept`, `Content-Type`, status, body, and cache validators handled properly?
7. **Caching/redirects:** does the client understand `304`, `Location`, and redirect-following safety?
8. **Retry write operations:** if `POST` times out, is there a way to verify outcomes or real deduplication?
9. **Long-running work:** if returning `202 Accepted`, does the client have a way to query status by job ID?
10. **Observability and security:** are logs/traces sufficient to correlate calls without exposing cookies, tokens, or personal data?

**Key takeaway:** *Stateless HTTP* refers to **protocol semantics not automatically maintaining application session context across requests**. It does not deny resource state, carts, logins, TCP/QUIC connections, caches, or background jobs. When an application needs to "remember", it passes explicit context via URLs, headers, cookies/tokens, and resource IDs, and uses appropriate business data to process each call. Understanding this boundary helps you read HTTP request–response journeys accurately, design scalable APIs, and properly handle caching, redirects, timeouts, and request retries.
