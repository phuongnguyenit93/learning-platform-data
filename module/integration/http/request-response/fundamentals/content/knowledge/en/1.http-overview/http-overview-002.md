# What Problem Does the Request–Response Model Solve?

## 1. The Big Picture: Why Do Systems Need a Unified Way to Ask and Answer?

Imagine a retail application with a mobile interface, while product details, inventory, and orders are managed by separate services. When a customer opens a product page, the app needs to know the **current price**. When the customer confirms a purchase, the app needs to know **whether the order request has been accepted**. The app cannot guess results from pre-stored data, nor should it directly access the internal databases of every service.

In a distributed system, the fundamental problem is: **one component needs information or wants to ask another component to perform an action, and then needs an answer it can understand and process**. The two sides may use different programming languages, infrastructure, data models, and deployment cadences.

The **request–response** model solves this communication part with a clear convention:

1. One side acts as the **client**, proactively creating a **request** for a specified target.
2. The receiving side acts as the **server**, interpreting the request and processing it within its scope of responsibility.
3. The server sends a corresponding **response**, describing the result or why it could not be fulfilled.
4. The client decides the next step based on the response, or on *not receiving a response*.

With **HTTP**, request–response has a shared set of semantics for URLs, methods, headers, bodies, status codes, caching, and redirects. Thus, components do not have to invent a basic communication format from scratch for each pair of applications.

> Key idea: request–response provides a **contracted communication boundary** between the requester and the provider. It solves how to ask questions, send commands, and receive the result of a single interaction; it does not automatically solve every distributed processing problem.

## 2. The Shape of an Interaction

Suppose an order tracking screen needs to display the status of order `1842`:

```mermaid
sequenceDiagram
    autonumber
    participant C as Mobile app (client)
    participant G as API Gateway
    participant O as Order service (server)
    C->>G: GET /v1/orders/1842
    G->>O: Forward request
    Note over O: Check permissions and look up order
    O-->>G: 200 OK + order status
    G-->>C: 200 OK + JSON
    Note over C: Display status to customer
```

**Who initiates?** The client decides when to send the request. **Who owns the data?** The order service decides which data is returned and who is allowed to access it. **What connects the two messages?** Each response belongs to a specific request; the HTTP library and transport protocol handle matching the response to the right call. Correlation IDs such as request ID or trace ID are additionally useful for tracking across multiple services, but do not replace HTTP's pairing mechanism.

Note: *client* and *server* are **roles in a single call**, not fixed labels for an entire system. The order service acts as a server when receiving requests from the app; right afterward, it can act as a client when calling the shipping service.

In HTTP, the server typically sends one final response per request, possibly preceded by `1xx` informational responses. A response may also **fail to reach the client** due to connection errors, timeouts, or an intermediate failure. Therefore, the model defines how communication happens, rather than promising that every request is guaranteed to receive a result.

## 3. Which Specific Problems Does This Model Solve?

| Integration problem | How HTTP request–response helps solve it | Limitations to understand |
|---|---|---|
| Not knowing which system to call | URLs locate resources or endpoints; DNS, proxies, and routing help find the target. | Endpoints must be configured and operated properly. |
| Unclear what the caller wants to do | Methods like `GET`, `POST`, `PUT`, `PATCH`, `DELETE` express operation semantics. | Both sides still must agree on a business contract. |
| Two systems have different technologies | HTTP messages and media types like JSON are implementation-language-independent interfaces. | Using JSON alone does not guarantee shared schema understanding. |
| Not knowing whether a request succeeded or failed | Status codes categorize results; headers and body add details. | Network errors can occur before a status is received. |
| Not knowing which call an answer belongs to | HTTP pairs requests and responses; each call has its own context, endpoint, and result. | Tracing across multiple services still needs distributed IDs/logs. |
| Needing to optimize repeated data reads | Caching and conditional requests allow reusing or validating content. | Cached data can be stale; policies must be configured accurately. |
| Needing common operations and inspection methods | Clients, gateways, proxies, logs, traces, and HTTP tools can observe the same rules. | Root-cause diagnosis still requires inspecting multiple layers. |

The three most common benefits are **decoupling implementations**, **clarifying the contract between both sides**, and **enabling the client to decide based on a structured result**. The server can change how it stores data as long as the HTTP contract promised to the client is preserved.

## 4. What Does a Request Need to Convey?

Consider a call to read product information (this is a hypothetical API used for learning):

```http
GET /v1/products/SKU-42?currency=VND HTTP/1.1
Host: api.example.com
Accept: application/json
Accept-Language: vi
Authorization: Bearer <access-token>
```

A suitable response might be:

```http
HTTP/1.1 200 OK
Content-Type: application/json; charset=utf-8
Cache-Control: private, max-age=30
Vary: Accept-Language

{"sku":"SKU-42","name":"Sổ tay","price":120000,"currency":"VND"}
```

The example is abbreviated to clarify semantics; fields for framing and transferring the body may be added by the HTTP library when actually sent.

Each component answers a different question:

| Component | Question answered | Example |
|---|---|---|
| Scheme, host, port in URL | Which service to contact and over which channel? | `https://api.example.com` |
| Path and query | Which resource, with which parameters? | `/v1/products/SKU-42?currency=VND` |
| Method | What operation is being requested? | `GET` retrieves a resource representation. |
| Request headers | Which formats does the client accept, and what identity/context is sent? | `Accept`, `Authorization` |
| Request body (if any) | What data needs to be transferred for the operation? | JSON when creating an order. |
| Response status | Which HTTP semantic category does the result belong to? | `200 OK` |
| Response headers | What data type is the server sending, and how can it be cached? | `Content-Type`, `Cache-Control` |
| Response body (if any) | What is the specific data or error detail? | Product JSON or error message. |

**The URL identifies the destination, the method expresses intent, headers describe context, the body carries content, and the status indicates the result category.** You cannot read only the JSON body and properly understand the entire communication.

### Reading and Writing Are Two Different Kinds of Requests

Reading a resource with `GET` is typically a **safe** and **idempotent** request: the client only expects to retrieve information, and repeated calls are not intended to change business state. When needing to create an order, the client usually sends `POST` with a body, and the server may return `201 Created` along with a `Location` header pointing to the new resource. `POST` is not guaranteed idempotent by default: two identical requests may produce two different outcomes.

Therefore, "did we receive a response?" is still not enough; you must know **whether the request was sent using the right method and contract**.

## 5. The Journey from Client Request to Client Answer

An actual HTTP call passes through stages outside business logic:

```mermaid
flowchart TD
    A[Application creates request] --> B[Resolve domain name and choose target]
    B --> C[Establish or reuse connection]
    C --> D[Send request over network]
    D --> E[Gateway / proxy / server receives request]
    E --> F[Authenticate, authorize, and process]
    F --> G[Generate status, headers, and body]
    G --> H[Transmit response back to client]
    H --> I[Client reads result and continues]
```

These steps can vary depending on infrastructure. For instance, an already-established TCP/TLS connection does not need a fresh handshake for each request. With HTTP/3, QUIC uses UDP and integrates TLS 1.3; with HTTP/2, multiple streams can share a single TCP connection. The server may sit behind a reverse proxy, gateway, or load balancer. Those differences do not change the principle that **the client sends a request and interprets the response to that request**.

The model gives an observable start and end point for the call, so the client can measure:

- **Latency (response time):** includes connection time, network transit, queue waiting, and server-side processing.
- **Error rate:** distinguishing HTTP `4xx`, `5xx` from errors where no HTTP response is received.
- **Throughput:** how many requests are processed over a period of time.
- **Traceability:** using request ID/trace context to correlate logs across services.

A slow response is not necessarily caused by a slow SQL query; the request may be stuck in the network, gateway, or a downstream dependency. That is why it is necessary to look at the entire **journey**, not just the source code of one endpoint.

## 6. What Can a Response Tell You and What Can It Not?

A status code usually helps the client decide its initial handling direction:

| Received result | Example interpretation | Reasonable client action |
|---|---|---|
| `200 OK` | Query completed, usually with data. | Read and validate body against schema. |
| `201 Created` | Resource created. | Save ID or access the URI in `Location`. |
| `202 Accepted` | Processing request accepted; may still be running. | Follow contract to check progress/result later. |
| `204 No Content` | Processed successfully, no response body. | Do not try to parse JSON from an empty body. |
| `304 Not Modified` | Existing cached copy is still usable per validation condition. | Reuse stored representation. |
| `400` / `422` | Request has syntax errors or content cannot be processed. | Display/fix data per error details. |
| `401` / `403` | Insufficient authentication or not permitted. | Handle login/permissions; do not resend endlessly. |
| `404 Not Found` | Resource not found per API. | Notify or handle non-existent case. |
| `409 Conflict` | Conflicts with current state. | Check business state; a new request may be needed. |
| `429 Too Many Requests` | Rate limited. | Throttle requests; consider `Retry-After`. |
| `500` / `502` / `503` / `504` | Server or intermediary issue. | Log error; consider controlled retries. |

The status code reflects the **HTTP outcome at the time the response was generated**, not a guarantee that every related business workflow has finished. For example, a `202 Accepted` response only says the task was accepted for processing; payment or report export results may arrive later.

Another case: the server returns `200` with JSON that violates the contract schema. At the HTTP level, the server replied successfully, yet the client still **cannot use the data properly**. For durable integration, both sides must agree on both **HTTP codes and data structure and meaning**.

## 7. When No Response Is Received: What Remains Unknown?

This is the most important limitation of the request–response model when **data-writing operations** are involved.

Suppose a customer clicks "Place order":

```mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant S as Order server
    C->>S: POST /v1/orders (order A)
    Note over S: Saved order A successfully
    S--xC: 201 Created lost due to connection drop
    Note over C: Client sees timeout, unsure if order was created
```

A request can fail at multiple points:

1. **Before reaching the server:** bad DNS, failed TLS handshake, unable to open connection.
2. **Reached the server but not finished processing:** overload, program error, database wait too long.
3. **Server processed it, response lost:** the client times out even though the business operation may have completed.

In the third case, **automatically resending an identical `POST`** can cause duplicate creation. Reliable handling depends on the API contract:

- Use an `Idempotency-Key` or unique transaction ID if the server supports it and clearly publishes its scope, validity period, and payload comparison rules.
- Provide a status-check endpoint by request/transaction ID before attempting to create anew.
- Automatically retry only when the operation can be repeated safely; set a bounded retry count, backoff, and jitter to avoid increasing load when the server is failing.
- Distinguish a **client-side timeout** (possibly with no HTTP response) from **`504 Gateway Timeout`** (the gateway actually returned an HTTP `504` response).

**Idempotency** speaks to the intended effect of repeating the same request, not a requirement that repetitions return the same status code. For example, `DELETE` may return `204` the first time and `404` the next time, while the resource remains in a non-existent state.

**HTTP does not implicitly guarantee "exactly once"** for ordering, charging, or reservation workflows. That guarantee must be designed additionally at the application and storage layers.

## 8. Synchronous Communication: Convenient but Creates Time Coupling

The request–response model is commonly used in **business-synchronous** calls: the client needs the server's result before it can decide the next step. "Synchronous" here **does not require** the program to block a thread; the client can use async/await or non-blocking I/O, yet the business flow still depends on the result.

For example:

```mermaid
sequenceDiagram
    autonumber
    participant U as Customer
    participant W as Retail app
    participant P as Product service
    participant K as Inventory service
    U->>W: Open product page
    W->>P: GET product info
    P-->>W: 200 + name, price
    W->>K: GET available quantity
    K-->>W: 200 + quantity
    W-->>U: Display product page
```

**Advantages:** easy to express Q&A flows, easy to check data at the moment it is needed, and convenient for short tasks like fetching profiles, looking up orders, and checking permissions.

**Costs:** if the app must wait sequentially on three services and each service is slow, latency adds up. A failure in one service can cascade to the rest. With a call chain A → B → C, a single user request can fan out into many sub-requests. Therefore, the system needs bounded timeouts, concurrency limits, retries, and a fallback plan when part of the information is unavailable.

Request–response **does not require** business processing to finish immediately. For a report-generation task taking several minutes, the server can quickly return `202 Accepted` with a job ID, and then the client polls status with another request:

```mermaid
sequenceDiagram
    participant C as Client
    participant S as Report server
    C->>S: POST /v1/reports
    S-->>C: 202 Accepted + jobId=rp_9
    C->>S: GET /v1/reports/jobs/rp_9
    S-->>C: 200 + status=running
    C->>S: GET /v1/reports/jobs/rp_9
    S-->>C: 200 + status=completed + resultUrl
```

These are still multiple **separate request–response exchanges**, but the long work is decoupled from the wait time of a single call. Problems involving event broadcasting or batch processing may fit better with message queues, publish–subscribe, or webhooks. If continuously updated data is required, consider streaming/SSE or WebSocket depending on communication direction and requirements; HTTP is not limited to fetching a short JSON and closing the connection.

### Each Request Has Its Own Context: Understanding Statelessness Correctly

HTTP is a **stateless** protocol at the application level: each request can be interpreted based on its own information, without requiring the protocol to remember the contents of previous requests. This **does not mean** the system cannot store business state or login sessions. The server can still store orders, maintain sessions, and identify users via cookies/tokens sent by the client in each request. Likewise, reusing an HTTP connection does not turn requests on that connection into a single business transaction. When an API requires a multi-step sequence, the contract must describe how to carry task IDs or state across calls.

## 9. Caching, Redirects, and Content Negotiation Change How Answers Are Understood

Request–response does not mean every request has to be processed from scratch by the exact same backend process.

### Caching: Getting Answers Faster, While Understanding Freshness

For read data that changes infrequently, a client-side cache, proxy, or CDN can serve a stored response. The `Cache-Control` header governs storage and reuse policies. `ETag` together with `If-None-Match` supports validating cached copies; if data has not changed, the server can return `304 Not Modified` so the client reuses the old body.

For instance, caching a product price for 30 seconds may be suitable for **display** if business rules allow it; however, when placing an order, the system must **re-verify price/inventory according to business rules at confirmation time**. Caching speeds up reads; it does not turn stale data into guaranteed-current data. The `no-cache` header allows storage but requires revalidation before use; `no-store` forbids storing the response.

### Redirects: Responses Asking the Client to Change Target

The server can return `3xx` and `Location`. For example, `307 Temporary Redirect` or `308 Permanent Redirect` requires the client to preserve method and body when following the redirect, whereas `303 See Other` directs the client to retrieve another resource using `GET` (or `HEAD` when appropriate). Not every `3xx` is an address redirect: `304` serves cache validation.

For data-writing integrations, check **whether the HTTP library automatically follows redirects**, how it handles method/body, and whether auth headers might be forwarded to an untrusted host.

### Content Negotiation: Same Resource, Multiple Representations

A request can use `Accept: application/json` or `Accept-Language: vi` to indicate preferred format and language; the response uses `Content-Type` and `Content-Language` to describe the data actually returned. When multiple representations can be cached, `Vary` helps caches distinguish variants. If the server does not support the requested response type, it may return `406 Not Acceptable`; if the media type of the **request body** is unsupported, the typical case is `415 Unsupported Media Type`.

Thus, **one URL does not necessarily always yield the same body**; the answer depends on method, headers, access permissions, timing, and data state.

## 10. Do Connections and HTTP Versions Change the Model?

HTTP/1.1, HTTP/2, and HTTP/3 differ in how they transport data, yet still use the same request–response semantic layer. Do not confuse **one request** with **one new TCP connection**.

| Version | Message transmission | Relation to request–response |
|---|---|---|
| **HTTP/1.1** | Text messages over TCP; with TLS when using HTTPS. Connections can be kept alive for reuse. | One connection can serve multiple requests over time. Sequential processing on the same connection is the common pattern. |
| **HTTP/2** | Binary frames and multiple streams multiplexed on one TCP connection; typically uses TLS. | Multiple request–response exchanges can operate concurrently and are accurately matched by stream. |
| **HTTP/3** | HTTP frames over QUIC running over UDP, with built-in TLS 1.3. | Supports multiple streams; packet loss in one stream does not block data transmission of other streams as in TCP. |

HTTPS protects data in transit via TLS/QUIC encryption and authentication; it does not automatically replace application-layer **user authentication, access authorization, and input validation**. HTTP libraries usually help the client negotiate a compatible version, so when designing APIs, prioritize contracts and semantically accurate error handling over depending on transport framing details.

## 11. End-to-End Example: Reading Inventory Then Requesting a Hold

Suppose a store sells an item with SKU `SKU-42`. The UI wants to display the remaining quantity; then the customer requests to reserve one unit.

**Step 1 — read for display:**

```http
GET /v1/inventory/SKU-42 HTTP/1.1
Host: api.example.com
Accept: application/json
```

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: private, max-age=5

{"sku":"SKU-42","available":3}
```

The client knows that at the moment represented by the response data, the system reported 3 items remaining. **This is only a state snapshot**: someone else may have ordered right afterward.

**Step 2 — request a hold via an operation that can change state:**

```http
POST /v1/reservations HTTP/1.1
Host: api.example.com
Content-Type: application/json
Accept: application/json
Idempotency-Key: checkout-1842-attempt-1

{"sku":"SKU-42","quantity":1}
```

When the reservation succeeds, the API may return:

```http
HTTP/1.1 201 Created
Content-Type: application/json
Location: /v1/reservations/r-1842
Cache-Control: no-store

{"id":"r-1842","sku":"SKU-42","quantity":1,"status":"held"}
```

If out of stock or the current state causes a conflict, this hypothetical API may return `409 Conflict` with a descriptive error. The `Idempotency-Key` header is **the contract convention of the example API**: it only prevents duplicate creation if the server actually implements key storage and matching logic. A client cannot create idempotency by adding a header that the server does not understand.

Across two calls, the request–response model has cleanly addressed two distinct needs: **fetching information for display** and **sending a state-changing request and receiving the result**. It does not guarantee that inventory stays unchanged between the two calls or that all ordering/payment steps succeed together; that is a consistency and business transaction problem.

### Try Analyzing Scenarios

| Scenario | What do you know for sure? | Appropriate next step |
|---|---|---|
| `GET /inventory/SKU-42` returns `200` and `available=3`. | There is a valid representation for the state the server/cache is providing. | Display; re-verify when performing the reservation operation. |
| `POST /reservations` returns `201` and ID `r-1842`. | The API reports that a reservation has been created. | Store the ID and proceed to the next workflow step. |
| `POST` returns `409`. | The server rejected due to a state conflict per the contract. | Let the customer choose another quantity or refresh data. |
| `POST` times out with no response. | Unknown whether the server created the reservation. | Look up status using an API-supported correlation/key before resending. |
| Gateway returns `503` and `Retry-After`. | An HTTP response was received reporting the service is temporarily unavailable. | Respect the wait hint; only retry safely per the contract. |

## 12. Using the Request–Response Model at the Right Time and with Right Expectations

**Appropriate when:**

- The client needs a specific result to decide what to do next, such as reading a profile, checking permissions, looking up a price, or creating a resource.
- The call can be clearly described as an endpoint, method, schema, statuses, and error rules.
- Latency and availability of the serving side are acceptable for the user experience or calling workflow.

**Need to supplement or choose another communication pattern when:**

- Work takes longer than a reasonable wait threshold: use `202` with a job ID, polling, callbacks, or queues per contract.
- Multiple services need to coordinate a large workflow: design explicit consistency, compensation, or orchestration; do not expect one HTTP response to be a distributed transaction.
- Data must be pushed continuously or multiple parties need to receive events: evaluate streaming, SSE, WebSocket, or publish–subscribe depending on direction and requirements.
- When network failures/timeouts can cause duplicate operations: require idempotency, status querying capability, bounded retries, and log/trace observability.

When designing an API, answer five questions:

1. **What does the client want to know or change?** Choose an endpoint and method with appropriate semantics.
2. **What does a valid request require?** Specify headers, authentication, body schema, and data constraints.
3. **What will be returned on success or error?** Define statuses, bodies, and important headers, including bodyless cases.
4. **What if the client does not receive a response?** Design timeouts, retries, deduplication, and result verification.
5. **Can data be stale or can the route change?** Account for caching, redirects, content negotiation, and gateways.

### Self-Check

1. Why should an app reading inventory with `GET` not treat the result as a hold commitment?
2. Does `202 Accepted` confirm a long report has finished generating or only that the request was accepted?
3. When a client times out after `POST`, why can it not conclude that the server has not created the order?
4. Are two HTTP/2 requests sharing a connection the same request?
5. Why is a `304 Not Modified` response different from a redirect to a new URL?

**Answer hints:** (1) Data can change between reading and ordering. (2) It only confirms acceptance for processing. (3) The response may have been lost after the server finished processing. (4) No; they are separate streams and exchanges. (5) `304` revalidates an existing cached copy and does not provide a new target URI.

**Conclusion:** request–response helps two systems issue requests, interpret results, and coordinate actions through a **clear communication contract**. When using HTTP, that contract encompasses URLs, methods, status codes, headers, bodies, caching, redirects, content negotiation, and transport-error handling rules. Understanding the model also means understanding its limits: a single response does not replace consistency guarantees, deduplication, and failure handling across the entire system.
