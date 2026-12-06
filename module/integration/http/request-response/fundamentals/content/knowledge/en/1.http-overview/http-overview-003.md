# End-to-End Example: Looking Up a Product and Submitting an Order Request

## 1. The Big Picture: Which Systems Does a Purchase Flow Pass Through?

A customer opens a retail app, searches for a notebook with SKU `NOTE-42`, checks the price and remaining quantity, and then orders two notebooks. Behind the UI there may be multiple services:

- **Client application:** receives user actions, sends HTTP requests, displays HTTP responses.
- **Product service:** manages product details, display prices, and inventory data for lookup.
- **Order service:** validates order conditions, confirms price and availability, and creates the order.
- **API gateway / reverse proxy (if present):** receives external requests and routes them to the relevant service.

Every system does not necessarily share the same database or implementation technology. HTTP gives them a unified communication interface: **the URL identifies the destination, the method expresses intent, headers and body carry data, and the status code along with the response describes the result**.

In this lesson, we walk through **a single scenario from product lookup to receiving the order result**, while also observing cached data, redirects, malformed payloads, server errors, and connection drops. The following endpoints, IDs, data, and tokens are completely **hypothetical**, used to understand HTTP behavior; they do not represent a live API.

### Hypothetical API Contract

| Need | Method and endpoint | Typical success |
|---|---|---|
| Look up the notebook | `GET /v1/products/NOTE-42?currency=VND` | `200 OK` with product data |
| Create an order for two notebooks | `POST /v1/orders` | `201 Created` with order ID and status |
| Look up the order after creation | `GET /v1/orders/ord_1842` | `200 OK` with latest status |
| Revalidate stored data | `GET /v1/products/NOTE-42` with `If-None-Match` | `200 OK` with fresh copy or `304 Not Modified` |

Assume the API hostname is `api.shop.example` and the scheme is `https`. The `.example` domain is reserved for documentation; **do not try calling the sample commands expecting a real server**.

## 2. Request–Response Journey Map

```mermaid
sequenceDiagram
    autonumber
    actor U as Customer
    participant C as App (client)
    participant G as API Gateway
    participant P as Product service
    participant O as Order service
    U->>C: Open NOTE-42 notebook page
    C->>G: GET /v1/products/NOTE-42
    G->>P: Forward read request
    P-->>G: 200 OK + price and available stock
    G-->>C: 200 OK + product JSON
    C-->>U: Display product
    U->>C: Order 2 notebooks
    C->>G: POST /v1/orders + JSON + Idempotency-Key
    G->>O: Forward order creation request
    Note over O: Authenticate, verify current price and quantity
    alt Order conditions met
        O-->>G: 201 Created + order ID
        G-->>C: 201 Created + order JSON
        C-->>U: Display created order
    else Insufficient stock
        O-->>G: 409 Conflict + details
        G-->>C: 409 Conflict
        C-->>U: Suggest adjusting quantity
    end
```

The key point lies at the **boundary between the two calls**:

1. The `GET` call provides **data for display**. The price and quantity shown are information at the time the server or cache provided that representation.
2. The `POST` call requests a **business state change**. The order service must re-verify order conditions; it must not blindly trust the quantity the UI read earlier.

The two responses are not an atomic transaction. If another customer buys up the remaining stock between the two calls, `POST` can fail even though the earlier `GET` returned `200`.

## 3. Step 1 — Client Locates the Resource via URL

Full lookup address:

```text
https://api.shop.example:443/v1/products/NOTE-42?currency=VND
```

Breaking down each component:

| Component | Value | Role |
|---|---|---|
| Scheme | `https` | Uses HTTP over a TLS-protected connection. |
| Host | `api.shop.example` | Hostname of the service/gateway. |
| Port | `443` | Standard HTTPS port; can be omitted from the URL since it is the default. |
| Path | `/v1/products/NOTE-42` | Identifies the product to look up per the API contract. |
| Query | `currency=VND` | Requests the desired price format or currency unit. |

A URL may also include a fragment such as `#details` when appearing in a web app, but **the fragment is not sent in the HTTP request**. The query can end up in logs, browser history, and cache keys; do not put passwords or access tokens in the query.

When the client calls the URL above, the network environment may need to look up DNS, establish or reuse a connection, negotiate TLS, and then send the HTTP message. DNS is not HTTP itself; HTTPS is HTTP protected via TLS/QUIC, not a new method.

## 4. Step 2 — Reading the Product Lookup Request

The following HTTP/1.1 message is a text-form example with no body:

```http
GET /v1/products/NOTE-42?currency=VND HTTP/1.1
Host: api.shop.example
Accept: application/json
Authorization: Bearer <access-token>
```

When transmitted over real HTTP/1.1, each header line ends with CRLF and the headers are separated from the body by a blank line. In this example, `GET` **has no body**. HTTP libraries may also add `User-Agent`, `Accept-Encoding`, or other headers.

**Why use `GET`?** The client wants to **read a representation** of a resource. Under HTTP semantics, `GET` is *safe* (does not intentionally request a business state change) and *idempotent* (repeating the same intent does not incur additional business side effects). This does not forbid the server from logging or counting views.

**What are the headers saying?**

- `Host` identifies the target host in HTTP/1.1.
- `Accept: application/json` indicates the client wants to receive JSON. This is **not** the data type the client is sending.
- `Authorization: Bearer ...` passes credentials per the security contract. The example has a placeholder token; a public product API may not require this header.

Omitting `Authorization` on an API that requires login may cause the server to return `401 Unauthorized`. Being authenticated without permission to view the resource may lead to `403 Forbidden`. These two cases differ even though both are in the `4xx` group.

## 5. Step 3 — Server Returns Product Data

Suppose the product is still for sale; the server returns:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: private, max-age=20
ETag: "note42-v7"
Content-Length: 94

{"sku":"NOTE-42","name":"So tay A5","price":120000,"currency":"VND","available":3,"version":7}
```

In this example, the body uses only ASCII characters and is exactly **94 UTF-8 bytes** long, matching `Content-Length: 94`. In HTTP/1.1, `Content-Length` expresses the number of content bytes transferred in the message when no other framing is used. Over HTTP/2 and HTTP/3, the transport structure uses binary frames so there is no text status line on the wire like in the example.

Reading the response layer by layer:

| Data | Explanation | What should the client do? |
|---|---|---|
| `200 OK` | The read request was processed successfully per HTTP. | Continue inspecting headers and body. |
| `Content-Type: application/json` | The representation being sent is JSON. | Parse JSON using an appropriate library. |
| `Cache-Control: private, max-age=20` | Allows a private cache to use this copy for up to 20 seconds while still fresh. | Do not store in a shared cache; respect expiration. |
| `ETag: "note42-v7"` | Version identifier of the representation. | Store so the cache can be revalidated. |
| `price: 120000`, `currency: VND` | Display price per the data the server just returned. | Display 120,000 VND per notebook. |
| `available: 3` | Available quantity at the moment the representation was generated. | Display quantity, but do not treat it as reserved stock. |
| `version: 7` | Hypothetical data version in the API. | Use only according to the meaning defined by the API contract. |

For two notebooks, the client can **estimate** `2 × 120000 = 240000 VND`. However, the final price, taxes, shipping fee, promotions, and purchase conditions must be confirmed by the order-processing side. Never allow the client to assert an authoritative total amount.

### Why Does a Successful Read Not Mean Ordering Will Succeed?

Suppose customer A just saw `available: 3` while customer B already ordered two notebooks. When A submits a request to order two notebooks, the actual remaining quantity may only be one. This is the time gap between **reading data** and **changing state**. The request–response model lets two systems exchange clear results, but does not lock data simply because a `GET` occurred.

## 6. Step 4 — Client Sends an Order Creation Request

The customer selects quantity `2`. The client issues a new request:

```http
POST /v1/orders HTTP/1.1
Host: api.shop.example
Authorization: Bearer <access-token>
Content-Type: application/json
Accept: application/json
Idempotency-Key: checkout-a8f1
Content-Length: 58

{"sku":"NOTE-42","quantity":2,"shippingMethod":"standard"}
```

The JSON body in the example is **58 UTF-8 bytes** long. Address, recipient, or payment method properties can be added in practice per the API contract, though this lesson intentionally uses non-sensitive data.

Distinguish the parts clearly:

- `POST` asks the `/v1/orders` resource to process the submitted data—here, **creating an order**.
- `Content-Type: application/json` informs that the **outgoing request body** is JSON.
- `Accept: application/json` states that the **desired response** is JSON.
- `Idempotency-Key` is a header following a **custom convention of the hypothetical API**, intended to identify the same order-creation intent if the client must resend. This header **has no effect on its own** unless the server implements a storage and deduplication mechanism.
- `Content-Length` is measured in **bytes**, not displayed character count. With accented Vietnamese Unicode characters, UTF-8 byte count can exceed the character count.

**Why not also send `price: 120000` as the final price?** The client may send an estimated price for comparison if the contract requires it, but **the server must determine the accepted price and check inventory at order creation time**. Blindly trusting client-provided price or inventory is wrong from both a business and security standpoint.

### The Server May Have to Perform Multiple Internal Steps

```mermaid
flowchart TD
    A[Receive POST create order] --> B{Valid token and permissions?}
    B -- No --> C[401 or 403]
    B -- Yes --> D{JSON valid per schema?}
    D -- No --> E[400 or 422]
    D -- Yes --> F{Same Idempotency-Key already processed?}
    F -- Yes --> G[Return recorded result per contract]
    F -- No --> H[Read price and check availability]
    H --> I{Sufficient stock and valid business rules?}
    I -- No --> J[409 Conflict with business error]
    I -- Yes --> K[Create order, record deduplication key]
    K --> L[201 Created and order ID]
```

The diagram shows **one API design choice**. How `400`, `409`, and `422` are categorized, the deduplication key policy, and when inventory is reserved must be specified accurately in the actual contract. Write operations must guarantee consistency through proper data and transaction design; HTTP does not automatically provide cross-service transactions.

## 7. Step 5 — Reading the Response on Successful Order Creation

Suppose the order side accepts two notebooks at unit price `120000 VND` and creates order ID `ord_1842`:

```http
HTTP/1.1 201 Created
Content-Type: application/json
Location: /v1/orders/ord_1842
Cache-Control: no-store
Content-Length: 124

{"id":"ord_1842","status":"pending_payment","sku":"NOTE-42","quantity":2,"unitPrice":120000,"total":240000,"currency":"VND"}
```

In the example, the response JSON has a length of **124 UTF-8 bytes**. The client should read at least three groups of information:

1. **Status `201 Created`:** the server announces that the order resource has been created.
2. **`Location` header:** provides the URI of the new resource (here, a relative path on the same origin).
3. **Body:** contains order ID, quantity, unit price, and status `pending_payment`.

**`201 Created` does not mean the order has been paid or delivered successfully.** The order resource has been created, while `status: pending_payment` expresses the **business** state. The client must display accurately: "Order created, awaiting payment", rather than turning it into "Payment successful".

The client can use `GET /v1/orders/ord_1842` to query status later. Whether the order can be read depends on the caller's permissions; a guessable ID must never become a way to bypass authorization.

### If Order Processing Takes a Long Time

Another design could accept the order request and return `202 Accepted` along with a `jobId` or `statusUrl`. In that case, the server **only confirms it has accepted the request for processing**, without yet guaranteeing the final order was created. The client needs to poll the status endpoint or receive a callback/webhook per contract. This is still a multi-exchange HTTP request–response model, with long work decoupled from the wait time of the first call.

## 8. Business Error: One Item Left but Customer Orders Two

Suppose inventory dropped to one right before the server received `POST`. Instead of creating an order, the example API contract returns:

```http
HTTP/1.1 409 Conflict
Content-Type: application/json
Cache-Control: no-store
Content-Length: 74

{"type":"out_of_stock","message":"Only 1 item is available","available":1}
```

This is **74 UTF-8 bytes** of JSON. `409 Conflict` indicates the request conflicts with the resource's current state per the API design. The server does not create an order in this hypothetical scenario; the client should update the quantity and ask the user whether they want to re-select.

Not every error should return `409`. Below are different scenarios within the same lookup/ordering flow:

| Scenario | Possible status | How should the client interpret it? |
|---|---|---|
| Product path does not exist | `404 Not Found` | Product not found per API. |
| Method not supported on endpoint | `405 Method Not Allowed` | Method invalid for resource; check `Allow`. |
| Missing/invalid token | `401 Unauthorized` | Valid authentication required per API mechanism. |
| Valid token but lacks permission | `403 Forbidden` | User is not permitted to perform the operation. |
| Malformed JSON syntax | `400 Bad Request` | Fix request format. |
| Syntactically valid JSON but `quantity: -2` violates rules | `422 Unprocessable Content`, if chosen by contract | Fix business data; do not resend identically. |
| Request media type is `text/plain` but API accepts only JSON | `415 Unsupported Media Type` | Fix `Content-Type` and body. |
| Client requests a response type the server cannot provide | `406 Not Acceptable` | Adjust `Accept` or use an appropriate endpoint. |
| Order conflicts with available quantity | `409 Conflict` per example API | Reload quantity / update cart. |
| Rate limit exceeded | `429 Too Many Requests` | Wait per `Retry-After` if present and throttle requests. |
| Internal error | `500 Internal Server Error` | Report temporary error; evaluate safe retry. |
| Service temporarily down or overloaded | `503 Service Unavailable` | Apply controlled retry per contract. |
| Gateway waited too long for upstream | `504 Gateway Timeout` | Gateway sent an error response; upstream business outcome may still be unknown. |

**Separate HTTP errors from business errors:** the status indicates the communication result category, while the body gives the specific reason per schema. Some APIs return `200` with `success: false` inside; when reading a real API you must follow its contract, though using semantically accurate status codes makes systems easier to integrate.

## 9. Caching: Why Can a Product Show Stale Information?

Product lookup is often called many times. Caching reduces latency but raises a crucial question: **is the returned data still fresh?**

In step 3, the response used:

```http
Cache-Control: private, max-age=20
ETag: "note42-v7"
```

This allows a **private** cache to reuse the response while it remains fresh within 20 seconds under the applicable caching policy. When needing to revalidate the stored copy, the client/cache can send a conditional request:

```http
GET /v1/products/NOTE-42?currency=VND HTTP/1.1
Host: api.shop.example
Accept: application/json
If-None-Match: "note42-v7"
```

If the current representation still matches the ETag, the server may return:

```http
HTTP/1.1 304 Not Modified
ETag: "note42-v7"
Cache-Control: private, max-age=20
```

`304 Not Modified` **contains no response body**; the client/cache reuses the stored body. If the product changed, the server may return `200 OK` with new JSON and a new ETag. Note:

- `Cache-Control: no-store` is a directive not to store the response; `no-cache` **does not forbid storing**, but requires revalidation before reuse.
- Data containing user info or tokens needs careful cache policy evaluation; `private` prevents shared caches from storing the response.
- Caching describes the freshness of a **representation**, not a right to hold inventory. The system must re-verify price and inventory during `POST /orders`.
- `304` is in the `3xx` group but **is not a directive redirecting the user to a different URL**.

If the same URL has multiple languages or media types, the response can use `Vary: Accept-Language` or `Vary: Accept` so caches distinguish the corresponding variants. Do not send `Vary` for a header if the server does not actually use it to select the representation.

## 10. Content Negotiation: Sending One Type, Wanting to Receive Another

In the order request:

```http
Content-Type: application/json
Accept: application/json
```

Two easily confused headers do two different jobs:

- **`Content-Type`** describes the media type of the **body being sent**: the order-creating client sends JSON; the order-creating server returning JSON also declares the `Content-Type` of the **response**.
- **`Accept`** expresses the media types **the client wants to receive** in the response. If the API supports both JSON and XML, `Accept` can help select the representation.

Suppose the client sends `Content-Type: text/plain` while the body is JSON and the server only supports JSON. The server may reject with `415`. If the client sends `Accept: application/xml` while the server cannot return XML, a `406` response may be appropriate. For language, `Accept-Language: vi` is the preferred language; `Content-Language: vi` describes the chosen language. For compression, `Accept-Encoding`/`Content-Encoding` indicates acceptable/applied content encodings such as `gzip` or `br`.

These headers allow two systems to negotiate representations without always creating a separate endpoint for every format.

## 11. Redirects: What Happens If an Endpoint Moves Address?

Suppose the API moves a read endpoint to a new version:

```http
HTTP/1.1 308 Permanent Redirect
Location: https://api.shop.example/v2/products/NOTE-42?currency=VND
```

The client may follow `Location` according to library configuration. Codes to distinguish:

| Status | Meaning | For an order-creation `POST` request |
|---|---|---|
| `301 Moved Permanently` | Target moved permanently. | Some clients with historical behavior may change `POST` to `GET`. |
| `302 Found` | Target moved temporarily. | Some clients with historical behavior may change `POST` to `GET`. |
| `303 See Other` | View a different result resource. | Normally switches to `GET` (or `HEAD` if appropriate). |
| `307 Temporary Redirect` | Temporary move, preserves method and body. | Remains `POST` with original body. |
| `308 Permanent Redirect` | Permanent move, preserves method and body. | Remains `POST` with original body. |
| `304 Not Modified` | Cached copy is still valid. | Not a URL redirect. |

For `POST /orders`, do not rely on an ambiguous redirect to guess whether the server received/saved the order before redirecting. You must know whether the client follows redirects automatically, whether method/body are preserved, and whether forwarding auth headers to the new host is permitted. **Never forward sensitive tokens or cookies to an untrusted host.**

## 12. Transport Errors and Timeouts: When Is It Still Unknown Whether the Order Was Created?

A `POST` call can create the order successfully yet lose the response. This is the biggest risk if the client blindly clicks "retry" without checking:

```mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant O as Order service
    C->>O: POST /v1/orders, Idempotency-Key: checkout-a8f1
    Note over O: Create ord_1842 and record key
    O--xC: 201 Created lost in transit
    Note over C: Timeout: unsure if order creation succeeded
    C->>O: GET /v1/orders or look up by request ID
    O-->>C: Sees order already created (per API contract)
    Note over C: Do not create another order
```

Error types to keep separate:

| Type | Client-side symptom | Conclusion that can be drawn |
|---|---|---|
| Unresolvable DNS, invalid TLS certificate, cannot open connection | Network error message, **no HTTP status**. | No HTTP response to inspect; check connectivity and configuration. |
| Request sent but client timed out waiting | Timeout, possibly **no HTTP response**. | Cannot conclude whether the server created the order or not. |
| Gateway returns `504` | HTTP response received with status `504`. | Gateway timed out waiting for upstream; upstream outcome may still be unknown. |
| Server returns `503` | HTTP response received with status `503`. | Service is unavailable as reported by server/gateway. |
| Server returns `409` | Business error response received. | Request conflicts with current state per API. |

**How to retry in a controlled way:**

1. Set connection and request-wait timeouts appropriate to UX and business needs; measure to know which stage is slow.
2. Classify retryable errors. `GET` can usually be resent; order-creating `POST` requires a deduplication mechanism per contract. Never retry infinitely, as that causes request storms.
3. If supported by the API, use the **same `Idempotency-Key` and same request payload** when resending the same intent. Do not reuse a key for a different order. Scope and expiration of the key depend on the API.
4. If the outcome remains ambiguous, look up by correlation ID or business ID. Exponential backoff with jitter helps when many clients experience an outage at once.
5. Log request/trace ID, endpoint, method, status, and duration; never write raw access tokens, passwords, or payment data to logs.

`Idempotency-Key` only works when the server implements result storage and enforces deduplication rules. HTTP **does not automatically guarantee** that a payment, order, or reservation request is executed exactly once.

## 13. HTTP Versions and Connections in the Same Scenario

The examples above use **HTTP/1.1** text representation for readability. If the same API is called using HTTP/2 or HTTP/3, the URL, method, headers, body, and status retain the same **HTTP semantics**, while encoding and transport differ:

| Version | Transport | Meaning during lookup/ordering |
|---|---|---|
| HTTP/1.1 | Over TCP; HTTPS adds TLS. Connections can be reused. | The client does not necessarily open a new TCP/TLS connection for each `GET`/`POST`. |
| HTTP/2 | Binary framing, header compression, multiple streams on one TCP connection. | Multiple calls can run concurrently on one connection; streams are clearly distinguished. |
| HTTP/3 | Runs over QUIC/UDP, built-in TLS 1.3, multiple streams. | Reduces one stream blocking other streams due to transport-layer packet loss. |

In most applications, the HTTP client negotiates the supported version automatically. Do not hardcode business logic assuming responses have a "text status line", because HTTP/2 and HTTP/3 do not transmit messages in that format. Retries, timeouts, authentication, caching, and status handling must still be designed at the application level.

A network connection is also **not a business session**. A long-lived TCP/QUIC connection does not mean requests form a single ordering transaction. HTTP has *stateless* semantics: order state is stored in the business system, while subsequent requests must carry sufficient context, such as tokens and order IDs, for the server to route and process them.

## 14. Practice with curl: Observing Each Request and Response

The commands below illustrate how to test a similar API. **`api.shop.example` is a hypothetical address**; to actually run them, replace it with an API host provided by your system. `<access-token>` is also a placeholder, not a valid credential.

### 14.1. Look Up a Product and Print Both Status and Headers

```bash
curl -i 'https://api.shop.example/v1/products/NOTE-42?currency=VND' \
  -H 'Accept: application/json' \
  -H 'Authorization: Bearer <access-token>'
```

`-i` tells `curl` to print response headers along with the body so you see `200`, `Content-Type`, `Cache-Control`, and `ETag`. If you need to inspect connection setup, protocol version, and redirects, use `-v`; note that verbose output may contain sensitive headers that must be masked before sharing.

### 14.2. Revalidate a Cached Copy with ETag

```bash
curl -i 'https://api.shop.example/v1/products/NOTE-42?currency=VND' \
  -H 'Accept: application/json' \
  -H 'If-None-Match: "note42-v7"'
```

If the current copy has not changed, you may receive `304` **with no body**. If it has changed, you may receive `200` and a fresh JSON copy. Actual results also depend on the API's caching policy.

### 14.3. Send JSON to Place an Order

```bash
curl -i 'https://api.shop.example/v1/orders' \
  -H 'Authorization: Bearer <access-token>' \
  -H 'Content-Type: application/json' \
  -H 'Accept: application/json' \
  -H 'Idempotency-Key: checkout-a8f1' \
  --data '{"sku":"NOTE-42","quantity":2,"shippingMethod":"standard"}'
```

`--data` makes `curl` default to `POST`, and `curl` sets body length info as needed. Look at `201`, `Location`, and the body on success; if you see `409`, read the error details instead of resending identically. On Windows PowerShell, you can invoke `curl.exe` to avoid confusion with the legacy Windows PowerShell alias.

### 14.4. Observe Status and Timing

```bash
curl -sS -o /dev/null \
  -w 'HTTP=%{http_code} total=%{time_total}s\n' \
  'https://api.shop.example/v1/products/NOTE-42?currency=VND'
```

When a DNS/connection error prevents the client from **receiving a response**, `curl` may print `HTTP=000`; that is a tool indicator, **not an HTTP status code**. The command uses `/dev/null` on Unix environments; on PowerShell you can swap how output is discarded according to the OS.

### When Checking Redirects

By default, `curl` does not automatically follow every redirect. The `-L` option allows following `Location`, but before adding it to a `POST` request with a token, you must understand its impact on method/body and the new target. Never disable TLS verification with `-k` just to "make the request work" in real environments.

## 15. Practice in Java with HttpClient

Since Java 11, `java.net.http.HttpClient` can send HTTP requests and read status/headers/body directly. The following example intentionally focuses on **how to observe the response**, not on implementing a full commercial application:

```java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;

public class ProductLookup {
    public static void main(String[] args) throws Exception {
        HttpClient client = HttpClient.newBuilder()
            .connectTimeout(Duration.ofSeconds(3))
            .build();

        HttpRequest request = HttpRequest.newBuilder()
            .uri(URI.create(
                "https://api.shop.example/v1/products/NOTE-42?currency=VND"))
            .timeout(Duration.ofSeconds(5))
            .header("Accept", "application/json")
            .GET()
            .build();

        HttpResponse<String> response = client.send(
            request, HttpResponse.BodyHandlers.ofString());

        System.out.println("HTTP status: " + response.statusCode());
        System.out.println("Content-Type: " +
            response.headers().firstValue("Content-Type").orElse("(none)"));
        System.out.println("Body: " + response.body());
    }
}
```

If the server returns `404` or `503`, Java `HttpClient` normally still returns an `HttpResponse` object for the program to inspect `statusCode()`. If DNS, TLS, or connection fails, the call may throw an exception instead of returning an HTTP status. Real applications need to handle both result groups **separately**, manage tokens securely, parse/validate JSON, and avoid printing sensitive data to logs.

To send `POST`, the client can use `HttpRequest.BodyPublishers.ofString(json)` along with `Content-Type`, `Authorization`, and `Idempotency-Key` headers per contract. When deciding to retry, evaluate the method and deduplication mechanism rather than just catching exceptions and resending.

## 16. Scenario Summary: What Does the Client Know for Sure?

| What the client observes | Correct conclusion | Next decision |
|---|---|---|
| `GET` returns `200`, `available=3` | There is a representation reporting 3 notebooks left. | Display, but re-verify at order creation step. |
| `GET` returns `304` | Cached representation is still valid against validation condition. | Reuse old body; do not parse a body from `304`. |
| `POST` returns `201`, ID `ord_1842` | Server reports the order was created. | Save ID, display business status `pending_payment`. |
| `POST` returns `202` and job ID | Server accepted request for processing. | Track job; do not report order completed yet. |
| `POST` returns `409` | Conflicts with current state per API contract. | Reload quantity, let customer adjust cart. |
| `POST` returns `415` | Submitted data format is not supported. | Fix `Content-Type` and body. |
| Request times out before receiving a response | Unknown whether request arrived or was processed. | Query result; retry `POST` only when deduplication is designed. |
| Gateway returns `504` | Received HTTP error response from gateway. | Check upstream outcome; retry per safe policy. |

### Self-Check Exercises

1. Why does a successful `GET /products/NOTE-42` not guarantee `POST /orders` will succeed?
2. A customer orders two notebooks; the displayed price is 120,000 VND/notebook. Which side must decide the accepted price when creating the order?
3. How do `Content-Type` and `Accept` differ in an order creation request?
4. When the server returns `304 Not Modified`, where does the client get the product data from?
5. A `POST` created an order, but the `201` response was lost; what action could cause a duplicate order?
6. Why is `curl`'s `HTTP=000` not an HTTP status?
7. Does `201 Created` paired with `status: pending_payment` mean payment succeeded?

**Reference answers:** (1) Inventory/price can change between the two calls. (2) The order server. (3) Outgoing body type vs. desired response type. (4) From the cached copy. (5) Resending `POST` without checking and without a deduplication mechanism. (6) It is how `curl` indicates no HTTP code was received. (7) No; the order resource was created, but its business status is still awaiting payment.

**Key takeaway:** through two very familiar operations—**looking up a product** and **submitting an order request**—we walked through the entire journey **URL → connection → request method/header/body → server processing → response status/header/body → result interpretation**. Caching, redirects, content negotiation, HTTP/1.1–3, and transport errors can alter what the client observes. Proper integration requires understanding each message **and** knowing its limits: an HTTP response confirms a communication event, whereas data consistency, duplicate-order prevention, and payment state are responsibilities of business design.
