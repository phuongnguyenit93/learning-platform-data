# Distinguishing HTTP, HTTPS, REST, and API

## 1. The Big Picture: Four Terms Belonging to Four Conceptual Layers

When programming client–server integrations, we often hear phrases like "call the REST API over HTTPS", "this API returns JSON", or "switch HTTP to HTTPS for security". They may describe the same system, yet **they are not four names for the same technology**.

Suppose the retail app wants to fetch details for product `P-42`. The app might call:

```text
https://api.shop.example/v1/products/P-42
```

In this example:

- **API** is the *interface/contract* that the product service provides so other apps know **which operations, data, and outcomes can be called**.
- **HTTP** is the *application protocol* defining how **requests and responses** are described using methods, target addresses, headers, status codes, bodies, and accompanying semantics.
- **HTTPS** is **HTTP communication over a secure channel**: on HTTP/1.1/2 it typically uses TLS over TCP, while HTTP/3 uses QUIC with built-in TLS 1.3. It protects messages in transit.
- **REST (Representational State Transfer)** is an *architectural style* with a set of constraints for building distributed systems, commonly applied when designing APIs over HTTP.

An API **can** use HTTP and HTTPS; that API **can** be designed according to REST. Each term answers a different question:

| Concept | What category is it? | Core question |
|---|---|---|
| **API** | Interface/contract between software components | "Which functions or data can external callers interact with, and under what rules?" |
| **HTTP** | Application-layer protocol | "Under what semantics do the client send requests and the server send responses?" |
| **HTTPS** | HTTP protected by TLS/QUIC mechanisms | "How are HTTP messages protected in transit?" |
| **REST** | Architectural style | "Under which architectural constraints should resources and interactions be organized?" |

> **Core distinction:** API defines **what is provided**; HTTP defines **how messages are exchanged**; HTTPS protects **the exchange channel**; REST guides **how interactions and resources are organized**.

In the **INTEGRATION_HTTP_REQUEST_RESPONSE_FUNDAMENTALS** module, these four concepts form the foundation for understanding the journey URL → method → headers/body → connection → status → response, as well as caching, redirects, content negotiation, and transport errors.

## 2. A Diagram Showing How the Concepts Relate

```mermaid
flowchart TD
    C["Client application"]
    A["API: contract GET /v1/products/{id}"]
    R["API design following REST style (if chosen)"]
    H["HTTP: method, URI, headers, status, body"]
    S["HTTPS: protects HTTP in transit"]
    T["TCP + TLS (HTTP/1.1, HTTP/2) or QUIC (HTTP/3)"]
    O["Server service and data"]
    C --> A
    A -. "Architectural choice" .-> R
    A --> H
    H --> S
    S --> T
    T --> O
```

The diagram shows a common combination, **not a mandatory relationship in every system**:

- An API does not have to be a web API; a Java library API like `List.add()` is also an API, with no HTTP needed.
- An HTTP API does not have to be REST: it can use RPC, GraphQL, SOAP, or a custom exchange protocol over HTTP.
- REST is also not an "HTTP version"; most web REST APIs leverage HTTP semantics, yet REST is a broader set of architectural constraints.
- HTTPS does not decide whether an API is REST. An RPC-style HTTP API can still be protected by HTTPS.

## 3. API: The Contract Between Provider and Consumer

**Application Programming Interface** is the interface a software component publishes for other components to call or interact with. APIs can exist at many levels:

| API type | Example | Does it necessarily use HTTP? |
|---|---|---|
| In-process library API | `java.util.List.add()` | No |
| OS API | Reading files, opening sockets via OS APIs | No |
| Database API | JDBC or driver interfaces | No |
| Web API | `GET /v1/products/P-42` | Commonly uses HTTP/HTTPS |
| RPC service API | Calling functions/operations on another service | Depends on tech; can use HTTP/2 |
| Event/message API | Publishing or receiving an event per schema | Can use a message broker, HTTP, or another protocol |

For an **HTTP API**, the contract usually needs to define:

1. **Address:** scheme, host, path, query, and endpoint version.
2. **Operations:** allowed methods and the meaning of each call.
3. **Request data:** headers, body, media types, schemas, and authentication rules.
4. **Response data:** status codes, headers, body, success schema, and error schema.
5. **Operational rules:** timeouts, retries, rate limits, idempotency, caching, redirects, and versioning changes.

Example contract for a product service:

| Item | Illustrative specification |
|---|---|
| Endpoint | `GET /v1/products/{id}` |
| Purpose | Retrieve representation of the product with identifier `id` |
| Request | Header `Accept: application/json`, token if private resource |
| Success | `200 OK` and JSON with `id`, `name`, `price`, `currency` |
| Not found | `404 Not Found` |
| Unauthorized / Forbidden | `401 Unauthorized` or `403 Forbidden` depending on scenario |
| Caching | Per `Cache-Control`/`ETag` if provided by the API |

**HTTP only transfers messages according to standard semantics; it does not automatically know which currency unit `price` uses, whether `quantity` can be negative, or whether an order must be paid before shipping.** Those rules must be specified in the contract and handled by the application.

## 4. HTTP: The Request–Response Exchange Protocol

HTTP stands for **Hypertext Transfer Protocol**. It began with the need to transfer web documents and is now widely used for integration APIs across browsers, mobile apps, gateways, and backends.

In an HTTP turn:

```mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant S as Server
    C->>S: Request: method + target + headers + optional body
    Note over S: Route, check permissions, process
    S-->>C: Response: status + headers + optional body
```

An HTTP request must express **destination** and **operation intent**. A response carries **HTTP-level outcome**. The same system can act as a server for calls from a browser while simultaneously acting as a client when calling another service.

### Example GET Request in HTTP/1.1

```http
GET /v1/products/P-42?currency=VND HTTP/1.1
Host: api.shop.example
Accept: application/json
Accept-Language: vi

```

Explanation:

- `GET`: method requesting to read a representation of the resource.
- `/v1/products/P-42?currency=VND`: request target, here consisting of **path** and **query**.
- `HTTP/1.1`: version and illustrative request line syntax.
- `Host`: target host in HTTP/1.1.
- `Accept`, `Accept-Language`: which data type and language the client wants to receive.
- The blank line ends the headers; this request **has no body**.

Full URL for the call:

```text
https://api.shop.example/v1/products/P-42?currency=VND
```

`https` is the scheme, `api.shop.example` is the host, `/v1/products/P-42` is the path, and `currency=VND` is the query. If the URL has a fragment `#details`, the fragment **is not sent in the HTTP request**. The HTTP method is not inside the URL; **the same URL** can support `GET` to read and `PUT` to update per contract.

### Example Response

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: private, max-age=30
ETag: "product-p42-v7"

{"id":"P-42","name":"Notebook A5","price":120000,"currency":"VND"}
```

The response consists of a **status line**, headers, blank line, and body. Status `200 OK` reports the request succeeded at the HTTP level; `Content-Type` describes the body format; `Cache-Control` and `ETag` guide storing and revalidating the representation.

Both text-format examples intentionally **abbreviate body-framing headers** to focus on semantics. In real HTTP/1.1, determining length and ending content must follow framing rules. Over HTTP/2 and HTTP/3, messages are transmitted using binary frames and pseudo-headers rather than text request/status lines like these.

## 5. HTTPS: HTTP Protected in Transit

An address starting with `https://` indicates the client uses HTTP over a secure connection mechanism. Typically:

- **HTTP/1.1 and HTTP/2 over HTTPS:** use TLS over TCP.
- **HTTP/3 over HTTPS:** uses QUIC over UDP, with built-in TLS 1.3.

TLS protects three key properties of data inside a protected connection:

| Property | Meaning in an HTTPS call |
|---|---|
| **Confidentiality** | Network observers cannot directly read encrypted HTTP contents when the connection is securely established. |
| **Integrity** | Unauthorized modification of protected data in transit can be detected. |
| **Server authentication** | The client verifies the server's identity via certificates and TLS authentication mechanisms to reduce spoofing risk. |

### High-Level HTTPS Journey

```mermaid
flowchart TD
    A["Client parses URL https://..."] --> B["DNS lookup when needed"]
    B --> C{"Select transport protocol"}
    C -->|HTTP/1.1 or HTTP/2| D["TCP connection + TLS handshake"]
    C -->|HTTP/3| E["QUIC + TLS 1.3"]
    D --> F["Protected HTTP exchange"]
    E --> F
    F --> G["Server / proxy processes and responds"]
```

This is a logical diagram; connections, TLS sessions, or DNS results may already be reused. With HTTP/2, multiple requests can traverse streams over one TCP connection concurrently; HTTP/3 uses multiplexing in QUIC. **HTTPS does not automatically create a new connection for every request**.

### What Changes When Switching from HTTP to HTTPS?

| Aspect | `http://` | `https://` |
|---|---|---|
| Transit protection | Plain HTTP is not protected by TLS | HTTP is protected by TLS/QUIC |
| Default port | Usually `80` | Usually `443` |
| URL scheme | `http` | `https` |
| Methods, statuses, body, and HTTP semantics | Still has `GET`, `POST`, `200`... | **Unchanged** in essence |
| API/user authentication | Must be designed in the application | **Still must be designed in the application** |

If unencrypted HTTP is used to send a Bearer token, an observer on the wire can capture the credential. Therefore, APIs handling identity, sensitive data, or critical business operations must be protected with HTTPS and proper TLS configuration.

### What Does HTTPS Help With and What Does It Not?

HTTPS **helps protect data on encrypted hops**, yet does not automatically:

- Guarantee the user has permission to view an order or act on a product.
- Prevent the server from accidentally returning sensitive data inside JSON.
- Enforce every business rule, such as price and inventory checks.
- Prevent all application-layer attacks such as SQL injection or bad input handling.
- Hide all network metadata, such as destination IP and certain connection details.
- Protect hops behind a gateway if TLS terminates at the gateway and upstream connections are not appropriately secured.

For certificate errors or failed TLS handshakes, the client usually **receives no HTTP response**, because HTTP communication may not even have started. Never disable certificate verification just to "make the call work".

## 6. REST: An Architectural Style, Not a Transport Protocol

**REST (Representational State Transfer)** is an **architectural style** for distributed systems. REST encourages designing interactions around resources, representations, and a uniform interface. HTTP is a popular medium for implementing web REST APIs because URIs, methods, statuses, headers, and caching are already built in.

REST does not define a new packet type replacing HTTP, a mandatory media type of JSON, or an `/rest` endpoint. Calling an API a "REST API" merely because it has `GET`/`POST` and JSON is not enough to show that REST architectural constraints have been met.

### REST Constraints to Know

| Constraint | Main idea | Practical connection |
|---|---|---|
| **Client–server** | Separate client UI concerns from server data/logic provisioning. | Clients do not depend on internal database tables. |
| **Stateless interactions** | Each request contains enough context for the server to understand; does not rely on client session conversation implicitly held by the server. | Use URIs/IDs, auth info, and proper context in requests; **resource state** can still be stored on the server. |
| **Cacheable** | Responses self-describe whether they can be stored/reused. | Use `Cache-Control` and appropriate validators. |
| **Uniform interface** | Interact with resources through a uniform interface with self-descriptive messages. | URIs identify resources, representations express data, methods/statuses carry semantics. |
| **Layered system** | Clients do not need to know how many intermediate layers sit between them and the server. | Proxies, gateways, caches, and load balancers can be used. |
| **Code on demand (optional)** | Server can transfer executable code to extend client functionality when appropriate. | E.g., websites receiving JavaScript; this is **not mandatory** for every REST API. |

The **uniform interface** constraint in REST also encompasses key ideas: resources are identified in requests, can be manipulated via representations, messages are self-descriptive, and **hypermedia** drives application interaction state (often called HATEOAS). Many HTTP APIs follow resource conventions while providing only statically documented URLs, so the degree to which REST constraints are met can vary.

### How Does Statelessness in REST Differ from HTTP's Property?

HTTP does not mandate an application session across requests; nevertheless, **HTTP applications can still use cookies and server-side sessions** to keep users logged in. REST's stateless constraint requires more strictly at the architectural level: the server does not keep client session context causing the next request to depend on a hidden conversational step. REST **does not forbid** the server from storing resources like orders, products, jobs, or accounts.

For example, `GET /orders/O-501` carrying required identifiers and credentials can be processed independently; the server still reads order state from the database. An API `POST /next` where the server only understands "next step" thanks to per-client wizard state depends more heavily on conversational sessions.

## 7. Resource and Representation: Why REST Does Not Equal JSON

A **Resource** is what is identified and interacted with: a product, order, list, or running job. A **Representation** is the information describing the resource's state transferred in an HTTP message at a given point in time.

Example:

```text
Resource: product P-42
URI:      /v1/products/P-42
JSON:     {"id":"P-42","name":"Notebook A5"}
HTML:     <h1>Notebook A5</h1>
```

The same resource can have multiple representations. This ties directly to content negotiation: if the server supports it, a request with `Accept: application/json` can receive JSON, while `Accept: text/html` can receive HTML. HTTP can use `Vary: Accept` so caches distinguish representations selected according to `Accept`.

REST does not require a resource to correspond one-to-one with a database row. For instance, `/v1/reports/monthly?month=2026-11` can be a resource generated from aggregated results. URIs describe identification; representations can be generated dynamically and change over time.

## 8. Resource-Oriented API Design vs. Command-Oriented Design

For the same need—"create an order"—several API designs can all run over HTTPS.

**Resource-oriented API:**

```http
POST /v1/orders HTTP/1.1
Host: api.shop.example
Content-Type: application/json
Accept: application/json

{"sku":"P-42","quantity":2}
```

The server may return:

```http
HTTP/1.1 201 Created
Content-Type: application/json
Location: /v1/orders/O-501
Cache-Control: no-store

{"id":"O-501","status":"pending_payment"}
```

**Procedure-call (RPC-like) API over HTTP:**

```http
POST /rpc HTTP/1.1
Host: api.shop.example
Content-Type: application/json
Accept: application/json

{"method":"createOrder","params":{"sku":"P-42","quantity":2}}
```

Both are **HTTP APIs**; both can be protected by **HTTPS**. The first uses the `orders` resource together with HTTP methods to express the action. The second passes a procedure name inside the body for the server to interpret. An RPC-like API can work well under its own contract, yet using HTTP/JSON does not make it REST.

### Comparison Table

| Question | Resource-oriented API | RPC-style API |
|---|---|---|
| What does the request target usually represent? | An identified resource/collection | An endpoint executing operations |
| How is the action expressed? | Primarily via HTTP method and URI | Usually via function/operation name, in URI or body |
| Can it use HTTP? | Yes | Yes |
| Can it use HTTPS? | Yes | Yes |
| Must it return JSON? | No | No |
| Automatically becomes REST by using HTTP? | No, other constraints still apply | No |

## 9. How Do RESTful APIs Typically Use HTTP Methods?

HTTP methods carry their own semantics; API design should leverage them instead of turning every request into a generic `POST`.

| Method | Example | Common intent | Safe? | Idempotent? |
|---|---|---|---|---|
| `GET` | `GET /v1/products/P-42` | Read representation | Yes | Yes |
| `HEAD` | `HEAD /v1/products/P-42` | Receive metadata like `GET` without response body | Yes | Yes |
| `POST` | `POST /v1/orders` | Submit payload for processing, often creating a new resource | No | Not guaranteed |
| `PUT` | `PUT /v1/products/P-42` | Create/replace target resource state per contract | No | Yes |
| `PATCH` | `PATCH /v1/products/P-42` | Request partial modification | No | Not guaranteed |
| `DELETE` | `DELETE /v1/products/P-42` | Request removal of resource/association per contract | No | Yes |
| `OPTIONS` | `OPTIONS /v1/products/P-42` | Query communication capabilities; can relate to CORS preflight | Yes | Yes |

*Safe* means the client does not intentionally ask for a business state change; the server may still log or collect metrics. *Idempotent* means repeating the **same request** has an intended effect equivalent to once, without requiring identical status/body across calls. For instance, the first `DELETE` may return `204`, and the next may return `404`.

**HTTP defines method properties; REST encourages using them semantically.** No HTTP standard requires `POST` to only create new records or `PUT` to always map to SQL UPDATE; the API contract decides business details within method semantics.

## 10. HTTP Status Codes Are Not "REST Error Codes"

Status codes belong to **HTTP**, not exclusively to REST. An RPC/GraphQL API over HTTP also has HTTP statuses; however, how business errors are reflected across status and body may differ by contract.

| Group | Meaning | Example in an HTTP API |
|---|---|---|
| `1xx` | Provisional information | `100 Continue` |
| `2xx` | Request processed successfully per HTTP | `200 OK`, `201 Created`, `202 Accepted`, `204 No Content` |
| `3xx` | Redirection or cache validation | `301`, `302`, `303`, `304`, `307`, `308` |
| `4xx` | Request issue or client-side condition | `400`, `401`, `403`, `404`, `409`, `415`, `422`, `429` |
| `5xx` | Server or intermediary error | `500`, `502`, `503`, `504` |

In the ordering example:

- `201 Created`: order resource created, possibly with `Location`.
- `202 Accepted`: server accepted processing, though final result **is not necessarily finished**.
- `409 Conflict`: operation conflicts with current state, e.g., insufficient stock per contract.
- `415 Unsupported Media Type`: server does not support the request body type.
- `429 Too Many Requests`: client exceeded published rate limit.
- `503 Service Unavailable`: service temporarily unavailable.

**HTTP status and business state are two layers.** `201` tells you the order was created, whereas JSON `"status":"pending_payment"` tells you **it is not paid yet**. Another API may return `200` with an error field inside the body; you must read the contract, though when designing new APIs you should use semantically accurate statuses and clear error schemas.

## 11. Headers and Body: REST Does Not Mandate a Single Format

When a client sends JSON:

```http
POST /v1/orders HTTP/1.1
Host: api.shop.example
Content-Type: application/json
Accept: application/json

{"sku":"P-42","quantity":2}
```

**`Content-Type`** describes the media type of the **body being sent**; **`Accept`** indicates the representation type the client wants to **receive**. A request can send `image/png` and expect an `application/json` response. HTTP transfers bytes along with metadata; REST does not force both request and response to use JSON.

Common headers:

| Header | Role |
|---|---|
| `Content-Type` | Content type of the present body, e.g., JSON/HTML/PDF |
| `Accept` | Media types the client wants to receive |
| `Accept-Language` / `Content-Language` | Preferred language / language of returned content |
| `Accept-Encoding` / `Content-Encoding` | Acceptable / applied content codings, e.g., `gzip` |
| `Authorization` / `Cookie` | Carries authentication context if required by API |
| `Location` | Redirect URI or URI of newly created resource |
| `Cache-Control`, `ETag`, `If-None-Match` | Caching policy and representation revalidation |
| `Retry-After` | Suggested retry wait time in applicable responses |

If the client cannot accept any representation the server can provide, `406 Not Acceptable` may be appropriate. If the submitted body has a media type the server does not support, `415 Unsupported Media Type` is the usual code. Do not confuse these two cases.

## 12. Caching Is an HTTP Feature That Is Also Useful in REST

Because HTTP has caching semantics, the server can instruct browsers, proxies, or CDNs to reuse responses. For read resources that change infrequently:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: private, max-age=60
ETag: "product-p42-v7"

{"id":"P-42","price":120000}
```

Caches can store the representation per policy; when needing to check freshness, the client/cache sends:

```http
GET /v1/products/P-42 HTTP/1.1
Host: api.shop.example
If-None-Match: "product-p42-v7"

```

If the matching representation has not changed, the server may return:

```http
HTTP/1.1 304 Not Modified
ETag: "product-p42-v7"
Cache-Control: private, max-age=60

```

`304 Not Modified` **has no response body**; the cache reuses the stored representation. `no-cache` allows storing yet requires **revalidating before reuse**, whereas `no-store` forbids storing. `private` prevents shared caches from storing the response, suitable when content is meant for a single user per policy.

When the server chooses different representations by `Accept-Language` or `Accept`, the `Vary` header helps caches distinguish variants. **Cacheability** is a REST constraint, and HTTP supplies standard tools to implement that constraint.

Note: inventory quantity returned in a `GET` response can change right after the client reads it. **Caching does not guarantee data is still accurate at order-creation time**; the order server must re-confirm business state.

## 13. Redirects: An HTTP Feature, Not REST Routing "by Magic"

The server can return a response pointing the client to another address:

```http
HTTP/1.1 307 Temporary Redirect
Location: https://api.shop.example/v2/products/P-42

```

An HTTP client can decide to follow `Location` and issue a **new request**. Different codes carry different semantics:

| Status | Meaning | Method when following |
|---|---|---|
| `301 Moved Permanently` | Permanent move | Some historical clients change `POST` to `GET` |
| `302 Found` | Temporary move | Some historical clients change `POST` to `GET` |
| `303 See Other` | View another resource | Usually uses `GET`; `HEAD` has corresponding rules |
| `307 Temporary Redirect` | Temporary move | **Preserves method and body** |
| `308 Permanent Redirect` | Permanent move | **Preserves method and body** |
| `304 Not Modified` | Cache validation | **Not a redirect to a new URL** |

Redirects belong to HTTP and do not require the API to be REST. Clients must understand their library's automatic redirect-following behavior, especially when state-changing `POST` requests are involved. Never send Bearer tokens or sensitive cookies to another untrusted origin merely because `Location` was returned.

## 14. Other Popular Non-REST APIs Can Also Use HTTPS

Do not judge API quality solely by asking "is it REST?". Interaction style must fit business needs and contracts.

| Interface style | Approach | HTTP/HTTPS connection |
|---|---|---|
| **REST-style HTTP API** | Resources, URIs, methods, representations, REST constraints | Commonly runs over HTTPS |
| **HTTP RPC** | Calls operations/functions exposed by server | Can use HTTP/HTTPS with dedicated endpoints and bodies |
| **GraphQL API** | Client sends queries/mutations per GraphQL schema | Commonly uses HTTP/HTTPS; one endpoint can serve many query types |
| **gRPC** | Service/method interface with protobuf and RPC semantics | Common gRPC implementations use HTTP/2; can be secured with TLS |
| **SOAP Web Service** | XML messages per SOAP specs and related contracts | Can be transported over HTTP/HTTPS, plus other bindings |
| **WebSocket** | Long-lived bidirectional channel | Established via HTTP mechanism; afterward communicates over WebSocket protocol |

For example, **GraphQL over HTTPS** still has URLs, HTTP methods, headers, and HTTP responses, yet GraphQL queries have semantics distinct from a typical REST endpoint. Similarly, **gRPC over HTTP/2** has both HTTP-layer statuses and its own RPC status mechanism.

**Selection conclusion:** REST is a useful style, not a mandatory standard for every API. Evaluate interaction requirements, schemas, cacheability, streaming, tooling, compatibility, and operational needs.

## 15. Two Security Layers: HTTPS and API Access Control

Suppose a client sends a request to view an order:

```http
GET /v1/orders/O-501 HTTP/1.1
Host: api.shop.example
Authorization: Bearer <access-token>
Accept: application/json

```

There are two separate questions:

1. **Is transit protected?** HTTPS with TLS/QUIC prevents reading and tampering with data across protected hops.
2. **Is the caller permitted to view this order?** The server must verify the token/session and check ownership or per-resource permissions. HTTPS does not know whether the user is allowed to view `O-501`.

Some practical rules:

- Use HTTPS and verify server certificates properly.
- Do not put access tokens, passwords, or sensitive data in URL queries, as URLs may be logged or shared.
- Scope permissions/tokens, enforce expiration and access scope; protect cookies with appropriate attributes.
- Authorize **per resource**: knowing a URI does not mean owning that URI.
- When a gateway terminates TLS, secure and authenticate downstream hops to backends per system requirements.
- In browsers, CORS controls whether JavaScript reads responses from another origin; **CORS does not replace authentication, authorization, or CSRF protection**.

HTTPS transport security is vital, yet an API can still fail on permissions or business logic if the server lacks validation.

## 16. Network Errors Are Not HTTP Statuses; REST Cannot Fix Transport Failures Either

When calling an API, the client can encounter two outcome groups:

| Group | Example | What to understand |
|---|---|---|
| **HTTP response received** | `200`, `201`, `400`, `409`, `429`, `502`, `504` | Client received a status; read headers/body per contract. |
| **No HTTP response received** | DNS error, invalid TLS certificate, cannot connect, network drop, client timeout | No HTTP status to interpret; uncertain whether the server processed the request. |

**`504 Gateway Timeout`** is an HTTP response generated by a gateway after waiting too long for upstream. **"Client timeout"** only states the client ran out of wait time, without necessarily receiving a `504` response.

For example, a client sends `POST /v1/orders`, the server creates order `O-501`, yet the `201 Created` response is lost:

```mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant S as Order server
    C->>S: POST /v1/orders
    Note over S: Created O-501
    S--xC: 201 Created lost
    Note over C: Timeout, outcome unclear
```

Resending the same `POST` can create two orders if the server lacks deduplication. Some APIs support `Idempotency-Key`, yet the header **only works when the server implements a policy to identify and store results by key**. Before retrying a write operation, look up status by ID or correlation key per contract; when retrying, cap attempts, use backoff/jitter, and respect `Retry-After` when appropriate.

HTTP is stateless at the protocol level, yet the server still stores **resource state** and needs consistency mechanisms. REST also does not automatically guarantee a business operation is executed "exactly once". HTTPS protects transit, yet does not eliminate timeouts or outcome ambiguity.

## 17. End-to-End Example: In One API, What Roles Do the Four Concepts Play?

Suppose a user opens a product page and clicks purchase:

```mermaid
sequenceDiagram
    autonumber
    actor U as User
    participant C as Client app
    participant G as HTTPS gateway
    participant P as Product API
    participant O as Order API
    U->>C: Open product page P-42
    C->>G: HTTPS GET /v1/products/P-42
    G->>P: Forward HTTP request
    P-->>G: 200 OK + product JSON
    G-->>C: HTTPS response
    C-->>U: Display product
    U->>C: Order 2 notebooks
    C->>G: HTTPS POST /v1/orders + JSON
    G->>O: Forward HTTP request
    O-->>G: 201 Created + Location
    G-->>C: HTTPS response
    C-->>U: Order created, awaiting payment
```

In this same scenario:

- **API** defines that reading products and creating orders exist, JSON schemas, and success/error states.
- **HTTP** defines `GET`, `POST`, URIs, headers, `200`, `201`, `Location`, and response bodies.
- **HTTPS** protects requests/responses on the connection between client and gateway; when the gateway forwards to another service, attention must be paid to protecting **the next hop**.
- **REST** is an architectural choice for organizing the `products` and `orders` resources, using a uniform interface and corresponding constraints. This communication flow **may** be part of a REST API, though a GET/POST diagram alone is insufficient to prove all REST constraints.

## 18. Practice Observing HTTP/HTTPS and API Contracts with curl

The following commands use the domain `api.shop.example` **strictly for illustration**; to run them for real, replace it with an authorized test API. Examples contain no real credentials.

### View Response Status and Headers

```bash
curl -i 'https://api.shop.example/v1/products/P-42' \
  -H 'Accept: application/json'
```

`-i` helps inspect status, `Content-Type`, cache headers, and body. You are inspecting an **HTTP response** of an **API** over **HTTPS**; how the URI and method are structured may reflect REST-style resource design.

### View TLS and Connection with Verbose

```bash
curl -v 'https://api.shop.example/v1/products/P-42'
```

`-v` gives connection and header details within the tool's scope, such as TLS and negotiated HTTP version. Never share verbose output containing Bearer tokens/cookies before masking sensitive information.

### Try a Request with a Body

```bash
curl -i 'https://api.shop.example/v1/orders' \
  -H 'Content-Type: application/json' \
  -H 'Accept: application/json' \
  -H 'Idempotency-Key: demo-intent-501' \
  --data '{"sku":"P-42","quantity":2}'
```

`curl --data` defaults to `POST`. Check status `201`, `Location`, and response body when assuming order creation succeeds; if receiving `409`, inspect the error schema and business state. Do not send order creation commands to production without knowing the impact and deduplication policy.

### Revalidate a Representation in Cache

```bash
curl -i 'https://api.shop.example/v1/products/P-42' \
  -H 'If-None-Match: "product-p42-v7"'
```

If the server supports validators and the representation has not changed, you may receive `304 Not Modified` with no body. If it changed, you may receive `200 OK` with a new body.

## 19. Java HttpClient: Consuming an HTTP API over HTTPS

This Java 11+ snippet illustrates a program acting as an **HTTP client**. It does not need to know whether the API is labeled REST: the program sends requests matching **the endpoint's contract** and reads responses.

```java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;

public class ApiProtocolDemo {
    public static void main(String[] args) throws Exception {
        HttpClient client = HttpClient.newBuilder()
            .connectTimeout(Duration.ofSeconds(3))
            .build();

        HttpRequest request = HttpRequest.newBuilder()
            .uri(URI.create("https://api.shop.example/v1/products/P-42"))
            .timeout(Duration.ofSeconds(5))
            .header("Accept", "application/json")
            .GET()
            .build();

        HttpResponse<String> response =
            client.send(request, HttpResponse.BodyHandlers.ofString());

        System.out.println("HTTP status: " + response.statusCode());
        System.out.println("Protocol version: " + response.version());
        System.out.println("Content-Type: " +
            response.headers().firstValue("Content-Type").orElse("(none)"));

        if (response.statusCode() == 200) {
            System.out.println("JSON representation: " + response.body());
        } else {
            System.out.println("Handle response per API contract");
        }
    }
}
```

At the Java level:

- **The Java API** of `HttpClient` is the library interface for programming requests.
- **HTTP** is the protocol the `HttpClient` object uses when sending calls.
- The `https://...` URL requires **HTTPS**, so TLS/certificates are handled in the connection stack per the corresponding version.
- The `/v1/products/P-42` endpoint may belong to a **REST-designed API**, though this depends on the server's architecture.

For `404` or `503`, Java `HttpClient` normally still returns an `HttpResponse` object so code can read `statusCode()`; on DNS/TLS/connection failure, `send()` may throw an exception. The example uses a hypothetical host and omits authentication, JSON parsing/validation, retries, or production logging; add them per actual contract and environment.

## 20. Common Misconceptions

| Claim | True or false? | Accurate understanding |
|---|---|---|
| "HTTP and HTTPS are two different API architectures." | **False** | They use the same HTTP semantics; HTTPS adds transport protection. |
| "An HTTP API that does not use REST cannot use HTTPS." | **False** | RPC, GraphQL, and many other API styles still use HTTPS. |
| "Every API is a web API." | **False** | APIs also include library, OS, and many other system interfaces. |
| "REST is simply HTTP + JSON." | **False** | REST is an architectural style with multiple constraints; JSON is a media type. |
| "Having HTTPS means the endpoint already enforces proper authorization." | **False** | TLS does not automatically check per-resource permissions. |
| "Code 404 only exists in REST APIs." | **False** | `404` is an HTTP status. |
| "Cache and ETag are only for REST." | **False** | They are HTTP mechanisms; any suitable API can use them. |
| "Using HTTP/2 or HTTP/3 means you can ignore methods/statuses." | **False** | HTTP semantics are preserved; primarily transport changes. |
| "HTTPS stops the server from processing twice when a client retries POST." | **False** | Preventing duplicates requires business/idempotency mechanisms. |
| "A resource API using GET/POST might be a REST API." | **True, yet insufficient to conclude** | Other REST constraints must also be evaluated. |

## 21. Self-Check Exercises and Suggested Answers

### Scenario 1: Accurate Naming

You write a Java backend exposing `POST /v1/orders` returning JSON over TLS. Someone says: "We're using HTTPS so the API is already REST."

**Hint:** Incorrect. HTTPS only protects HTTP in transit. The API may apply REST or another design style; evaluate REST constraints and how resources are organized.

### Scenario 2: API Without a Network

A program calls `List.add("item")` in Java. Is that an API? Does it need HTTP/HTTPS?

**Hint:** It is a Java library API. It does not need HTTP/HTTPS because in-program calls do not necessarily cross a network.

### Scenario 3: Same Endpoint, Two Formats

Client A sends `Accept: application/json` and client B sends `Accept: text/html` to the same URI. If the server supports both, must they be two different resources?

**Hint:** No. They can be two representations of one resource; use `Content-Type` and `Vary` appropriately when needed.

### Scenario 4: TLS Error

Java `HttpClient` reports it cannot verify the server certificate before sending the HTTP request. Do you have a `401` or `500` status to handle?

**Hint:** Usually **there is no HTTP response/status**, because the TLS step failed; handle the connection/security exception. Never disable certificate checking.

### Scenario 5: Retrying Order Creation

Client sends `POST`, server created the order, yet the response was lost. Can we conclude the order was not created because `201` was not received?

**Hint:** No. Check status/correlation key or use a server-supported idempotency key before resending.

### Scenario 6: Status Group

A GraphQL API over HTTPS returns HTTP `200` with a payload containing an `errors` field. Is there a contradiction because "only REST has statuses"?

**Hint:** No. HTTP status and GraphQL-layer errors are two separate mechanisms; read both the GraphQL contract and the HTTP response.

### Scenario 7: Caching

A `GET` has an `ETag` and the cache receives `304`. Does this feature belong to HTTP, REST, HTTPS, or JSON alone?

**Hint:** `ETag`/`If-None-Match` and `304` are HTTP caching mechanisms. They are useful for REST APIs, can be transferred over HTTPS, and do not depend on JSON.

## 22. Checklist Before Calling a Service Over HTTP

1. **Identify the API:** are endpoints/operations, request schema, response schema, and business rules clear?
2. **Identify the protocol:** which HTTP method, what URL, which headers/body are needed, and what statuses can be received?
3. **Protect the connection:** use HTTPS, verify certificates, and avoid leaking credentials via queries/logs or redirects?
4. **Assess design style:** is the API resource-oriented per REST or RPC/GraphQL/gRPC? Does the client follow the actual contract rather than assuming every API is REST?
5. **Read data accurately:** are `Content-Type`, `Accept`, JSON/schema, status, and body validated?
6. **Caching and redirects:** are `Cache-Control`, `ETag`, `304`, `Location`, and safe redirect behavior handled?
7. **Handle transport errors:** are `4xx/5xx` HTTP responses separated from DNS/TLS/timeout errors with no response?
8. **Retry safety:** for state-changing operations, is there a deduplication mechanism or result lookup before retrying?

**Key takeaway:** **API** is the software interface; **HTTP** defines request–response; **HTTPS** protects HTTP transmission; **REST** is an architectural style for resource interactions. A system can combine all four, yet only by understanding each concept separately can you accurately read URLs, methods, statuses, headers, and bodies, properly operate caching/redirects/content negotiation, secure transport, and handle integration errors safely.
