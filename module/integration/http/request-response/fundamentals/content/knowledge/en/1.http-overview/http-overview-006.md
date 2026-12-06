# From User Action to Network Request and Returned Result

## 1. The Big Picture: What Actually Happens When a User Clicks a Button?

A customer opens a product page, sees the price of notebook `P-42`, and clicks **Order 2 notebooks**. On the UI, those are two very short interactions. Behind the scenes, there may be a whole chain of work:

1. The browser or app receives the user action.
2. UI code decides **whether a network call is needed** and prepares the data.
3. The HTTP client determines the URL, method, headers, and body; connects to the right server or reuses a connection.
4. The request travels across the network, possibly through a CDN, proxy, or API gateway, to the responsible server.
5. The server authenticates, validates input, executes business logic, and generates a response.
6. The HTTP client receives status, headers, and body; UI code interprets the outcome and displays success, error, or a waiting state.

This is the core journey of the **INTEGRATION_HTTP_REQUEST_RESPONSE_FUNDAMENTALS** module: understanding client–server communication from URL to method, status code, headers, body, protocol versions, connections, caching, redirects, content negotiation, and transport errors.

**Distinguish immediately:** a user action **does not guarantee an HTTP request occurs**. A button might only open a client-side menu; data might be served from memory or cache; another action might generate multiple requests; and an HTTP request might fire automatically without direct action, such as loading images or periodic refreshes.

In this lesson, we follow a hypothetical scenario:

| Component | Value |
|---|---|
| Website opened by user | `https://shop.example` |
| Product read API | `GET /api/v1/products/P-42` |
| Order creation API | `POST /api/v1/orders` |
| Product | Notebook `P-42`, displayed price 120,000 VND/unit |
| Quantity to order | `2` |
| Hypothetical success result | Order `O-501`, status `pending_payment` |

The `.example` domain and all data are purely illustrative, **not a real API**. The JavaScript example calls use relative paths on the same origin `https://shop.example` to focus on the HTTP flow.

## 2. Diagram of the Entire Journey

```mermaid
sequenceDiagram
    autonumber
    actor U as User
    participant UI as Browser UI
    participant H as HTTP client / cache
    participant G as Gateway / reverse proxy
    participant P as Product service
    participant O as Order service
    U->>UI: Open P-42 page
    UI->>H: fetch GET /api/v1/products/P-42
    alt Cache is fresh enough
        H-->>UI: Return stored representation
    else Need network call
        H->>G: HTTP GET
        G->>P: Route request
        P-->>G: 200 OK + product JSON
        G-->>H: Response
        H-->>UI: Status, headers, body
    end
    UI-->>U: Display name, price, quantity
    U->>UI: Click Order 2 notebooks
    UI->>UI: Validate input and switch to sending state
    UI->>H: fetch POST /api/v1/orders + JSON
    H->>G: HTTP POST
    G->>O: Route and validate request
    O-->>G: 201 Created + order data
    G-->>H: Response
    H-->>UI: Status, headers, body
    UI-->>U: Show O-501 pending payment
```

The diagram uses HTTP in a request–response exchange. In reality, DNS, connection, TLS, permission checks, database access, and cache handling may occur across different layers or machines. Each call has its own lifecycle; a successful `GET` **does not promise** the subsequent `POST` will succeed.

## 3. Stage 1 — A UI Event Turns into Intent

On the web, an action can be handled in three common ways:

| UI action | Typical mechanism | What learners should watch for |
|---|---|---|
| Clicking a link `<a href="/products/P-42">` | Browser navigates and may load a new document. | Browser manages navigation, caching, redirects, and sub-resources. |
| Submitting an HTML `<form>` | Browser can issue a `GET` or `POST` request per `method`/`action`. | Body type is usually form encoding or multipart per `enctype`. |
| Clicking a JavaScript-handled button | Event handler calls `fetch`/XMLHttpRequest or an HTTP library. | App manages loading, errors, JSON parsing, and UI updates itself. |

In an SPA-style UI, a button might be handled as follows:

```javascript
const button = document.querySelector("#reload-product");

button.addEventListener("click", async () => {
  const response = await fetch("/api/v1/products/P-42", {
    headers: { Accept: "application/json" }
  });
  console.log(response.status);
});
```

This is a simple example: user clicks → browser fires `click` event → callback calls `fetch` → browser prepares the HTTP call. `fetch` returns a **Promise**; `await` waits asynchronously for the call's outcome, which does not mean JavaScript freezes the entire browser until the response arrives.

In a real application, a handler should set loading state, handle HTTP errors, network errors, request cancellation, and ensure it does not overwrite UI that has already been superseded by a newer action. A later section will build a more complete handler.

### When Does a Click Not Create a Request?

- Data is already in application state and does not need reloading.
- A service worker or HTTP cache provides a matching response without hitting origin.
- The user clicks a component that only updates client-side presentation.
- Input validation rejects sending, e.g., quantity is 0.

Therefore, when debugging, inspect the **event handler and Network panel** rather than assuming a request happens just because the UI has a button.

## 4. Stage 2 — Client Builds URL, Method, Headers, and Body

When loading product `P-42`, the client needs to answer: "Which resource am I calling and what do I want to do with it?"

### URL Identifies the Destination

Example full URL:

```text
https://shop.example/api/v1/products/P-42?currency=VND
```

| Component | Value | Role |
|---|---|---|
| Scheme | `https` | Uses HTTP over a secure connection. |
| Host | `shop.example` | Target domain name. |
| Port | Implicit `443` | Default HTTPS port if URL omits port. |
| Path | `/api/v1/products/P-42` | Selects the API resource or endpoint. |
| Query | `currency=VND` | Parameter defined by the API contract. |

Fragments like `#reviews` are handled on the client side and **not sent in the HTTP request**. Avoid putting tokens, passwords, or sensitive data in the query because URLs can enter browser history, gateway logs, and monitoring tools.

### HTTP/1.1 Request Form for Learners to Read

```http
GET /api/v1/products/P-42?currency=VND HTTP/1.1
Host: shop.example
Accept: application/json
Accept-Language: vi

```

In this HTTP/1.1 message format:

- **Request line:** `GET` is the method; followed by the request target and HTTP version.
- **Headers:** `Host` specifies the target host; `Accept` is the desired representation type; `Accept-Language` is the preferred language.
- **Blank line:** separates the headers from the body. This `GET` request **has no body**.

Some libraries add headers automatically; examples in this documentation omit transport framing details. HTTP/2 and HTTP/3 do not send text request lines like the one above, yet **the semantics of the corresponding method, target, and headers remain the same**.

### Difference Between Read Requests and Write Requests

| Call | Goal | Body | Key properties |
|---|---|---|---|
| `GET /api/v1/products/P-42` | Read product representation. | Usually none. | Safe, idempotent per HTTP semantics. |
| `POST /api/v1/orders` | Request processing and order creation. | Usually order JSON. | Not guaranteed idempotent by default. |

`GET` has *safe* semantics: the client is not requesting a business state change; logging and analytics may still happen. *Idempotent* means repeating the same request has an intended effect equivalent to sending it once. It does not guarantee `GET` returns the exact same data every time, as price or inventory can change.

## 5. Stage 3 — From URL to Connection and Packets

Once the app has described the request, the browser/HTTP client must deliver it somewhere capable of handling it. General sequence:

```mermaid
flowchart TD
    A[Receive HTTPS URL] --> B[Check cache and reuse potential of existing connections]
    B --> C{New connection needed?}
    C -- Yes --> D[Resolve domain name if needed]
    D --> E[Establish connection and TLS / QUIC security]
    C -- No --> F[Prepare to send request]
    E --> F
    F --> G[Transmit request]
    G --> H[Receive response or error]
```

Steps do not necessarily occur exactly once or follow a single path. The browser might already have a DNS record, an existing connection, a proxy, or a cached response. With HTTP/3, QUIC setup differs from TCP; the sequence above only shows **logical decisions**, not a fixed packet capture trace.

| Component | Purpose | If an error occurs |
|---|---|---|
| DNS | Resolves domain name to an address for connecting when needed. | Resolution error; likely no HTTP response yet. |
| TCP | Provides a reliable byte stream for common HTTP/1.1 and HTTP/2. | Cannot open connection or connection drops. |
| TLS | Encrypts and authenticates HTTPS connections per configuration. | Certificate or handshake error; no HTTP response yet. |
| QUIC | Transport for HTTP/3 over UDP, integrating TLS 1.3 and multiple streams. | Setup errors or connection drops may occur. |
| HTTP | Carries request/response semantics over the chosen channel. | May receive HTTP `4xx/5xx`, or receive no response at all. |

**HTTPS is not an HTTP version.** HTTP/1.1 can use TLS; HTTP/2 on the web typically uses TLS; HTTP/3 uses QUIC with built-in TLS 1.3. HTTPS protects data in transit over encrypted hops, yet the server must still authenticate users and authorize access.

### Must Every Request Open a New Connection?

No. HTTP/1.1 allows keeping connections alive for reuse; HTTP/2 uses binary frames and multiplexes multiple streams over a single TCP connection; HTTP/3 multiplexes streams over QUIC, reducing cross-stream blocking on packet loss. Two requests sharing a connection remain **two separate HTTP interactions and two separate business decisions**.

## 6. Stage 4 — Proxy, Gateway, and Server Receive the Request

A request from the browser may pass through multiple layers:

```mermaid
flowchart LR
    C[Browser] --> G[CDN / Reverse proxy]
    G --> A[API Gateway]
    A --> P[Product service]
    A --> O[Order service]
    P --> D[(Product data)]
    O --> E[(Order data)]
```

In the example, `/api/v1/products/...` is routed by the gateway to the product service, while `/api/v1/orders` is routed to the order service. The gateway may attach a request ID or forward trace context, perform preliminary auth, rate limit, and route by API version.

The server typically executes these steps:

1. Identify the supported endpoint and method.
2. Authenticate identity and check permissions for the target resource.
3. Validate query, headers, body, schema, and data constraints.
4. Execute business logic, possibly calling a database or other services.
5. Choose the status code, response headers, and representation, and send the response back to the client.

**HTTP does not decide pricing or inventory logic.** It only provides the communication language. Which price the server returns, how much can be ordered, and whether an order is created are all decided by the contract and business rules.

### A Server Can Be a Client of Another Server

When the Order service calls the Inventory service to check and reserve stock, the Order service is the **server for the order-creation request from the gateway**, and simultaneously the **client to the Inventory service**. Each sub-call has its own timeout, status, and failure modes. Total wait time can grow because of this dependency chain.

## 7. Stage 5 — GET Response Is Created and Returned

Suppose the product service returns a JSON representation:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: private, max-age=30
ETag: "p42-v3"
Vary: Accept-Language

{"id":"P-42","name":"Notebook A5","price":120000,"currency":"VND","available":3}
```

Read the response top to bottom:

| Component | What the client learns |
|---|---|
| `200 OK` | Server reports the read request succeeded per HTTP semantics. |
| `Content-Type: application/json` | Body is JSON; client can parse per API schema. |
| `Cache-Control: private, max-age=30` | Private caches may reuse the response during its appropriate freshness window. |
| `ETag: "p42-v3"` | Validator to revalidate the stored representation. |
| `Vary: Accept-Language` | Caches must check requested language when selecting cached copies. |
| `price`, `available` | Business data sent in the JSON response at the time of this representation. |

The response may pass through the gateway before reaching the browser. The browser may decompress the body if `Content-Encoding` is used and supported by the HTTP stack. **HTTP status does not guarantee the JSON matches the schema the app expects**: the client must still validate critical fields before using them.

The response body is a representation of the product **resource**. The resource is the concept "product P-42"; JSON is only one representation of it, which can change over time. Thus `available: 3` is data for display, **not a commitment holding three items** for the person who just opened the page.

## 8. Stage 6 — UI Code Turns the Response into Display State

In a web app, network calls are usually wired to UI states:

```mermaid
stateDiagram-v2
    [*] --> Idle
    Idle --> Loading: User opens / reloads
    Loading --> Success: Valid response + parse succeeded
    Loading --> Empty: No data per contract
    Loading --> Error: HTTP error / network error / bad data
    Success --> Loading: User refreshes
    Error --> Loading: Retry
    Empty --> Loading: Retry
```

JavaScript example using the Fetch API:

```javascript
async function loadProduct(productId) {
  const url = "/api/v1/products/" + encodeURIComponent(productId);
  const response = await fetch(url, {
    method: "GET",
    headers: { Accept: "application/json" }
  });

  // fetch() still returns a Response if the server replies with HTTP 404 or 503.
  if (!response.ok) {
    throw new Error("HTTP " + response.status);
  }

  const mediaType = response.headers.get("Content-Type") || "";
  if (!mediaType.toLowerCase().includes("application/json")) {
    throw new Error("Response is not JSON per contract");
  }

  const product = await response.json();
  if (typeof product.price !== "number" ||
      typeof product.available !== "number") {
    throw new Error("Product data missing valid fields");
  }
  return product;
}
```

The function returns data; the UI layer can use the result to update the DOM or framework state:

```javascript
async function showProduct() {
  const status = document.querySelector("#product-status");
  status.textContent = "Đang tải sản phẩm...";

  try {
    const product = await loadProduct("P-42");
    status.textContent =
      product.price.toLocaleString("vi-VN") + " VND, còn " +
      product.available + " sản phẩm";
  } catch (error) {
    status.textContent = "Không tải được sản phẩm. Hãy thử lại.";
    console.error(error);
  }
}
```

Key point: `fetch` only **succeeds on the network and receives a response** when its Promise resolves. For statuses `404` or `503`, `fetch`'s Promise usually **does not automatically reject**; you must check `response.ok` or `response.status`. Conversely, DNS/TLS/connection errors can cause `fetch` to reject before any Response exists. Reading or parsing the body can also fail independently.

If HTML needs to display server-sent text, prefer DOM APIs like `textContent` for untrusted data and avoid directly concatenating unsanitized strings into `innerHTML`.

## 9. Stage 7 — Clicking "Order": Validating Input and Creating POST

After the user sees the price and selects quantity `2`, the UI layer must validate the action and issue a **state-changing** request. Illustrative HTTP/1.1 request:

```http
POST /api/v1/orders HTTP/1.1
Host: shop.example
Content-Type: application/json
Accept: application/json
Idempotency-Key: checkout-P42-intent-501

{"sku":"P-42","quantity":2}
```

Here:

- `POST` expresses a request for the orders endpoint to process the payload; order creation is the business operation per the API contract.
- `Content-Type: application/json` describes the **outgoing request body**, while `Accept: application/json` says the client wants to **receive JSON**.
- The body contains item SKU and quantity; the final authoritative price must be determined and verified by the **server**.
- `Idempotency-Key` is a header per the **hypothetical API convention**, helping the server recognize the same intent when resending is required. It only works if the server **actually implements** deduplication and result storage.

The UI can prevent rapid repeated clicks by disabling the button while sending, yet disabling the button **is not enough to guarantee** avoiding two orders: the client could refresh, run on multiple devices, or lose the response. Deduplication must be enforced at the server per the business contract.

### What Can the Server Return When Processing POST?

A hypothetical success response:

```http
HTTP/1.1 201 Created
Content-Type: application/json
Location: /api/v1/orders/O-501
Cache-Control: no-store

{"id":"O-501","status":"pending_payment","quantity":2,"total":240000,"currency":"VND"}
```

**`201 Created`** reports that the order resource was created. **`Location`** provides the URI of the order. The body contains status **`pending_payment`**, meaning the order is awaiting payment — **do not display "Payment successful"** merely because `201` was received.

If the order is queued for background processing, another API might return `202 Accepted` with a job ID for the client to look up later. `202` confirms acceptance, **not completion**. If inventory is insufficient, the hypothetical API may return `409 Conflict` with information on how many items remain.

## 10. Catching Errors in the Right Place in the UI When Creating an Order

An order-creation handler must distinguish: **input errors**, **HTTP errors with a received response**, **body read/parse errors**, and **transport errors with no response**.

```javascript
async function placeOrder(quantity, idempotencyKey) {
  if (!Number.isInteger(quantity) || quantity <= 0) {
    throw new Error("Invalid quantity");
  }

  const response = await fetch("/api/v1/orders", {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
      Accept: "application/json",
      "Idempotency-Key": idempotencyKey
    },
    body: JSON.stringify({ sku: "P-42", quantity })
  });

  if (response.status === 409) {
    throw new Error("Insufficient stock or state changed");
  }
  if (response.status === 429) {
    throw new Error("Rate limit exceeded; please try again later");
  }
  if (!response.ok) {
    throw new Error("Server returned HTTP " + response.status);
  }
  if (response.status !== 201) {
    throw new Error("Result differs from expected order-creation contract");
  }

  const order = await response.json();
  if (!order || typeof order.id !== "string") {
    throw new Error("Missing order ID in response");
  }
  return order;
}

// Generate a new key for ONE ordering intent.
// If needing to resend this exact intent, reuse the key per the API contract.
const intentKey = "checkout-" + crypto.randomUUID();
```

The example function describes an **API that returns `201` when order creation finishes**. For APIs using `202`, replace the logic with job tracking. Real-world code must also check timeouts, permissions, CSRF/session, button states, detailed error info, and handling tasks with uncertain outcomes. Never reuse the same key for two distinct purchase intents.

### Mapping Responses to UI Handling

| Scenario | What the HTTP client observes | What should the UI do? |
|---|---|---|
| `200 OK` on `GET` | Valid product JSON | Display price/stock |
| `201 Created` on `POST` | Order ID and status | Display "Order created", save ID for tracking |
| `202 Accepted` | Job accepted, not yet complete | Display "Processing", track progress |
| `204 No Content` | Success, no body | Do not call `response.json()` on an empty body |
| `400` / `422` | Invalid request | Display fields to fix per contract |
| `401` / `403` | Missing valid auth / lacking permission | Prompt login or show access denied |
| `404` | Resource not found | Display not found; optionally return to list |
| `409 Conflict` | State conflict, e.g., out of stock | Reload inventory, suggest choosing a new quantity |
| `429 Too Many Requests` | Rate limit | Pause, consider `Retry-After` |
| `500` / `502` / `503` / `504` | Server or gateway error | Report disruption; retry per safe rules |
| No response received | DNS, TLS, connection drop, timeout | Do not assume the server did not process `POST` |

## 11. Caching: Requests Are Created but Might Not Reach the Server

When the user reopens a product, the browser/cache can return a stored representation if policy permits. Example response:

```http
Cache-Control: private, max-age=30
ETag: "p42-v3"
```

When needing to revalidate the representation, the cache/client can send:

```http
GET /api/v1/products/P-42?currency=VND HTTP/1.1
Host: shop.example
If-None-Match: "p42-v3"

```

If the selected representation has not changed, the server may return:

```http
HTTP/1.1 304 Not Modified
ETag: "p42-v3"
Cache-Control: private, max-age=30

```

**`304` has no response body**. The cache reuses the stored content. During normal `fetch` calls, the browser can handle HTTP-layer cache revalidation and deliver a response using the stored representation to the app; do not assume JavaScript code will always directly receive `304`.

- `no-store` directs caches not to store the request/response per directive.
- `no-cache` **allows storing** but requires revalidation before reuse.
- `private` allows private caches to store, disallowing shared caches from storing that response.
- Order data and personal information require appropriate protective cache policies.

Even when a page displays `available: 3` from a fresh cache, inventory data **may already have changed on the server**. Therefore, order-creation `POST` must re-verify.

## 12. Redirects and Content Negotiation Change What the Client Sees

### Redirects: One Action Can Generate Extra Requests

Suppose the server announces the product endpoint moved:

```http
HTTP/1.1 307 Temporary Redirect
Location: https://shop.example/api/v2/products/P-42

```

With `307` and `308`, when following a redirect, the client preserves method and body; `303 See Other` typically directs the client to read another resource with `GET`; with `301`/`302`, some clients may change `POST` to `GET` due to historical behavior. `304 Not Modified` is not a redirect.

Browser `fetch` by default may **automatically follow redirects**, so the response the app code eventually receives may come from the final destination URL. You can inspect `response.redirected` and `response.url`, yet sensitive redirect control—especially with tokens and `POST`—must be designed upfront at the client/gateway layer. Never send credentials to an untrusted origin.

### Content Negotiation: Same URI Can Return Multiple Representations

Request:

```http
GET /api/v1/products/P-42 HTTP/1.1
Host: shop.example
Accept: application/json
Accept-Language: vi
Accept-Encoding: gzip, br

```

The server can choose JSON, localized content, and a compressed body. `Content-Type` describes the media type actually returned; `Content-Language` describes the language; `Content-Encoding` describes the content coding applied. If the representation depends on request headers, `Vary` helps caches distinguish variants.

Distinguish negotiation errors: `406 Not Acceptable` typically relates to the response type the client accepts, while `415 Unsupported Media Type` relates to a **request body** type the server does not support. Do not assume a body is JSON merely because the URL contains `/api/`.

## 13. When the Network Fails Mid-Order: Status May Remain Unclear

This is a situation that cannot be handled merely by seeing the word "timeout":

```mermaid
sequenceDiagram
    autonumber
    actor U as User
    participant C as App
    participant S as Order server
    U->>C: Click Place order
    C->>S: POST /api/v1/orders + Idempotency-Key
    Note over S: Recorded order O-501 successfully
    S--xC: 201 response lost on network
    Note over C: Timeout, unsure whether order was created
    C-->>U: Status unknown, needs verification
    C->>S: Query status by request ID/key if API supports it
    S-->>C: Confirm order O-501 already exists
    C-->>U: Show created order, do not create second order
```

Notes:

1. **A client-side timeout is not an HTTP status code.** If there is no response, the client receives no status to read.
2. **`504 Gateway Timeout` differs from a client-side timeout:** `504` is a response the gateway actually generated and sent; upstream may still have processed part or all of the request.
3. **Retrying `GET`** can usually rely on idempotent semantics; **retrying `POST`** requires knowing the deduplication contract or checking status first.
4. With `Idempotency-Key`, the server must define scope, validity period, payload matching, and handling of duplicate requests. Having the client add a header the server ignores **does not make `POST` safe**.
5. If retries are permitted, cap attempts, use exponential backoff with jitter, and respect `Retry-After` when appropriate.

Aborting a request in the browser (e.g., `AbortController.abort()`) also **does not prove the server aborted the business operation**. The request may have reached the server and completed before the client stopped waiting.

## 14. Observing with Developer Tools: Verifying Each Stage

In Chrome/Edge/Firefox, the **Network** tab helps track requests when opening pages and clicking buttons. Label names or display layouts may vary across browsers/versions, yet a useful workflow is:

1. Open Developer Tools → **Network**, keep the tab open, and reload the page.
2. Filter **Fetch/XHR** to focus on APIs; note that requests loading HTML, CSS, JS, and images are also HTTP.
3. Click the `GET` request and inspect **Headers**: URL, method, status, response headers; check query and `Accept`.
4. View **Preview/Response**: does the actual JSON contain `price`, `available`, and contract fields?
5. Open **Timing** to compare waiting, sending, receiving, and results served from cache or service worker if any.
6. Click **Order** and inspect the `POST` request: request payload, `Content-Type`, and `201`/`409`/`5xx` response.
7. If you see a redirect, inspect the request chain or final URL; if you see a cache hit, check the cache source and cache headers.
8. If the request fails without a status, inspect errors in Console/Network and correlate backend logs using request ID/trace ID.

| Tool symptom | Investigation hint |
|---|---|
| No request appears after clicking | Did the event handler run, did the client skip the call, or did it use cached data? |
| Request reports `404` | Check path, query, environment, and server routes. |
| `POST` request reports `415` | Check `Content-Type` and actual body sent. |
| Server returns `200` but UI errors | Check JSON parsing, schema, null values, unexpected data. |
| Request shows `307` or a different URL | Check `Location`, redirect policy, and method/body. |
| CORS error | Check origin, preflight, and CORS response headers; do not equate with authorization. |
| `(failed)`, TLS error, or timeout | Check connectivity, certificates, DNS, gateway, logs, and whether the request reached the server. |

**CORS** is a browser security policy governing when JavaScript can read responses from another origin. In this example, the UI uses same-origin API paths, so the normal flow does not need cross-origin CORS. If UI `https://shop.example` calls `https://api.shop.example`, that is **cross-origin**; the browser may send an `OPTIONS` preflight, for example before sending `POST` with `Content-Type: application/json`. A successful preflight or CORS allowance **does not replace** authentication, authorization, and CSRF protection for operations that need them.

## 15. Practice Without a UI: Reproducing Steps with curl

The commands use a hypothetical documentation host; replace with a valid test API if running for real.

### Read Product and Observe Headers

```bash
curl -i 'https://shop.example/api/v1/products/P-42?currency=VND' \
  -H 'Accept: application/json' \
  -H 'Accept-Language: vi'
```

`-i` shows response headers and body, helping verify status, `Content-Type`, ETag, and cache policy.

### Send Order Creation Request

```bash
curl -i 'https://shop.example/api/v1/orders' \
  -H 'Content-Type: application/json' \
  -H 'Accept: application/json' \
  -H 'Idempotency-Key: checkout-demo-P42-501' \
  --data '{"sku":"P-42","quantity":2}'
```

`curl --data` uses `POST` by default. Real APIs may require authentication, cookies/sessions, or custom headers; do not send order-creation requests to production without understanding the impact.

### View Connection and Timing

```bash
curl -v 'https://shop.example/api/v1/products/P-42'
```

`-v` shows request/response and connection details; redact tokens, cookies, and sensitive info before sharing output. Some tools use `000` to indicate no HTTP code was received; that is **not an HTTP status**.

### Revalidate Cache with ETag

```bash
curl -i 'https://shop.example/api/v1/products/P-42?currency=VND' \
  -H 'If-None-Match: "p42-v3"'
```

If supported by the server and the representation has not changed, the response may be `304` with no body; if it changed, you may receive `200` with new content.

## 16. Connecting to Java HttpClient: Same Journey, Different Interface Layer

A Java backend application can also be an HTTP client, even with no user clicking directly. With Java 11+, `java.net.http.HttpClient` uses the same principles of URL, method, headers, status, and body:

```java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;

public class HttpJourney {
    public static void main(String[] args) throws Exception {
        HttpClient client = HttpClient.newBuilder()
            .connectTimeout(Duration.ofSeconds(3))
            .build();

        HttpRequest request = HttpRequest.newBuilder()
            .uri(URI.create("https://shop.example/api/v1/products/P-42"))
            .timeout(Duration.ofSeconds(5))
            .header("Accept", "application/json")
            .GET()
            .build();

        HttpResponse<String> response =
            client.send(request, HttpResponse.BodyHandlers.ofString());

        System.out.println("HTTP status = " + response.statusCode());
        System.out.println("Content-Type = " +
            response.headers().firstValue("Content-Type").orElse("(none)"));
        System.out.println("Body = " + response.body());
    }
}
```

For `404` or `503`, Java `HttpClient` normally still returns an `HttpResponse` for the program to inspect `statusCode()`. When DNS, TLS, or connection fails, the call may throw an exception before receiving a response. Like the browser, a Java client must decide timeouts, retries, and data interpretation per the contract. Do not use synchronous `send` on a UI thread where blocking the thread degrades UX; use `sendAsync` when appropriate.

## 17. Exercises: Analyzing an Action Sequence

Suppose the user just opened product `P-42` and wants to buy two notebooks:

**Scenario A.** The user sees "Loading..." yet Network shows no new request. Can we conclude it is a server error?

**Hint:** No. Maybe the event handler did not run, UI state did not update, data was served from cache/service worker, or code never called `fetch`. Check the client first.

**Scenario B.** `GET` returns `200` with `available: 3`, yet order-creation `POST` returns `409`.

**Hint:** There is not necessarily an HTTP error. Stock could have changed between the two calls; `POST` failing for insufficient stock is a business conflict. Reload data and ask the user to choose a suitable quantity.

**Scenario C.** `fetch` receives `503 Service Unavailable`. Does `catch` necessarily run if the code only writes `await fetch(...)`?

**Hint:** No. `fetch` usually resolves when an HTTP response is received, even `503`; code must check `response.ok` or `status` and handle it explicitly.

**Scenario D.** The user clicks create order, the client times out, and there is no HTTP response. Is it certain the order was not created?

**Hint:** No. The server may have recorded the order while the response was lost in transit. Query the result per API mechanism or reuse the idempotency key for the same intent if supported by the server.

**Scenario E.** Developer Tools reports `304 Not Modified`, yet the UI still displays stale data. Should you parse a JSON body from `304`?

**Hint:** No. `304` has no body; it revalidates the cached representation. Check policy and stored data; if instant fresh state is required, business logic must design an appropriate refresh rule.

**Scenario F.** Order-creation `POST` returns `201 Created` and `status: pending_payment`. May the UI display "Paid"?

**Hint:** No. HTTP confirms the order resource was created; the business status field says the order is still awaiting payment.

**Scenario G.** The website calls an API on a different origin and the browser sends `OPTIONS` before `POST`. Did the user click "Order" twice?

**Hint:** No. `OPTIONS` may be a CORS preflight performed by the browser to check cross-origin policy. It is distinct from the `POST` request executing the business action.

## 18. Checklist for Tracing an Action End-to-End

When a client–server feature behaves unexpectedly, check in order:

1. **Action:** was the user event actually handled? Did logic decide to call the API?
2. **Request:** do URL, method, query, `Accept`, `Content-Type`, and body match the contract?
3. **Connection:** was a new DNS, TCP/TLS, or QUIC setup needed; did an error happen before HTTP began?
4. **Intermediaries:** did cache/service worker, redirects, CDN, proxy, or gateway affect the path?
5. **Server:** did the request reach the right endpoint? How did authentication, authorization, validation, and business logic behave?
6. **Response:** which HTTP status was received? Do headers specify format/cache/redirect? Is there a body or not?
7. **Interpretation:** did code check `response.ok`, handle `204/304`, parse schema, and update UI state accurately?
8. **Failures:** if no response arrived, were network errors separated from `5xx`, and was status checked before retrying writes?
9. **Observability:** are request ID/trace ID, secret-masked logs, timings, and call counts available for correlation?

**Key takeaway:** a single click is just the start of an intent. From UI to displayed result is the chain **event → build HTTP request → route/connect → server processing → HTTP response → interpret and update UI**. Understanding each layer accurately lets you separate UI bugs, network failures, and HTTP errors while properly handling caching, redirects, content negotiation, protocol versions, timeouts, and write operations needing deduplication.
