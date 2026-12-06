# Clients in HTTP: Browsers, Mobile Apps, and Other Services

When people talk about the **HTTP request–response** model, many picture a user opening a browser and visiting a website. That is a common case, but **a client is not necessarily a browser or a user's device**. A mobile app, a command-line program, a scheduled job, or a backend service can all act as a client if they **initiate an HTTP request** and receive an HTTP response.

In the HTTP journey, the client decides **which URL to send the request to, which method to use, what headers/body to provide, and how to handle the response**. Understanding this role properly helps design client–server communication that aligns with method semantics, status codes, caching, redirects, content negotiation, protocol versions, and network connections.

## 1. Client as a Role in Communication

An **HTTP client** is a component that creates and sends an HTTP request to an HTTP server, then receives and processes the response (if the exchange succeeds up to the stage where a response is received). An **HTTP server** is a component that receives requests and produces responses. These two terms describe roles in **a specific exchange**, not the fixed identity of an entire application.

For example, when a user views an order:

```mermaid
sequenceDiagram
    autonumber
    participant B as Browser
    participant O as Order Service
    participant I as Inventory Service
    B->>O: GET /api/orders/123
    Note over B,O: B is client; O is server
    O->>I: GET /api/items/42/availability
    Note over O,I: O becomes client; I is server
    I-->>O: HTTP 200 + inventory data
    O-->>B: HTTP 200 + order data
```

In the diagram, `Order Service` is **both a server to the browser and a client to `Inventory Service`**. A single service can perform both roles, even concurrently across different requests.

> **Distinction:** A human user is not synonymous with an HTTP client. The user interacts with the UI; **software** such as a browser creates the request. An automated backend calling an API without an interactive user present is still an HTTP client.

### What Does a Client Typically Do?

1. **Construct the target:** select a URL consisting of a scheme (`https`), host, port (if any), path, and query string.
2. **Define the request:** select a method (`GET`, `POST`, `PUT`, ...), headers (`Accept`, `Authorization`, `Content-Type`, ...), and a body when needed.
3. **Send the request over the network:** resolve the domain name and use an appropriate connection; with HTTPS, establish and verify TLS security. HTTP libraries usually handle most of this for the application.
4. **Read the response:** receive the status code, headers, and body; decode the content according to the returned format.
5. **Decide the next step:** display content, write to cache, follow a redirect, report an error, re-authenticate, perform a controlled retry, or close/cancel the operation.

Note: not every request opens a new connection. A client can **reuse connections**; HTTP/2 allows multiple request streams over a single connection, and HTTP/3 uses QUIC. The semantics of URLs, methods, status codes, headers, and bodies still apply, even though message representation on the wire differs across versions.

## 2. A Request–Response from the Client's Perspective

Suppose a client wants to retrieve information about product `42` from an API. The example below uses **text-based HTTP/1.1 message syntax for easy observation**:

```http
GET /v1/products/42?locale=vi HTTP/1.1
Host: api.example.test
Accept: application/json
Accept-Language: vi

```

The server might respond with:

```http
HTTP/1.1 200 OK
Content-Type: application/json; charset=utf-8
Cache-Control: public, max-age=60
Vary: Accept-Language

{"id":42,"name":"Bình giữ nhiệt","price":250000,"currency":"VND"}
```

Components the client needs to understand:

| Component | Meaning to the client |
| --- | --- |
| URL `https://api.example.test/v1/products/42?locale=vi` | `https` selects the secure protocol, `api.example.test` identifies the host, `/v1/products/42` is the path, and `locale=vi` is the query. **The `#...` fragment of a URL is not sent in an HTTP request.** |
| Method `GET` | Requests a representation of the resource; according to HTTP semantics, this is a safe method and is not used to request state changes. |
| Request header `Accept` | The client indicates it wants JSON; the server can use this information to select a representation or return `406 Not Acceptable`. |
| Request header `Accept-Language` | The client states a language preference; the server can select an appropriate version. |
| Status `200 OK` | The server responded successfully to the request. The client still needs to verify that the content matches the expected format and schema. |
| Response header `Content-Type` | Indicates the media type of the body—here, UTF-8 encoded JSON. |
| Response headers `Cache-Control` and `Vary` | Allows caching under a 60-second lifetime policy and distinguishes variants by `Accept-Language`. |
| JSON body | The actual data for the client to parse and use. |

`api.example.test` is an illustrative domain name, not an actual API service to access. In practice, exchanges over HTTP/2 or HTTP/3 do **not** directly use a text start line like the HTTP/1.1 example; the HTTP library translates equivalent information into frames/fields of the negotiated version.

The next section compares three common types of clients that share the **same HTTP protocol** but differ in runtime environment and handling responsibilities.

## 3. Web Browsers as HTTP Clients

A browser creates requests when a user enters a URL, clicks a link, reloads a page, submits a form, or when JavaScript calls `fetch()`. A single page load can trigger **multiple requests** to fetch HTML, CSS, JavaScript, images, and API data.

```mermaid
flowchart LR
    U[User opens page] --> B[Browser]
    B -->|GET /| W[Web server]
    W -->|HTML| B
    B -->|GET /app.js| W
    B -->|GET /api/products| A[API server]
    A -->|JSON| B
    B --> R[Render UI]
```

Here, the browser automatically manages many details such as cookies, cache, redirects, TLS certificates, connections, and content decoding. JavaScript on the page can control sending requests to APIs, but it remains subject to **browser security policies**.

Example of calling an API with JavaScript:

```javascript
async function laySanPham(id) {
  const controller = new AbortController();
  const timeout = setTimeout(() => controller.abort(), 5000);

  try {
    const response = await fetch(
      `https://api.example.test/v1/products/${encodeURIComponent(id)}`,
      {
        method: "GET",
        headers: { Accept: "application/json" },
        signal: controller.signal
      }
    );

    // fetch() still returns a Response when the server returns HTTP 404/500.
    if (!response.ok) {
      throw new Error(`Request failed: HTTP ${response.status}`);
    }

    return await response.json();
  } finally {
    clearTimeout(timeout);
  }
}
```

In the snippet above:

- `method` and `Accept` indicate what data the client is requesting and in what format.
- `response.ok` is true when the status is in the `200`–`299` range; **`fetch()` does not automatically throw an error just because of a `404` or `500` status**. Network errors, aborted requests, or access blocked by browser policy are what typically cause the promise to reject.
- `response.json()` can fail if the body is not valid JSON, even when the server returns `200`.
- `AbortController` sets an application-level timeout; `fetch` does not have a built-in `timeout` parameter in seconds.

### Same-Origin Policy, CORS, and Cookies

A specific characteristic of **JavaScript running inside a web page** is the **same-origin policy**. Two URLs share the same *origin* when they have the same scheme, host, and port. For example, the page `https://app.example.test` and the API `https://api.example.test` have **different origins** even though both belong to the same higher-level domain.

Browsers use **CORS (Cross-Origin Resource Sharing)** to decide whether JavaScript on one origin is allowed to read a response from another origin. The server must return appropriate CORS headers such as `Access-Control-Allow-Origin`. Some requests also trigger a **preflight `OPTIONS`** request before the actual request, depending on the method/headers and CORS specification conditions; not every cross-origin request triggers a preflight.

Cookies can be attached by the browser according to domain, path, `Secure`, `SameSite`, and the request's credentials mode. If cookie-based authentication is used, the backend must also implement appropriate CSRF protections. With JavaScript `fetch`, sending **cross-origin** cookies requires proper credentials configuration on the client and matching CORS headers from the server; `Access-Control-Allow-Origin: *` is invalid for responses shared with credentials.

**CORS is a protection mechanism enforced by the browser, not an API authentication mechanism.** The API must still verify access permissions even when requests come from command-line tools or backends that are not subject to browser CORS restrictions.

## 4. Mobile Apps as HTTP Clients

Android/iOS apps can call the exact same APIs as a browser, but they typically use networking libraries or the operating system's HTTP stack. For instance, a shopping app sends `POST /v1/orders`, or calls `GET /v1/orders/123` to update status.

Illustrative example in **Kotlin using the OkHttp library** (assuming the project already includes the OkHttp dependency):

```kotlin
import okhttp3.OkHttpClient
import okhttp3.Request

// Run on an I/O thread or within a Dispatchers.IO coroutine;
// do not call execute() directly on the Android main thread.
fun laySanPham(client: OkHttpClient): String {
    val request = Request.Builder()
        .url("https://api.example.test/v1/products/42")
        .header("Accept", "application/json")
        .get()
        .build()

    client.newCall(request).execute().use { response ->
        if (!response.isSuccessful) {
            throw IllegalStateException("HTTP ${response.code}")
        }
        return response.body?.string()
            ?: throw IllegalStateException("Response has no body")
    }
}
```

An `OkHttpClient` instance should be **reused** to take advantage of its connection pool, rather than creating a new one for every request. The snippet focuses on illustrating how to build and read a request; a real application must handle timeouts, I/O errors, login state, and JSON structure according to the API contract.

Important characteristics when the client runs on a mobile device:

| Scenario | Behavior to design for |
| --- | --- |
| Switching between Wi-Fi and cellular, losing signal, or entering airplane mode | Detect connection errors, provide a UI notification, and offer a sync plan when connectivity returns. |
| Latency and metered network data | Paginate, compress responses where appropriate, leverage HTTP caching, and avoid unnecessary reloads. |
| App moves to the background or user leaves the screen | Cancel unneeded requests; use background execution mechanisms that respect OS limits. |
| Access token expires | Handle `401` responses, run the token refresh flow per security design, and avoid infinite retry loops. |
| Sensitive data | Use HTTPS, validate certificates, store tokens in platform-appropriate secure storage; never log tokens. |

**Native** mobile apps are usually not governed by the browser's CORS policy for JavaScript. However, a **WebView running a web page** can still be subject to web origin/CORS restrictions. One must never infer that "no CORS" means "no server-side permission checks are needed."

## 5. A Backend Service Is Also an HTTP Client

In a multi-service system, component A receives a request from an external client and then calls service B. When making that outbound call, **A is acting as an HTTP client**. The same applies to non-UI workloads such as batch jobs, schedulers, queue workers, or third-party integration apps.

Java 11+ example using `java.net.http.HttpClient` to read inventory data:

```java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;

public class InventoryClientExample {
    public static void main(String[] args) throws Exception {
        HttpClient client = HttpClient.newBuilder()
                .connectTimeout(Duration.ofSeconds(3))
                .followRedirects(HttpClient.Redirect.NEVER)
                .build();

        HttpRequest request = HttpRequest.newBuilder()
                .uri(URI.create("https://inventory.example.test/v1/stock/42"))
                .timeout(Duration.ofSeconds(5))
                .header("Accept", "application/json")
                .GET()
                .build();

        HttpResponse<String> response = client.send(
                request,
                HttpResponse.BodyHandlers.ofString()
        );

        if (response.statusCode() == 200) {
            System.out.println(response.body());
        } else {
            System.err.println("Inventory API returned HTTP " + response.statusCode());
        }
    }
}
```

The example disables automatic redirect following so the caller can see and decide how to handle `3xx` statuses. In production service code, you should use a shared HTTP client, manage endpoint/timeout configuration, distinguish error categories, validate returned data, and propagate **correlation/trace IDs** across services according to system conventions.

### Common Differences in Service-to-Service Calls

- **Authentication:** typically uses access tokens, mTLS, or service-to-service identity mechanisms. `User-Agent` or an IP address is not sufficient to prove identity and access rights.
- **Timeouts:** the duration of a downstream call consumes the time budget of the upstream request. You need to configure connect timeouts, request timeouts, and sometimes end-to-end deadlines across the processing flow.
- **Resilience:** consider connection pooling, concurrency limits, circuit breakers, and retries with backoff and jitter when genuinely appropriate.
- **Error observability:** log status, duration, target destination, and request ID; avoid logging personal data, cookies, tokens, or entire sensitive bodies.
- **Operation semantics:** automatically retrying `GET` on transient errors can be reasonable; retrying a `POST` that creates a payment/order can cause duplicate operations if the server does not support an idempotency key or equivalent mechanism.

A backend can also act as a client when calling **third-party** services (payments, shipping, email). Those endpoints have their own rate limits, authentication policies, timeouts, and error codes that must be respected.

## 6. Comparing the Three Client Types

| Criterion | Browser | Native mobile app | Backend service |
| --- | --- | --- | --- |
| What triggers the request? | Navigation, forms, page resources, JavaScript | User actions, data sync, background tasks | Another request, scheduled job, message, or event |
| Common libraries/stacks | Browser networking stack, `fetch`, `XMLHttpRequest` | URLSession, OkHttp, framework HTTP libraries | Java HttpClient, OkHttp, Apache HttpClient, language HTTP libraries |
| Browser CORS policy | Applies to JavaScript on the page | Usually does not apply to native code; WebView is a separate case | Does not apply in the way browsers enforce it |
| Common authentication | Session cookies, bearer tokens depending on app architecture | Access tokens, device session mechanisms | Service credentials, machine-to-machine tokens, mTLS |
| Operational risks | CORS, cookies/CSRF, loading many assets, browser compatibility | Dropped connections, network switches, battery, background execution limits | Dependency chains, connection pool exhaustion, cascading timeouts |
| Who manages rendering? | Browser and JavaScript/UI | Application UI | Usually forwards results to another service or job |

All of them can send `GET` or `POST`, receive `2xx`, `4xx`, `5xx`, and use `Content-Type`, `Accept`, and `Authorization`. **The type of software does not determine the meaning of HTTP methods or status codes.**

## 7. Same Response, Different Client Reactions

Suppose an API returns the following responses. HTTP defines the general meaning of statuses/headers; the client software decides the specific action based on its needs.

| Response / Scenario | Browser | Mobile app | Backend service |
| --- | --- | --- | --- |
| `200 OK`, JSON body | Update the UI | Update the screen and local data | Parse JSON and continue business logic |
| `201 Created` after `POST` | Display the newly created resource | Navigate to the new object's details | Store the returned identifier; read `Location` if present |
| `204 No Content` | Treat as success with no body | Complete the action without parsing JSON | Record success, do not expect a payload |
| `301`/`308` or `302`/`307` | Typically handles navigation/redirects per browser policy | Library may follow redirects depending on configuration | Control redirects carefully, especially when tokens or sensitive data are present |
| `304 Not Modified` | Cache can reuse the stored representation | HTTP cache uses stored data if available | HTTP cache managed by client or application configuration |
| `400 Bad Request` / `422 Unprocessable Content` | Show invalid input message per API | Display form-linked errors | Fix the request or return an appropriate business error to the caller |
| `401 Unauthorized` / `403 Forbidden` | Check login or permissions | Re-authenticate if following the proper flow | Check service credentials/permissions; avoid infinite request loops |
| `404 Not Found` | Show not-found view | Show non-existent data state | Handle missing-resource business branch |
| `429 Too Many Requests` / `503 Service Unavailable` | Show busy state, retry sensibly | May defer synchronization | Back off, bounded retries; honor `Retry-After` if provided |
| Network drop, DNS/TLS error, or timeout **with no HTTP response yet** | `fetch` rejects or navigation shows an error | Library throws an I/O error | Network exception/error; no status code to read |

**Crucial distinction:** receiving `HTTP 500` means **an HTTP response was received**. Conversely, when a connection fails or the TLS handshake fails, there may be **no HTTP response or status code at all**. Do not lump both cases into the same error-handling branch.

### Redirects, Caching, and Content Negotiation from the Client's Perspective

**Redirects:** on a `3xx` response with `Location`, the client can send a follow-up request to the new URL. `307 Temporary Redirect` and `308 Permanent Redirect` require preserving the method and body when automatically redirecting; `303 See Other` directs retrieval of the new address using `GET` (except for `HEAD`). Behavior for `301`/`302` has historical compatibility aspects regarding changing `POST` to `GET`, so you must understand your library's redirect policy before using it for data-modifying operations. Be careful when following redirects to another origin: do not inadvertently send credentials or sensitive data to an untrusted destination.

**Caching:** a client can retain cacheable responses to reduce latency and bandwidth. `Cache-Control` sets caching directives; `ETag` and `If-None-Match` help revalidate data, and `304 Not Modified` allows reusing the stored body. Not every HTTP library has a disk cache enabled by default; caching policies and capabilities must be verified for each environment.

**Content negotiation:** clients use `Accept`, `Accept-Language`, and `Accept-Encoding` to express desired format, language, or content encoding. The server can choose a variant and return `Content-Type`, `Content-Language`, and `Content-Encoding` accordingly. `Vary` tells caches which request headers affect representation selection. `Content-Type` on a **request body** (for example `application/json`) describes the format of data the client is sending; it does not mean "I want a JSON response"—that is the role of `Accept`.

## 8. End-to-End Example: Creating an Order

A user clicks **Place Order** on a website. The browser issues `POST /api/orders` with JSON. `Order Service` handles the request while also acting as a client to ask `Inventory Service` whether stock is available.

```mermaid
sequenceDiagram
    autonumber
    participant B as Browser (client)
    participant O as Order Service (server + client)
    participant I as Inventory Service (server)
    B->>O: POST /api/orders (JSON)
    O->>I: GET /api/stock/42
    I-->>O: 200 OK (available: true)
    O-->>B: 201 Created (Location: /api/orders/123)
    Note over B: Display order #123
```

What changes if the system encounters failures?

1. If the request from the browser **never reaches** `Order Service`, the browser sees a network error or timeout; there may be no HTTP status.
2. If `Inventory Service` returns `503`, `Order Service` must decide whether to retry within its time budget or return an appropriate error (such as `503`) to the browser.
3. If the browser **already sent `POST` and lost the connection before receiving the response**, the order **might already have been created**. Automatically resending `POST` risks creating duplicate orders. The API should support an **idempotency key** for data-creation operations at risk of duplication from retries; the client reuses the same key for the same logical request per the API contract.
4. If the HTTP response is `201`, the client can read the `Location` header to access the newly created order. The URL in `Location` may be absolute or relative, and the client processes it according to URL resolution rules.

This example shows how separating client/server roles helps trace failures: the browser → Order Service request is distinct from the Order Service → Inventory Service request, even though both use HTTP.

## 9. Common Misconceptions

- **"Client means frontend."** Incorrect. Any program that issues an HTTP request can be a client, including backends and workers.
- **"A server can only reply; it cannot call elsewhere."** Incorrect. One application can be a server on one connection and a client on another.
- **"Browsers, mobile apps, and backends have different status codes."** Incorrect. Status codes are returned by the HTTP server using the same semantics; it is how each client **handles** them that differs.
- **"Getting blocked by CORS means the API didn't receive the request or the API is already secure."** You cannot conclude that. CORS primarily controls whether web page JavaScript can read cross-origin responses; the server must still authenticate and authorize requests.
- **"Any error always produces status 500."** Incorrect. DNS, TLS, timeout, or cancellation errors can occur before any HTTP response exists.
- **"`Content-Type: application/json` is enough to receive JSON."** Incorrect. `Content-Type` describes the body being sent; `Accept` expresses the desired response format, and the client must still verify the `Content-Type` and data actually received.
- **"Retrying any request is harmless."** Incorrect. Retries must account for method semantics, actual endpoint idempotency, and effects that may already have occurred on the server.

## 10. Check Your Understanding

**Scenario A.** An Android app calls `GET https://api.example.test/v1/products` and receives `200 OK` with JSON. Who is the client, and who is the server? Does the server need to enable CORS for the native Android app to read the response?

**Scenario B.** `Billing Service` receives `POST /payments` from `Order Service` and returns `201 Created`. Why can `Order Service` still be called an HTTP server in the same system?

**Scenario C.** JavaScript calls `fetch()` and the API returns `404`. Does `fetch()` necessarily reject? If DNS fails, will `response.status === 404` be present?

**Reference answers:**

1. A: The native Android app is the client, and the API is the server. Browser CORS policy typically does not apply to HTTP calls from native code.
2. B: Roles change per exchange; `Order Service` is a client when calling `Billing Service`, but remains a server when receiving requests from elsewhere.
3. C: `fetch()` normally resolves to a `Response` for HTTP `404`; the application checks `response.ok`/`status` itself. A DNS failure can cause the promise to reject with no HTTP response from which to read a status.

**Key takeaway:** *Client* is **the party that initiates a request in an HTTP exchange**, not a label reserved for web browsers. Whether running in the web, mobile, or backend, every client must understand URLs, methods, headers, bodies, status codes, and transport errors; the differences lie in the execution environment, security policies, and how response results are used.
