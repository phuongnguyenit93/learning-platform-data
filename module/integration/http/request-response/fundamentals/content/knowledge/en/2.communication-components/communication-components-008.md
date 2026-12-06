# Responsibility Boundaries Between Application, Libraries, and Infrastructure in HTTP

In an **HTTP request–response** exchange, the client calls a URL and passes a method, headers, and body; the server returns a status code, headers, and body. Looking only at the code calling an API, it is easy to assume the **application** handles everything itself—from DNS, TLS, connections, retries, and redirects to business logic. In reality, a request traverses multiple software and infrastructure layers, each with its own decision-making power and failure modes.

For example, a client receives `504 Gateway Timeout` when calling an order-creation API. Who has to fix it: the developer writing order logic, the HTTP client library, or the reverse proxy operator? The answer depends on **how far the request got, which component generated the response, and which hop caused the wait**. Separating responsibilities helps design semantically accurate communication, avoid unsafe retries, keep secrets protected, and diagnose errors faster.

This lesson belongs to the **Communication Components** chapter and focuses on three layers: **application**, **HTTP libraries/frameworks**, and **infrastructure**. Throughout each section, we connect those layers' responsibilities to URLs, methods, status codes, headers, bodies, HTTP versions, caching, redirects, content negotiation, and transport errors.

## 1. Three Main Responsibility Layers

| Layer | Main question | Typical tasks |
| --- | --- | --- |
| **Application (application code)** | *Which operation is wanted, what data is valid, and how should the outcome be handled?* | Choose endpoints/methods, construct business requests, authenticate/authorize resources, check stock, create orders, map business errors, decide safe retries |
| **HTTP library/framework** | *How are HTTP messages represented, sent, received, and parsed?* | Build requests, serialize/deserialize, HTTP framing, manage connections, client TLS, timeouts, redirects/cookies/caching **per features and configuration**, route controllers, write responses |
| **Infrastructure** | *Which network points does the request pass through, and how is it operated/protected/distributed?* | DNS, network routing, CDN, reverse proxy, API gateway, load balancer, edge TLS termination, shared caching, health checks, traffic limits, per-hop observability |

This is a **separation of responsibilities**, not necessarily three completely separate processes or teams. A Spring Boot application can run embedded Tomcat, containing both business code and an HTTP framework. An API gateway can simultaneously route, load-balance, authenticate, cache, and generate its own responses. What matters is identifying **which component is actually executing each function** in the architecture under consideration.

### Three Levels of Work in an API Call

```mermaid
flowchart LR
    A["Application client\nPicks URL/method,\nbusiness logic & errors"] --> L["HTTP client library\nHeaders/body, TLS,\nconnections, framing"]
    L --> I["Infrastructure\nDNS, CDN, gateway,\nproxy, LB"]
    I --> H["HTTP server + framework\nParse, route, serialize"]
    H --> B["Application server\nAuthorization, rules,\ndata/transactions"]
    B --> H
    H --> I
    I --> L
    L --> A
```

On the **client side**, the application calls an HTTP library to send requests. On the **server side**, the application receives inputs already decoded and routed by the web server/framework. Multiple infrastructure hops may sit in between; each hop can open a separate connection and use a different HTTP version.

> **Principle:** Know which layer *executes the technical operation* and which layer *owns the policy/meaning*. A library may resend a request automatically if configured, yet **the application and API owner must decide whether retrying is safe for the business operation**.

## 2. Following a Request from Start to Finish

Suppose a mobile app requests order details:

```http
GET /v1/orders/123?include=items HTTP/1.1
Host: api.example.test
Accept: application/json
Authorization: Bearer <access-token>
X-Request-ID: req-123

```

This is a **text-based HTTP/1.1 representation for learning structure**. Over HTTP/2 and HTTP/3, equivalent info travels in the protocol version's fields and frames/streams, without a single literal `GET ... HTTP/1.1` start line on the wire.

One possible flow:

```mermaid
sequenceDiagram
    autonumber
    participant A as App code (client)
    participant L as HTTP client library
    participant G as Gateway / LB
    participant W as HTTP server + framework
    participant S as OrderService
    participant D as Database

    A->>L: GET URL, Accept, Authorization
    L->>G: HTTPS request (connect, TLS, HTTP)
    G->>W: Forward HTTP request
    W->>S: getOrder(123, identity)
    S->>D: Read and verify access permissions
    D-->>S: Order data
    S-->>W: Business result
    W-->>G: 200 OK + JSON
    G-->>L: HTTP response
    L-->>A: Status, headers, body
    Note over A: Parse and display order
```

Reading the flow by responsibility:

1. **App client** decides to read order `123` via `GET`, requests JSON, and supplies appropriate credentials. It also decides when to show spinners, cancel requests, or report errors.
2. **HTTP client library** assembles the message, connects to the entry point, negotiates protocols if supported, and sends/receives data. Whether it automatically follows redirects, stores cookies, uses caches, or retries **depends on the library and its configuration**.
3. **DNS/edge/gateway/LB** get traffic to the right target, enforce policies, and choose upstreams. The gateway can return a response early without calling OrderService.
4. **HTTP server/framework** reads the current hop's request, runs filters, routes to handlers, parses data, and serializes responses.
5. **OrderService** decides whether the order exists and whether the user may view it; queries the database or downstreams.
6. **On the return path**, the gateway can add headers, cache, or handle upstream errors; the HTTP library passes status/headers/body or reports transport errors to the app client.
7. **App client** distinguishes `2xx` from `4xx`/`5xx`, validates body format, and updates the UI or next business steps.

**One logical request** does not mean a single network connection. If the gateway opens a new connection to the origin, each hop has its own timeouts, TLS, pooling, and logs.

## 3. Boundaries Around URLs, DNS, and TLS

### 3.1. App Picks Target; Libraries and Infra Find the Path

Illustrative URL:

```text
https://api.example.test:443/v1/orders/123?include=items
└scheme┘ └────host─────┘port└────path─────┘└─query───┘
```

| Decision | Who is typically responsible? |
| --- | --- |
| Which API to call, which resource/ID and query to pick | Client application or business configuration |
| URL normalization/encoding and building request target | URI/HTTP library, using data supplied by the app |
| Which infrastructure a domain name points to | DNS/infrastructure; depends on zone config, resolvers, and network |
| Resolving hostname on the client | HTTP stack and OS resolver or configured resolver |
| TCP/TLS or QUIC setup, client-side certificate verification | HTTP/TLS stack per config; certificates and endpoints operated by infra |
| Deciding which actual backend receives the request | Reverse proxy/gateway/load balancer and service discovery |
| Which paths and methods are handled | Gateway/framework routes and application API contract |

**DNS does not understand business path `/v1/orders/123`**: DNS generally resolves names/addresses, whereas a gateway/L7 proxy can route by host, path, and method. A public domain can resolve to a CDN or load balancer IP, not necessarily the origin's IP.

### 3.2. HTTPS Is a Shared Responsibility

When calling HTTPS, the client stack normally verifies certificates and hostnames against trust configuration. Infrastructure manages certificates and TLS termination points; applications must **never disable certificate verification** as a "quick fix" for connection errors.

```mermaid
flowchart LR
    C["Client + TLS stack"] -->|"HTTPS/TLS #1"| E["Gateway\nTLS termination"]
    E -->|"HTTPS/TLS #2 or internal HTTP"| O["Origin"]
```

TLS hops #1 and #2 are two separate security relationships. HTTPS from browser to gateway **does not automatically ensure** gateway → origin is also encrypted. Conversely, an L4 load balancer may use TLS passthrough without decrypting HTTP.

**TLS authentication and user authentication are also distinct.** Server certificates let the client authenticate the network endpoint; bearer tokens/session cookies let the API authenticate a user or client per application mechanisms. Using mTLS for service-to-service auth is an infra/security choice that still requires resource-level authorization.

## 4. Boundaries Around HTTP Methods, Headers, Bodies, and Statuses

| HTTP component | Application decides | Library/framework handles | Infrastructure can influence |
| --- | --- | --- | --- |
| `GET`/`POST`/`PUT`/`DELETE` | Method fitting API semantics | Represents method per protocol | Gateway may allow only certain methods; must not alter arbitrarily breaking semantics |
| URL/path/query | Resource, filters, IDs, and input data encoding | Request target formatting, URI handling | Path rewriting, hostname routing, target balancing |
| `Accept` | Desired response media type | Sends header; framework content negotiation if configured | CDN/cache must separate variants when appropriate |
| `Content-Type` | Data type of sent/received bodies per contract | Serializer/parser, may auto-set when library API supports | Proxy altering body must update metadata accordingly |
| `Authorization`/cookies | Selects auth scheme, protects secrets, supplies credentials | Attaches header/cookie per API, cookie jar if configured | Gateway can verify tokens; must enforce trusted boundaries |
| Request body | Data to create/update, business constraints | Serialization, encoding, framing, streaming | Body limits, compression/decompression, routing/filtering |
| HTTP status | Maps business outcomes to contract statuses | Executes response, exposes status to caller | Gateway/proxy can **generate** a status itself or forward from origin |
| Response body | Accurate data and stable schema | Serialization/deserialization; transfer handling | Caching, compression, or response transformation per config |
| `Cache-Control`/`ETag`/`Vary` | Chooses freshness policy, privacy, and validators | Framework can assist conditional responses/cache APIs | Shared cache/CDN enforces cache policy and cache keys at its layer |
| `Location`/redirects | Determines whether redirect matches business intent | Can auto-follow redirects if configured | Edge can redirect to HTTPS or switch hostnames |

### 4.1. Content Negotiation

Client can send:

```http
GET /v1/reports/7 HTTP/1.1
Host: api.example.test
Accept: application/pdf
Accept-Language: vi
Accept-Encoding: gzip, br

```

**The application** decides whether the system can provide a Vietnamese PDF report; **the framework** can pick a converter and build the response; **the gateway/CDN** can cache and compress per configuration. The response must set consistent metadata such as `Content-Type`, `Content-Language`, `Content-Encoding`, and `Vary` when request headers influence representation.

Do not confuse `Content-Type` of a **request body** with `Accept` of the **desired response**. Sending JSON to an endpoint that only accepts XML can warrant `415 Unsupported Media Type`; demanding an unsupported response format can warrant `406 Not Acceptable` per negotiation policy.

### 4.2. Which Component Produced the Status?

```http
HTTP/1.1 404 Not Found
Content-Type: application/problem+json

{"title":"Order not found","status":404}
```

A `404` status can come from a **gateway with no matching route** or from **OrderService missing the order** via an adapter/framework. Identical status codes do not prove identical causes. Likewise:

- `401 Unauthorized` can come from a gateway or security middleware requesting valid credentials.
- `403 Forbidden` can come from an edge policy or domain permission refusal.
- `429 Too Many Requests` can come from a gateway rate limit or origin self-limiting.
- `502 Bad Gateway` usually stems from a gateway/proxy encountering an upstream issue, yet still requires inspecting hop logs for root cause.
- `504 Gateway Timeout` is an **HTTP response** from a component acting as a gateway when waiting for upstream times out.
- DNS/TLS/connection failures can happen when **no HTTP response exists at all**; no status code is available for the app to read.

**Do not assign blame to a layer based solely on a status code.** Use request IDs, edge/gateway logs, upstream metrics, application traces, and database timings to locate the failing hop.

## 5. What Does an HTTP Library Do, and What Must the Application Do?

An HTTP library can offer features such as connection pooling, TLS, redirects, cookies, caching, compression, retries, and JSON serialization, yet **feature sets and defaults vary by library, version, and configuration**.

| Task | Library may provide | Application must still decide |
| --- | --- | --- |
| Send request | Request builder API and I/O | Right URL/method/credentials |
| JSON request/response | Serializer/parser or JSON library integration | Schema, validation, data errors, API version compatibility |
| Timeouts | Connect timeout, request timeout, cancellation | Business time budget and fallback |
| Redirects | Follow `Location` if enabled | Where redirects may go, how credentials/body carry over, risk of method change |
| Retries | May retry certain failures per policy | Safe for side-effecting operations; limits, backoff, idempotency |
| Caching | May provide HTTP cache if configured | Whether data is cacheable, private vs. public, TTL, and invalidation |
| Cookies | Cookie store/jar when supported | Session/permissions, logout, CSRF, and secure credential storage |
| TLS | Certificate/hostname verification via stack | Reasonable trust configuration; never skip certificates |
| HTTP version | Protocol negotiation/implementation | Never assume the final hop uses the same version |
| Metrics/traces | Hooks/interceptors/callbacks | Span names, correlation IDs, redacting secrets, business error analysis |

For instance, Java's `java.net.http.HttpClient` supports HTTP/2 where appropriate and provides builders for redirects and timeouts; **do not assume it automatically turns JSON into domain objects or builds safe order retries**. The app still must read statuses, inspect bodies, and uphold the API contract.

## 6. Java Example: An Application Using an HTTP Client Library

The example below uses **Java 17+**, relying solely on the JDK (no external HTTP dependencies). The code illustrates a client reading a public product. Host `api.example.test` is only an example address; replace it with a live endpoint to run.

```java
import java.io.IOException;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;
import java.util.Locale;
import java.util.NoSuchElementException;

public final class ProductApiClient {
    // One HttpClient can be reused to benefit from connection pooling.
    private final HttpClient http = HttpClient.newBuilder()
        .connectTimeout(Duration.ofSeconds(3))
        .followRedirects(HttpClient.Redirect.NEVER)
        .build();

    public String getProductJson(long productId)
            throws IOException, InterruptedException {
        if (productId <= 0) {
            throw new IllegalArgumentException("productId must be positive");
        }

        HttpRequest request = HttpRequest.newBuilder()
            .uri(URI.create(
                "https://api.example.test/v1/products/" + productId))
            .timeout(Duration.ofSeconds(5))
            .header("Accept", "application/json")
            .GET()
            .build();

        HttpResponse<String> response =
            http.send(request, HttpResponse.BodyHandlers.ofString());

        int status = response.statusCode();

        if (status == 200) {
            String type = response.headers()
                .firstValue("Content-Type")
                .orElse("")
                .toLowerCase(Locale.ROOT);
            if (!type.startsWith("application/json")) {
                throw new IOException("Unexpected Content-Type: " + type);
            }
            // Example returns a string; real apps must parse and validate JSON.
            return response.body();
        }

        if (status == 404) {
            throw new NoSuchElementException(
                "Product does not exist: " + productId);
        }

        // Covers remaining 3xx, 4xx, 5xx: caller must decide how to proceed.
        throw new IOException("Product API returned HTTP " + status);
    }
}
```

Responsibility breakdown:

1. **The application** knows resource `/v1/products/{id}` and method `GET` are appropriate; validates `productId` before sending.
2. **The JDK library** handles HTTP request assembly, connections, I/O, status, and response body as a string.
3. **The application configures** connect timeout, request timeout, and `Redirect.NEVER`. Disabling automatic redirects lets the caller inspect `3xx`, especially if an endpoint might redirect to a different host.
4. **The application checks** status `200`, media type, and the meaning of `404`. `BodyHandlers.ofString()` only decodes the body into a `String`; it **does not validate JSON schema**.
5. **All other `3xx`/`4xx`/`5xx`** responses are surfaced to the caller. A production system should use richer error types, a JSON parser, and an explicit retry policy if needed.
6. **Infrastructure** routes the domain to CDN/gateway/origin and may emit cached responses, redirects, or proxy errors. The code cannot infer that solely from the status.

**Note on timeouts:** `connectTimeout` mainly governs establishing a new connection; when reusing connections, it is not a limit on the entire business call. `HttpRequest.Builder.timeout` sets a client-side request time limit per JDK semantics, yet cannot replace an end-to-end deadline spanning multiple downstream hops.

### 6.1. Distinguishing HTTP Responses from Transport Exceptions

Two outcome categories from `http.send(...)`:

```text
Case A: HTTP response received
  send() -> HttpResponse
  response.statusCode() == 404 or 503
  Application reads status, headers, body per contract.

Case B: No complete HTTP response received
  send() -> IOException / HttpTimeoutException / TLS error...
  No response.statusCode() to inspect.
  Request may never have reached origin, or was processed before response was lost.
```

`HttpTimeoutException` is an I/O error; it is **not equivalent to HTTP 408 or 504**. `408 Request Timeout` and `504 Gateway Timeout` are statuses of **actual responses** from HTTP components. When a request fails due to transport, whether side effects occurred on the server may be unknown.

A library may perform very limited internal retries depending on error/protocol type, so check configuration and contracts. **Never assume every library call transmits strictly once to the origin.**

## 7. Server Example: Framework Translating HTTP into Business Logic

On the server side, the HTTP runtime and framework manage parsing/routing/serialization; business services decide data. Example in **Spring Boot 3, Java 17+, Spring Web**:

```java
package example.orders;

import java.util.Map;
import java.util.Optional;

import org.springframework.http.MediaType;
import org.springframework.http.ResponseEntity;
import org.springframework.stereotype.Service;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

record OrderDto(long id, String state) {}

@Service
class OrderService {
    private final Map<Long, OrderDto> orders =
        Map.of(123L, new OrderDto(123L, "CONFIRMED"));

    Optional<OrderDto> findVisibleOrder(long orderId) {
        // Illustrative: real apps must verify identity and owner/tenant permissions.
        return Optional.ofNullable(orders.get(orderId));
    }
}

@RestController
@RequestMapping("/v1/orders")
class OrderController {
    private final OrderService service;

    OrderController(OrderService service) {
        this.service = service;
    }

    @GetMapping(value = "/{id}", produces = MediaType.APPLICATION_JSON_VALUE)
    ResponseEntity<OrderDto> get(@PathVariable long id) {
        return service.findVisibleOrder(id)
            .map(ResponseEntity::ok)
            .orElseGet(() -> ResponseEntity.notFound().build());
    }
}
```

In this example:

- **Tomcat/Jetty/HTTP runtime** accepts connections, parses requests, and sends responses; **Spring MVC** maps `GET /v1/orders/123` to the controller, extracts path parameters, and produces the JSON response.
- **OrderController** is the HTTP adapter: calls the service and maps present data to `200` and missing data to `404`.
- **OrderService** determines business data. The snippet illustrates using a `Map`; real apps must verify user permissions before returning orders.
- **Proxies/gateways** in front can check auth or rate limits, route requests, or generate errors before the controller runs.

If the client calls `DELETE /v1/orders/123` when the app only registers `GET`, the framework can return `405 Method Not Allowed` without **ever calling OrderService**. If the client sends malformed JSON to a JSON endpoint, the parser/adapter can return an error before entering the business method. Never blame every `4xx` on the database.

## 8. Infrastructure Can Generate Responses Before the Application

Common infrastructure includes **CDN/reverse proxies**, **API gateways**, **load balancers**, firewalls/WAFs, DNS, and networking. They enforce their own policies:

| Component | What it can do | Signals and boundaries |
| --- | --- | --- |
| DNS | Resolves `api.example.test` to serving addresses | DNS failures happen before HTTP; DNS never emits `404` for an API route |
| CDN | Caches responses, terminates TLS, forwards to origin on MISS | `200` may be a cache HIT; origin never receives the request |
| Reverse proxy | Picks upstreams, adds metadata/tracing, rewrites paths, terminates TLS | Can return `502`/`504`, redirects, or error pages |
| API gateway | Matches method/path, enforces auth/quota/rate limits, CORS | Can return `401`/`403`/`429` before the application |
| L4 load balancer | Forwards flows/connections to endpoints | Does not necessarily inspect HTTP headers/body |
| L7 load balancer | Distributes by HTTP request/host/path and health | Can generate HTTP responses itself when no valid upstream exists |
| Origin runtime | Parses HTTP and dispatches requests to the app | Can reject malformed requests before the controller |
| Internal database/cache | Supplies data to business services | Does not directly send HTTP statuses to clients without a translation layer |

### 8.1. Why `200` Does Not Prove the Application Ran

```mermaid
sequenceDiagram
    participant C as Client
    participant E as CDN cache
    participant O as Origin app

    C->>E: GET /v1/products/42
    alt Cache HIT still fresh
        E-->>C: 200 OK + stored JSON
        Note over O: Does not receive this request
    else Cache MISS / needs revalidation
        E->>O: GET /v1/products/42
        O-->>E: 200 + body or 304
        E-->>C: Appropriate response
    end
```

If the origin returns `304 Not Modified` to a CDN's conditional request, the CDN can use its stored body to return `200` to an unconditional client. Thus, the client-side status need not match the status on every hop.

### 8.2. Why `502`/`504` Does Not Automatically Point to an Application Bug

A gateway can return `502` when receiving an invalid upstream response, or `504` when upstream fails to respond in time. Root causes can lie in internal DNS, TCP/TLS, connection pools, thread pools, databases, downstream HTTP calls, or slow business logic. Measure **connect time**, **upstream response time**, request traces, and relevant logs.

**Infrastructure can emit the status, yet the fix may still belong in the application or a dependency.** Rely on evidence instead of assigning ownership solely from an HTTP code.

## 9. Who Decides Retries, Timeouts, and Idempotency?

This is where blurred responsibility boundaries cause the most severe bugs.

### 9.1. Three Types of Timeouts

| Timeout | Primarily applied at | Example |
| --- | --- | --- |
| **Connect timeout** | HTTP client / proxy establishing an upstream connection | Fails to connect to target host within 3 seconds |
| **Read/request timeout** | HTTP client or gateway waiting on a request/hop | Gateway waits 5 seconds for origin then emits `504` |
| **Business deadline** | Application / orchestration system | Entire order-view operation must complete within a 2-second budget |

These limits can overlap. A proxy read timeout is not necessarily a **total-duration** limit if infrastructure only measures gaps between read events; verify exact semantics for your tool. In a client → gateway → origin → database chain, deadlines must account for network cost, queueing, serialization, and downstreams rather than mechanically adding numbers.

### 9.2. Retrying Is a Side-Effecting Decision

Suppose a client sends:

```http
POST /v1/orders HTTP/1.1
Host: api.example.test
Content-Type: application/json
Idempotency-Key: order-client-req-9

{"productId":42,"quantity":1}
```

The origin creates the order and commits, yet the connection drops before `201 Created` reaches the client:

```mermaid
sequenceDiagram
    participant C as Client
    participant G as Gateway
    participant O as OrderService
    participant D as Database
    C->>G: POST /v1/orders + Idempotency-Key
    G->>O: Forward POST
    O->>D: COMMIT order #123
    D-->>O: Succeeded
    Note over C,G: Connection lost before receiving response
    O-->>G: 201 Created + Location
    Note over C: Unsure whether request completed
```

Responsibilities:

- **Application/client** decides whether to retry or query status; for side-effecting operations it must follow the idempotency contract.
- **HTTP library** only retries if configured/designed; it cannot intrinsically know "the order was already written."
- **Gateway/LB** must not blindly replay every `POST` after a timeout without knowing replay safety; multi-layer retries can amplify traffic.
- **Origin/application service** must implement duplicate-prevention rules if the API promises `Idempotency-Key`, storing outcomes and handling repeated calls with the same key per design.
- **Database** provides transactions/constraints as the foundation for correctness; neither caches nor TLS can replace them.

`GET` is safe/idempotent in HTTP semantics and therefore **easier to consider retrying**, though it still requires attempt caps, backoff/jitter, honoring `Retry-After`, and overall deadlines. `PUT`/`DELETE` being idempotent in method semantics **does not guarantee** every real endpoint implements it properly or that external side effects are safe to replay; always check the API contract.

**Never assume "client timeout" means the server did no work.** Transport failures can occur after the origin already completed business execution.

## 10. Caching Boundaries: Libraries, CDNs, and Applications

A system can have multiple cache layers:

```mermaid
flowchart LR
    B["Browser/app HTTP cache"] --> C["CDN/shared HTTP cache"]
    C --> O["Origin application"]
    O --> R["App cache\nRAM / Redis"]
    R --> D[("Database")]
```

| Layer | Who operates it? | What must stay accurate? |
| --- | --- | --- |
| Browser/private HTTP cache | Browser or caching HTTP library | `private` policy, freshness, validators, cookie/session context |
| CDN/reverse proxy/shared HTTP cache | Infrastructure | `Cache-Control`, `Vary`, cache keys, public/private data boundaries |
| App cache RAM/Redis | Application and data infra | TTL, invalidation, consistency, permissions, cache stampedes |
| Database | Storage infra and app code | Source-of-truth data and transactions; does not replace caches automatically |

### 10.1. Example HTTP Cache Policy

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: public, max-age=60
ETag: "product-42-v7"
Vary: Accept-Language

{"id":42,"name":"Bình giữ nhiệt"}
```

- **Application/origin** must determine whether the representation is public or personalized, choose accurate validators, and specify policy.
- **HTTP framework** can assist generating `ETag`, checking `If-None-Match`, and returning `304 Not Modified` when unchanged.
- **CDN/browser caches** compute freshness, keys, and `Vary`. On a fresh cache HIT, the origin receives no new request.
- **Application cache** inside the origin can store product objects, yet does not automatically sync with `max-age=60` on the external CDN.

`Cache-Control: no-cache` **does not forbid storing**, rather requiring revalidation before reuse; `no-store` forbids compliant caches from storing the corresponding response/request, yet is not a command purging all prior data. `private` blocks shared caches while still permitting private caches under applicable conditions.

### 10.2. Caching and Permissions

Never mark `GET /v1/me` or per-account order responses as publicly cacheable if doing so could serve one user's cached copy to another. Gateways/CDNs cannot automatically guess which JSON holds sensitive data; application and infrastructure must share a clear cache policy contract. `Vary` handles header-based variants, not authorization and origin permission checks.

## 11. Redirects and Authentication: Shared Responsibilities

### Redirects

The origin or gateway may return:

```http
HTTP/1.1 308 Permanent Redirect
Location: https://api.example.test/v2/products/42
```

**The application** decides whether business URLs should redirect; **framework/proxy** produces the right HTTP status and `Location`; **HTTP client library** can auto-follow redirects if enabled. Redirects trigger a **new request** from the client, unlike internal gateway forwarding.

Distinguish:
- `307 Temporary Redirect` and `308 Permanent Redirect` require preserving method/body when auto-following.
- `303 See Other` typically switches to `GET` for the new URL (except `HEAD`).
- `301`/`302` have historical compatibility behaviors in some clients, notably for `POST`.
- Redirecting to another origin can alter cookie/credential scope; never forward bearer tokens blindly to untrusted hosts.

### Authentication and CORS

- **The application** decides whether a user/tenant may read, create, or edit a resource. A gateway can check general tokens, yet business authorization usually requires resource data.
- **Security middleware/frameworks** provide filters and auth tools; defining the right security policy remains the designer/configurator's responsibility.
- **Infrastructure** can terminate TLS/mTLS, filter requests, enforce quotas, and supply identity headers across a trusted hop.
- **Browsers** enforce CORS policies when JavaScript reads cross-origin responses; backends must still authenticate and authorize. CORS does not block non-browser HTTP clients.

If using `Forwarded` or `X-Forwarded-For`/`X-Forwarded-Proto` to recover original client IP/scheme, **only trust values from trusted proxies after normalization**. Internet clients can spoof these headers. Never place bearer tokens, session IDs, or secrets in URLs, query strings, or public logs.

## 12. Boundaries Across HTTP/1.1, HTTP/2, and HTTP/3

Each hop can use a different version:

```text
Browser --HTTP/3, QUIC/TLS--> CDN/Gateway
        --HTTP/2, TCP/TLS-----> Reverse proxy
        --HTTP/1.1, TCP-------> Origin HTTP runtime
```

| Concern | Managed by HTTP stack / infra | What the application needs to know |
| --- | --- | --- |
| HTTP/1.1 text start line and framing | Parser, serializer, connection behavior | Method/status/headers/body still carry standard semantics |
| HTTP/2 frame/stream multiplexing | Protocol implementation, flow control | Many requests can share one connection |
| HTTP/3 over QUIC | QUIC streams, TLS, connection management | Do not infer the origin runs HTTP/3 just from the browser |
| Hop-by-hop fields | Proxy/runtime handles `Connection` and related fields per version | Never rely on hop-by-hop headers as an end-to-end contract |
| End-to-end semantic fields | Proxies forward/transform validly per config | `Accept`, `Content-Type`, `Cache-Control` remain meaningful across appropriate hops |
| Streaming/body limits | Runtime/proxy and I/O library | Avoid carelessly buffering huge files; define cancellation/partial-response handling |

HTTP versions do not solve **business semantics**. For example, HTTP/2 multiplexing does not make `POST` idempotent; HTTP/3 does not replace auth or transactions.

Some tasks require coordination: a response stream might already have sent `200` headers and part of the body before business code hits an error. Once bytes are on the wire, the server **can no longer change the status to `500`**; applications and clients must design framing/protocols to detect truncated streams.

## 13. Diagnosing with Evidence Instead of Guessing Layers

A slow or failing request must be observed from multiple vantage points. The table below helps identify who needs to fix what:

| Symptom | First place to check | Who might need to fix it? |
| --- | --- | --- |
| DNS cannot resolve `api.example.test` | Resolver, DNS config, chosen hostname | DNS infra or app misconfigured URL |
| TLS certificate validation failure | Certificate chain, hostname, truststore, TLS endpoint | Certificate infra or client configuration |
| `400` from malformed JSON request | Body and `Content-Type`, converter/validation | Client app generating data or server adapter validation |
| `404` on non-existent route | Gateway/framework route table | API config or client-selected URL |
| `404` when ID has no record | Handler/domain logs | Data/business state or client passed wrong ID |
| `401` on expired token | Token/session validation, `WWW-Authenticate` if present | Client auth flow or service auth |
| `403` on private resource | Identity/permissions, policy | Domain authorization or gateway policy |
| `429` | Rate limiter/quota and limit key | Gateway infra or app quota design |
| `502`/`504` | Upstream connect/read logs, network, origin processing | Gateway, LB, runtime, DB, or slow service |
| `503` | Health/readiness, overload, maintenance, upstream availability | Infrastructure or unavailable application |
| JSON body mismatches schema | Content-Type, body, serializer, and API contract | Server application and client parser |
| Client timed out yet server wrote order | Correlation ID, transactions, idempotency logs | Application and retry policy, possibly infra |
| Wrong language from CDN | `Vary`, cache key, `Accept-Language` | Origin header policy and shared cache config |
| Only one browser sees stale data | Browser/Service Worker cache and CDN cache HIT | Cache/invalidation policy, not necessarily a DB bug |

### 13.1. Request IDs and Distributed Tracing

Each hop should carry enough info to link a request across the system:

```mermaid
sequenceDiagram
    participant C as Client
    participant G as Gateway
    participant O as Order API
    participant DB as Database
    C->>G: GET /orders/123 + request ID
    Note over G: Log route, upstream, timing
    G->>O: Forward + normalized trace context
    Note over O: Log handler, business result, timing
    O->>DB: Query
    DB-->>O: Data
    O-->>G: 200 OK
    G-->>C: 200 OK
```

- **Edge/gateway:** log route, cache HIT/MISS, upstream target, upstream status, timeouts, and duration.
- **HTTP runtime/framework:** log handler, validation/auth/filter outcomes, and body read/serialize timing when instrumented.
- **Business service:** log operation type, outcome, transaction, downstream duration, and business error codes.
- **Client:** log redacted URL, status or transport error, request ID, and observed duration.

You can use standard `traceparent` or internal request IDs; **client-supplied IDs must be validated/normalized** at trust boundaries. A request ID is **not** a credential/session ID and should not embed personal info. Never log `Authorization`, `Cookie`, tokens, or raw sensitive bodies just for debugging.

### 13.2. Practical Questions Before Concluding

1. **Is there an actual HTTP response?** If not, investigate DNS/TCP/TLS failures, timeouts/cancellations, and whether the request even reached the server.
2. **Who generated the response?** Check gateway logs, cache metadata, and upstream statuses; client-seen status can differ from origin status.
3. **Did the request enter the business handler?** Check routing/filters/validation and logs rather than guessing from `4xx`.
4. **Did side effects already occur?** For `POST`/`PUT`/`DELETE`, check transactions, idempotency keys, and actual state before retrying.
5. **How many timeout and retry layers exist?** Retrying at client + gateway + service can multiply request load.
6. **Was the representation cached/transformed?** Check `Cache-Control`, `Vary`, `ETag`, `Content-Encoding`, and custom cache keys.

## 14. Practicing with curl by Responsibility Layer

`*.example.test` hostnames are illustrative addresses and **are not guaranteed to have live endpoints**. Replace them with hosts in your learning environment to test.

### 14.1. Inspecting Responses at the Entry Point

```bash
# Status, headers, and body seen by the client
curl --include \
  --header 'Accept: application/json' \
  https://api.example.test/v1/products/42

# Inspect connection / protocol on the hop curl calls
curl --verbose https://api.example.test/v1/products/42
```

`--verbose` can expose auth headers, cookies, or sensitive info. Only share redacted logs. It does not reveal **gateway → origin** connections without tools/logs on that hop.

### 14.2. Inspecting Redirects and Caching

```bash
# By default, redirects are not followed; you can see 3xx + Location
curl --include https://api.example.test/old-path

# Explicitly follow redirects and observe the journey
curl --include --location https://api.example.test/old-path

# Conditional GET if the server provides an accurate ETag
curl --include \
  --header 'If-None-Match: "product-42-v7"' \
  https://api.example.test/v1/products/42
```

`304 Not Modified` has no response body. If the client/cache does not already hold the corresponding representation, `304` cannot be treated as empty JSON. Running conditional requests with `curl` only illustrates the protocol; a client/library cache wanting to reuse bodies needs an appropriate storage mechanism.

### 14.3. Distinguishing Server Errors from Path Errors

```bash
# API returns 404 or 500 (if the server actually returns one): curl still gets an HTTP response
curl --include https://api.example.test/v1/products/999999

# Client-side time limits in curl; a timeout may produce no HTTP status
curl --verbose \
  --connect-timeout 3 \
  --max-time 5 \
  https://api.example.test/v1/products/42
```

If curl hits `--max-time`, execution cuts off mid-flight; depending on progress, **the origin may still be processing or may already have finished**. Client timeouts do not replace timeout and retry controls at the gateway/origin.

## 15. Misconceptions to Avoid

- **"Calling `http.send()` means the application directly controls TCP/TLS."** No. The application calls an abstraction; the library and transport stack handle lower layers.
- **"The HTTP library understands payment semantics to retry accurately."** No. Business safety/idempotency must be guaranteed by application/API design.
- **"Configuring public HTTPS means every hop to the origin is encrypted."** No. Check TLS termination and upstream transport.
- **"If the gateway authenticated, the origin needs no resource authorization."** No. Design trust boundaries and resource-level permission checks.
- **"`502` or `504` tells you the exact failing Java class."** No. Those are responses from a gateway component in upstream scenarios; root cause requires tracing.
- **"Getting `200` proves the origin just ran."** No. A CDN/shared cache can serve `200` from a stored entry.
- **"`404` always means business logic missed a record."** No. A gateway/router/framework may simply lack a matching route.
- **"`no-cache` means do not store."** No. It requires revalidation before reusing a stored copy.
- **"HTTP/3 in the browser means the Java service must speak QUIC."** No. Gateways can convert protocols per hop.
- **"A valid TLS certificate means the user is logged in."** No. Transport endpoint authentication differs from user/session authentication.
- **"Timeout means no side effects occurred."** No. The origin may have committed before the response was lost.
- **"Connection pools, HTTP caches, and application caches are the same thing."** No. Pools optimize connections, HTTP caches store representations, and app caches store business data.
- **"The framework decides the business convention of `409` vs. `422` for out-of-stock."** The framework helps build responses; the API contract/application must pick a consistent mapping.

## 16. Self-Check Scenarios

**Scenario A.** A mobile app makes `GET /v1/orders/123` using Java HttpClient, but DNS fails to resolve `api.example.test`. Which layer should be checked first? Is there an HTTP status to read?

**Scenario B.** The gateway validates an access token and forwards the request to OrderService. User A asks to view an order owned by User B. Who must decide whether to return the data?

**Scenario C.** The browser receives `200` product JSON, yet the origin has no request log. Did the app fail to log? Which intermediary should be inspected?

**Scenario D.** The client receives `504 Gateway Timeout` after 5 seconds, yet the backend logs that it created the order at second 6. Can this happen? Should the client immediately retry `POST`?

**Scenario E.** An app calls `GET /v1/reports/7` with `Accept: application/pdf`, yet the server only has JSON. Which layer decides supported API formats, and what can the framework help with?

**Scenario F.** The browser speaks HTTP/3 to the CDN, the CDN speaks HTTP/2 to the gateway, and the gateway speaks HTTP/1.1 to the origin. Does business logic have to change `GET`/`POST` handling per version?

**Scenario G.** Clients A and B receive the wrong language from the CDN even though the origin returns correct `vi` and `en` variants based on `Accept-Language`. Who needs to review which settings?

**Scenario H.** A developer enables auto-follow redirects on an API call sending a bearer token. The response redirects to a different, untrusted host. Why must both library settings and application contracts be inspected?

**Scenario I.** The origin receives a valid request, the service returns `OrderNotFound`, and the controller turns it into `404`. In this case, what do the HTTP runtime, adapter, and domain each do?

**Scenario J.** When a request times out, the client, gateway, and OrderService are all configured to retry three times. What problem can occur, and where should responsibility be reassigned?

### Reference Answers

1. A: Check the URL/app config and DNS/resolver/network; this can be a pre-HTTP error with no status code.
2. B: Resource-level permissions must be checked at the origin/application or a policy engine with sufficient data and a trusted boundary; a valid token alone is not enough.
3. C: A CDN or reverse proxy cache HIT can return data without calling the origin; check `Age`, cache HIT/MISS, and edge logs.
4. D: Yes. The gateway can time out before the backend completes; retrying `POST` requires an idempotency key/reconciliation to avoid duplicate orders.
5. E: The application and API contract determine supported formats; the framework/controller can perform content negotiation and return `406` or the matched response.
6. F: No. Each HTTP hop handles its own framing/transport; basic method/status and business semantics remain unchanged.
7. G: The origin must declare `Vary: Accept-Language` when that header affects representation, and the CDN must use the right cache key/variant handling.
8. H: The library can issue a new request automatically; the application must restrict redirect scope and credential forwarding to avoid leaking tokens to untrusted hosts.
9. I: Runtime receives/sends HTTP; controller/adapter routes and maps the outcome to `404`; domain determines the order does not exist.
10. J: This can cause **retry amplification** and duplicate side effects; establish a single coherent retry policy with caps/deadlines, distinguishing idempotent calls from writes, so multiple layers do not replay unconditionally.

---

**Remember:** In an HTTP journey, the **application** owns resource meaning, business rules, permissions, and outcome handling policies; the **HTTP library/framework** provides mechanics to build/parse/send requests and responses, manage connections, and support features per configuration; **infrastructure** provides DNS, routing, TLS endpoints, proxies, gateways, load balancing, and caching across hops. These boundaries can overlap and must be defined through configuration, API contracts, logs, and tracing. When failures happen, ask **how far the request traveled, who generated the response, whether side effects already occurred, and which layer owns the right fix** before changing code or tweaking retries/timeouts.
