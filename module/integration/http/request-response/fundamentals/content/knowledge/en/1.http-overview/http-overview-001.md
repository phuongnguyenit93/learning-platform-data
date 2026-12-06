# What is HTTP and Its Role in System Integration

## 1. The Big Picture: What Problem Does HTTP Solve?

Suppose a retail application needs to fetch product prices from a catalog management system, submit orders to an order processing service, and look up delivery status from a shipping partner. These systems may be written in different languages, run on different machines, and be operated by different teams. They need a way to communicate that both sides understand.

**HTTP (Hypertext Transfer Protocol)** is an application-layer protocol that defines how a **client** sends a *request* and a **server** returns a *response*. HTTP originally served for loading web documents, but is now a common foundation for building APIs, service-to-service communication, and system integration.

In an HTTP exchange, both sides agree on the core information:

- **Where to?** The URL identifies the resource or API endpoint.
- **What to do?** Methods such as `GET`, `POST`, `PUT`, `PATCH`, and `DELETE` describe the intent.
- **In what format is data exchanged?** Headers describe the context and format; the body (if present) carries the content.
- **What is the outcome?** The status code indicates the result category; response headers and body provide detailed information.

HTTP is a **message-exchange protocol**, not synonymous with JSON, REST, or a specific programming language. HTTP can carry HTML, JSON, images, binary files, or streamed data. REST is an API design style that commonly uses HTTP; there are also APIs that use GraphQL, RPC, or custom organization over HTTP.

### Where Does HTTP Sit in an Integration System?

```mermaid
sequenceDiagram
    autonumber
    participant A as Retail app (client)
    participant G as API Gateway / Reverse Proxy
    participant B as Order service (server)
    A->>G: POST /v1/orders over HTTPS
    G->>B: Forward request
    B-->>G: 201 Created + order data
    G-->>A: 201 Created + order data
```

Here, the retail application acts as a client to the order API. In another processing flow, the order service itself can become a **client** when calling the inventory API. The client/server role is determined **per interaction**, not fixed for an entire application. Gateways, proxies, and load balancers may sit in between, but both ends still follow HTTP semantics.

## 2. A Request–Response Lifecycle

When a client calls `https://api.example.com/v1/orders`, the high-level journey is:

1. **Identify the destination:** the client parses the URL and may query DNS to find the IP address of the domain name. DNS is a connection-supporting step, not part of the HTTP message.
2. **Establish or reuse a connection:** HTTPS establishes a secure channel with TLS (over TCP with HTTP/1.1 and HTTP/2; with HTTP/3, TLS is integrated into QUIC). An existing connection may be reused.
3. **Send the request:** the client transmits the method, request target, headers, and body if needed.
4. **Process:** the server or intermediate components authenticate, route, read data, execute business logic, and generate a response.
5. **Receive the response:** the client reads the status, headers, and body, then decides whether to display data, continue the workflow, or handle errors.

An HTTP transaction can pass through many machines and many intermediate components. Wait time can arise in DNS, connection setup, TLS, the network, the gateway, the database, or the business logic itself. Therefore, "the API is slow" is not enough to conclude that the server is processing slowly.

### HTTP/1.1 Message Example

Order creation request (the address, item code, and data are all **illustrative**, not a real API):

```http
POST /v1/orders HTTP/1.1
Host: api.example.com
Content-Type: application/json
Accept: application/json
Authorization: Bearer <access-token>
Content-Length: 30

{"sku":"BOOK-42","quantity":2}
```

Corresponding response:

```http
HTTP/1.1 201 Created
Content-Type: application/json
Location: /v1/orders/ord_123
Cache-Control: no-store
Content-Length: 64

{"id":"ord_123","sku":"BOOK-42","quantity":2,"status":"created"}
```

In this HTTP/1.1 representation, the **first line** is the request line or status line; followed by the headers, a blank line, and then the body if present. On the wire, HTTP/2 and HTTP/3 message syntax differs from HTTP/1.1 (using binary frames and pseudo-headers); text-based examples remain useful for understanding general **semantics**.

Reading the example in order:

| Component | Meaning in the example |
|---|---|
| `POST` | Asks the server to process creating an order. |
| `/v1/orders` and `Host` | Identifies the target resource within the server's scope. |
| `Content-Type: application/json` | The request body contains JSON. |
| `Accept: application/json` | The client wants to receive a JSON representation. |
| `Authorization: Bearer ...` | Passes authentication credentials according to the API's security contract. |
| `201 Created` | The server reports that the resource has been created. |
| `Location` | Provides the URI of the newly created order (here, a relative path). |
| Response body | Returns data for the client to use in the next step. |

Actual headers may also include `Date`, `Content-Length`, `Transfer-Encoding`, `traceparent`, and other fields depending on the HTTP version, server, and infrastructure. **Not every request or response has a body**; for example, `HEAD`, `204 No Content`, and `304 Not Modified` do not carry response content in the way a typical `200 OK` response does.

## 3. URL, Method, and Resource

### The URL Tells the Client Where It Is Contacting

Consider the URL:

```text
https://api.example.com:443/v1/products/42?currency=VND#details
```

- **Scheme** `https` specifies using HTTP over a secure channel; `http` is HTTP communication without a TLS protection layer.
- **Host/port** specifies where to connect (with HTTPS, the default port is typically `443`; HTTP is typically `80`).
- **Path** helps identify the resource, such as product `42`.
- **Query** passes parameters, such as the currency to display. The query is part of the request target and often appears in logs, history, and cache keys; avoid placing passwords or secret tokens here.
- **Fragment** `#details` is processed on the client side and **is not sent in the HTTP request** to the server.

The URL identifies the target; the **method** expresses the requested operation. The same path can support different methods.

### Methods Carry Semantics, Not Just Operation Names

| Method | Common usage | Safe? | Idempotent? |
|---|---|---|---|
| `GET` | Read a representation of a resource. | Yes | Yes |
| `HEAD` | Retrieve metadata similar to `GET` but without a response body. | Yes | Yes |
| `POST` | Submit data for the target resource to process; commonly used for creation. | No | Not guaranteed |
| `PUT` | Create or replace the state of a resource at a specified URI. | No | Yes |
| `PATCH` | Apply partial modifications. | No | Not guaranteed |
| `DELETE` | Request deletion of a resource. | No | Yes |
| `OPTIONS` | Query communication options of a resource; can be used in CORS preflight. | Yes | Yes |

**Safe** means the method is not intended to ask the server for a meaningful state change for the user (logging or access counting may still occur). **Idempotent** means the *intended effect* of sending the same request multiple times is equivalent to sending it once; it does not mean every response must have the same status. For instance, the first `DELETE` may return `204`, and a subsequent one may return `404`, while the resource remains in a deleted state.

This semantics is especially important when a client times out and considers resending. Repeating a `POST` to create an order without a control mechanism can create **two orders**. Some APIs support a deduplication key (`Idempotency-Key`); use it only when the API contract clearly defines how the server handles that key.

## 4. Status Codes: HTTP Result vs. Business Result

Status codes have three digits, grouped by the first digit:

| Group | Interpretation | Examples to remember |
|---|---|---|
| `1xx` | Provisional information during the exchange. | `100 Continue` |
| `2xx` | The request was successfully processed according to HTTP semantics. | `200 OK`, `201 Created`, `202 Accepted`, `204 No Content` |
| `3xx` | Redirection or using a suitable cached copy. | `301`, `302`, `303`, `304`, `307`, `308` |
| `4xx` | There is an issue with the request or client-side conditions. | `400`, `401`, `403`, `404`, `409`, `415`, `422`, `429` |
| `5xx` | The server or an intermediate component failed to process a valid request. | `500`, `502`, `503`, `504` |

Codes commonly confused during integration:

- `200 OK`: success, usually with a body; `201 Created`: resource created; `202 Accepted`: accepted for processing but **completion is not yet committed**; `204 No Content`: success with no response body.
- `400 Bad Request`: invalid request syntax or format; `401 Unauthorized`: missing or invalid authentication credentials; `403 Forbidden`: the server understands the request but refuses access permission; `404 Not Found`: resource not found; `405 Method Not Allowed`: method not supported for the resource.
- `409 Conflict`: conflicts with the current state, e.g., the product is already reserved; `415 Unsupported Media Type`: the submitted body format is not accepted; `422 Unprocessable Content`: valid syntax but content cannot be processed; `429 Too Many Requests`: rate limit exceeded.
- `500 Internal Server Error`: server-side error; `502 Bad Gateway`: gateway received an invalid response from upstream; `503 Service Unavailable`: temporarily unavailable; `504 Gateway Timeout`: gateway waited too long for upstream.

**HTTP status and business outcome are not always identical.** A `202 Accepted` request may start a background job; the client needs to query status via another endpoint. In addition, a poorly designed API might return `200` with `{"success":false}`: in that case, you must read the **API contract**, not guess success from the body or status alone. For new APIs, use semantically accurate status codes and a consistent error format.

More importantly: when DNS fails, the TLS handshake breaks, or the connection drops before receiving a response, the client may **receive no HTTP status at all**. "Connection timed out" on the client side is not a `504` status unless a gateway actually sent a `504` response.

## 5. Headers and Body: How Is Data Expressed?

Headers are message metadata used for data formatting, authentication, caching, routing, and diagnostics.

| Header | Typical role |
|---|---|
| `Content-Type` | Media type of the **body being sent**, such as `application/json`, `text/plain; charset=utf-8`. |
| `Accept` | Media types the client **wants to receive**, e.g., `application/json`. |
| `Accept-Language` / `Content-Language` | Preferred language / language of the returned content. |
| `Accept-Encoding` / `Content-Encoding` | Compression accepted by the client / content encoding of the response (such as `gzip`, `br`). |
| `Authorization` | Authentication credentials for calling the API per the agreed mechanism. |
| `Cache-Control`, `ETag`, `If-None-Match` | Caching policy and revalidation of cached copies. |
| `Location` | URI of a newly created resource or redirect target. |
| `Retry-After` | Suggested time to wait before retrying, commonly seen in some `429` or `503` responses. |
| `traceparent` or custom request ID | Correlates logs/traces of a call across multiple services. |

The body contains the actual content: JSON is common for REST APIs, but HTTP also transfers XML, HTML, images, files, `multipart/form-data`, or other data streams. `Content-Type` describes the **current body**, whereas `Accept` describes the **expectation for the response**. These two values can differ; for example, a client sends an `image/png` image and receives JSON containing recognition results.

### Content Negotiation: Choosing a Suitable Representation

A client can request:

```http
GET /v1/reports/7 HTTP/1.1
Host: api.example.com
Accept: application/json
Accept-Language: vi
Accept-Encoding: gzip, br
```

The server can return Vietnamese JSON and compress the data if supported. When a resource has multiple representations, the server should return an appropriate `Vary` header (e.g., `Vary: Accept, Accept-Language`) so caches do not serve the wrong version to another client. If it cannot fulfill the requested response type, the server may return `406 Not Acceptable`; if the **submitted body** has an unsupported type, the typical case is `415 Unsupported Media Type`.

## 6. Caching and Redirects Directly Affect Integration

### Caching: Responses Are Not Always Generated Fresh

Caches can reside in the browser, application, CDN, or intermediate proxy. For suitable data, caching helps reduce latency and server load; however, misconfigured policies can cause clients to see stale data or inadvertently store sensitive content.

Example of a response allowing storage for 60 seconds with a version identifier:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: public, max-age=60
ETag: "product-42-v3"

{"id":42,"price":250000}
```

When checking whether the stored copy is still fresh, the client/cache can send:

```http
GET /v1/products/42 HTTP/1.1
Host: api.example.com
If-None-Match: "product-42-v3"
```

If the resource has not changed, the server may return `304 Not Modified` **with no body**, allowing the client to reuse the cached content. `Cache-Control: no-store` instructs not to store the response; `no-cache` means the stored copy must be **revalidated before reuse**, not "do not store". For personal data, consider `private` and `no-store` depending on sensitivity. Do not assume every `POST` or token-bearing response will be cached like a public `GET`.

### Redirects: `3xx` Statuses Can Change the Journey

The server can send `Location` to direct the client to another URI:

```http
HTTP/1.1 307 Temporary Redirect
Location: https://api.example.com/v2/orders
```

Codes to distinguish clearly:

| Status | Primary meaning | Effect on method |
|---|---|---|
| `301 Moved Permanently`, `308 Permanent Redirect` | Permanent move. | `308` preserves method and body; with `301`, some historical clients may change `POST` to `GET`. |
| `302 Found`, `307 Temporary Redirect` | Temporary move. | `307` preserves method and body; with `302`, some historical clients may change `POST` to `GET`. |
| `303 See Other` | Points to a resource to view the result, often after `POST`. | Client uses `GET` (or `HEAD` if the prior request was `HEAD`) to fetch the new URI. |
| `304 Not Modified` | The cached copy is validated as still usable. | **Not** a redirect to a new URL. |

For data-writing APIs, the client must know whether the HTTP library automatically follows redirects, preserves the method/body, and forwards headers containing authentication credentials to the new target. Do not automatically resend credentials to a different host without verifying trust.

## 7. How Do HTTP/1.1, HTTP/2, and HTTP/3 Differ?

The **semantics** of methods, statuses, and most headers remain consistent across versions; the key differences lie in message representation and transport.

| Version | Transport | Key characteristics |
|---|---|---|
| **HTTP/1.1** | Usually over TCP, adding TLS when using HTTPS. | Text-based messages; connections can be reused; multiple requests on one connection typically have to be processed sequentially in practice. |
| **HTTP/2** | TCP; commonly combined with TLS on the public web. | Binary framing, header compression, multiple streams multiplexed over a single connection. Still affected by packet loss at the TCP layer. |
| **HTTP/3** | QUIC over UDP, with built-in TLS 1.3. | Multiplexing at the QUIC layer; reduces head-of-line blocking across streams on packet loss, with improvements in connection setup and migration. |

**HTTPS** means HTTP protected by encryption and authentication via TLS/QUIC; it is not a new HTTP method or version. Even when using HTTPS, the backend still needs to verify identity, access permissions, input data, and how sensitive information is protected. If TLS terminates at a gateway or reverse proxy, downstream hops must also have appropriate protection measures.

For API integration, the HTTP client and server usually negotiate the supported version. Most importantly for application developers, use the correct URL, method, headers, status handling, timeouts, and retry policy; do not couple business logic to HTTP/2 or HTTP/3 framing details.

## 8. When a Request Fails: Separating HTTP, Network, and Business Errors

An integration system must distinguish whether **the server returned an HTTP response** or **the request received no response**.

| Symptom | Example | Handling approach |
|---|---|---|
| Error before a response | Unresolvable DNS, invalid TLS certificate, connection error, client-side timeout. | Check DNS, endpoint, certificates, firewall, network, and timeouts; it may be unknown whether the server processed the request. |
| `4xx` response | `400`, `401`, `403`, `404`, `409`, `422`. | Fix the request/permissions or handle business conflict; typically do not retry identically forever. |
| `429` response | Rate limited. | Respect `Retry-After` if present, throttle call rate, and use backoff. |
| `5xx` response | `500`, `502`, `503`, `504`. | Log service or gateway error, consider controlled retries if the operation is safe. |
| `2xx` response with unexpected data | Missing contract fields, invalid business state. | Check API schema/contract, logs, and business state; do not rely solely on status. |

### Timeouts and Retries Are a Correctness Problem

Suppose a client sends `POST /v1/orders`, the server creates the order successfully, but the response is lost in transit. The client only sees a timeout; blindly resending `POST` could create a second order.

To handle this reliably:

1. Set reasonable timeouts for connecting and waiting for responses; distinguish client timeouts from `504` returned by a gateway.
2. Only automatically retry operations whose semantics are safe to repeat, or that have a server-confirmed deduplication mechanism. Use exponential backoff with jitter and cap the number of attempts.
3. For create/charge/order operations, use a request ID or idempotency key per the API contract; if the outcome is unclear, prefer **querying transaction status** before retrying.
4. Log the request ID, method, endpoint with sensitive data stripped, status, latency, and error code; correlate logs/traces on both sides.

One note when integrating with web applications: **CORS** is a browser mechanism controlling whether a web page can read responses from another origin; a request blocked by the browser due to CORS may still have reached the server. Backend-to-backend API calls are generally not subject to browser CORS mechanisms, though they still require normal authentication and authorization.

## 9. Practice Reading an API Call

The `curl` command-line tool lets you inspect responses and headers (the following URLs are hypothetical examples and must be replaced with actual endpoints when testing):

```bash
# View status, response headers, and body.
curl -i 'https://api.example.com/v1/products/42' \
  -H 'Accept: application/json'

# View more connection details and the send/receive process.
curl -v 'https://api.example.com/v1/products/42'

# Send JSON to create a resource.
curl -i 'https://api.example.com/v1/orders' \
  -H 'Content-Type: application/json' \
  -H 'Accept: application/json' \
  --data '{"sku":"BOOK-42","quantity":2}'
```

`curl --data` uses `POST` by default. In practice, APIs may require authentication tokens and custom headers. When sharing `curl -v` output or logs, **mask tokens, cookies, and personal information** before sending them to others.

When analyzing a call, ask yourself in order:

1. Do the URL, path, and query point to the right resource? Is the method semantically correct?
2. Did the client send a `Content-Type` matching the body? Does `Accept` match the expected response data type?
3. Was an HTTP status received? If so, which group does it belong to, and what do the response body/headers say?
4. Did redirects, caching, gateways, timeouts, or retries alter the observed outcome?
5. If a data-writing request loses its response, is there a way to look up the result or prevent duplicate creation?

## 10. From HTTP to Reliable Integration Design

A good HTTP contract specifies the **endpoint, method, request/response schema, status codes, errors, authentication, rate limits, timeouts, retries, and deduplication mechanism**. That is the foundation for two systems to evolve independently while interacting consistently.

Example with an order and inventory service:

- `GET /v1/products/42` reads product data; results may support caching if non-sensitive and permitted by policy.
- `POST /v1/reservations` requests reserving inventory; needs defined handling when out of stock (e.g., `409`), retries, and duplicate-reservation prevention.
- `GET /v1/reservations/{id}` allows looking up status when a `POST` was accepted but the client did not receive the final result.
- `429` and `503` inform the client to throttle its rate or handle temporary disruption instead of flooding with continuous requests.

HTTP is well suited for client–server interactions and synchronous APIs, but a single request–response does not automatically guarantee cross-system transactions, exactly-once message delivery, or long-running task processing. Such requirements may additionally need idempotency, queues, webhooks, events, or business compensation mechanisms. HTTP can also be used for streaming and other interaction patterns; do not equate HTTP with *always* returning JSON immediately.

**Key takeaway:** understanding HTTP means understanding the full journey **URL → method → request headers/body → connection and intermediaries → status → response headers/body → next processing decision**. When you grasp the semantics of each step and distinguish network errors from HTTP errors, API integration becomes easier to test, easier to troubleshoot, and safer.
