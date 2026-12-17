# Distinguishing HTTP Client, REST Client, SDK, and API Gateway

In service-integration applications, the terms **HTTP client**, **REST client**, **SDK**, and **API gateway** frequently appear together, yet they refer to components with very different responsibilities. Confusing them leads to hard-to-maintain designs: reimplementing capabilities an SDK already handles, stacking retries across multiple layers, or assuming an API gateway automatically handles network errors for an application's outbound calls.

This lesson belongs to the **HTTP Client Overview** chapter of the **INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT** module. Its goal is to identify each component accurately, understand how they collaborate when an application sends HTTP requests and receives HTTP responses, and choose where to configure authentication, timeouts, retries, connections, error handling, and observability. These foundations prepare for hands-on implementation with **JDK `HttpClient`**, **Spring `RestClient`**, and **Spring `WebClient`**.

## 1. Four Concepts from Four Perspectives

| Component | Nature | Typical Responsibilities | Examples |
| --- | --- | --- | --- |
| **HTTP client** | Library or component that **sends HTTP requests** from a program and receives HTTP responses | Builds URIs, methods, headers, and bodies; manages connections, TLS, timeouts; sends/reads data | JDK `java.net.http.HttpClient`, Apache HttpClient, OkHttp |
| **REST client** | Usage of an HTTP client oriented toward **REST APIs**, often providing ergonomic APIs for resources and data representations | Expands URI paths/variables, sends JSON, converts responses to objects, handles status codes | Spring `RestClient`, `WebClient` when calling REST APIs |
| **SDK (Software Development Kit)** | Library suite built to interact with **a specific product or service**, providing high-level business abstractions | Defines typed models, domain methods, authentication, and pagination per API contract; may embed retries | `PaymentSdk.createPayment(...)`, cloud provider SDKs |
| **API gateway** | **Intermediary service receiving and forwarding** network requests, typically sitting in front of one or more backends | Routing, access control, rate limiting, monitoring, and sometimes request/response transformation | Public gateway `/api/**` routing to microservices |

**Crucial distinction:** HTTP clients, REST clients, and SDKs are components that *an API-calling application uses inside its own source code*. An API gateway is a *running network service* listening at an endpoint address. It is not a library that replaces making HTTP calls from your application.

Concepts can overlap: Spring `RestClient` is both an HTTP client functionally and a REST client from a programming-API perspective. An SDK may internally use `RestClient`, `WebClient`, another HTTP client, or even a different protocol. Therefore, the diagram below illustrates **responsibility layers**, without requiring every system to separate all four layers strictly.

```mermaid
flowchart LR
    A["Integration application"] --> B["Service B SDK<br/>(if used)"]
    B --> C["REST client / HTTP client"]
    A -. "Can call directly" .-> C
    C --> D["Service B API gateway<br/>(if present)"]
    D --> E["Service B backend"]
    C -. "Can call directly" .-> E
```

For example, an e-commerce app needing to query an order at `https://api.partner.example/v1/orders/123` can build the request manually with JDK `HttpClient`, use Spring `RestClient` to map JSON into `OrderDto`, or call `partnerSdk.orders().get("123")`. All three paths may traverse a partner-operated gateway before reaching the order service.

## 2. HTTP Client: The HTTP Exchange Layer

An HTTP client answers: **"How do I send an HTTP request from the current process and receive a response?"** It can invoke REST APIs, GraphQL, RPC over HTTP, webhook endpoints, or download a file; it is not bound to the REST style.

A request looks like this:

```http
GET /v1/orders/123 HTTP/1.1
Host: api.partner.example
Accept: application/json
Authorization: Bearer <access-token>
X-Request-ID: a1b2c3
```

The response may be:

```http
HTTP/1.1 200 OK
Content-Type: application/json

{"id":"123","status":"PAID"}
```

The HTTP client handles transporting requests and responses, but **does not inherently know** that `PAID` represents a payment status or which exception should represent a business error like `ORDER_NOT_FOUND`. With a low-level HTTP client, the developer usually inspects status codes and converts JSON to data models explicitly.

Example using JDK `HttpClient` (Java 11+):

```java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;

// Create once and reuse for the application lifecycle.
HttpClient http = HttpClient.newBuilder()
    .connectTimeout(Duration.ofSeconds(2))
    .followRedirects(HttpClient.Redirect.NEVER)
    .build();

// accessToken is supplied by the application's secret/auth management mechanism.
HttpRequest request = HttpRequest.newBuilder()
    .uri(URI.create("https://api.partner.example/v1/orders/123"))
    .timeout(Duration.ofSeconds(4))
    .header("Accept", "application/json")
    .header("Authorization", "Bearer " + accessToken)
    .GET()
    .build();

HttpResponse<String> response =
    http.send(request, HttpResponse.BodyHandlers.ofString());

if (response.statusCode() >= 200 && response.statusCode() < 300) {
    String json = response.body(); // Convert JSON to DTO here.
} else {
    // Classify 4xx/5xx; do not treat every response as success.
    throw new IllegalStateException(
        "Partner API returned HTTP " + response.statusCode());
}
```

`connectTimeout` bounds connection establishment; `HttpRequest.timeout` sets a per-request limit according to the JDK's mechanism. Connect timeouts, response wait times, body-reading duration, and overall business deadlines are distinct concepts to differentiate when picking libraries. This simple example reads the entire response into a string; for large payloads, consider streaming and size limits.

**Note:** URLs and tokens in the example are illustrative. In real systems, store tokens in appropriate secret management, use HTTPS exclusively for sensitive data, never log tokens, and reuse the client to leverage connection management.

## 3. REST Client: Calling APIs Around Resources and Representations

REST is an *architectural style* for APIs, not a separate protocol alongside HTTP. A RESTful API typically models resources using URIs, leverages method semantics such as `GET`, `POST`, `PUT`, `PATCH`, and `DELETE`, and exchanges resource representations in JSON or other formats. A REST client makes working with that style convenient—expanding URI templates, setting `Accept`/`Content-Type`, converting JSON to DTOs, and mapping HTTP errors.

Within the Spring ecosystem, distinguish the API names clearly:

- **`RestClient`** (Spring Framework 6.1+): a synchronous client offering a fluent API for HTTP/REST calls with built-in body conversion.
- **`WebClient`** (Spring WebFlux): a reactive client suited for asynchronous flows, streaming, and non-blocking execution needs.
- **`RestTemplate`**: a long-standing synchronous API; new code on modern Spring typically considers `RestClient` per the guidance of the framework version in use.

Example with Spring `RestClient`:

```java
import org.springframework.http.HttpHeaders;
import org.springframework.http.MediaType;
import org.springframework.web.client.RestClient;

record OrderDto(String id, String status) {}

RestClient restClient = RestClient.builder()
    .baseUrl("https://api.partner.example")
    .defaultHeader(HttpHeaders.ACCEPT, MediaType.APPLICATION_JSON_VALUE)
    .build();

OrderDto order = restClient.get()
    .uri("/v1/orders/{id}", "123")
    .headers(headers -> headers.setBearerAuth(accessToken))
    .retrieve()
    .body(OrderDto.class);
```

The application does not need to manually assemble URIs or write boilerplate JSON converters on every call; Spring uses matching message converters on the classpath. By default, `retrieve()` throws errors on `4xx`/`5xx` responses; the application should classify these into business, authentication, or transient errors according to the partner's contract.

`WebClient` can express the same request as a `Mono<OrderDto>`:

```java
import org.springframework.web.reactive.function.client.WebClient;
import reactor.core.publisher.Mono;

WebClient webClient = WebClient.builder()
    .baseUrl("https://api.partner.example")
    .build();

Mono<OrderDto> orderResult = webClient.get()
    .uri("/v1/orders/{id}", "123")
    .headers(headers -> headers.setBearerAuth(accessToken))
    .retrieve()
    .bodyToMono(OrderDto.class);
```

Do not call `.block()` carelessly inside a reactive pipeline, as it ties up execution threads and defeats non-blocking benefits. Conversely, a synchronous system does not need to migrate its entire codebase to reactive solely because the target API is RESTful.

**A REST client still requires an HTTP transport.** Capabilities like connection pooling, DNS, TLS, proxies, timeouts, and body transmission come from the underlying HTTP stack. Choosing a REST client means knowing and configuring the HTTP stack beneath it; timeout and pool behaviors are not identical across JDK, Apache HttpClient, and Reactor Netty.

## 4. SDK: Provider- or Domain-Specific Interface

An SDK answers: **"What does the application need to accomplish with this service?"** Rather than tracking individual URLs, headers, and JSON structures, calling code interacts with the provider's domain model:

```java
// Conceptual illustration; not a real SDK API.
PaymentResult payment = paymentSdk.payments().create(
    new CreatePaymentRequest(orderId, amount, currency)
);
```

An SDK may provide strongly typed DTOs, pagination, request signing, token acquisition/refresh, provider-specific error codes, file uploads, streaming, and controlled retries. Which features actually exist must be verified against the **specific SDK** documentation and version; the label "SDK" does not guarantee safe timeouts, pooling, or retries out of the box.

Benefits and trade-offs of using an SDK:

| Benefit | Trade-off to Manage |
| --- | --- |
| Less boilerplate for endpoints and JSON | Tied to the provider's versioning and release schedule |
| Built-in DTOs, pagination, and domain errors | Can obscure HTTP status codes, headers, or network root causes |
| May bundle request signing, tokens, and retries | Default retries or timeouts may conflict with application policy |
| Mirrors the API's business conventions | May lag behind the newest endpoints or features |

For example, if an SDK performs up to **three attempts** for a `POST /payments` and an application's service wrapper also performs up to **three attempts** around the SDK call, up to **nine HTTP requests** could fire for the same operation (if every attempt triggers). For payments or order creation, that repetition can cause duplicate transactions if the server lacks idempotency support. Designate exactly one layer to own retries and understand the SDK's internal retry policy.

**An SDK does not necessarily use REST.** It might call non-REST HTTP APIs, gRPC, or other protocols. If an API is simple, requires strict request control, and lacks a well-maintained SDK, using a REST client directly is often clearer.

## 5. API Gateway: Network Entry Point on the Service Provider Side

An API gateway typically sits **in front of backends** to receive client traffic. For instance, `https://api.partner.example` is a gateway hostname: requests to `/v1/orders/123` are authenticated, rate-checked, and routed to an internal order service by the gateway. The calling application still needs an HTTP client, REST client, or SDK to send the request.

```mermaid
sequenceDiagram
    participant App as Integration application
    participant Client as HTTP/REST client or SDK
    participant GW as API gateway
    participant Order as Order service
    App->>Client: getOrder("123")
    Client->>GW: GET /v1/orders/123 + Authorization
    GW->>GW: Check auth / quota / route
    GW->>Order: Forward request
    Order-->>GW: 200 + JSON
    GW-->>Client: 200 + JSON
    Client-->>App: OrderDto or SDK value
```

A gateway can handle authentication, rate limiting, TLS termination, routing, load balancing, header transformation, logging, and occasionally retries. Yet **never assume** a gateway always handles all of these; capabilities depend on the product and deployment setup. A gateway can also return `401`, `403`, `429`, `502`, `503`, or `504` generated by itself before the request ever reaches the backend.

In organizations with an internal gateway, the gateway usually governs **inbound traffic** into services. A separate component such as an egress proxy or service mesh may govern **outbound traffic** from an application. Neither removes the responsibility to configure the HTTP client properly on the caller side.

## 6. Responsibilities Frequently Placed at the Wrong Layer

| Concern | At Client / SDK | At Gateway / Server | Design Principle |
| --- | --- | --- | --- |
| **Authentication** | Attaches Bearer tokens, API keys, signatures; refreshes credentials as needed | Validates tokens, permissions, and quotas per policy | Gateway validation does not remove the client's duty to send valid credentials. |
| **Timeouts** | Bounds connection, request duration, and total business deadline | Bounds upstream wait and processing duration | Design one **end-to-end deadline**; layer timeouts must be consistent. |
| **Retries** | Selects transient errors, backoff, jitter, max attempts; respects idempotency | May retry upstreams per configuration | Avoid stacked retries across layers that cause request amplification and duplicate transactions. |
| **Connection management** | Reuses clients, pools, idle timeouts, TLS, proxies | Maintains connections to backends | Never create a new client/connection pool per request. |
| **Error handling** | Separates network errors, timeouts, `4xx`, and `5xx`; maps to application errors | Returns standard statuses or gateway errors | HTTP `4xx`/`5xx` responses differ from receiving no response at all. |
| **Observability** | Tracks latency, retry counts, statuses, exceptions; propagates trace context | Logs, metrics, and traces inbound/upstream calls | Use correlation IDs/traces to link flows while masking tokens and sensitive data. |

### Timeouts, Retries, and Idempotency Must Be Evaluated Together

Suppose a client sends `POST /v1/orders` to create an order. After four seconds the client times out without receiving a response. This **does not prove** the server failed to create the order: the request may have finished processing while the response was lost. Immediately retrying an equivalent `POST` can create two orders.

A safer approach is:

1. If supported by the server, send a stable `Idempotency-Key` for the same order-creation intent; this is an API-provided contract, not a header that automatically works with every server.
2. Set bounded timeouts and attempt limits within the business time budget; use exponential backoff with jitter between attempts, and respect `Retry-After` when applicable.
3. Retry only transient failures allowed by the contract—such as certain connection errors, `429`, `502`, `503`, `504`; never blindly retry `400`, `401`, `403`, or permanent business errors.
4. When uncertain whether the server processed the request, prefer querying status via a unique request identifier or using a reconciliation mechanism; never equate a timeout with failure.

HTTP defines method semantics: `GET` is designed to be safe and idempotent; `PUT`/`DELETE` have idempotent semantics; `POST` is generally non-idempotent. Even so, actual API behavior must be verified in contract documentation. Even idempotent requests carry load cost, so never retry infinitely.

### Two Distinct Failure Forms to Record

- **HTTP response received:** e.g., `404` order not found, `401` invalid token, `429` quota exceeded, `503` service temporarily unavailable. The client can read status/headers/body and act per policy.
- **No complete HTTP response:** e.g., DNS failure, connection refused, TLS handshake error, socket closed mid-stream, or timeout. The client must handle I/O-layer exceptions and must never invent a synthetic HTTP status code for the failure.

When logging or recording metrics, include the target system name, method, normalized URI template (`/v1/orders/{id}` rather than sensitive values), status if available, exception type, duration, retry count, and trace/correlation ID. Never log raw `Authorization` headers, API keys, payment details, or sensitive bodies.

## 7. Choosing Components Based on Practical Needs

| Situation | Starting Choice | Rationale |
| --- | --- | --- |
| Small Java app calling custom HTTP endpoints needing fine control | **JDK `HttpClient`** | Built into the JDK; suitable when managing JSON/error mapping directly is acceptable. |
| Synchronous Spring app calling JSON REST APIs | **Spring `RestClient`** | Fluent API, URI templates, and DTO mapping integrate cleanly with Spring. |
| Reactive or streaming app needing non-blocking pipelines | **Spring `WebClient`** | Supports `Mono`/`Flux`, streaming, and reactive composition. |
| Partner provides a well-maintained Java SDK covering needed APIs | **Partner SDK** | Cuts bespoke integration code; verify its timeout, retry, and error handling. |
| Multiple backends needing a single entrypoint with centralized routing, auth, and quotas | **Provider-side API gateway** | Enforces edge policies; the caller-side client is still needed. |

No choice removes the need to understand the HTTP contract. For instance, an SDK may simplify creating orders, yet the application must still handle timeouts and idempotency; a gateway may return `429`, yet the client must still honor rate limits.

## 8. Design Illustration in an Integration Application

Suppose a synchronous service receives a request to check shipping status and must call a carrier's REST API. A clean architecture looks like:

```text
ShippingController
    -> ShippingService (business logic; time budget)
       -> ShippingPartnerAdapter (translates partner errors into app errors)
          -> RestClient (URI, headers, JSON, status)
             -> HTTP transport (TLS, timeouts, pool)
                -> Partner gateway (if present)
                   -> Shipping API
```

Inside `ShippingPartnerAdapter`, the application configures bounded retries for status-lookup `GET` calls, obtains tokens from a shared credential manager, translates partner `404` responses into a domain-appropriate outcome, and emits metrics/traces. If replacing `RestClient` with an SDK, responsibilities already handled by the SDK should not be duplicated; keeping the adapter remains valuable so provider-specific data types do not leak throughout the application.

During testing, use an HTTP stub like WireMock or MockWebServer to simulate `200`, `400`, `401`, `429` with `Retry-After`, `503`, slow responses, and dropped connections. Assert actual request counts, timeouts, error mappings, and absence of tokens in logs. Gateways can be integration-tested separately to verify routing, authentication, and edge-generated errors.

## 9. Knowledge Self-Check

1. **An application calls a REST API through a gateway. Does it still need an HTTP client?** Yes. An application-side library or stack must still construct and send HTTP requests; the gateway only receives and forwards network requests.
2. **When using Spring `RestClient`, are you using an HTTP client or a REST client?** Both at different levels of abstraction: it is an HTTP client API with a REST-friendly interface, backed by an HTTP transport underneath.
3. **Does using an SDK guarantee safe retries?** No. You must inspect which methods, error types, and attempt limits the SDK retries, and how idempotency is preserved.
4. **Does a client timeout while creating an order mean the server definitely did not create it?** No. Handle the uncertain state via an idempotency key or status lookup/reconciliation per the API contract.
5. **Are a `503` response and a DNS error the same?** No. `503` is an HTTP response with a status code; a DNS error happens before any HTTP response is received and typically surfaces as an exception.

**Key takeaway:** An **HTTP client** handles the HTTP exchange; a **REST client** streamlines calling REST APIs; an **SDK** encapsulates a specific service's contract and operations; an **API gateway** manages requests at the provider's network edge. When designing a reliable client, know *which component owns* timeouts, retries, authentication, connections, and error handling at every step of the request–response flow.
