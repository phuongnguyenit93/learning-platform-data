# Essential HTTP Knowledge Before Writing a Client

An HTTP client is the component that actively sends requests to a service and interprets responses. In integration applications, a client must do more than "call the API": it must preserve HTTP semantics, transmit data safely, detect errors, and behave sensibly under unstable network conditions. This provides the foundation before learning how to implement clients with **JDK `HttpClient`**, **Spring `RestClient`**, or **Spring `WebClient`**.

After this lesson, you will be able to:

- Read an HTTP exchange and identify URI, method, headers, body, status, and their meanings.
- Select the proper HTTP method for a business operation and distinguish **safe**, **idempotent**, and **cacheable**.
- Understand how redirects, authentication, content negotiation, caching, and HTTP error groups work.
- Recognize the boundary between protocol errors and network failures to configure appropriate timeouts, retries, and resource limits.

## 1. HTTP Is a Request-and-Response Exchange Protocol

A typical API call follows this sequence:

~~~text
Application calls client
    |
    v
DNS resolution -> open TCP connection -> TLS handshake (for HTTPS)
    |
    v
Send HTTP request -> server/proxy processes -> receive HTTP response
    |
    v
Inspect status + headers -> read/decode body -> return result or error
~~~

HTTP defines the **semantics** of communication between client and server; TCP, TLS, and underlying transports govern how bytes cross the network. An API can return HTTP **404** rapidly even when the connection is completely healthy; conversely, a connection can drop before the client receives any HTTP status at all.

By nature, HTTP is a *stateless* protocol: each request must supply enough context for the server to understand it. Authentication via cookies or bearer tokens, login sessions, shopping carts, or long-running workflows are layered on top of HTTP rather than turning each connection into a stateful "business session."

### Example HTTP Exchange

Illustrative request when a client reads product details:

~~~http
GET /v1/products/42?locale=vi HTTP/1.1
Host: api.example.com
Accept: application/json
Authorization: Bearer <access-token>
X-Request-ID: req-7f31
~~~

Illustrative response:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json; charset=utf-8
ETag: "product-42-v3"
Cache-Control: private, max-age=60

{"id":42,"name":"Keyboard","price":790000}
~~~

The snippets above highlight application-level fields, omitting certain headers and framing details. Real HTTP/1.1 messages are delimited by CRLF; HTTP/2 and HTTP/3 encode messages differently while retaining the core concepts of **method**, **URI**, **status**, **headers**, and **body**.

| Component | Request | Response |
| --- | --- | --- |
| Start line | Method and target, e.g. `GET /v1/products/42` | Status, e.g. `200 OK` |
| Headers | `Accept`, `Authorization`, `Content-Type`… | `Content-Type`, `Cache-Control`, `ETag`… |
| Body | May contain JSON, form data, file, stream… | May contain JSON, file, stream, or be empty |
| Meaning | What the client asks the server to do | How far the server processed it and what information it returned |

**Note:** An HTTP response with status 400 or 500 is still a valid HTTP response. **DNS**, **TLS**, **connection reset**, or **read timeout** errors can prevent the client from receiving any response at all.

## 2. URI: Exact Resource Address

Example:

~~~text
https://api.example.com:443/v1/products/42?locale=vi&include=stock#detail
\___/   \_____________/ \_/ \____________/ \____________________/ \_____/
scheme       host      port      path              query         fragment
~~~

- **Scheme**: usually `https`; `http` transmits data without a TLS protection layer.
- **Host**: domain name or server address; the client usually performs DNS resolution to connect.
- **Port**: may be omitted when using default port 443 for HTTPS or 80 for HTTP.
- **Path**: identifies the endpoint/resource, e.g. `/v1/products/42`.
- **Query**: filter, pagination, language parameters…, e.g. `locale=vi`.
- **Fragment**: the part after `#` used client-side; **not sent in the HTTP request target**.

### Rules for Safe URI Assembly

Suppose a user searches for products matching the keyword **USB-C charger & accessories**. Spaces, `&`, and Unicode characters must be encoded according to position (for example, in Vietnamese `sạc USB-C & phụ kiện`):

~~~text
Logical value:     sạc USB-C & phụ kiện
Encoded query:     q=s%E1%BA%A1c%20USB-C%20%26%20ph%E1%BB%A5%20ki%E1%BB%87n
~~~

Use a **URI builder** or encode **component by component** (path segment, query parameter). Never concatenate untrusted input directly into a URI; likewise, never percent-encode an already assembled URI, as that turns delimiters like `/`, `?`, and `&` into data. Distinguish `+` in `form-urlencoded` forms from spaces in general URI contexts.

Three practical points:

1. **Path and query carry distinct meanings.** `/products/42` usually denotes one product; `/products?category=keyboard` usually filters a collection. Never assume a server ignores parameter ordering or duplicate query parameters.
2. **Never place secrets in URLs.** Tokens, passwords, or personal data in query strings can appear in logs, browser history, monitoring tools, and intermediaries.
3. **Restrict destination addresses.** If a client accepts URLs from untrusted data, validate allowed scheme/host/port and guard redirects and DNS resolution; this is a prime vector for SSRF (server-side request forgery).

## 3. Method: Every Request Has Semantics

The HTTP method expresses the **intent** of the request. Using the right method lets clients determine when caching, retrying, or conditional updates are valid.

| Method | Typical Use | Safe? | Idempotent per HTTP? |
| --- | --- | --- | --- |
| **GET** | Retrieve a resource representation | Yes | Yes |
| **HEAD** | Read metadata like `GET`, without receiving a response body | Yes | Yes |
| **POST** | Submit data for server processing, often creating a new operation | No | Not by default |
| **PUT** | Create/replace resource state at a known URI | No | Yes |
| **PATCH** | Partially modify resource state | No | Not by default |
| **DELETE** | Request resource deletion | No | Yes |
| **OPTIONS** | Query supported capabilities/communication options | Yes | Yes |

**Safe** means the client requests no business-state change on the server. Server-side access logging or metrics collection does not negate `GET`'s safe semantics. **Idempotent** means sending the same request **multiple times** has the same intended effect on server state as sending it **once**; responses across attempts need not be identical.

Examples:

- **GET /products/42** reads data and can be retried under appropriate error conditions.
- **PUT /profiles/42** with the same representation can be re-executed without creating two profiles; note that secondary side effects like logs or timestamps may still occur.
- **DELETE /products/42** may return 204 the first time and 404 subsequently, yet the resource remains in the "deleted" state.
- **POST /orders** can create **two orders** if resent after succeeding when the response was lost. Retrying safely requires an idempotency mechanism **guaranteed by the server API**, such as an `Idempotency-Key` header tied to one logical order.
- **PATCH /accounts/42** meaning "increment balance by 100" is normally non-idempotent; `PATCH` meaning "set language to vi" can be designed idempotently. Never infer safety solely from the method name.

**Cacheable** does not equal safe or idempotent. `GET` and `HEAD` are common caching candidates; `POST` can only be cached under explicit HTTP conditions. Caching decisions also depend on status, headers, client/server policies, and data sensitivity.

## 4. Status Code: Inspect Outcome Before Reading the Body

Status is the HTTP-layer signal of processing outcome. Main groups:

| Group | Meaning | Examples |
| --- | --- | --- |
| **1xx** | Informational interim response | `100 Continue` |
| **2xx** | Request successfully processed per that status's semantics | `200`, `201`, `202`, `204`, `206` |
| **3xx** | Redirection or conditional/cached result | `301`, `302`, `303`, `304`, `307`, `308` |
| **4xx** | Request has an issue or cannot be fulfilled in the client/context | `400`, `401`, `403`, `404`, `409`, `412`, `422`, `429` |
| **5xx** | Server or upstream encountered an error while fulfilling | `500`, `502`, `503`, `504` |

### Common Status Codes in Integration

| Status | Practical Meaning | Client-Side Handling Direction |
| --- | --- | --- |
| **200 OK** | Success; may carry a representation | Read body per `Content-Type` and expected schema |
| **201 Created** | Resource created | May read the new URI from `Location` |
| **202 Accepted** | Accepted for processing, **completion not yet confirmed** | Follow the API's job-tracking/polling mechanism |
| **204 No Content** | Success, **no response body** | Do not attempt to parse JSON from an empty body |
| **206 Partial Content** | Returns partial data for a `Range` request | Verify `Content-Range` when resuming downloads |
| **304 Not Modified** | Representation unchanged per cache condition | Use stored representation; do not parse as a new JSON body |
| **400 Bad Request** | Malformed syntax/parameters in request | Fix request |
| **401 Unauthorized** | Missing or invalid authentication credentials | Execute authentication/token flow per API contract |
| **403 Forbidden** | Request understood but access denied | Check permissions; do not retry unconditionally |
| **404 Not Found** | No matching target representation/resource | Handle as a business outcome based on context |
| **409 Conflict** | Conflict with current resource state | Reload state and resolve conflict if applicable |
| **412 Precondition Failed** | Condition like `If-Match` no longer holds | Re-read resource before updating |
| **422 Unprocessable Content** | Understood data cannot be processed semantically | Surface/handle validation errors |
| **429 Too Many Requests** | Rate limit exceeded | Throttle rate, inspect `Retry-After`, bounded retry |
| **500 Internal Server Error** | Server internal failure | Log error; retry only if operation is safe |
| **502 Bad Gateway** | Gateway received invalid response from upstream | May be transient |
| **503 Service Unavailable** | Server temporarily unavailable | Consider `Retry-After` and controlled retry |
| **504 Gateway Timeout** | Gateway waited too long for upstream | Do not equate with client-side read timeout |

**Never assume every `2xx` must carry JSON**, or every `4xx`/`5xx` carries a schema-compliant body. An error response may be **`application/problem+json`** (Problem Details), HTML from a proxy, or an empty body. Clients must inspect status and `Content-Type` before parsing, and retain status, API error code, and request ID for diagnostics.

HTTP `401` and `403` do not mean the same thing: `401` concerns authentication and often carries `WWW-Authenticate`; `403` means the server refuses authorization. A connection failure caused by an expired TLS certificate **has no HTTP status** even though the business call could not proceed.

## 5. Headers and Body: Understanding Exchanged Data Precisely

**Headers** are request/response metadata. Header names are case-insensitive; a single header may carry multiple values depending on its definition. Never blindly merge every header with commas—especially `Set-Cookie`.

| Header | Role |
| --- | --- |
| **Host** | Target host in HTTP/1.1; HTTP/2 uses corresponding authority metadata |
| **Accept** | Representation format the client wants to receive, e.g. `application/json` |
| **Content-Type** | Data type **currently inside the body**, e.g. `application/json` |
| **Accept-Language** | Preferred response language |
| **Accept-Encoding** | Content compression supported by client, e.g. `gzip` |
| **Content-Encoding** | How the body was encoded/compressed; must be decoded before interpreting |
| **Authorization** | Request authentication credentials |
| **WWW-Authenticate** | Authentication challenge from server, commonly with `401` |
| **Location** | URI of newly created resource or redirect destination |
| **ETag**, **If-None-Match**, **If-Match** | Representation version comparison and conditional updates |
| **Cache-Control**, **Vary** | Caching policy and request headers affecting representation |
| **Retry-After** | Suggested wait duration when server requests delay |
| **traceparent**, **X-Request-ID** | Distributed tracing / request correlation data (system-dependent) |

Distinguish two commonly confused headers:

~~~http
POST /v1/orders HTTP/1.1
Host: api.example.com
Accept: application/json
Content-Type: application/json; charset=utf-8
Authorization: Bearer <access-token>

{"sku":"KB-01","quantity":2}
~~~

- **Content-Type: application/json** describes the JSON the client **sends**.
- **Accept: application/json** asks the server to prefer **returning** JSON.
- **Body** can be JSON, XML, `multipart/form-data`, `application/x-www-form-urlencoded`, binary, or a data stream. Parse JSON only when status, body, and `Content-Type` match the API contract.
- For JSON, UTF-8 is the universal baseline; never assume all text payloads share the same charset unless the API confirms it.

### Body Length and Framing

In HTTP/1.1, **Content-Length** specifies body length in bytes; **Transfer-Encoding: chunked** streams content in chunks when total length is not known upfront. Never set conflicting `Content-Length` and `Transfer-Encoding` headers. HTTP/2 uses binary frames to transmit payloads and does not use HTTP/1.1 chunked encoding; HTTP/3 uses its own framing.

When downloading files or calling streaming APIs, clients must avoid loading huge payloads entirely into RAM. Enforce size limits, process streams incrementally, and decompress carefully—small compressed payloads can expand dramatically upon decompression. When sending multipart requests, let the library generate the boundary; never set a `Content-Type` manually without its boundary.

## 6. Redirects: Changing Destination Can Alter Request Meaning

Redirects instruct the client to locate a resource or continue an operation at another URI via the **Location** header. Never enable unbounded redirect following without understanding library behavior.

| Status | Meaning | Effect on Method When Client Redirects |
| --- | --- | --- |
| **301 Moved Permanently** | URI moved permanently | Historical compatibility causes `POST` to sometimes change to `GET` |
| **302 Found** | URI moved temporarily | `POST` sometimes changes to `GET` |
| **303 See Other** | View result at another URI | Typically changes method to `GET` |
| **307 Temporary Redirect** | Temporary redirect | Preserves method and body |
| **308 Permanent Redirect** | Permanent redirect | Preserves method and body |

Example: **`POST /payments`** receives **`307`** with `Location` pointing to another host. A client automatically resending the same body and `Authorization` header can introduce security exposure or duplicate transactions if misconfigured. Cap redirect hops; validate scheme, host, and credential-forwarding policies; consider disallowing downgrades to unencrypted HTTP. For non-idempotent requests, follow redirects only when explicitly allowed by the API contract.

**`304 Not Modified`** sits in `3xx` yet is not a directive to resend to another URL; it is the outcome of conditional caching.

## 7. Caching and Conditional Updates

Caching reduces latency, request counts, and server load, but misconfiguration risks serving stale data or leaking data across users.

### Conditional Reads with ETag

~~~text
Attempt 1:
GET /v1/products/42
<- 200 OK, ETag: "v3", body: {...}

Attempt 2:
GET /v1/products/42
If-None-Match: "v3"
<- 304 Not Modified, no new representation
~~~

The client can reuse its valid cached representation on attempt 2. **`Cache-Control`** (e.g., `max-age`, `no-cache`, `no-store`, `private`) governs caching behavior; **`Vary`** indicates which request headers (such as `Accept-Language`) vary the representation. **`no-cache`** requires revalidation before reusing cached data; **`no-store`** forbids storing the response in HTTP caches. For personal data, respect per-user partitioning and server cache directives.

### Conditional Writes to Prevent Lost Updates

~~~text
GET /v1/profiles/42
<- 200 OK, ETag: "rev-8"

PUT /v1/profiles/42
If-Match: "rev-8"
Content-Type: application/json

{"displayName":"An"}

<- 200/204 if succeeded; 412 if version changed
~~~

`If-Match` enforces version-based preconditions: the client must handle **`412`** with an appropriate conflict-resolution flow rather than unconditionally repeating `PUT` and overwriting someone else's update.

## 8. HTTPS, Authentication, and Data Protection

**HTTPS = HTTP over TLS**. TLS encrypts data in transit, authenticates the server via certificates, and detects tampering on the wire. Production clients must verify hostnames and certificate trust chains; never enable "trust all certificates" as a workaround for TLS errors.

Common authentication mechanisms:

- **Bearer token**: sent in the `Authorization` header; an exposed token acts as direct access authority, so protect it in both logs and telemetry.
- **Basic**: Base64-encodes credentials rather than encrypting secrets; use only over TLS and when required by the API contract.
- **Cookie/session**: HTTP clients must honor cookie scope, `SameSite`/`Secure`/`HttpOnly` attributes as applicable; never forward cookies arbitrarily across services.
- **mTLS**: both peers authenticate via certificates when required by internal or partner integrations.

Never put tokens in query strings or log raw `Authorization` headers, `Set-Cookie` headers, or sensitive request/response bodies. When a client receives dynamic URLs, guard against SSRF and redirects to disallowed internal addresses. When traversing proxies, proxy authentication (e.g., `407 Proxy Authentication Required`) is separate from origin server authentication.

## 9. Connections and HTTP Versions Affect Performance

| Aspect | HTTP/1.1 | HTTP/2 | HTTP/3 |
| --- | --- | --- | --- |
| Common transport | TCP, optionally with TLS | TCP + TLS in typical web deployments | QUIC over UDP with integrated TLS |
| Multiple requests | Connection reuse possible; concurrency often needs multiple connections | Multiplexes many streams on one connection | Multiplexes streams within QUIC |
| Wire format | Text lines and body | Binary frames | Frames over QUIC |
| API semantics | `GET`, `POST`, headers, status… | Preserved | Preserved |

Reusing connections via a **connection pool** reduces DNS/TCP/TLS overhead, yet any connection can break when a server closes idle sockets, network routes shift, or a proxy drops a session. Manage resources carefully and do not instantiate a fresh HTTP client per request when the library is designed for long-lived reuse. For streaming response bodies, consume or close streams properly to release connections back to the pool.

Never equate one TLS connection with one business transaction. HTTP/2 and HTTP/3 permit many concurrent requests; losing one response does not prove whether the server executed that operation. Cap concurrency in alignment with SLAs, connection limits, rate limits, and server capacity.

## 10. Timeouts: Know Which Phase You Are Waiting On

A call can stall at several stages:

~~~text
DNS lookup | TCP connect | TLS handshake | send request |
wait for headers | read body | parse response
                   \________________________/
                   may be interrupted mid-way
~~~

Libraries may expose different timeout types:

| Timeout / Limit | What Does It Protect? | Example Scenario |
| --- | --- | --- |
| **Connect timeout** | Time to establish connection to server | IP does not respond to TCP handshake |
| **Read/response timeout** | Time waiting for data/response per library definition | Server accepts request but sends no headers or stalls mid-body |
| **Request/overall deadline** | Maximum time budget for the logical operation | Calling system must not exceed SLA |
| **Pool acquisition timeout** | Time waiting for an idle connection in the pool | Excessive concurrent requests |

Actual names and scopes **differ across JDK `HttpClient`, `RestClient`, and `WebClient`**. For example, JDK `HttpClient` exposes `HttpClient.Builder.connectTimeout` and `HttpRequest.Builder.timeout`, yet do not assume every phase and every `BodyHandler` shares identical timeout protection. With `WebClient`, timeout configuration often lives on the HTTP connector/transport.

An **overall deadline** must cover attempt count, retry delays, and necessary processing. If an upstream caller has only 1 second left for the whole task, do not launch three attempts of 5 seconds each. Also distinguish:

- **HTTP `408`/`504`**: an HTTP response carrying a status code arrived.
- **Socket timeout / request timeout**: client-side wait failure; may have no status code.
- **Connection refused / DNS failure / TLS error**: failure establishing or securing the connection, not necessarily processed by the application server.

## 11. Retries: Useful Only When Both Safe and Bounded

Retrying means resending a request after a transient error, yet a timeout does not prove the server never executed the request. This distinction is especially hazardous for `POST` calls creating orders, payments, or notifications.

Retry decisions should verify **all three factors**:

1. **Operation semantics**: is it HTTP-idempotent, or backed by an API-guaranteed idempotency key/deduplication mechanism?
2. **Error type**: connection resets, timeouts, `408`, `429`, `502`, `503`, `504` may be transient; `400`, `401`, `403`, `404`, validation failures, and untrusted TLS certificates usually require fixing the root cause first.
3. **Budget**: is sufficient deadline, attempt allowance, and load headroom left? Can the body/stream be replayed safely?

Reference policy for an **idempotent `GET`**:

~~~text
Attempt 1 -> transient error
Wait randomly within 0..200 ms
Attempt 2 -> transient error
Wait randomly within 0..400 ms
Attempt 3 -> succeed or return error
~~~

This illustrates **exponential backoff with jitter**, not fixed intervals for every service. Bound max attempts, total deadline, and concurrency; prioritize service contracts and **`Retry-After`** when provided. `Retry-After` may be **seconds** or an **HTTP date**. Never immediately retry bursts of requests simultaneously, as doing so amplifies load on an already struggling service.

For `POST /orders`, distinguish:

- **Server returns `400`**: fix payload; retrying the identical request will not help.
- **Server returns `503` before processing, and API guarantees safety**: may retry per contract.
- **Connection dropped after sending body**: unknown whether the order was created. Require a server-supported idempotency key or an order-status lookup API by business ID to reconcile before resending.

**Not every `5xx` error should be retried**, and retries do not replace circuit breakers, rate limiting, bulkheads, or monitoring. Those reliability mechanisms live in the application design and rely on accurately distinguishing HTTP statuses from transport failures.

## 12. JDK `HttpClient` Example: Observing HTTP in Order

The Java example below performs a simple `GET`, configures connect timeout and request timeout, and disables automatic redirects so the application decides how to handle them. The URL is illustrative; replace with a live endpoint to run against a real server.

~~~java
import java.io.IOException;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.net.http.HttpTimeoutException;
import java.nio.charset.StandardCharsets;
import java.time.Duration;

public class ProductClientExample {
    public static void main(String[] args) {
        HttpClient client = HttpClient.newBuilder()
                .connectTimeout(Duration.ofSeconds(3))
                .followRedirects(HttpClient.Redirect.NEVER)
                .build();

        HttpRequest request = HttpRequest.newBuilder()
                .uri(URI.create("https://api.example.com/v1/products/42"))
                .timeout(Duration.ofSeconds(5))
                .header("Accept", "application/json")
                .GET()
                .build();

        try {
            HttpResponse<String> response = client.send(
                    request,
                    HttpResponse.BodyHandlers.ofString(StandardCharsets.UTF_8)
            );
            int status = response.statusCode();
            String contentType = response.headers()
                    .firstValue("Content-Type").orElse("");

            if (status == 200 && contentType.startsWith("application/json")) {
                // Parse JSON only after checking status and Content-Type.
                System.out.println(response.body());
            } else if (status == 204) {
                System.out.println("Success, no body.");
            } else {
                System.err.println("HTTP status: " + status);
            }
        } catch (HttpTimeoutException e) {
            System.err.println("Timed out: " + e.getMessage());
        } catch (IOException e) {
            System.err.println("I/O error during HTTP call: " + e.getMessage());
        } catch (InterruptedException e) {
            Thread.currentThread().interrupt();
            System.err.println("Task was interrupted.");
        }
    }
}
~~~

This example intentionally **omits automatic retries**: retrying properly also requires knowing business semantics, the API contract, deadlines, and load-limiting policies. In real applications, use a JSON parser with explicit schema and validation; bound body sizes; avoid printing full bodies or exceptions containing sensitive data to logs. Depending on the library, reuse the client and properly close streaming response resources.

When moving to **Spring `RestClient`** or **`WebClient`**, the same principles hold: specify method and URI, set proper headers, separate statuses from connection errors, configure timeouts, retry only when safe, and instrument requests. Exact APIs and transport configuration differ.

## 13. Observing and Testing Abnormal Network Scenarios

To verify whether a client is truly reliable, measure at least: **method**, **normalized host/route**, **status**, **duration**, **retry count**, **timeouts**, **exception type**, and **request/trace ID**. Avoid logging access tokens, cookies, card numbers, or full URIs containing sensitive query parameters. Standard distributed-tracing headers like `traceparent` or system-defined request IDs link logs across services.

A meaningful test matrix:

| Simulated Scenario | What to Verify |
| --- | --- |
| `200` with valid JSON | Decodes with proper charset and parses per schema |
| `204` or `304` with empty body | Does not attempt to parse JSON |
| `400`/`422` with error body, or `500` returning HTML | Preserves status; error handling does not depend on valid JSON |
| `301`/`302`/`307`/`308` to another host | Bounded redirects; method/body and `Authorization` controlled |
| `429` with `Retry-After` | Honors wait hint, stays under deadline, avoids abnormal load spike |
| `503` or mid-stream connection reset | Retries only eligible operations with backoff and caps |
| Server receives `POST` then drops connection before response | No duplicate transactions; uses reconciliation or idempotency key |
| DNS failure, connection refused, invalid TLS cert | Separates transport errors from HTTP status codes |
| Slow server or oversized body | Timeouts and memory bounds engage properly |
| Stale cache / changed `ETag` | `304` uses cached copy, `412` prevents overwriting newer changes |

Mock HTTP servers or fault-injecting proxies can be used in integration tests. Do not test only `200` responses: many production outages happen **before an HTTP response exists** or **after the server has already received the request**.

## 14. Pre-Deployment HTTP Client Checklist

1. **Endpoint contract:** which URI, method, parameters, media types/schemas, and statuses can appear?
2. **Input safety:** are path/query segments encoded properly; are only expected hosts/schemes allowed; are SSRF and unwanted redirects blocked?
3. **Authentication and TLS:** are tokens/cookies/certificates present, how are credentials rotated/refreshed, and is sensitive data redacted from logs?
4. **Response handling:** are `2xx`, `3xx`, `4xx`, `5xx` separated; are empty bodies, `Content-Type`, charset, large payloads, and parse errors handled?
5. **Consistency:** is the operation idempotent; are `ETag`/`If-Match` or server-supported idempotency keys required?
6. **Resource limits:** are connection reuse, concurrency caps, per-stage timeouts, overall deadline, and stream closing clear?
7. **Error policy:** which errors are retryable, max attempts, backoff/jitter, `Retry-After` parsing, and rate-limit compliance?
8. **Observability/testing:** are request IDs, metrics, safe logs, and tests for DNS/TLS/timeout/redirect/connection drops in place?

### Self-Check

1. A client sends a `POST` to create an order and hits a read timeout. Can it conclude the order was not created and resend immediately? Why or why not?
2. A `GET` receives **`304 Not Modified`**. Where should the client obtain the JSON content?
3. The server returns **`204 No Content`**, yet client code unconditionally invokes a JSON parser. Where is the design flaw?
4. Why is **`PUT`** considered idempotent even if two consecutive `PUT` calls return different status codes?
5. An application has a 2-second deadline; is a policy of retrying three times with a 5-second request timeout each reasonable?

**Suggested answers:** (1) No, because the server may have received and processed it; deduplication/reconciliation is required. (2) From the valid cached representation. (3) Assuming every successful response carries a JSON body. (4) Idempotency evaluates the intended effect on server state, not identical responses. (5) No, the retry policy must fit within the overall deadline.

### Authoritative References

- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110): methods, statuses, headers, conditional requests, redirects.
- [RFC 9111 — HTTP Caching](https://www.rfc-editor.org/rfc/rfc9111): caching, freshness, revalidation.
- [RFC 3986 — Uniform Resource Identifier](https://www.rfc-editor.org/rfc/rfc3986): URI components and percent-encoding.
- [RFC 9457 — Problem Details for HTTP APIs](https://www.rfc-editor.org/rfc/rfc9457): structured error message format.

Mastering these principles before picking a library API ensures your HTTP client honors service contracts, protects data, and behaves consistently both under normal network conditions and during failures.
