# HTTP: Synchronous at the Interaction Level and Asynchronous at the Program Level

## 1. The Big Picture: With Request–Response, Why Does Code Still Run Asynchronously?

Imagine a customer opening a product page. The application needs to call `GET /v1/products/P-42`, receive the price and inventory quantity, and only then display the accurate details. In terms of **business dependency**, rendering needs the call's result: the request is sent, the response is received, and the client interprets the result.

However, the application does not have to **keep a thread blocked waiting** from sending the request until receiving the result. Java can use `HttpClient.sendAsync()` returning a `CompletableFuture`; JavaScript can use `fetch()` returning a `Promise`. While waiting on the network, the program can accept other events, do other work, or process other requests.

Those are two distinct dimensions:

- **At the HTTP interaction level:** a request is paired with the response belonging to that request; many operations need the response to decide the next business step. We commonly describe this as *question–answer* or synchronous interaction in terms of result dependency.
- **At the program level:** the caller can wait via a **blocking/synchronous** call or use **non-blocking/asynchronous APIs**, callbacks, futures, promises, or an event loop.

> **Do not conclude that "HTTP is a blocking protocol".** HTTP defines request–response semantics, does not force client threads to block, and also supports multiple concurrent interactions, streaming, and asynchronous usage patterns. The phrase "HTTP is synchronous at the interaction level" here refers to the question–answer dependency **within a typical call**, not an absolute limitation of the protocol.

This lesson belongs to the **Big Picture** topic of the `INTEGRATION_HTTP_REQUEST_RESPONSE_FUNDAMENTALS` module. We use URL, method, status code, headers, body, connections, and HTTP versions to explain the request–response journey, then connect caching, redirects, content negotiation, and transport errors to synchronous/asynchronous programming.

## 2. Separating Four Frequently Mixed Questions

| Question | Layer considered | Example | What it does NOT mean… |
|---|---|---|---|
| Does the client need the request result to continue? | **Business/interaction flow** | Waiting for order check result before showing notice | That a thread must block for that entire duration |
| Does the API call block the current thread? | **Programming API** | Java `send()` blocks the thread; `sendAsync()` returns a future | That the server must process synchronously or asynchronously |
| Does the server finish the work immediately during the call? | **Server-side business processing** | `201 Created` after creating an order; `202 Accepted` when enqueuing a job | Whether the client used `await` or not |
| How many requests are transmitted at the same time? | **Protocol/connection** | HTTP/2 has multiple streams on one connection | That multiple requests are one business transaction |

All of the following cases can happen:

1. Client calls **blocking** `send()`, server processes immediately and returns `200`.
2. Client calls **non-blocking** `sendAsync()`, server still processes immediately and returns `200`.
3. Client calls **blocking** `send()` to receive `202` quickly; work still runs in the background on the server.
4. Client calls `sendAsync()` to receive `202`; afterward, it keeps querying status with other requests.

Therefore, **async in client code** and **async in server business processing** are two **independent** choices.

## 3. Reading an HTTP Call at the Interaction Level

Suppose a Java or web app reads product info from the hypothetical API `https://api.shop.example`:

```http
GET /v1/products/P-42?currency=VND HTTP/1.1
Host: api.shop.example
Accept: application/json

```

The server may return:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: private, max-age=30
ETag: "p42-v8"

{"id":"P-42","price":120000,"currency":"VND","available":3}
```

These components carry meaning independent of how the client waits:

| Component | Meaning |
|---|---|
| `GET` | Requests retrieving a resource representation; a *safe* and idempotent method per HTTP semantics |
| `/v1/products/P-42?currency=VND` | Path identifies the product and query selects the currency unit per contract |
| `Host` | Target host in HTTP/1.1 |
| `Accept: application/json` | Client wants to receive a JSON representation |
| `200 OK` | Server reports the read request succeeded per HTTP |
| `Content-Type` | Response body contains JSON |
| `Cache-Control`/`ETag` | Reuse policy and validator of the representation |
| JSON body | Business data that the application must parse/validate |

The HTTP/1.1 text examples are **abbreviated**: real transmitted messages must have a valid way to determine length and terminate the body. Over HTTP/2 and HTTP/3, equivalent semantic fields are encoded as frames/pseudo-headers rather than sending text request/status lines like the above.

**Note:** price and inventory can change between two requests. The same URL, method, and `Accept` do not force the server to return the exact same JSON every time. Stateless HTTP does not promise the server remembers that a client previously received a specific price.

## 4. Two Timelines: "Waiting for the Result" and "Blocking a Thread"

Consider a request that takes some time for the network and server to process. On the interaction axis, both programming styles have a request sent and a response returning:

```mermaid
sequenceDiagram
    autonumber
    participant A as Thread calling send()
    participant H as HTTP stack
    participant S as Server
    A->>H: send(request)
    H->>S: HTTP GET
    Note over A: Calling thread is blocked while waiting
    S-->>H: HTTP 200 + JSON
    H-->>A: Return HttpResponse
    Note over A: Run next statement
```

In the asynchronous style:

```mermaid
sequenceDiagram
    autonumber
    participant A as Initiating thread
    participant H as HTTP stack
    participant S as Server
    participant K as Completion callback
    A->>H: sendAsync(request)
    H-->>A: Return CompletableFuture immediately
    Note over A: Can do other work
    H->>S: HTTP GET
    S-->>H: HTTP 200 + JSON
    H->>K: Complete future / invoke callback
    Note over K: Process status and body
```

In both diagrams, **the server can still execute the exact same business logic and return the exact same response**. The primary difference is how the client uses execution resources while the request is in flight. Callbacks do not necessarily run on the initial thread; code must account for the threading model and update UI properly.

### Comparison Table

| Characteristic | Blocking | Non-blocking/asynchronous |
|---|---|---|
| Calling HTTP from Java code | `client.send(request, handler)` | `client.sendAsync(request, handler)` |
| Return value at call time | Method waits and returns `HttpResponse` or throws error | Returns `CompletableFuture<HttpResponse<...>>` before exchange finishes |
| Calling thread | Blocked while waiting for the call | Can continue work after initiating |
| How result is received | Line after `send()` | Callback/continuation or awaiting the future later |
| Used for | Short flows, simple sequential code, environments where waiting is acceptable | High-concurrency I/O, callback/reactive models, avoiding holding threads just to wait |
| HTTP correctness | Unchanged | Unchanged |

**Async does not inherently make the server faster.** It can help the application use threads more efficiently and organize concurrency better, yet network latency, query time, and server processing time still exist.

## 5. Java Example: `HttpClient.send()` Waits for a Response

Since Java 11, `java.net.http.HttpClient` supports sending requests synchronously or asynchronously. The snippet below uses only the standard library:

```java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;

public class BlockingProductRequest {
    public static void main(String[] args) throws Exception {
        HttpClient client = HttpClient.newBuilder()
            .connectTimeout(Duration.ofSeconds(3))
            .build();

        HttpRequest request = HttpRequest.newBuilder()
            .uri(URI.create(
                "https://api.shop.example/v1/products/P-42?currency=VND"))
            .timeout(Duration.ofSeconds(5))
            .header("Accept", "application/json")
            .GET()
            .build();

        System.out.println("1. Before sending");
        HttpResponse<String> response = client.send(
            request, HttpResponse.BodyHandlers.ofString());
        System.out.println("2. Response received: HTTP " + response.statusCode());

        if (response.statusCode() == 200) {
            System.out.println("Body: " + response.body());
        } else {
            System.out.println("Handle error per API contract");
        }
    }
}
```

In this example, the `main` execution thread waits for `send()` to finish before printing the second line. With `BodyHandlers.ofString()`, Java receives and builds the string body before returning `HttpResponse<String>` to the caller.

Distinguish:

- Server returns `404`/`503`: normally `send()` **still returns** an `HttpResponse` with the corresponding `statusCode()`.
- DNS, TLS, connection drop, timeout, or cancellation: may **throw an exception**, with no HTTP response to read.
- `request.timeout(...)` limits call execution duration at the API level, yet a timeout **does not prove** the server did not process the request.

This snippet runs with Java 11+, though the `api.shop.example` domain is reserved for illustration, **not a live API**. Real implementations must configure authorized endpoints, handle exceptions, and parse/validate the JSON schema.

## 6. Java Example: `sendAsync()` Returns a Future Without Immediately Blocking the Calling Thread

With the same URL and method, we change how the code is written:

```java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;
import java.util.concurrent.CompletableFuture;

public class AsyncProductRequest {
    public static void main(String[] args) {
        HttpClient client = HttpClient.newHttpClient();
        HttpRequest request = HttpRequest.newBuilder()
            .uri(URI.create("https://api.shop.example/v1/products/P-42"))
            .timeout(Duration.ofSeconds(5))
            .header("Accept", "application/json")
            .GET()
            .build();

        CompletableFuture<Void> completed = client
            .sendAsync(request, HttpResponse.BodyHandlers.ofString())
            .thenAccept(response -> {
                if (response.statusCode() == 200) {
                    System.out.println("JSON: " + response.body());
                } else {
                    System.out.println("HTTP " + response.statusCode());
                }
            })
            .exceptionally(error -> {
                System.err.println("Could not complete request: " + error);
                return null;
            });

        System.out.println("Can handle other work while waiting for HTTP");
        completed.join(); // Only to prevent CLI program from exiting before callback.
    }
}
```

Breakdown:

1. `sendAsync()` starts an HTTP exchange and returns a `CompletableFuture`.
2. `thenAccept(...)` runs when the future completes with a response at the API call level, **even if the HTTP status is `404`**, so the callback must still check the status.
3. `exceptionally(...)` handles the future completing exceptionally, e.g., connection loss or timeout.
4. `completed.join()` at the end **does block the `main` thread**; it is used here only to keep the CLI program alive long enough for the example. Calling `join()` right after `sendAsync()` in a flow that must be non-blocking defeats the non-blocking benefit of the design.

**When using callbacks, do not assume the callback runs on the UI thread or on the thread that initiated the request.** For GUIs, dispatch UI updates onto the proper thread per framework rules; for server apps, avoid blocking the event loop with synchronous I/O inside callbacks.

A `CompletableFuture` is also not "an already available result": it represents **a result that will become available or an error that will be recorded**. Code can combine multiple futures or register continuation work without waiting immediately.

## 7. Two Independent Requests: Sequential vs. Parallel

A page needs product details and shipping fees. If the two calls **do not depend on each other's data**, sending them sequentially can lengthen total wait time:

```mermaid
sequenceDiagram
    participant C as Sequential client
    participant P as Product API
    participant F as Shipping quote API
    C->>P: GET /products/P-42
    P-->>C: 200 + product
    C->>F: GET /shipping/quote
    F-->>C: 200 + fee
    Note over C: Only now are both results available
```

With parallel initiation:

```mermaid
sequenceDiagram
    participant C as Async client
    participant P as Product API
    participant F as Shipping quote API
    C->>P: GET /products/P-42
    C->>F: GET /shipping/quote
    F-->>C: 200 + fee
    P-->>C: 200 + product
    Note over C: Combine both responses once completed
```

For two independent I/O calls, total parallel wait time can be close to the slowest call's duration instead of adding the two durations. This is only a **potential benefit**: connections, server limits, bandwidth, connection pools, and actual load can change the outcome. If call B needs an ID generated by A, you cannot send B before receiving A.

In Java, two futures can be combined:

```java
var productFuture = client.sendAsync(
    productRequest, HttpResponse.BodyHandlers.ofString());
var shippingFuture = client.sendAsync(
    shippingRequest, HttpResponse.BodyHandlers.ofString());

var combined = productFuture.thenCombine(shippingFuture,
    (productResponse, shippingResponse) -> {
        if (productResponse.statusCode() != 200 ||
            shippingResponse.statusCode() != 200) {
            throw new IllegalStateException("One API returned an HTTP error");
        }
        return productResponse.body() + "\n" + shippingResponse.body();
    });

combined.thenAccept(System.out::println);
```

This snippet is an **illustrative fragment**, assuming `client`, `productRequest`, and `shippingRequest` already exist. It focuses on `thenCombine`, omitting end-of-chain exception handlers, concurrency limits, or data parsing. When one request fails, design degradation behavior, partial results, or full failure according to business needs.

## 8. JavaScript `fetch()` and `async/await`: Sequential Syntax, Non-Blocking UI Execution

In the browser, `fetch()` returns a `Promise<Response>`. The call below reads cleanly thanks to `await`:

```javascript
async function loadProduct() {
  const response = await fetch("/api/v1/products/P-42", {
    method: "GET",
    headers: { Accept: "application/json" }
  });

  if (!response.ok) {
    throw new Error("HTTP " + response.status);
  }

  const product = await response.json();
  return product;
}

async function showProduct() {
  const label = document.querySelector("#product-state");
  label.textContent = "Đang tải...";
  try {
    const product = await loadProduct();
    label.textContent = "Giá: " + product.price + " VND";
  } catch (error) {
    label.textContent = "Không thể tải sản phẩm";
    console.error(error);
  }
}
```

Explaining the two levels of "waiting":

- `await fetch(...)` **suspends the remainder of that async function**, without blocking the browser's entire event loop. The browser can still handle events and paint the UI.
- When `fetch`'s Promise fulfills, the client receives a `Response` object; the body may still need to be read. `await response.json()` continues waiting asynchronously to read and parse JSON.
- `fetch()` **does not automatically reject merely because of HTTP `404` or `503`**; you must check `response.ok` or `status`. Dropped connections, certain security/CORS errors, or aborted requests can cause the Promise to reject.
- `await` syntax looks like sequential code, yet its waiting mechanism differs from thread-blocking calls like Java's `send()`.

If two calls are independent, the browser can use `Promise.all(...)`:

```javascript
const [productResponse, shippingResponse] = await Promise.all([
  fetch("/api/v1/products/P-42"),
  fetch("/api/v1/shipping/quote?sku=P-42")
]);

if (!productResponse.ok || !shippingResponse.ok) {
  throw new Error("At least one request returned an HTTP error");
}
const [product, shipping] = await Promise.all([
  productResponse.json(),
  shippingResponse.json()
]);
```

This example sits inside an `async function`. `Promise.all` rejects if one Promise rejects, yet **does not automatically abort the other requests**; for HTTP status errors, `fetch` Promises still resolve and code must check statuses as shown above.

## 9. How the Server Processes: Business Synchrony Does Not Require Thread Blocking

On the server side, there are at least two ways to complete a product-read call:

**Process directly and return the result:**

```mermaid
sequenceDiagram
    participant C as Client
    participant S as Server
    participant D as Database
    C->>S: GET /products/P-42
    S->>D: Read product data
    D-->>S: Return record
    S-->>C: 200 OK + JSON
```

The server can write a controller with blocking code or use non-blocking APIs to wait on the database. Both still return `200` once data is available. **Server-side async APIs avoid holding threads idle just waiting for I/O**, yet do not change the status, JSON, or API contract observed by the client.

In Java applications, you may encounter:

| Server model | Common usage | Things to watch |
|---|---|---|
| Thread-per-request with blocking I/O | Servlet or controller calling blocking JDBC | Easy to follow per thread; must manage thread counts and resource limits |
| Async request processing | Async Servlet, `DeferredResult`, `CompletableFuture` | Decouples request lifetime from holding one thread waiting, yet must still complete the response on time |
| Reactive/non-blocking | Reactor/Netty, Spring WebFlux when using a compatible stack | Avoid blocking on the event loop; must design backpressure and error handling |
| Virtual threads (modern Java) | Blocking-style code on virtual threads | Can simplify I/O-waiting code at high concurrency, yet does not make the database or network faster |

**Asynchrony is not a tool to speed up CPU-bound work**. Heavy computation still consumes CPU; async is primarily useful when work must **wait for I/O** or when organizing multiple independent tasks. Calling blocking JDBC on an event loop expecting non-blocking code can increase latency across the entire system even if the controller is declared reactive.

## 10. Long-Running Tasks: `202 Accepted` Is Asynchrony at the Business Level

Let's switch from product lookup to **report export**. A report may take minutes. If the client needs an HTTP response within a short time, the server can accept the request, create a background job, and immediately return:

```http
POST /v1/reports HTTP/1.1
Host: api.shop.example
Content-Type: application/json
Accept: application/json

{"month":"2026-11","format":"csv"}
```

```http
HTTP/1.1 202 Accepted
Content-Type: application/json
Location: /v1/jobs/J-42
Cache-Control: no-store

{"jobId":"J-42","status":"queued"}
```

The client can query next using **a new request**:

```http
GET /v1/jobs/J-42 HTTP/1.1
Host: api.shop.example
Accept: application/json

```

```http
HTTP/1.1 200 OK
Content-Type: application/json

{"jobId":"J-42","status":"running"}
```

Later, the same endpoint can return `status=completed` along with a result URI. This is **polling**: multiple independent request–response calls used to observe a long-running task. Using `Location` and the `jobId` schema in the `202` response is a **hypothetical API contract**, not a guarantee that every `202` must contain those fields.

```mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant A as Report API
    participant Q as Queue / worker
    C->>A: POST /reports
    A->>Q: Record job J-42
    A-->>C: 202 Accepted + jobId
    Note over Q: Background processing
    C->>A: GET /jobs/J-42
    A-->>C: 200 + running
    Q-->>A: Job completed
    C->>A: GET /jobs/J-42
    A-->>C: 200 + completed and result URI
```

**`202 Accepted` only indicates the request was accepted for processing, not that the report will succeed.** The API needs to define states such as `queued`, `running`, `completed`, `failed`, expiration policies, and how to fetch results. Polling must use a reasonable interval, a time limit, and respect `Retry-After` when provided by the server.

### Two Kinds of "Async" When Encountering `202`

- A client can **block** waiting for the `202` response using Java `send()`; the server still runs the job in the background.
- A client can go **non-blocking** using `sendAsync()` to receive `202`; the server also runs the job in the background.
- After receiving `202`, both kinds of clients need a way to track job status **if the business process needs the final outcome**.

Looking solely at the Java method or solely at the HTTP status is **insufficient** to determine whether the entire workflow is synchronous or asynchronous.

## 11. Polling, Webhooks, SSE, and WebSockets: Options for Receiving Later Results

Not every long task should require the client to ask repeatedly. Several options:

| Mechanism | Who initiates sending info after job creation? | Suitable when | Considerations |
|---|---|---|---|
| **Polling** | Client sends `GET` periodically | Simple APIs, few long tasks | Result detection delay and extra requests |
| **Long polling** | Client sends request, server delays response until an update or timeout | Wanting fewer polls when events are sparse | Managing many long-lived requests, timeout limits |
| **Webhook** | Server calls a receiver-registered HTTP endpoint when an event occurs | Backend-to-backend integration | Webhook verification, retries, deduplication, event ordering |
| **Server-Sent Events (SSE)** | Server pushes events over a streaming HTTP response | One-way server → browser updates | Long-lived connections, proxy timeouts, resume, buffering, infrastructure |
| **WebSocket** | Both sides exchange messages over a WebSocket connection | Continuous two-way interaction | Long-lived connections, auth, heartbeats, scaling, delivery semantics |

SSE uses an HTTP response stream with media type `text/event-stream`; it can send multiple events inside **one streaming response**. WebSocket is a separate exchange protocol after setup via the appropriate handshake mechanism, not simply a JSON HTTP response with multiple bodies.

These options show: **HTTP is not restricted to sending a request and forcing a thread to block until receiving an entire JSON**. With streaming, clients can process body chunks before the response ends. With webhooks, each callback notification is itself a separate request–response where client/server roles may reverse.

## 12. HTTP/1.1, HTTP/2, HTTP/3, and Transport-Layer Concurrency

The HTTP version changes how messages are represented and transported, **without forcing programs to use blocking or async**.

| Version | Common transport | Consequence for concurrent requests |
|---|---|---|
| **HTTP/1.1** | Text messages over TCP, HTTPS adds TLS; connections can be reused | Many clients open multiple connections for concurrency; pipelining has limitations and is rarely used |
| **HTTP/2** | Binary frames, streams multiplexed on one TCP connection | Multiple request–responses can be in flight concurrently, each stream having its own ID |
| **HTTP/3** | QUIC over UDP with built-in TLS 1.3, multiple streams | Packet loss on one stream does not force other streams to wait for retransmission as in TCP head-of-line blocking |

**One connection is not one request**. With HTTP/2, a client may be waiting for response A while also having sent request B on the same connection; responses for the two streams can interleave. With HTTP/1.1, a library can also achieve concurrency via multiple connections.

When you use Java `sendAsync()` or JavaScript `Promise.all`, the underlying HTTP client may reuse connections, open more connections, or multiplex depending on version and policy. **Do not equate "async" with "HTTP/2"**: Java `sendAsync()` can run over HTTP/1.1 and HTTP/2; HTTP/2 can be used by a program calling blocking `send()`.

### Practical Limits of Concurrency

Do not fire unlimited requests simply because an API is async. Bottlenecks can arise from connection pools, stream limits, threads/event loops, CPU, databases, rate limits, and downstream services. Apply concurrency limits, sensible queues, backpressure, or semaphores depending on the model, while measuring latency and error rates under real load.

## 13. Caching and Redirects: One Client Operation Is Not Always One Trip to Origin

When a client calls `GET`, the browser, proxy, or CDN may already hold a cached copy. Response:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: private, max-age=30
ETag: "p42-v8"

{"id":"P-42","price":120000,"currency":"VND","available":3}
```

If the cached copy is fresh, the program-level API call may complete without sending a new request to origin. When needing revalidation, the client/cache can send:

```http
GET /v1/products/P-42?currency=VND HTTP/1.1
Host: api.shop.example
If-None-Match: "p42-v8"

```

If the matching representation still aligns, the server can return `304 Not Modified`, with no response body; the cache reuses its stored copy. `no-cache` allows storing yet requires revalidating before reuse, whereas `no-store` forbids storing. Having a cache serve data does not alter whether the programming API is blocking or non-blocking.

A redirect can also cause the library to perform **more than one HTTP request** for a single program-level call:

```http
HTTP/1.1 307 Temporary Redirect
Location: https://api.shop.example/v2/products/P-42

```

`307` and `308` preserve method/body when the client follows the redirect; `303` typically directs the client to use `GET`; `304` is not a redirect. When handling redirects with credentials or `POST`, understand whether the library automatically follows `Location`, preserves method/body, sends sensitive headers to another origin, and risks duplicate processing.

**Do not infer that the latency of a `sendAsync()` call is solely the final endpoint's processing time**: it can include DNS, connection setup, TLS, gateway, redirects, cache revalidation, and reading the response body.

## 14. Content Negotiation and Body: Receiving a Response Does Not Mean Data Processing Is Done

A request can send:

```http
GET /v1/products/P-42 HTTP/1.1
Host: api.shop.example
Accept: application/json
Accept-Language: vi
Accept-Encoding: gzip, br

```

The server can pick a localized JSON representation, optionally compress the body, and declare appropriate `Content-Type`, `Content-Language`, `Content-Encoding`, and `Vary` headers. Clients must distinguish:

- **`Accept`:** media types the client accepts in the response.
- **`Content-Type`:** media type of the body in the message currently being sent.
- **`Accept-Encoding`/`Content-Encoding`:** acceptable/applied content codings, such as compression.
- **`Vary`:** tells caches which request headers affect representation selection.

When using `fetch()`, receiving `Response` after `await fetch(...)` **does not mean the body has been parsed**; `await response.json()` is a subsequent step that can fail due to an empty body, non-JSON content, or interruption while reading. In Java, `BodyHandlers.ofString()` builds a string body per the chosen handler; using `BodyHandlers.ofInputStream()` or streaming handlers requires the app to manage reading and closing streams properly.

A `204 No Content` response has no body; `304 Not Modified` also has no body. Clients should not invoke JSON parsing for these two statuses. If the requested media type has no matching representation, `406 Not Acceptable` may be returned; if the request body uses a media type the server does not support, `415 Unsupported Media Type` may be received.

## 15. Timeouts: Waiting Asynchronously Does Not Remove Network Risks

Both blocking and async calls can encounter:

| Incident | Is there an HTTP response? | Needed handling |
|---|---|---|
| Unresolvable DNS or failed TLS handshake | Usually **no** | Handle connection/security error; do not assign a synthetic HTTP status |
| Client times out before receiving response | Possibly **no** | Uncertain how far the server processed the request |
| Server returns `404` or `409` | **Yes** | Read status and business error schema |
| Server/gateway returns `503` | **Yes** | Temporarily unavailable; evaluate retry policy |
| Gateway returns `504 Gateway Timeout` | **Yes** | Gateway timed out waiting for upstream; upstream business state may be ambiguous |
| Body truncated while reading | Headers may have arrived, yet body is incomplete | Handle read/parse error; do not treat partial data as valid |

**A client-side timeout is not an HTTP status code.** Java may throw an exception and a JavaScript Promise may reject; in that case no `Response`/`HttpResponse` necessarily exists. Canceling a request in a library also does not guarantee the operation on the server was canceled.

### Canceling a Wait in JavaScript with `AbortController`

```javascript
async function loadProductWithTimeout() {
  const controller = new AbortController();
  const timeoutId = setTimeout(() => controller.abort(), 5000);
  try {
    const response = await fetch("/api/v1/products/P-42", {
      signal: controller.signal,
      headers: { Accept: "application/json" }
    });
    if (!response.ok) throw new Error("HTTP " + response.status);
    return await response.json();
  } finally {
    clearTimeout(timeoutId);
  }
}
```

The example above uses a 5-second timer to call `controller.abort()` if the operation has not finished, and clears the timer in `finally`. In supported environments, `AbortSignal.timeout(5000)` is also a concise option. This is a client-side wait limit, **not an HTTP status**; aborting or giving up waiting does not prove the server has not modified data.

## 16. Retries and Idempotency: Async Does Not Make POST Safer

Suppose a customer buys two notebooks:

```http
POST /v1/orders HTTP/1.1
Host: api.shop.example
Content-Type: application/json
Accept: application/json
Idempotency-Key: order-intent-501

{"sku":"P-42","quantity":2}
```

The server created order `O-501`, but the `201 Created` response was lost:

```mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant S as Order API
    C->>S: POST /v1/orders + Idempotency-Key
    Note over S: Recorded order O-501
    S--xC: 201 response lost
    Note over C: Future fails / await throws / send times out
    C->>S: Query status by ID/key if API supports it
    S-->>C: Return existing result
```

What **does not change** whether the client uses blocking calls, futures, or Promises: it **cannot be sure** whether the request executed solely from not receiving a response. Resending `POST` can create two orders if the server lacks deduplication.

Principles:

1. `GET`, `HEAD`, `PUT`, and `DELETE` have idempotent semantics at the HTTP method level; `POST` and `PATCH` **are not guaranteed idempotent by default**.
2. `Idempotency-Key` in the example is an **API-contract** convention. It is effective only when the server actually stores/matches the key and payload, defining scope and expiration.
3. For state-changing operations, prefer **status lookup** or a safe retry policy published by the server.
4. When retrying, cap attempts, use backoff/jitter, and respect `Retry-After` if applicable to avoid overloading.
5. Never reuse the same idempotency key for **two different ordering intents**.

Async helps organize work while waiting; it **does not inherently provide exactly-once semantics** for ordering, payments, or reservations.

## 17. Tracing the Journey with Developer Tools, curl, and Logs

### Browser Inspection

In Developer Tools → **Network**, open the product page and check:

1. **Request URL/Method:** were `GET /v1/products/P-42` or `POST /v1/orders` actually sent?
2. **Timing:** connection wait, request send, response wait, content download; are there cache hits or unusually slow requests?
3. **Status:** `200`/`201`/`202` or `4xx/5xx`; did the connection drop before a status arrived?
4. **Headers:** `Accept`, `Content-Type`, `Cache-Control`, `Location`, `ETag`, `Vary`, `Retry-After`.
5. **Payload/Response:** do the sent body and received body match the schema?
6. **Waterfall:** are two requests waiting on each other due to sequential code or actually running concurrently?

Inspecting the waterfall alone **is insufficient to prove** whether the server uses blocking threads or reactive code: those choices sit inside the server. Server-side logs/metrics/tracing are needed for analysis.

### Inspection with curl

Commands are illustrative only; `api.shop.example` is not a live API:

```bash
curl -i 'https://api.shop.example/v1/products/P-42' \
  -H 'Accept: application/json'
```

`-i` shows response status, headers, and body. To inspect connections and timing:

```bash
curl -v 'https://api.shop.example/v1/products/P-42'
```

`-v` can display TLS details, HTTP version, and headers. When using real tokens/cookies, **mask secrets** before sharing output.

For background jobs:

```bash
curl -i 'https://api.shop.example/v1/jobs/J-42' \
  -H 'Accept: application/json'
```

Compare the job `status` inside the **JSON body** with the HTTP `status code`. A `GET /jobs/J-42` request can return HTTP `200` while the body says `"status":"running"`. The HTTP request succeeded; the business job **has not finished**.

### Logging and Tracing in Async Applications

A single user request can spawn many sub-requests. Use request IDs/trace context (e.g., `traceparent` per your ecosystem) to correlate initiating, sending, receiving responses, and callback handling events. When code executes across threads or callbacks, `ThreadLocal`-based logging context does not always propagate automatically: proper context propagation is needed.

Never write raw Bearer tokens, cookies, passwords, or payment data into logs. When measuring latency, break out queue time, connection/TLS, upstream wait, body reading, and application processing to find the true bottleneck.

## 18. Choosing a Model by Requirement, Not Just the Word "Async"

| Need | Implementation approach to consider | Explanation |
|---|---|---|
| CLI tool calling one API and printing output | Blocking `send()` may suffice | Easy to read, low concurrency |
| Backend needing to call multiple independent services | `sendAsync()`, future composition, or suitable non-blocking model | Can reduce sequential wait time and idle waiting threads |
| Frontend must not freeze UI during API calls | `fetch()` + `async/await` | Waits asynchronously inside handler, keeping other events responsive |
| Server returning quickly for heavy/long tasks | `202 Accepted` + job ID + polling/webhook | Decouples task lifetime from a single HTTP request |
| Continuous progress updates from server | SSE or streaming; WebSocket if two-way needed | Account for connection duration and infrastructure |
| API with writes that must not duplicate | Server-side deduplication and result verification | Cannot be solved merely by switching to async |
| High-load system | Concurrency limits, timeouts, backpressure, load testing | Async does not grant infinite resources |

A sound engineering choice must answer **who waits for the result**, **which thread is waiting**, **whether the server completed the business action or merely accepted it**, and **what happens if the response is lost**.

## 19. Scenario Exercises with Suggested Answers

### Exercise 1 — Java Blocking or Synchronous Interaction?

Java calls `HttpClient.sendAsync()` and registers `thenAccept(...)` to update an internal cache upon receiving `200`. Is HTTP still request–response?

**Hint:** Yes. The HTTP exchange still consists of a request and response; the difference is that the calling thread does not wait via `send()`. The callback processes the result once the future completes.

### Exercise 2 — Putting `join()` Right After `sendAsync()`

A developer writes `client.sendAsync(...).join()` inside a function handling thousands of concurrent requests and says "it's completely async".

**Hint:** Not really. `sendAsync()` returns a future, yet `join()` blocks the calling thread until the future completes. Consider continuation/composition or an appropriate waiting model.

### Exercise 3 — Does `await` Freeze the Browser?

A handler calls `await fetch(...)` to load a product. Can the browser continue accepting clicks and rendering while waiting?

**Hint:** Yes, provided no heavy synchronous CPU work occupies the event loop. `await` pauses the remainder of the async function, not the entire browser.

### Exercise 4 — `202 Accepted`

A client using Java `send()` receives `202` and `jobId=J-42`. Is the report ready to download?

**Hint:** Not necessarily. `202` only says the server accepted processing; you must query status or receive a callback per contract. Using a blocking client API does not make a background job synchronous.

### Exercise 5 — Two Parallel Calls

A client needs product price and shipping fee. If the fee depends on weight that is only in the product response, can both requests be sent simultaneously?

**Hint:** You cannot send the shipping-fee calculation request **with accurate data** before knowing the weight, unless the client already has reliable info from another source. Account for business dependencies, not just `Promise.all`.

### Exercise 6 — Is There an HTTP Response?

A `sendAsync()` call completes exceptionally due to an invalid TLS certificate. Can the program handle `statusCode()==500`?

**Hint:** No, because no HTTP response may have been formed. Handle the TLS/connection exception. `500` exists only when the server sent an HTTP response with that status.

### Exercise 7 — `fetch()` and `404`

The browser uses `fetch()` and the server returns `404 Not Found`. Does the Promise reject by default on `404`?

**Hint:** No. `fetch()` normally resolves to a `Response` whenever an HTTP response is received. Code must check `response.ok` or `response.status`.

### Exercise 8 — Lost Response on Order Creation

A client uses `sendAsync()` to create an order; the server recorded the order, yet the `201` response was lost. Would switching to `send()` eliminate duplicate-order risk?

**Hint:** No. Blocking or non-blocking does not change the ambiguity of a lost response. There must be status lookup or idempotency on the server.

### Exercise 9 — Multiplexing

Two HTTP/2 requests run concurrently on the same TCP connection. Does that mean the two requests are one business transaction or one response?

**Hint:** No. They are separate streams/request–responses. HTTP/2 multiplexing belongs to the message transport layer and does not create a transaction.

### Exercise 10 — Caching and `304`

The app receives cached data after an `If-None-Match` check, while origin returned `304` with no body. Should the client try to parse JSON from the `304` body?

**Hint:** No. `304` revalidates the existing cached copy and carries no new body. The browser/HTTP cache can handle this layer before returning the representation to the app.

## 20. Checklist Before Choosing Blocking, Non-Blocking, or Background Jobs

1. **Identify result-dependent steps:** does the user need the response immediately or can they receive a job ID to check later?
2. **Identify threads and event loops:** does the current call block a thread? Are `join()`, blocking JDBC, or heavy CPU work called where non-blocking is required?
3. **Analyze concurrency:** which APIs are independent to call in parallel, and which must execute sequentially?
4. **Read the HTTP contract:** are method, URL, `Accept`/`Content-Type`, status, body, and error codes handled properly?
5. **Check long/streaming responses:** does the body arrive at once, in chunks, or as an event stream? Are memory and time bounded?
6. **Pick suitable protocol/connections:** how do HTTP/1.1–3 affect multiplexing, pooling, and timeouts without dictating the programming model?
7. **Handle caching/redirects:** can responses come from cache or traverse multiple URLs; are credentials and method/body protected on redirect?
8. **Separate HTTP errors and transport errors:** is there a `4xx/5xx` status or completely no response?
9. **Design safe retries:** does order-creation `POST` have a deduplication key, status lookup, and retry cap?
10. **Ensure observability:** are trace/request IDs, timings, concurrency limits, and secret-masked logs in place?

**Key takeaway:** HTTP request–response describes **the relationship between a request message and a response message**, whereas blocking/non-blocking describes **how a program organizes waiting for and processing results**. Java `sendAsync()`, JavaScript `fetch()`, or HTTP/2 multiplexing do not turn a business action into a background job. Conversely, HTTP `202 Accepted` can decouple long work from request wait time regardless of whether the client uses `send()` or `sendAsync()`. Understanding these layers clearly helps you build HTTP integrations with reasonable latency, efficient resource usage, accurate status/header/body reading, and safety across caching, redirects, timeouts, and retries.
