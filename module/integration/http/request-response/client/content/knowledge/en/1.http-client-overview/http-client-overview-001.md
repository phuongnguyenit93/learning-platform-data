# What Is an HTTP Client and Its Role in Request–Response Integration

## 1. Where Does an HTTP Client Sit in an Integration System?

An **HTTP client** is an application-side component that actively sends HTTP requests to a server or API, receives responses, and converts those results into information the application can use. A client can be a library inside a Java program, a service-integration adapter class, a browser, a mobile app, or a background process.

For example, the **Order** service needs to know whether a product is in stock. It calls the **Inventory** service API over HTTP. In this communication, the Order service acts as the *HTTP client*, while the Inventory service acts as the *HTTP server*. A service can simultaneously be a server to its own consumers and a client when calling another service.

Within the scope of the **`INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT`** module, we focus on **designing reliable HTTP clients for service-integration applications**: building URIs, methods, and headers; sending and receiving payloads; authentication; error classification; setting timeouts; sensible retries; connection reuse; observability; and testing behavior under unstable network conditions. Representative tools are **JDK `HttpClient`**, **Spring `RestClient`**, and **Spring `WebClient`**.

After this lesson, learners will be able to:

- Explain the role of an HTTP client in the request–response model and distinguish between a client and a server.
- Identify the components that make up an HTTP request and an HTTP response.
- Describe the processing flow from a business call to returned data or an error.
- Recognize the responsibilities that distinguish an HTTP client used in integration from a simple HTTP call.
- Choose an initial approach among JDK `HttpClient`, Spring `RestClient`, and `WebClient`.

## 2. The Nature of the Request–Response Model

HTTP is an application-layer protocol. In the request–response model, the client actively sends a **request**, and the server processes it and returns a **response**. Every HTTP transaction has a corresponding request message and response message; reusing the same network connection across multiple transactions does not alter this relationship.

```mermaid
sequenceDiagram
    participant App as Order Service
    participant Client as HTTP client
    participant API as Inventory API
    App->>Client: Check stock for SKU-42
    Client->>API: GET /v1/stocks/SKU-42
    API-->>Client: 200 OK + inventory JSON
    Client-->>App: Available stock quantity
```

At the application level, the call looks simple. At the operational level, the client must also resolve the host, establish or reuse a connection, negotiate TLS when using HTTPS, transmit data, wait for a response, and handle cases where no response arrives.

Key distinctions to keep in mind:

| Concept | Role | Example |
| --- | --- | --- |
| **HTTP client** | Initiates outbound requests, receives and interprets responses | Order service calling the Inventory API |
| **HTTP server** | Receives requests, processes them, and produces responses | Inventory API returning available stock quantity |
| **API contract** | Convention for paths, methods, payloads, status codes, and errors | `GET /v1/stocks/{sku}` returning JSON |
| **Calling application** | Decides what data is needed and what business action follows the call | Allowing or rejecting an order |
| **HTTP library** | Provides mechanisms to build requests, send, receive, and manage networking | JDK `HttpClient`, `RestClient`, `WebClient` |

**An HTTP client does not guarantee business success on its own.** It may receive `200 OK` while the payload is malformed, missing fields, or violates business rules. Therefore, the integration layer usually needs to validate both the HTTP response and its content and translate them into a meaningful outcome for the rest of the application.

## 3. What Does an HTTP Request Consist Of?

Example stock lookup request:

```http
GET /v1/stocks/SKU-42?warehouse=HCM HTTP/1.1
Host: inventory.example.com
Accept: application/json
Authorization: Bearer <access-token>
X-Request-ID: req-7c42
```

Main components:

| Component | Meaning | Practical Notes |
| --- | --- | --- |
| **URI** | Identifies the target resource; includes scheme, host, path, and optional query | Use `https://` for networked services; properly encode path/query parameters; avoid arbitrary string concatenation from inputs |
| **HTTP method** | Expresses the intended operation: `GET`, `POST`, `PUT`, `PATCH`, `DELETE`… | Method affects expectations around safety, idempotency, and retryability |
| **Headers** | Carries metadata such as content type, authentication credentials, and tracing | `Accept`, `Content-Type`, `Authorization`, `traceparent`, or request ID |
| **Body** | Payload data sent with the request, typically when creating or updating resources | Can be JSON, form data, plain text, or binary; not every request has a body |
| **HTTP version** | Governs how messages are transmitted over a connection | HTTP/1.1 and HTTP/2 differ in transport capabilities but both use the request–response model |

Example order-creation request with a body:

```http
POST /v1/orders HTTP/1.1
Host: orders.example.com
Content-Type: application/json
Accept: application/json
Idempotency-Key: order-submit-8d21

{"customerId":"C-17","sku":"SKU-42","quantity":2}
```

`Content-Type` tells the server **the format of the outgoing payload**; `Accept` tells the server what format the client wants to **receive**. `Idempotency-Key` is a convention supported by *some APIs* to identify repeated submissions of the same operation; adding this header only takes effect if the server-side API contract actually processes it.

## 4. What Does an HTTP Response Consist Of?

Example stock query response:

```http
HTTP/1.1 200 OK
Content-Type: application/json
X-Request-ID: req-7c42

{"sku":"SKU-42","available":12,"warehouse":"HCM"}
```

The three parts to inspect are the **status code**, **response headers**, and **response body**. The status code indicates how the server treated the request at the HTTP level; the body usually holds the data or detailed error information. The client should interpret them according to the API contract rather than making rigid assumptions from the status code alone.

| Status Group | General Meaning | Typical Integration Application Reaction |
| --- | --- | --- |
| **2xx** | Request was successfully processed at the HTTP level | Read, validate, and transform the payload; `204 No Content` may have no body |
| **3xx** | Redirection or information about a resource at another location | Follow redirects only when security policy and the API contract permit |
| **4xx** | Request was not accepted or cannot be fulfilled as sent | E.g., `400` invalid data, `401` missing/invalid authentication, `403` insufficient permissions, `404` not found, `429` rate limit exceeded |
| **5xx** | Server or server-side component encountered a failure | E.g., `500`, `502`, `503`, `504`; consider bounded retries when appropriate |

Some error responses still carry a valid JSON body, for example:

```json
{
  "code": "OUT_OF_STOCK",
  "message": "Insufficient product quantity",
  "requestId": "req-7c42"
}
```

An HTTP client in the integration layer should translate this error into an appropriate business result rather than leaking the raw status code or raw library message to every caller.

## 5. Complete Processing Flow of an API Call

Consider the action "check stock before confirming an order." A reliable HTTP call typically goes through the following steps:

1. **Receive the business request:** the `getAvailableQuantity(sku)` method is invoked. The integration layer accepts business-level parameters without exposing URL details to upper layers.
2. **Build the request:** combine the base URI with the path, encode parameters, select the method, attach authentication headers, and request JSON format. If needed, generate a request ID or propagate trace context.
3. **Send over the network:** the client resolves the domain name if required, uses an appropriate connection, and transmits the request over HTTP/HTTPS. Connections may be reused from a pool.
4. **Wait for and receive the response:** if the server replies, read the status, headers, and body; otherwise, errors such as DNS failure, TLS error, connection drop, or timeout occur.
5. **Interpret the outcome:** check the status, deserialize JSON, validate data, and map HTTP/business errors to result types or exceptions understood by the application.
6. **Record telemetry and manage resources:** measure duration, log safely, update metrics/traces, and release or consume the body properly so the connection can be reused.

There are **three outcome classes** to distinguish:

- **Successful response with valid data:** e.g., `200` with `available: 12`; the application can proceed.
- **Server responded via HTTP but reported an error:** e.g., `404`, `429`, `503`, or `200` containing an invalid business state.
- **No complete HTTP response received:** e.g., DNS resolution failure, connection reset, TLS handshake failure, timeout. Do not artificially assign these network errors a `500` status code as if the server had sent HTTP `500`.

In particular, **a timeout does not prove the server did not process the request**. If a payment request is sent and then times out, the server may already have recorded the payment while the response was lost. The decision to resend must rely on the nature of the operation and the API's deduplication mechanism.

## 6. Example with JDK `HttpClient`

Since Java 11, the JDK provides `java.net.http.HttpClient` to send requests synchronously via `send` or asynchronously via `sendAsync`. The example below reads an order over HTTPS; URI, timeouts, and status classification are shown explicitly. The domain `api.example.com` is an illustrative address, not a real callable endpoint.

```java
import java.io.IOException;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;
import java.util.NoSuchElementException;

public class OrderLookup {
    // Reuse HttpClient across multiple requests to leverage connections.
    private static final HttpClient CLIENT = HttpClient.newBuilder()
            .connectTimeout(Duration.ofSeconds(2))
            .followRedirects(HttpClient.Redirect.NEVER)
            .build();

    public static String fetchOrder() throws IOException, InterruptedException {
        HttpRequest request = HttpRequest.newBuilder()
                .uri(URI.create("https://api.example.com/v1/orders/OD-123"))
                .timeout(Duration.ofSeconds(5))
                .header("Accept", "application/json")
                .GET()
                .build();

        HttpResponse<String> response =
                CLIENT.send(request, HttpResponse.BodyHandlers.ofString());

        if (response.statusCode() == 200) {
            // Example returns JSON as String; real applications must deserialize
            // and validate schema before using it.
            return response.body();
        }
        if (response.statusCode() == 404) {
            throw new NoSuchElementException("Order OD-123 not found");
        }
        throw new IOException("Order API returned HTTP " + response.statusCode());
    }
}
```

Explanation of key decisions:

- **`HttpClient` is reused:** there is no need to create a new client instance per request; this reduces connection management overhead.
- **`connectTimeout` and `HttpRequest.timeout` serve different purposes:** connect timeout bounds connection establishment; request timeout bounds waiting for a response according to JDK HTTP client behavior. Neither replaces an overall time budget for the entire business call chain.
- **`send` is a blocking call:** the method returns when a response arrives or throws an exception. `sendAsync` returns a `CompletableFuture`, suitable for coordinating asynchronous tasks.
- **Not every error status causes `send` to throw an exception:** an `HttpResponse` can still be returned for `404` or `503`; the status code must be read and handled explicitly.
- **`IOException` and `InterruptedException` must be handled by the caller:** I/O errors may be network-related; if catching `InterruptedException` instead of propagating it, restore the interrupt flag via `Thread.currentThread().interrupt()`.

The example focuses on the protocol. In a real application, client configuration, base URL, authentication credentials, JSON converters, and error-mapping logic should be separated from business code.

## 7. HTTP Clients in the Spring Ecosystem

Spring provides multiple levels of abstraction so applications do not have to manipulate every detail of `HttpRequest` and `HttpResponse` directly.

| Tool | Style | Best Suited When |
| --- | --- | --- |
| **JDK `HttpClient`** | Standard JDK API supporting synchronous calls and `CompletableFuture` | Java applications wanting minimal dependencies and direct control over HTTP handling |
| **Spring `RestClient`** | Fluent API, synchronous (blocking) | Spring applications using synchronous flows that need integration with Spring configuration and data conversion |
| **Spring `WebClient`** | Asynchronous/reactive API returning `Mono`/`Flux` | Spring WebFlux applications or integration flows requiring non-blocking I/O coordination and streaming data handling |

With **Spring Framework 6.1+**, `RestClient` can be used as follows:

```java
RestClient client = RestClient.builder()
        .baseUrl("https://api.example.com")
        .build();

String orderJson = client.get()
        .uri("/v1/orders/{id}", "OD-123")
        .accept(MediaType.APPLICATION_JSON)
        .retrieve()
        .body(String.class);
```

With `WebClient`, the result can be kept in reactive form:

```java
WebClient client = WebClient.create("https://api.example.com");

Mono<String> orderJson = client.get()
        .uri("/v1/orders/{id}", "OD-123")
        .retrieve()
        .bodyToMono(String.class);
```

The two Spring examples only illustrate request syntax; `RestClient`, `MediaType`, `WebClient`, and `Mono` require their corresponding imports. By default, `retrieve()` handles 4xx/5xx statuses via Spring's error-reporting mechanism, unlike the JDK example that checks `statusCode()` manually. In production implementations, timeouts, authentication, error decoding, and observability must be configured explicitly. With `WebClient`, calling `block()` indiscriminately inside a reactive pipeline can negate the benefits of non-blocking I/O.

No library automatically guarantees contract compliance or safe retries. Choosing a tool should match the application's architecture and load requirements, followed by designing connection, error, timeout, and observability policies.

## 8. Core Responsibilities When Designing a Reliable HTTP Client

### 8.1. Integration Boundary and API Contract

Do not scatter URLs, headers, and status-checking logic across business services. A dedicated client class, such as `InventoryApiClient`, can expose `getAvailability(sku)` and return an `Availability` object. Callers do not need to know which JSON field names the server returns or which status code represents "not found."

Explicitly define:

- Base URL, path/query parameters, methods, and request/response formats.
- Required fields, date-time formats, and versioning rules.
- Which statuses represent normal business outcomes and which are errors requiring handling.
- Rules for retries, idempotency, timeouts, and body size limits.

### 8.2. Security and Authentication

Use **HTTPS** with valid TLS certificate verification; attach credentials per API requirements, typically `Authorization: Bearer ...` or a request-signing mechanism. Tokens need least-privilege scopes, appropriate lifetimes, and separately managed refresh flows. Never log tokens, API keys, passwords, or sensitive bodies.

When URLs or hosts are constructed from untrusted input, restrict allowed destination targets to prevent **SSRF** (abusing the server to send requests to internal networks). Redirect policies must also evaluate forwarding requests or sensitive headers to different hosts.

### 8.3. Timeouts, Retries, and Idempotency

Omitting timeouts can leave a request hanging indefinitely across an integration chain. Conversely, overly aggressive timeouts can trigger false failures while the server is still processing legitimately. Balance **connect timeout**, **response timeout**, the operation's overall deadline, and the system's latency requirements.

Retries should only apply when failures are likely transient—such as certain connection errors, `429`, or `503`—and when the operation can be repeated safely. Cap the retry count, use **exponential backoff** with randomness (**jitter**), honor `Retry-After` if provided by the API, and ensure the overall deadline is not exceeded. If too many clients retry simultaneously without delay, they can overwhelm an already overloaded service further.

In HTTP semantics, `GET` is *safe* and *idempotent*; `PUT` and `DELETE` are defined as *idempotent* with respect to the intended effect of the request. However, real APIs may implement conventions incorrectly or introduce unintended side effects. `POST` is generally non-idempotent. Especially when calling order-creation or payment APIs, retry only when the API contract provides a deduplication mechanism (such as an active idempotency key).

### 8.4. Connection and Resource Management

Keep a configured client and reuse it to leverage **connection pooling/keep-alive** when supported by the library and server. Repeatedly creating clients incurs extra DNS/TCP/TLS overhead and wastes resources. Control concurrent connections, response size, data read rates, and close or consume response bodies according to each library's guidelines—this is especially critical with streaming.

### 8.5. Observability and Error Handling

Record metrics such as **request count**, **latency**, **error rate by status/error type**, **retry count**, and **timeouts**. Propagate a trace ID or correlation ID across services so a request can be traced from Order to Inventory. Logs should include target service name, method, normalized route, duration, and error type; avoid logging tokens and personal data.

The client must distinguish among connection errors, timeouts, deserialization errors, API contract errors, and rejected business outcomes. A generic `"API call failed"` exception lacks enough context to decide whether to retry, return an error to the user, or alert operations.

## 9. Decision Example in a Real-World Scenario

Suppose an e-commerce application executes two steps:

1. Call `GET /v1/stocks/SKU-42` to check stock.
2. Call `POST /v1/payments` to create a payment.

If step 1 encounters `503 Service Unavailable`, the application may retry a few times with backoff within the time budget, because it is a read operation and is normally repeatable. If step 2 **has sent the request and then times out**, it cannot conclude that the payment failed. Immediately sending a new request could create a duplicate charge. The proper approach is to follow the payment API's contract: use a server-supported idempotency key or query transaction status before deciding how to proceed.

| Scenario | What the HTTP Client Observes | Typical Handling Direction |
| --- | --- | --- |
| `200` with valid JSON | Successful response received | Deserialize, validate data, return business result |
| `404` when looking up an order | Server reports not found | Map to "order does not exist"; do not retry unconditionally |
| `401` or `403` | Authentication or authorization failed | Check configuration/token/permissions; avoid blind retries |
| `429` with `Retry-After` | Server asks caller to slow down | Rate-limit calls and consider retrying per guidance |
| `503` on a `GET` call | Server temporarily unavailable | Bounded retry with backoff if within time budget |
| Timeout after `POST /payments` | Unknown whether server created the transaction | Check status/idempotency before resending |
| `200` with invalid body schema | HTTP succeeded, payload unusable | Report contract/deserialization error, monitor to fix compatibility |

## 10. What Should HTTP Client Tests Verify?

Even a single-method client should be tested at the **HTTP boundary**, typically using a mock HTTP server or local test server capable of returning controlled responses and injecting network failures. Important cases include:

- **Contract-compliant requests:** verify method, path, query, `Accept`/`Content-Type` headers, mock token, and body.
- **Successful responses:** test JSON deserialization, missing required fields, `204` with no body, and invalid data.
- **HTTP errors:** simulate `400`, `401`, `404`, `429`, `500`, and `503` to verify error mapping.
- **Network anomalies:** delay responses to trigger timeouts, close connections unexpectedly, or return truncated payloads.
- **Retries:** verify maximum attempts, wait intervals, retry eligibility conditions, and that unsafe operations are not re-sent.
- **Security and observability:** ensure tokens never appear in logs; verify request IDs and metrics are recorded as expected.

Do not rely exclusively on real APIs for testing, because network conditions and external data make results hard to reproduce. End-to-end testing against a real API remains valuable but serves a different goal: verifying compatibility with the integration environment.

## 11. Common Misconceptions

| Misconception | Accurate Understanding |
| --- | --- |
| "Sending an HTTP call succeeded, so the business operation succeeded." | Status, body, schema, and business rules must still be verified. |
| "Every error has an HTTP status code." | DNS, TLS, connection drops, and timeouts can happen before receiving a complete response. |
| "Timeout means the server did nothing." | The server may have executed the operation while the response arrived late or was lost. |
| "Adding retries always makes a system more reliable." | Retrying under the wrong conditions can cause duplicate side effects or worsen overload. |
| "Using HTTPS is enough for security." | Authentication, authorization, token protection, URL validation, and safe logging are still required. |
| "Using `WebClient` makes everything non-blocking." | Call patterns, connectors, and calling `block()` determine actual runtime behavior. |

## 12. Summary

An HTTP client is the application's **outbound communication boundary**: turning business intent into an HTTP request, receiving an HTTP response, and converting it into meaningful data or errors. The request–response protocol itself is straightforward, yet stable service integration demands control over URIs, methods, headers, authentication, timeouts, retries, connections, and observability.

A sound design begins with **the API contract and operation semantics**, and only then selects JDK `HttpClient`, Spring `RestClient`, or `WebClient`. When network errors occur, the client must preserve the distinction between "the server reported a failure" and "it is unknown whether the server processed the request"; this is the foundation for building safe and reliable integration applications.
