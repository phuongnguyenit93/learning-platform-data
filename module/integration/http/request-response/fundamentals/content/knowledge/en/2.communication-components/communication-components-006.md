# Distinguishing the HTTP Server from the Business Logic Behind It

When a client sends `GET /v1/products/42`, we often hear "the server reads the product and returns JSON." That phrasing is convenient, yet easily blurs two different parts:

- **The HTTP server** is responsible for accepting HTTP communication, understanding the request, routing it to an appropriate handler, and building/sending a valid response.
- **Business logic** decides whether an operation is permitted, which data is correct, whether a resource exists, how state can transition, and which dependent systems must be called.

Both collaborate within a single request–response exchange, sometimes in the same process, yet they **do not share the same responsibilities**. Separating them when reading logs, designing APIs, and diagnosing incidents helps distinguish URL/method/header/body errors from business-rule errors, understand status codes properly, and know which layer controls caching, redirects, content negotiation, and connections.

## 1. "HTTP Server" Can Refer to Multiple Component Levels

First, clarify how the word **server** is used in practice.

| Usage | Primary meaning | Examples |
| --- | --- | --- |
| **Physical/virtual machine** | Where processes run; one machine can run many processes | VM, datacenter host |
| **HTTP server software/runtime** | Software that accepts connections, parses HTTP, and sends responses | Nginx, Apache HTTP Server, Tomcat, Jetty, Undertow, Netty when configured to serve HTTP |
| **Web/API application** | Software implementing endpoints and business logic, usually running inside/via an HTTP runtime | Spring Boot application |
| **Origin server** | The role authoritative for generating responses for a target resource | Product API responsible for `/v1/products/**` |
| **Reverse proxy/API gateway** | Component sitting before the origin, forwarding or handling requests per policy | CDN edge, gateway, L7 proxy |

In a Spring Boot API using Spring MVC, the HTTP server may be **Tomcat embedded inside the application**. Tomcat receives and handles the protocol/connections, then passes requests to the Servlet/filter chain and Spring MVC's `DispatcherServlet`. Developer-written controllers and services decide data, rules, and most response content.

If the application uses Spring WebFlux with Netty, runtime details and concurrency models differ, yet the semantic boundary remains: **the HTTP layer operates communication; the business layer decides business outcomes**.

> **Not identical:** a single process can contain both an HTTP server and business code. "Having two roles" does not require deploying two microservices, two machines, or two processes.

## 2. From Client to Business Logic: Which Layers Does a Request Traverse?

Suppose a client requests product information:

```http
GET /v1/products/42 HTTP/1.1
Host: api.example.test
Accept: application/json
X-Request-ID: req-42

```

One possible journey looks like this:

```mermaid
flowchart TD
    C["Client\nHTTP request"] --> E["Reverse proxy / Gateway\n(may or may not exist)"]
    E --> H["HTTP server runtime\nTLS if terminated here;\nHTTP parser, connection, I/O"]
    H --> F["Framework pipeline\nfilters / interceptors / router"]
    F --> A["Controller / HTTP adapter\nreads path/query/body, builds response"]
    A --> S["Application / Domain service\nbusiness rules"]
    S --> R["Repository / integration clients"]
    R --> D[("Database / other services")]
    D --> R
    R --> S
    S --> A
    A --> F
    F --> H
    H --> E
    E --> C
```

The diagram shows **one deployment possibility**, not a fixed path for every framework. A proxy layer may return a response early, a filter layer may block the request before the controller, a service may return cached data, and a simple endpoint may not call a database.

You can trace it via four questions:

1. **Did the request reach the HTTP runtime?** If DNS/TCP/TLS failed at the client, an HTTP request might not even have reached the application.
2. **Which handler did the runtime/framework route to?** If no route matches or the method is wrong, an error may be returned before running business logic.
3. **How far did business logic execute?** The service may succeed, reject per rules, wait on a database, or call another service.
4. **Was the full response sent back to the client?** The server generating data does not guarantee the client received the complete status/headers/body.

## 3. Responsibilities of the HTTP Runtime vs. Business Logic

### 3.1. What Do the HTTP Server and HTTP Framework Do?

An HTTP runtime typically works with the framework to:

- **Accept connections:** listen on ports, manage sockets, TLS when HTTPS terminates here, timeouts, limits, and connection reuse.
- **Handle framing/protocol:** parse HTTP/1.1 start lines, header fields, and body framing; or handle HTTP/2, HTTP/3 frames/streams if supported by the runtime/hop.
- **Validate messages:** detect malformed HTTP syntax, oversized headers, improper body framing, or unsupported cases.
- **Dispatch requests:** hand requests to configured routers, filters, middleware, servlets/controllers/handlers.
- **Assist reading/writing bodies:** receive streaming or buffered bodies; expose APIs for the app to parse JSON/XML/forms; encode responses per the current hop's protocol.
- **Send responses:** emit status codes, headers, and bodies complying with rules on response types, body length, connections, and HTTP versions.
- **Manage concurrency:** manage threads/event loops, queues, backpressure, or appropriate I/O mechanisms; handle client disconnects at the protocol level.

These capabilities depend on the product and installed middleware. For instance, **Tomcat** does not intrinsically know "whether an order has enough inventory"; **Spring MVC** does not inherently know "whether this user may edit this order" unless the application writes or configures the corresponding rule.

### 3.2. What Does Business Logic Do?

Business logic is typically responsible for:

- **Data rules:** does the product exist, what state is an order created in, is the quantity valid.
- **Business constraints:** do not oversell inventory; completed payments cannot be paid again.
- **Resource permissions:** which user/tenant may view, edit, or delete a record.
- **Transactions and consistency:** update data under proper conditions, manage transactions, concurrency, and business idempotency.
- **Coordinating dependencies:** query repositories, send requests to other services, publish events, or sync caches.
- **Business outcomes:** return a meaningful success value or raise a meaningful business error, such as `ProductNotFound` or `InsufficientStock`.

**Translating** between business errors and HTTP statuses/headers/bodies usually belongs in the **controller, exception handler, or HTTP adapter**, rather than hardcoding HTTP status codes directly inside the domain core.

### 3.3. Responsibility Matrix for an Order-Reading API

| Scenario | Typically handled by | Reason |
| --- | --- | --- |
| Cannot establish TCP/TLS | Client, network, proxy, or HTTP server endpoint | Has not reached business processing |
| Malformed HTTP header syntax | HTTP parser/runtime | Invalid message at the protocol layer |
| `GET /v1/orders/123` selects route | Router/framework | Maps URL/method to handler |
| Missing/invalid bearer token | Security middleware/gateway per config | Authentication at the assigned checkpoint |
| User A cannot read User B's order | Authorization logic in domain/application or equivalent policy | Resource-specific permission |
| Order `123` does not exist | Service/repository determines; HTTP adapter maps `404` | Business logic knows the data |
| Slow database | Repository/downstream; controller/runtime manages timeouts | Business dependency affects HTTP timing |
| Return `200` + JSON | Handler/framework builds HTTP representation and runtime sends it | Combines business outcome with protocol |
| Client disconnects while server writes response | HTTP runtime/transport, may propagate cancellation signal to app | Transport failure during or after processing |

There is no rule stating "everything before the controller is handled by a pure HTTP server." Security filters, CORS, routing, and serialization are **framework/middleware/application-configured capabilities** running atop the HTTP runtime, not necessarily core features of a TCP/HTTP parser.

## 4. A Server Can Return an HTTP Response Without Running Business Logic

There are at least three common cases:

### 4.1. Invalid Message

For example, a client sends an HTTP/1.1 request missing required info, with headers exceeding limits, or with unparseable framing. The HTTP runtime can reject the request and return `400 Bad Request`, `431 Request Header Fields Too Large`, or an appropriate error **before any controller is called**. For unparseable requests or severely broken connections, the runtime can also close the connection without sending a complete response.

### 4.2. No Route or Unsupported Method

Suppose an application registers `GET /v1/products/{id}` without registering a matching `DELETE`. The framework/router can return `404 Not Found` or `405 Method Not Allowed` depending on route-matching state; `405` must include an `Allow` header listing the methods supported by the target resource per HTTP rules.

This result can originate at an **API gateway, router, or application framework**, not necessarily at a database-reading service.

### 4.3. Middleware Replies Early

Security middleware can return `401 Unauthorized` or `403 Forbidden`; a rate limiter can return `429 Too Many Requests`; CORS preflight `OPTIONS` can be handled at the gateway or middleware. None of these cases **automatically invoke business code**.

```mermaid
sequenceDiagram
    participant C as Client
    participant H as HTTP runtime / Framework
    participant M as Middleware
    participant S as Business service

    C->>H: GET /v1/orders/123
    H->>M: Run policy checks
    alt Missing valid credentials
        M-->>H: 401 + WWW-Authenticate
        H-->>C: HTTP 401
        Note over S: Not invoked
    else Allowed to proceed
        M->>S: Read order with verified identity
        S-->>M: Order object
        M-->>H: 200 + JSON
        H-->>C: HTTP 200
    end
```

The diagram simplifies the controller/adapter step to focus on how middleware can short-circuit a request early.

## 5. A Service Can Execute Business Logic Without Knowing About HTTP

A helpful design principle is that **the business core does not depend on whether requests arrive via HTTP, CLI, message consumers, or scheduled jobs**.

For example, the same "check inventory" operation can be triggered by:

- Endpoint `GET /v1/stock/42`.
- An `OrderRequested` event from a message broker.
- An inventory reporting batch job.
- An operational CLI command.

If business code only accepts business inputs and returns meaningful outputs/errors, different adapters can reuse it.

```mermaid
flowchart LR
    HTTP["HTTP controller"] --> S["InventoryService\nbusiness rules"]
    MSG["Message consumer"] --> S
    JOB["Scheduled job"] --> S
    S --> DB[("Inventory repository")]
```

Conversely, if a service accepts `HttpServletRequest` directly and calls `response.sendError(404)` in every branch, it becomes tightly coupled to HTTP; writing unit tests, running batches, or consuming messages becomes much harder. Keeping handling in a controller can still be fine when simple, yet **as business logic grows**, separating HTTP adapters from business logic clarifies reuse and testing.

## 6. Java Spring Boot Example: HTTP Adapter and Business Service

Suppose a Spring Boot 3 app uses Java 17 or newer and already includes **Spring Web** along with a JSON message converter (usually provided by the Spring Boot web starter). We build an API to fetch a product by ID.

### 6.1. Business Core: ProductService.java

```java
package example.products;

import java.util.Map;
import java.util.Optional;
import java.util.concurrent.ConcurrentHashMap;

import org.springframework.stereotype.Service;

@Service
public class ProductService {
    // Mock data for illustration; real apps use a repository/database.
    private final Map<Long, Product> products =
        new ConcurrentHashMap<>(Map.of(
            42L, new Product(42L, "Bình giữ nhiệt", 250_000L)
        ));

    public Optional<Product> findById(long id) {
        return Optional.ofNullable(products.get(id));
    }
}

record Product(long id, String name, long priceVnd) {}
```

Here `findById` **does not know** whether the request used `GET` or `POST`, generates no status codes, and emits no HTTP headers. It expresses the operation *find product by ID* and returns a business value (`Optional<Product>`). To keep layers clear, data is held in a `Map`; real caches/databases require proper transaction, mutation, and synchronization strategies.

### 6.2. HTTP Adapter: ProductController.java

```java
package example.products;

import java.util.concurrent.TimeUnit;

import org.springframework.http.CacheControl;
import org.springframework.http.MediaType;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/v1/products")
public class ProductController {
    private final ProductService products;

    public ProductController(ProductService products) {
        this.products = products;
    }

    @GetMapping(value = "/{id}", produces = MediaType.APPLICATION_JSON_VALUE)
    public ResponseEntity<Product> getById(@PathVariable long id) {
        return products.findById(id)
            .map(product -> ResponseEntity.ok()
                .cacheControl(CacheControl
                    .maxAge(60, TimeUnit.SECONDS)
                    .cachePublic())
                .body(product))
            .orElseGet(() -> ResponseEntity.notFound().build());
    }
}
```

Reading by responsibility:

| Line / Function | Which layer? |
| --- | --- |
| `@GetMapping("/{id}")` | Framework maps HTTP method/path to controller |
| `@PathVariable long id` | HTTP adapter reads/adapts URI parameter into a Java type |
| `products.findById(id)` | Invokes business logic |
| `Optional.empty()` | Business information: product not found |
| `ResponseEntity.notFound()` | Adapter maps missing resource to HTTP `404` |
| `ResponseEntity.ok().body(product)` | Adapter creates HTTP `200` and JSON representation via serializer |
| `Cache-Control` | HTTP metadata controlling response caching, suitable since the example data is public |
| Creating sockets, sending frames/bodies | HTTP runtime/web server and framework serialization |

In real applications, only add `cachePublic()` when the representation is **truly public and user-independent**. `Product` in the example contains no private data; real APIs may need `private` or `no-store`.

### 6.3. Who Actually Listens on the Port?

`ProductController` does not call `ServerSocket.bind(...)` or decrypt TLS itself. When the Spring Boot app runs with an appropriate web server, the runtime can open port `8080` (a common configurable default). The framework discovers controllers, registers handler mappings, and invokes them when valid requests arrive.

```text
Client
  -> HTTP server TCP/TLS endpoint (Tomcat/Jetty/Netty...)
  -> HTTP parser + framework dispatcher
  -> ProductController.getById(id)
  -> ProductService.findById(id)
  -> ProductController creates ResponseEntity
  -> JSON converter + HTTP runtime writes response
  -> Client
```

**Note:** in a setup with a reverse proxy, HTTPS may terminate at Nginx/API gateway and the proxy may use internal HTTP/1.1 to Spring Boot. In that case, the Spring Boot process **does not necessarily accept TLS connections directly from the browser**, yet still processes HTTP requests on the gateway → origin hop.

### 6.4. Observing with curl

Assuming this application is running on `localhost:8080`:

```bash
# Product exists: handler returns result, framework serializes JSON
curl --include \
  -H 'Accept: application/json' \
  http://localhost:8080/v1/products/42

# Product does not exist: adapter maps to HTTP 404
curl --include \
  http://localhost:8080/v1/products/999

# Method has no mapping: framework typically handles 405
curl --include \
  -X DELETE http://localhost:8080/v1/products/42
```

Expected observations under the example's configuration:

- `GET /v1/products/42` → `200 OK`, `Content-Type: application/json`, `Cache-Control`, and body containing `id`, `name`, `priceVnd`.
- `GET /v1/products/999` → `404 Not Found`; the business service does not construct status codes itself.
- `DELETE /v1/products/42` → usually `405 Method Not Allowed` from routing/mapping; actual behavior also depends on other routes and security filters in the app.

These are **real requests sent to a local endpoint when a running app is available**; the snippets are code examples, not proof that a server was executed in this lesson environment.

## 7. Distinguishing Protocol Errors, Input Data Errors, and Business Errors

A request can fail at different layers:

| Symptom | Typical cause | Layer usually deciding |
| --- | --- | --- |
| No HTTP status because DNS/TCP/TLS failed | Cannot reach endpoint | Client/transport/network |
| `400 Bad Request` | Malformed HTTP syntax or invalid input per API conventions | Runtime/parser, validator, or adapter |
| `405 Method Not Allowed` | Method not allowed for a resource with a matching route | Router/framework |
| `413 Content Too Large` | Request body exceeds size limit | Runtime, gateway, or middleware |
| `415 Unsupported Media Type` | Endpoint does not support the request body's media type | Framework/controller/policy |
| `422 Unprocessable Content` | Syntax/media type understood, yet content cannot be processed | Validation/domain and HTTP adapter |
| `401 Unauthorized` | Valid authentication requirement not satisfied | Gateway/security middleware |
| `403 Forbidden` | Request understood yet refused | Security policy/domain authorization |
| `404 Not Found` | Resource missing or policy hides existence | Router or business logic + adapter |
| `409 Conflict` | Operation conflicts with resource's current state, e.g. version conflict | Domain/application and adapter |
| `500 Internal Server Error` | Unexpected processing failure not explicitly mapped | Application/framework exception handling |
| `502 Bad Gateway` / `504 Gateway Timeout` | Gateway encountered bad upstream response or timed out waiting | Proxy/gateway |
| Client times out reading response | May not have received full response even if business logic ran | Transport/client and path |

**A status code only expresses an HTTP outcome, not absolute proof of where the error occurred.** `404` can come from a gateway having no route or a service finding no record; `500` can be emitted by the gateway itself or the app; `502` can stem from TCP, TLS, or an invalid upstream response.

### Mapping Domain Errors to HTTP

Suppose order creation business logic has these outcomes:

- `OrderCreated(orderId)`: created successfully.
- `ProductNotFound(productId)`: product does not exist.
- `InsufficientStock(productId)`: insufficient inventory.
- `OrderVersionConflict(orderId)`: version conflict on update.

The domain layer can return an explicit result type or throw defined business exceptions. The controller/exception mapper chooses status and error body aligning with the **API contract**. Example:

| Business outcome | Common HTTP mapping | Note |
| --- | --- | --- |
| Order created successfully | `201 Created` + `Location` | Return info on new resource when appropriate |
| Product does not exist | `404 Not Found` | Not every input error is a `404` |
| Insufficient stock | `409 Conflict` or `422 Unprocessable Content` depending on semantics and contract | Must be consistent so clients know how to handle |
| Not permitted to create order for another user | `403 Forbidden` | Permission checks may have to run in business logic |
| Update conflict | `409 Conflict` or `412 Precondition Failed` if using HTTP preconditions | `412` ties to HTTP conditions like `If-Match` |
| Unexpected internal error | `500 Internal Server Error` | Log internally; do not expose stack traces or secrets to clients |

**HTTP does not dictate "out of stock must be `409`."** The API contract must pick a consistent representation. The domain core does not need to know `409` or `422`; the HTTP adapter decides.

### Error Response Format

An API can use consistent JSON for error responses, for example:

```http
HTTP/1.1 409 Conflict
Content-Type: application/problem+json

{
  "type": "https://docs.example.test/problems/insufficient-stock",
  "title": "Insufficient stock",
  "status": 409,
  "detail": "Sản phẩm 42 không đủ số lượng yêu cầu"
}
```

`application/problem+json` is a media type used for describing issues under the Problem Details standard. The `docs.example.test` URL is illustrative only. Do not include exception stacks, passwords, tokens, or unnecessary internal info in bodies returned to clients. The actual response status remains what clients must check; the error body provides info for display and handling.

## 8. URL, Method, Headers, Body: Which Layer Should Understand What?

We can split by abstraction level:

| HTTP component | What the HTTP/adapter layer cares about | What the business layer typically cares about |
| --- | --- | --- |
| **URL** | Scheme/host, path/query, route resolution, and path parameters | Validated IDs or filters converted into business inputs |
| **Method** | `GET`, `POST`, `PUT`, `PATCH`, `DELETE`, `HEAD`, `OPTIONS`; routing and semantics | Business intent: read, create, edit, cancel; does not necessarily need to know the HTTP method |
| **Request headers** | `Authorization`, `Accept`, `Content-Type`, conditional headers, tracing | Verified identity and necessary business context; avoid coupling directly to all headers |
| **Request body** | Content framing, media type, JSON/XML parsing, size limits | Input data validated for types and constraints |
| **Status code** | Deciding `200`/`201`/`404`/`409`... in adapter or middleware | Success, missing data, conflict, denial, dependency error as business outcomes |
| **Response headers** | `Content-Type`, `Location`, `Cache-Control`, `ETag`, CORS | Data/version for building metadata when needed |
| **Response body** | Serialization and byte transmission over HTTP | Business data produced/provided by the service |

For example, `Content-Type: application/json` in a request tells the adapter **the incoming body** is JSON; `Accept: application/json` tells it the client **wants JSON back**. If JSON syntax is invalid, the adapter can return `400` before calling the service. If the JSON is valid yet asks to buy 100 units when only 5 remain, that is a **business** issue and the HTTP adapter must pick an appropriate status per contract.

### Why Not Accept the Whole HttpServletRequest in Every Service?

Most business services do not need `Host`, `User-Agent`, `Connection`, or body framing details. Forcing every service to handle raw HTTP requests directly:

- Couples business logic to the framework and transport.
- Makes input validation inconsistent when multiple endpoints call the same service.
- Forces unit tests to construct unnecessary HTTP objects.
- Makes reusing logic from message consumers, CLIs, or scheduled jobs difficult.

Separating input DTOs/commands/domain objects for business services makes code clearer and easier to test, though **you do not have to create empty pass-through layers for trivial endpoints**. The goal is sensible responsibility boundaries.

## 9. Caching and Conditional Requests: The HTTP Layer Collaborates with Business Logic

Suppose an origin serves a public product resource. Business logic knows the **data version**, while the HTTP adapter can derive an `ETag` from the corresponding representation version and handle conditional GET.

First pass:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: public, max-age=60
ETag: "product-42-json-v7"

{"id":42,"name":"Bình giữ nhiệt","priceVnd":250000}
```

Next pass, client or cache sends:

```http
GET /v1/products/42 HTTP/1.1
Host: api.example.test
If-None-Match: "product-42-json-v7"

```

If the representation matching the validator is unchanged, the server can return:

```http
HTTP/1.1 304 Not Modified
ETag: "product-42-json-v7"
Cache-Control: public, max-age=60

```

`304` **has no response body**. The cache can use its stored body. Responsibilities can be split as follows:

- Domain/repository determines the current data or version.
- HTTP adapter/framework determines whether `304` applies based on request conditions and representation.
- HTTP runtime emits the response with valid status/headers.
- Browser/CDN caches follow `Cache-Control`, `Vary`, `ETag`, and age rules.

A **shared HTTP cache** at a CDN can return a response before the request ever reaches the origin; that cache lives in a separate component. An **application cache** inside the service (RAM/Redis) only speeds up data retrieval after the origin receives a request, unless the architecture also includes outer cache tiers.

### Cache Metadata Is a Shared Responsibility

Do not use `public` for user/tenant-specific data if a shared cache could leak data. The domain can provide visibility or version info; the HTTP layer decides `private`, `no-store`, `Vary`, and corresponding headers. You cannot conclude data is definitely fresh against the database simply because a response still has remaining `max-age`.

## 10. Redirects and Content Negotiation: Who Decides?

### Redirects

A redirect is an HTTP `3xx` response with `Location` directing the client to another URL; proxies, frameworks, or business logic may decide to issue one.

```http
HTTP/1.1 308 Permanent Redirect
Location: https://api.example.test/v2/products/42

```

Examples:
- A reverse proxy redirects an old hostname to a new hostname before the request reaches the origin.
- A controller returns `303 See Other` so the client retrieves an operation's result at another URL.
- The domain determines a resource moved, and the adapter produces a redirect response per contract.

**A redirect is not internal forwarding**: a proxy forwarding a request to an upstream usually does not require the client to issue a new request; a redirect returns a response for the client to decide on sending a follow-up. With `307`/`308`, clients automatically following redirects must preserve method/body; `303` typically leads to `GET` (except `HEAD`).

### Content Negotiation

Client sends:

```http
GET /v1/reports/7 HTTP/1.1
Host: api.example.test
Accept: application/pdf
Accept-Language: vi

```

The framework/adapter can select a Vietnamese PDF representation if supported, or return `406 Not Acceptable` under appropriate conditions. The domain can supply format-neutral report data; an adapter or presentation service creates PDF/JSON. If a client sends a `POST` body in a format the server does not support, `415 Unsupported Media Type` is generally more appropriate than `406`.

If a response is compressed, distinguish:
- `Accept-Encoding`: which encodings the client is willing to accept.
- `Content-Encoding`: the actual encoding of the representation/body.
- TLS: protects the connection between TLS endpoints, not a `Content-Encoding` value.
- `Vary`: informs caches which request headers affect which representation must be distinguished.

Negotiation mechanics usually live in the HTTP adapter/framework; the business service only needs to know what business data to produce, unless format is an essential part of the business request.

## 11. Connections and HTTP Versions Belong to Which Layer?

The HTTP server or edge component is responsible for operating connections and protocols for the hop it serves.

| Concept | HTTP/runtime/infra layer | Domain/service |
| --- | --- | --- |
| TCP handshake, TLS handshake | TCP/TLS endpoint, reverse proxy/web server | Not directly manipulated in typical business code |
| HTTP/1.1 parsing | Start line, `Host`, headers, and message framing | Does not need to read raw bytes |
| HTTP/2 | Frames/streams, multiplexing, flow control | Receives requests already decoded by the framework |
| HTTP/3 | HTTP over QUIC, stream and connection behavior | Core business semantics remain unchanged |
| Keep-alive/connection pool | Reduces repeated connection setup, manages timeouts | May affect latency, yet usually does not decide order rules |
| Request body streaming | Mechanism to read bytes asynchronously or sequentially | Chooses how to process business content as the stream arrives |
| Backpressure/cancellation | Runtime/reactive framework coordinates flow | Should cooperate with task cancellation where appropriate, especially for long work |
| Response framing | Chooses how to emit body and terminate message | Returns meaningful data/outcomes |

One logical request can traverse multiple connections and HTTP versions:

```text
Browser --HTTP/3, QUIC--> CDN/Gateway
        --HTTP/2 + TLS----> Reverse proxy
        --HTTP/1.1--------> Spring Boot origin
```

Different hops can terminate and re-establish TLS. Thus when a client uses HTTP/3, **that does not mean the business service or origin process directly handles HTTP/3**. The app receives request semantics through the framework on the internal hop.

### Reading Streaming Bodies Differs from Reading Small JSON

For a few KB of JSON, the framework typically parses the body into a DTO. For multi-GB uploads or streaming responses:

- The HTTP runtime must handle framing, size limits, flow control, and client disconnects.
- Application code can process data incrementally to avoid holding the entire body in RAM.
- Business code must determine whether the file is allowed to be uploaded, who owns it, where to store it, and validate constraints.
- The response may start sending before all business processing completes; errors occurring after headers are sent **may no longer be able to change the status code**.

For example, once a server has sent status `200` and part of a response stream and then hits a data-read failure, it cannot simply change the already-sent response to `500` as if the client had received zero bytes. Both application and client must design the stream protocol/format and how to detect truncated streams.

## 12. Threads, Event Loops, Timeouts, and Cancellation Responsibility

How an app runs atop its HTTP runtime affects latency and throughput capacity:

- **Synchronous Servlet/MVC** typically processes requests on container-managed threads unless specific async mechanisms are used. Blocking database or HTTP calls can tie up threads while waiting.
- **Reactive/event-loop** models like Netty typically require avoiding blocking I/O on the event loop; business code must integrate with the framework's async/non-blocking mechanisms.
- **Timeouts** can exist at the client, gateway, HTTP runtime, database, and downstream HTTP clients. They do not have to match.
- **Client disconnect** does not guarantee business transactions automatically roll back or backend tasks automatically stop; that depends on the runtime and application code.

Example:

```mermaid
sequenceDiagram
    participant C as Client
    participant G as API gateway
    participant H as HTTP runtime + controller
    participant S as OrderService
    participant D as Database

    C->>G: POST /v1/orders
    G->>H: Forward request
    H->>S: createOrder
    S->>D: COMMIT create order
    D-->>S: Write succeeded
    Note over C,G: Client times out before receiving response
    S-->>H: OrderCreated(123)
    H-->>G: 201 Created
    Note over G,C: Response may not reach client
```

The client not receiving `201` **does not prove the order was not created**. When retrying `POST`, you need an idempotency key or status-reconciliation query per API. The HTTP runtime may detect a cancelled connection; business logic may still have committed before cancellation.

**Tune the right layer:** raising connect timeout to fix insufficient inventory makes no sense. Conversely, changing inventory rules will not fix TCP/TLS errors. Diagnosis must start at the layer where evidence points.

## 13. Observing and Pinpointing Which Layer Failed

### 13.1. Using Status, Logs, and Traces in Context

Suppose the client receives `504 Gateway Timeout`. The gateway may not have received an origin response in time due to:
- Slow or failing gateway → origin connectivity.
- Origin waiting on a connection pool, thread pool, database, or downstream.
- Gateway timeout shorter than actual processing time.

`504` is an HTTP response from the gateway; **the origin did not necessarily send `504`**. If the client reports `java.net.ConnectException` or `fetch()` rejects due to a network error, there may be **no HTTP response** to inspect. Never treat "status = 0" as a valid HTTP status; 0 in some tool APIs is merely a UI convention meaning no HTTP status exists.

To locate the failing layer, combine checks across:

1. **Client:** URL, method, relevant request headers, timestamp, transport error vs. HTTP status.
2. **Edge/proxy:** did the request arrive, route/cache HIT/MISS, upstream status, timeout/connection failures.
3. **HTTP server:** was the request validly parsed and dispatched to a handler, or rejected for size, timeout, or method?
4. **Framework/controller:** did the route match, what were auth/filter/validation outcomes, what response was built?
5. **Business service:** which rules executed, which data/transactions changed?
6. **Dependencies:** database/queries, caches, downstream HTTP calls, responses, and timeouts.
7. **Response path:** was the full response emitted through proxies to the client or cut off mid-flight?

### 13.2. Request IDs Connect the Layers

With a gateway present, you can propagate a **request ID/trace context** per architecture:

```http
GET /v1/orders/123 HTTP/1.1
Host: api.example.test
X-Request-ID: req-2026-042

```

The gateway and application can generate or validate the ID, then log it alongside route and timing. However, **client-supplied IDs do not prove identity**; systems must enforce trust boundaries and normalization policies to prevent spoofing and log injection. Avoid logging `Authorization`, cookies, or secret data.

Hypothetical log table:

| Component | ID | Outcome | Meaning |
| --- | --- | --- | --- |
| Gateway | `req-2026-042` | Upstream response `404` | Forwarded to application |
| HTTP runtime | `req-2026-042` | Request accepted | Valid message, route handled |
| ProductController | `req-2026-042` | `findById(999)` | Invoked business logic |
| ProductService | `req-2026-042` | `Optional.empty()` | Data not found |
| HTTP adapter | `req-2026-042` | `404 Not Found` | Mapped missing data to HTTP |

These lines are **conceptual illustrations**. Real software may log at different hops or only part of the chain. Do not assume you know the exact response source from status alone.

### 13.3. Observing with curl

When running a local app on `localhost:8080`:

```bash
# Read status, headers, and body
curl --include http://localhost:8080/v1/products/42

# Inspect connection hop, HTTP request, and response seen by curl
curl --verbose http://localhost:8080/v1/products/42

# Try a URL with no matching business record
curl --include http://localhost:8080/v1/products/999

# Try a method not registered in the example
curl --include -X DELETE http://localhost:8080/v1/products/42
```

`curl --verbose` can print sensitive info in real environments; redact tokens, cookies, or personal data before sharing logs. In systems with proxies, curl usually observes only the **public/client hop**; seeing downstream and controller execution requires internal logs/traces.

## 14. When to Put Logic in the Server/Gateway vs. the Service?

There is no rule forcing all logic into either controllers or services. Divide by **scope of responsibility**:

| Task | Usually appropriate location | Things to consider |
| --- | --- | --- |
| TLS termination, port/socket, HTTP version | HTTP server/reverse proxy | Which layer terminates TLS? Is traffic re-encrypted to the origin? |
| Request size limits / timeouts | Gateway/runtime | Do they fit upload/streaming needs? |
| Routing method/path to handler | HTTP framework/gateway | Any version conflicts or host/path rewrites? |
| JSON parsing and type/syntax validation | Controller/adapter, framework | Do input errors return consistent status/body? |
| General token authentication | Gateway/security middleware per design | Does the origin block paths bypassing the gateway? |
| Resource-owner authorization | Application/domain service or trusted policy engine | Is enough business data available to determine permissions? |
| Pricing, inventory check, order creation | Domain/application service | How are transactions, races, and idempotency handled? |
| Database reads or calling other HTTP services | Repository/integration layer | Timeouts, retries, caching, and dependency errors |
| Choosing `201`/`404`/`409`, building error responses | HTTP adapter/exception mapping | Is the API contract consistent? |
| `Cache-Control`, `ETag`, `Vary` | HTTP adapter/framework/proxy coordinating with domain version/visibility | Any risk of private data leaking via shared cache? |
| Structured logging, traces/metrics | Gateway/runtime/framework/service together | Consistent IDs, sensitive data masked |

In simple systems, a controller can call a repository directly. When business rules grow complex, introduce a clear service layer, while avoiding pointless pass-through layers that add no meaning.

## 15. Common Misconceptions

- **"The HTTP server is the business service."** They can run in the same process yet have distinct responsibilities: receiving/sending HTTP vs. enforcing business rules.
- **"Every request arriving at the app's port runs the controller."** HTTP parsers, routers, or filters can reject requests before the controller is invoked.
- **"Status `404` is always returned by the database."** Databases do not return HTTP statuses to clients; `404` can come from routing or an adapter mapping missing data.
- **"`500` means the HTTP server is down."** The runtime may still accept/answer HTTP normally while application code threw an exception; conversely, some transport errors have no HTTP response.
- **"`502` and `504` are errors thrown by a business method."** Usually they indicate gateway/upstream issues; tracing is needed to find the root cause.
- **"When a controller returns an object, sending the response is finished."** The framework/runtime still has to serialize and transmit bytes; the client can disconnect in the meantime.
- **"`ResponseEntity.ok()` proves the data is right."** `200` only denotes the programmatic HTTP outcome; data must still satisfy business rules and the API contract.
- **"Receiving `Content-Type: application/json` means the business service must understand JSON."** Adapters usually parse JSON into business inputs beforehand; the service does not have to know media types.
- **"HTTP/3 means business code handles QUIC."** The protocol can terminate at the edge or runtime; business code usually receives data already decoded by the framework.
- **"Client timeout guarantees writes rolled back."** No. Side effects may already have committed; idempotency/reconciliation is required.
- **"CORS provides enough security for an API."** CORS is enforced by browsers in web contexts and does not replace backend authentication/authorization.

## 16. Self-Check Questions

**Scenario A.** A client sends an HTTP/1.1 request with syntactically invalid headers and the runtime rejects it before reaching the controller. Does the business service need to know the HTTP status code? Which layer should handle it?

**Scenario B.** A controller calls `ProductService.findById(999)` and receives `Optional.empty()`. Who decides to return `404 Not Found`? Why should `HttpServletResponse` not be embedded into the service core?

**Scenario C.** A gateway returns `401 Unauthorized` due to a missing access token. The origin service has no log of the request. Is this definitely lost logging?

**Scenario D.** A business service just committed an order, yet the client timed out before receiving `201`. Why can resending `POST` be dangerous? What mechanism is needed?

**Scenario E.** The server returns `304 Not Modified` after a conditional GET. What are the roles of business data/version, the HTTP adapter, and the cache in this case?

**Scenario F.** The browser uses HTTP/3 to the CDN; the Spring Boot origin receives HTTP/1.1. Is there a contradiction? Does the business service need to distinguish these two versions?

**Scenario G.** An app needs both an HTTP endpoint and a message handler to check inventory. Where should the inventory-checking rule live so it can be reused?

**Scenario H.** The client receives `504`. How do you determine whether the cause lies in the gateway timeout, the origin HTTP server, or a downstream database?

### Reference Answers

1. A: The runtime/parser validates HTTP syntax and builds an appropriate error if possible; the business service does not need to process raw HTTP.
2. B: The controller/HTTP adapter maps "missing product" to `404`. The service should return a business outcome so it stays reusable from message handlers/jobs/CLIs.
3. C: No. The gateway can return `401` before forwarding, so the origin never receives the request.
4. D: The commit may already have occurred. You need an **idempotency key**, result lookup or reconciliation mechanism, and an appropriate retry policy.
5. E: The domain provides state/version; the HTTP adapter checks the validator and can pick bodyless `304`; the cache reuses the stored representation.
6. F: No contradiction. Each hop negotiates its own HTTP version; business logic can remain unchanged.
7. G: Create a shared business service; the HTTP controller and message consumer act as adapters calling into that service.
8. H: Use request IDs/traces, gateway and origin logs, upstream connect/wait times, thread/connection pool metrics, query logs, and downstream data; `504` alone does not prove which layer is the root cause.

---

**Remember:** The **HTTP server/runtime** accepts connections, reads/writes messages per HTTP version, manages I/O, and dispatches requests into the framework; the **HTTP adapter/controller** converts URL, method, headers, and body into business inputs and maps outcomes into status/headers/body; the **business service** decides data rules and actual operations. They can run inside the same application yet fail at different layers. Reading this boundary accurately explains caching, redirects, content negotiation, HTTP errors, and network failures without confusing "server processed" with "client received response."
