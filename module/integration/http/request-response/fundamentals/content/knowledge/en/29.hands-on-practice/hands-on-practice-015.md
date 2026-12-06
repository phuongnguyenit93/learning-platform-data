# Fundamentals Summary and Next Paths: HTTP Client, REST, SSE, or WebSocket

> **Chapter:** Hands-On Practice  
> **Module:** `INTEGRATION_HTTP_REQUEST_RESPONSE_FUNDAMENTALS` — Understanding the HTTP request–response journey through URLs, methods, status codes, headers, bodies, protocol versions, and connections; reading messages, analyzing caching, redirects, content negotiation, and transport errors.

By the end of fundamentals, the goal is not merely calling a URL and printing JSON. You should be able to explain **which steps a request passes through**, **what the server actually returned**, **how the client interprets the response**, and **why two calls to the same endpoint can yield different outcomes**. From that foundation, you can choose your next specialization: building resilient Java HTTP clients, designing REST APIs, streaming one-way events with Server-Sent Events (SSE), or two-way communication via WebSockets.

This lesson includes a capstone mental map, a local HTTP lab using Java and `curl`, criteria for choosing among technologies, and a practice roadmap. Examples use dummy data and require no accounts or external APIs.

## 1. What Layers Make Up a Request–Response?

When a Java application or browser calls `https://api.example.test:443/v1/items?page=2`, the journey can be diagrammed as:

```mermaid
sequenceDiagram
    participant C as HTTP client
    participant N as DNS / connection / TLS
    participant P as Proxy / Gateway (if present)
    participant S as HTTP server
    C->>N: Resolve name, establish connection, and TLS if HTTPS
    N-->>C: Connection ready
    C->>P: HTTP request: method, target, headers, body
    P->>S: Forward per routing/policy
    S-->>P: HTTP response: status, headers, body
    P-->>C: Response after intermediary handling
    Note over C: Check status, headers, body, cache, redirect
```

Proxies/gateways may be absent or multi-layered, and steps are optimized/reused depending on the HTTP version. Follow-up calls can reuse connections, serve from cache, or redirect to another URL. Over HTTPS, DNS/connection/TLS can fail **before any HTTP status code exists**.

### 1.1. Seven Components You Must Read Fluently

| Component | Questions You Must Answer | Common Traps |
|---|---|---|
| **URL** | How are scheme, host, port, path, and query interpreted? | Confusing path/query with origin; placing credentials in URLs |
| **Method** | What do `GET`, `HEAD`, `POST`, `PUT`, `PATCH`, `DELETE` imply? | Confusing "idempotent" with "always returns the same status" |
| **Status code** | Did the server report success, redirect, client error, or server error? | Treating `304` as an error; assuming `fetch`/Java always throws on `4xx` |
| **Headers** | What did the client request and how did the server instruct handling? | Confusing `Accept` with `Content-Type`; ignoring `Cache-Control`/`Location` |
| **Body** | What format is the payload, and is there a schema contract? | Parsing JSON when status `204` has no body; ignoring charset/encoding errors |
| **HTTP version** | How do HTTP/1.1, HTTP/2, and HTTP/3 differ at the transport layer? | Thinking HTTP/2 changes the meaning of `200`, `GET`, or `ETag` |
| **Connection** | How do DNS/TCP/TLS/QUIC, timeouts, and connection close/reuse affect things? | Calling every `Failed to connect` error HTTP `500` |

Textual example in **HTTP/1.1**:

```http
GET /v1/items?page=2 HTTP/1.1
Host: api.example.test
Accept: application/json
Accept-Encoding: gzip
User-Agent: DemoClient/1.0

```

```http
HTTP/1.1 200 OK
Content-Type: application/json; charset=utf-8
Cache-Control: private, max-age=60
Vary: Accept-Encoding
ETag: "items-page-2-v1"

{"items":[{"id":7,"name":"Notebook"}],"page":2}
```

In HTTP/2 and HTTP/3, messages are not sent as plain text lines like above; the protocols use binary frames and pseudo-headers such as `:method`, `:path`, `:scheme`, and `:authority`. Application-level **semantics** of methods, statuses, and headers remain largely intact. HTTP/2 multiplexes multiple streams over one connection; HTTP/3 runs over QUIC instead of TCP. Neither turns an HTTP API into a WebSocket.

**Easy-to-forget URL detail:** A fragment like `#section` is client-side and **does not appear in the HTTP request target** sent to the server; path and query can be sent. For an origin, the triple scheme + host + port determines same-origin vs. cross-origin; changing the path does not change the origin.

## 2. HTTP Rules to Carry Forward into Deeper Study

### 2.1. Choosing Methods by Semantics

| Method | Typical Meaning | Safe? | Idempotent per HTTP Semantics? |
|---|---|---|---|
| `GET` | Read resource state/representation | Yes | Yes |
| `HEAD` | Retrieve metadata matching `GET` without response body | Yes | Yes |
| `POST` | Submit data for processing/creation per endpoint contract | No | Not by default |
| `PUT` | Create or replace resource state at target URI | No | Yes |
| `PATCH` | Apply partial modification | No | Not by default |
| `DELETE` | Request removal of target mapping/resource | No | Yes |

*Safe* means the client does not intentionally request state-changing side effects; *idempotent* means repeating an identical request has an **intended effect** equivalent to a single call. It does not require identical statuses or bodies every time: a successful `DELETE` can return `204` first and `404` later while remaining idempotent in final state. For payment-creating `POST`s, safe retries may need a **server-enforced `Idempotency-Key`**; sending a header from the client does nothing unless the server implements deduplication.

### 2.2. Interpreting Status Codes and Bodies

| Class / Code | Practical Interpretation |
|---|---|
| `1xx` | Interim information; e.g., `100 Continue` and `101 Switching Protocols` when applicable |
| `200 OK` | Request succeeded; body may contain a representation |
| `201 Created` | Resource created; often pairs with `Location` pointing to the new resource |
| `204 No Content` | Succeeded with **no response body** |
| `206 Partial Content` | Returns a partial slice per range request |
| `301` / `302` | Redirects with historical method-switching behavior when followed; never assume every client preserves `POST` |
| `307` / `308` | Redirects requiring preserving method and body when followed |
| `304 Not Modified` | Conditional cache validation response; **carries no body**, not a redirect to a new address |
| `400` / `401` / `403` / `404` | Bad request / valid auth needed / permission denied / resource not found |
| `406` / `415` | Cannot fulfill acceptable representation / unsupported request media type |
| `429` | Too many requests; consider `Retry-After`, rate limits, and backoff |
| `500` / `502` / `503` / `504` | Server error / bad gateway upstream response / temporarily unavailable / gateway timeout |

Java `HttpClient` returns an `HttpResponse` when the server replies `404` or `500`: you must generally **check `response.statusCode()` yourself**. Exceptions like `ConnectException`, `UnknownHostException`, or `HttpTimeoutException` indicate network setup/communication failures, **not responses with status codes**. In browser `fetch`, HTTP `4xx`/`5xx` responses likewise do not reject the Promise by default, whereas network/CORS failures do.

### 2.3. Understanding Headers by Purpose Group

- **Content negotiation:** `Accept` states which response media types the client accepts; `Content-Type` describes the content type being sent. For example, setting `Accept: application/json` while sending a `Content-Type: text/plain` request body communicates two distinct facts. `Accept-Language`, `Accept-Encoding`, and `Content-Encoding` handle language and compression selection.
- **Caching:** `Cache-Control` governs cacheability and lifetime; `ETag` and `If-None-Match` support version validation; `Last-Modified` and `If-Modified-Since` provide time-based equivalents. `Vary` declares which request header dimensions affect representation selection.
- **Redirects:** `Location` can hold a relative or absolute URL; inspect intermediate hops and watch for method changes, host changes, or HTTPS-to-HTTP downgrades. Clients must not forward credentials blindly to untrusted destinations.
- **Authentication / access control:** `Authorization` and `Cookie` can hold secrets; `WWW-Authenticate` explains `401`. CORS headers control whether browser scripts may read cross-origin responses, never replacing backend authorization.
- **Observability:** Request IDs, trace IDs, and durations aid diagnosis, provided tokens, sessions, and sensitive query values are stripped before exporting logs/HARs.

**Key cache relationship:**

```mermaid
flowchart LR
  A[GET resource] --> B[Server returns 200 + ETag]
  B --> C[Client stores representation if cache policy permits]
  C --> D[GET + If-None-Match]
  D --> E{ETag still matches?}
  E -->|Yes| F[304, no new body]
  E -->|No| G[200 + new body/ETag]
```

`304` only works when the client holds a stored representation to reuse per cache rules. Standard `curl` **does not operate an HTTP cache like a browser**: sending `If-None-Match` manually and getting `304` is for observing the protocol; `curl` will not reattach the prior body for you.

## 3. Capstone Lab with Java and curl

### 3.1. Goals and Setup

Run a small HTTP server at `127.0.0.1:8085`, with no real accounts or data. Across one endpoint, you will observe **GET + ETag + 304**, **content negotiation + 406**, **POST JSON + 201/415**, **unsupported method + 405**, and **redirect + 307**. This lesson illustrates HTTP/1.1 locally; it does not simulate full TLS, HTTP/2, HTTP/3, or a production API.

Requires JDK 11 or newer and `curl`. On older Windows PowerShell, use `curl.exe` to ensure you invoke curl rather than the PowerShell alias. The examples below use Bash syntax; run them in Git Bash or adjust quoting/line continuation for other shells.

Create **your own practice file** in the learner's environment named `HttpJourneyLab.java`:

```java
import com.sun.net.httpserver.HttpExchange;
import com.sun.net.httpserver.HttpServer;
import java.io.IOException;
import java.io.OutputStream;
import java.net.InetSocketAddress;
import java.nio.charset.StandardCharsets;
import java.util.Locale;

public class HttpJourneyLab {
    private static final String ETAG = "\"items-v1\"";

    public static void main(String[] args) throws IOException {
        HttpServer server = HttpServer.create(
                new InetSocketAddress("127.0.0.1", 8085), 0);

        server.createContext("/items", HttpJourneyLab::items);
        server.createContext("/legacy-items", HttpJourneyLab::redirect);

        server.start();
        System.out.println("Listening at http://127.0.0.1:8085");
    }

    private static void items(HttpExchange x) throws IOException {
        if (!"/items".equals(x.getRequestURI().getPath())) {
            send(x, 404, "application/problem+json",
                    "{\"detail\":\"Not found\"}");
            return;
        }

        String method = x.getRequestMethod();
        if ("GET".equals(method)) {
            String accept = x.getRequestHeaders()
                    .getFirst("Accept");
            String normalized = accept == null
                    ? "*/*"
                    : accept.toLowerCase(Locale.ROOT);

            // Simulates only two common Accept expressions.
            if (!(normalized.contains("application/json")
                    || normalized.contains("*/*"))) {
                send(x, 406, "application/problem+json",
                        "{\"detail\":\"Only JSON is available\"}");
                return;
            }

            x.getResponseHeaders().set("ETag", ETAG);
            x.getResponseHeaders().set(
                    "Cache-Control", "private, max-age=0, must-revalidate");
            x.getResponseHeaders().set("Vary", "Accept");

            if (ETAG.equals(x.getRequestHeaders()
                    .getFirst("If-None-Match"))) {
                x.sendResponseHeaders(304, -1);
                x.close();
                return;
            }

            send(x, 200, "application/json",
                    "{\"items\":[{\"id\":1,\"name\":\"Book\"}]}");
            return;
        }

        if ("POST".equals(method)) {
            String type = x.getRequestHeaders()
                    .getFirst("Content-Type");
            String mediaType = type == null ? ""
                    : type.split(";", 2)[0].trim();
            if (!"application/json".equalsIgnoreCase(mediaType)) {
                send(x, 415, "application/problem+json",
                        "{\"detail\":\"Send application/json\"}");
                return;
            }

            // Demo checks media type only; does not validate JSON/schema.
            x.getRequestBody().readAllBytes();
            x.getResponseHeaders().set("Location", "/items/2");
            send(x, 201, "application/json", "{\"id\":2}");
            return;
        }

        x.getResponseHeaders().set("Allow", "GET, POST");
        send(x, 405, "application/problem+json",
                "{\"detail\":\"Method not allowed\"}");
    }

    private static void redirect(HttpExchange x) throws IOException {
        x.getResponseHeaders().set("Location", "/items");
        x.sendResponseHeaders(307, -1);
        x.close();
    }

    private static void send(HttpExchange x, int status,
                             String type, String body) throws IOException {
        byte[] bytes = body.getBytes(StandardCharsets.UTF_8);
        x.getResponseHeaders().set(
                "Content-Type", type + "; charset=utf-8");
        x.sendResponseHeaders(status, bytes.length);
        try (OutputStream output = x.getResponseBody()) {
            output.write(bytes);
        }
    }
}
```

**Intentional limitations:** This is a simulated server for reading HTTP. It does not parse JSON, persist data, limit body sizes, enforce concurrency controls, authenticate, or fully implement `Accept`/`If-None-Match` per spec. Never copy this handling pattern into production. JDK `HttpServer` is meant for simple testing/debugging.

Compile and run in the first terminal:

```bash
javac HttpJourneyLab.java
java HttpJourneyLab
```

If your JDK/setup requires declaring the `jdk.httpserver` module, run `javac --add-modules jdk.httpserver HttpJourneyLab.java` and `java --add-modules jdk.httpserver HttpJourneyLab`.

### 3.2. Testing Each Behavior and Explaining the Outcome

**Experiment 1 — GET and reading the message:**

```bash
curl -i 'http://127.0.0.1:8085/items' -H 'Accept: application/json'
```

Expect: `200 OK`, `Content-Type: application/json; charset=utf-8`, `ETag: "items-v1"`, `Cache-Control`, `Vary: Accept`, and JSON. `-i` shows both response headers and body. Identify which method the request used, what format the server sent, and what role ETag plays.

**Experiment 2 — Conditional request and 304:**

```bash
curl -i 'http://127.0.0.1:8085/items' -H 'If-None-Match: "items-v1"'
```

Expect: `304 Not Modified`, carrying `ETag` yet **no new body**. This illustrates a cache check; `curl` does not retain the body from Experiment 1.

**Experiment 3 — Content negotiation:**

```bash
curl -i 'http://127.0.0.1:8085/items' -H 'Accept: text/plain'
```

Expect: `406 Not Acceptable`. The lab server only offers JSON and rejects `text/plain`. If a server also offered a text representation, it could pick that instead of returning `406`.

**Experiment 4 — Wrong request media type:**

```bash
curl -i 'http://127.0.0.1:8085/items' -H 'Content-Type: text/plain' --data 'hello'
```

`--data` makes curl use `POST` when no method is specified. Expect: `415 Unsupported Media Type` because the endpoint expects the body to be declared as JSON. This validates **request `Content-Type`**, not `Accept`.

**Experiment 5 — Simulated resource creation:**

```bash
curl -i 'http://127.0.0.1:8085/items' -H 'Content-Type: application/json' --data '{"name":"Pen"}'
```

Expect: `201 Created`, `Location: /items/2`, body `{"id":2}`. In the lab, the server does not actually store or validate the object; distinguish **observing a status** from proving a business operation persisted durably.

**Experiment 6 — Unsupported method:**

```bash
curl -i -X DELETE 'http://127.0.0.1:8085/items'
```

Expect: `405 Method Not Allowed` and `Allow: GET, POST`. Do not confuse with `404`: the resource path exists, yet this method is unsupported by the handler.

**Experiment 7 — Redirect and method preservation:**

```bash
curl -i 'http://127.0.0.1:8085/legacy-items'
curl -i -L 'http://127.0.0.1:8085/legacy-items'
```

The first command shows `307 Temporary Redirect` with `Location: /items`. The second follows redirects, showing both the redirect response and final response with `-i -L`. For `307`, if the original request were `POST`, compliant clients must keep method and body when redirecting; `301/302` have varying historical behaviors across clients. When testing redirects with real auth, guard target destinations and credential forwarding.

**Experiment 8 — Measuring only status and time:**

```bash
curl -sS -o /dev/null -w 'status=%{http_code} time=%{time_total}s\n' 'http://127.0.0.1:8085/items'
```

This command suits Bash; on Windows replace `/dev/null` with `NUL`. It prints basic metadata only, without replacing detailed traces when diagnosing DNS/TLS/proxies. The lab uses loopback HTTP, so **no TLS session** exists to observe here.

### 3.3. Reading Responses with Java HttpClient

Create `HttpJourneyClient.java` to compare against `curl`:

```java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;

public class HttpJourneyClient {
    public static void main(String[] args) throws Exception {
        HttpClient client = HttpClient.newBuilder()
                .connectTimeout(Duration.ofSeconds(3))
                .followRedirects(HttpClient.Redirect.NEVER)
                .build();

        HttpRequest request = HttpRequest.newBuilder()
                .uri(URI.create("http://127.0.0.1:8085/items"))
                .timeout(Duration.ofSeconds(5))
                .header("Accept", "application/json")
                .GET()
                .build();

        HttpResponse<String> response = client.send(
                request, HttpResponse.BodyHandlers.ofString());

        System.out.println("HTTP version: " + response.version());
        System.out.println("Status: " + response.statusCode());
        System.out.println("ETag: " +
                response.headers().firstValue("ETag").orElse("(none)"));
        System.out.println("Body: " + response.body());
    }
}
```

Run:

```bash
javac HttpJourneyClient.java
java HttpJourneyClient
```

Key observations: Java returns a response object with `statusCode()` and `headers()`; the code uses `BodyHandlers.ofString()` to read the body. To process real JSON, use a proper parser and validate `Content-Type`, charset, and schema. For very large payloads or long streams, avoid reading everything into a `String` by default.

**Criteria-based extension:** Update the client to issue three requests with `If-None-Match`, `Accept: text/plain`, and `/legacy-items`. Record status/body for each. Enable `followRedirects(HttpClient.Redirect.NORMAL)` to see the difference, while explicitly defining your real app's redirect policy before enabling it automatically.

### 3.4. From Lab Observations to Real Application Principles

| Lab Observation | Questions When Bringing to a Project |
|---|---|
| `200` with JSON | Is the schema stable? How does the client handle missing/extra fields, parse errors, and charsets? |
| `201` with `Location` | Did the resource actually persist? Will POST retries create duplicates? |
| `304` | Does the client have a cache to reuse? How are `Vary` and privacy handled? |
| `406` and `415` | Are `Accept`/`Content-Type` contracts explicit? Are error messages standardized? |
| `307` | Can redirect loops or host switches happen? Does the client preserve method and protect tokens? |
| `405` | Which methods does the endpoint advertise? Is `Allow` accurate? |
| Timeout/connection reset | Did the request reach the server? Is auto-retrying safe? |
| `ETag`/`Cache-Control` | Might client/proxy caches store sensitive data? |

## 4. Path 1: Deepening HTTP Client Development in Java

This path fits when integrating external APIs, calling microservices, building SDKs, writing batch jobs, or making clients resilient to network failures. From the lab, expand along these engineering questions:

1. **Building valid requests:** URI encoding, methods, request headers, `BodyPublishers`, JSON serialization, secure authentication channels, never hardcoding secrets.
2. **Reading responses accurately:** status codes, `Content-Type`, `BodyHandlers`, JSON/schemas, bodyless vs. body-bearing responses, `4xx`/`5xx` branches.
3. **Controlling time:** connect timeouts vs. total request timeouts; setting deadlines, cancellation, and resource cleanup.
4. **Redirects and security:** choosing redirect policies, host/scheme checks, sensitive header forwarding, and hop limits.
5. **Smart retries:** separating transient connection errors, timeouts, and `429`/`503` from permanent errors; exponential backoff, jitter, `Retry-After`, idempotency. Never auto-retry payment POSTs unless the server guarantees deduplication.
6. **Load and resources:** connection reuse, HTTP/2 where supported, concurrency limits, async `sendAsync`, body streaming, and backpressure.
7. **Observability:** request/correlation IDs, timings, statuses, error classification; never log raw `Authorization`, cookies, auth codes, or personal data.

A production-ready HTTP client wrapper needs clear policies for timeouts, retries, redirects, and error mapping. `sendAsync` returns a `CompletableFuture` for async workflows, yet **async does not automatically mean faster** on every workload, nor does it eliminate the need to bound concurrent requests.

**Practice project:** Write `CatalogApiClient` calling a mock API; parse JSON, enforce timeouts and cancellation, avoid retrying non-idempotent operations, and collect `method/route/status/duration` metrics. Test against a mock server returning `200`, `429` with `Retry-After`, `500`, and dropped connections. Deliverables include a "retry or not, and why" decision table alongside secret-redacted logs.

## 5. Path 2: Designing REST APIs

**REST** is an architectural style built around resources, representations, and constraints such as a uniform interface, statelessness, and cacheability. HTTP is a protocol with specific methods and headers. A JSON-over-HTTP API **does not automatically become fully RESTful** just because its URLs use nouns.

Practice along these dimensions:

| Dimension | What to Practice |
|---|---|
| **Resource modeling** | `/orders`, `/orders/{orderId}`, collections, subresources, relationships; designing stable URIs |
| **Method semantics** | `GET` read, `POST` create/process, `PUT` replace, `PATCH` partial edit, `DELETE` remove; handling retries |
| **Response contract** | `201 + Location`, `204` when bodyless, `400/401/403/404/409/422` semantically; consistent error format |
| **Representations** | `Content-Type`, `Accept`, schemas, versioning, pagination, filtering/sorting, charsets |
| **Caching & concurrency** | `ETag`, `If-None-Match`, `If-Match`, `304`, and `412 Precondition Failed` when preconditions are used |
| **Security & operations** | Authn/authz, rate limiting, idempotency, private data caching, tracing, API docs, contract testing |

Example order management API:

```http
POST /v1/orders HTTP/1.1
Host: api.example.test
Content-Type: application/json
Accept: application/json

{"items":[{"sku":"BOOK-1","quantity":1}]}
```

```http
HTTP/1.1 201 Created
Location: /v1/orders/42
Content-Type: application/json

{"id":42,"status":"created"}
```

Subsequently, `GET /v1/orders/42` can return `200` with `ETag: "order-42-v3"`; updates can use `If-Match` to prevent concurrent overwrites when the server implements preconditions. This exercise ties **method + status + headers + body + cache** into one coherent contract.

**Practice project:** Design a task or order management API with collections/items, pagination, filters, structured errors, authn/authz, ETags, and tests for concurrent update races. Write an OpenAPI spec and test error/redirect branches, not only the `200` happy path.

## 6. Path 3: SSE for One-Way Updates from Server

**Server-Sent Events (SSE)** uses a **long-lived HTTP response** for the server to stream sequential events to the client; primary data flow is **server → client**. In browsers, `EventSource` consumes `text/event-stream` events and typically reconnects automatically per protocol rules. Client-to-server actions like starting commands, commenting, or updating data still use regular separate HTTP requests (`POST`/`PUT`...).

SSE fits job progress, notifications, processing status, and live metrics that do not need continuous bidirectional messaging. Example message (blank lines separate events):

```http
HTTP/1.1 200 OK
Content-Type: text/event-stream; charset=utf-8
Cache-Control: no-cache

id: 41
event: progress
data: {"percent":20}

id: 42
event: progress
data: {"percent":50}

: keep-alive comment

```

`id` is an event identifier the server can use for resumption; `event: progress` names the event type; one or more `data:` lines form the payload; lines starting with a colon are comments and trigger no JavaScript event. When disconnected, SSE clients can send `Last-Event-ID` on reconnect; **the server must store/replay events** to avoid gaps. Never assume SSE provides exactly-once delivery out of the box.

Browser client:

```javascript
const stream = new EventSource("/events");

stream.addEventListener("progress", (event) => {
  const value = JSON.parse(event.data);
  console.log("Progress:", value.percent);
});

stream.onerror = () => {
  console.log("SSE encountered an issue; check connection and retry policy");
};

// When events are no longer needed:
// stream.close();
```

Topics to study further:

- **True streaming:** Server flushes each event without buffering the whole response; gateways/proxies/CDNs can buffer data and break real-time delivery.
- **Reconnection:** Event IDs, event retention policy, reconnect intervals, deduplication, and ordering.
- **Access control:** SSE requests still require authn/authz; CORS applies when `EventSource` calls another origin. Standard `EventSource` does not let you set arbitrary request headers like `fetch`, requiring compatible auth design.
- **Performance:** Long-lived connections, connection/stream limits, and proxy timeouts; HTTP/2 multiplexing can help in some deployments.
- **Operations:** Server cleanup on client disconnect, heartbeats, and resource caps. Never emit secrets into event data or logs.

**Practice project:** Build a simulated task flow where `POST /jobs` returns `202 Accepted` and an ID, and `GET /jobs/{id}/events` streams SSE updates from 0–100%. Test network drops/reconnects, duplicate events, proxy buffering, and stream termination. Keep `GET /jobs/{id}` to fetch current snapshot state for reconciliation.

## 7. Path 4: WebSocket for Bidirectional Communication

**WebSocket** establishes a communication session capable of sending messages in **both directions** over a long-lived connection. Commonly over HTTP/1.1, the client sends an **HTTP Upgrade handshake** and the server agrees with `101 Switching Protocols`; afterward, traffic flows as **WebSocket frames** rather than per-message HTTP requests/responses with status codes.

Simplified HTTP/1.1 WebSocket handshake example:

```http
GET /ws HTTP/1.1
Host: api.example.test
Upgrade: websocket
Connection: Upgrade
Sec-WebSocket-Version: 13
Sec-WebSocket-Key: dGhlIHNhbXBsZSBub25jZQ==
Origin: https://app.example.test

```

```http
HTTP/1.1 101 Switching Protocols
Upgrade: websocket
Connection: Upgrade
Sec-WebSocket-Accept: s3pPLMBiTxaQ9kYGzzhZRbK+xOo=

```

This is the **HTTP/1.1** upgrade mechanism. WebSockets can also be bootstrapped over HTTP/2 (extended `CONNECT`) and newer supporting protocols, so do not assume every WebSocket handshake uses status `101` identically.

Browser client example:

```javascript
const socket = new WebSocket("wss://api.example.test/ws");

socket.addEventListener("open", () => {
  socket.send(JSON.stringify({ type: "subscribe", channel: "orders" }));
});

socket.addEventListener("message", (event) => {
  console.log("Message:", event.data);
});

socket.addEventListener("close", (event) => {
  console.log("Socket closed:", event.code, event.reason);
});
```

WebSocket suits chat, live collaboration, presence, interactive tools, or patterns where both sides actively push messages. It demands more application-layer design than an HTTP `GET`:

1. **Message contract:** `type`, version, payload, application errors, message IDs, and ordering.
2. **Lifecycle:** handshake, auth, protocol-level ping/pong, session close, reconnect, resume after drops.
3. **Flow control:** caps on message count, size, rate, and slow-consumer handling.
4. **Scaling:** managing long-lived connections, load balancing, cross-node broadcasting, pub/sub as needed.
5. **Security:** use `wss://` on untrusted networks; validate `Origin` for browser connections, plus **server-side** authn and authz. Browser WebSocket APIs do not follow `fetch`-style CORS, and checking Origin alone does not authenticate non-browser clients. Avoid placing bearer tokens in query URLs where logs capture them.

**Practice project:** Build a small chat room with `join`, `message`, and `leave` events; test disconnects, fast senders, expired sessions, and reconnects. Design rules to avoid duplicate message handling if operations must be preserved. Do not choose WebSockets merely for "realtime" when periodic status polling suffices.

## 8. Choosing HTTP Request–Response, REST, SSE, or WebSocket?

These **are not four mutually exclusive alternatives**. An HTTP client sends requests; REST is an API design style; SSE is one-way event streaming over HTTP; WebSocket is a bidirectional protocol. One product often combines several.

| Primary Need | Usually Appropriate Option | Why |
|---|---|---|
| Loading lists, CRUD records, calling partner APIs | HTTP request–response with fitting REST/HTTP contracts | Clear requests, familiar statuses/headers/caching, broad tooling |
| Making a Java HTTP client reliable under network faults | Master `java.net.http.HttpClient` first | Timeouts, retries, redirects, concurrency, and body streaming are foundational |
| Client occasionally asks "anything new?" | HTTP polling at sensible intervals | Simple, cache-friendly, easy to operate for low-frequency needs |
| Server continuously pushes notifications/progress to browser | SSE | One-way, clean event format, leverages HTTP |
| Both client and server frequently push messages | WebSocket | Low-latency bidirectional channel once established |
| Reading current resource state plus receiving live updates | REST/HTTP `GET` + SSE or WebSocket | GET fetches snapshot; stream delivers deltas; enables resync after disconnects |

Decisions typically start with **data direction and recovery requirements**: who initiates messages, at what frequency, whether replay is needed, whether servers must retain connection state, what current proxies support, and whether operations can monitor long-lived connections.

```mermaid
flowchart TD
    A[Application needs data exchange] --> B{Needs continuous updates?}
    B -->|No| C[HTTP request-response / REST fits]
    B -->|Yes| D{Who needs to send proactively?}
    D -->|Mainly server to client| E[SSE + HTTP for actions]
    D -->|Frequently both directions| F[WebSocket]
    C --> G[Design HTTP client + timeout/cache/retry]
    E --> H[Design reconnect and replay]
    F --> I[Design message protocol and flow control]
```

### Questions to Answer Before Choosing

- Does the system truly need near-real-time updates, or is 10–30 second polling sufficient?
- If the network drops for 30 seconds, must the client **replay every missed event**, or is the latest snapshot enough?
- How many concurrent connections will exist? What are the limits and timeouts of current proxies/CDNs/load balancers?
- Is the data sensitive? Where do authentication and authorization run on reconnect?
- Are clients browsers, mobile apps, or Java backends? How do HTTP/2, SSE, WebSocket support, and network policies differ?
- Do you need binary messages, two-way control, or strict message ordering?

## 9. Recommended Practice Roadmap After This Module

You do not need to learn every technology at once. Progress from **accurate HTTP** to the **right abstraction for your problem**.

| Stage | Target Competency | Self-Verification Deliverable |
|---|---|---|
| **A. Solidify HTTP** | Read raw request–response, method/status/header/body, conditional cache, redirects, content negotiation, connection errors | Result table for Experiments 1–8; explain every status without guessing |
| **B. Java HTTP client** | Timeouts, redirect policies, JSON/schemas, retries/idempotency, async, observability | Client with tests for `2xx`, `4xx`, `5xx`, timeouts, invalid JSON, redirects |
| **C. REST design** | Resources, contracts, validation, authentication, pagination, caching, concurrency control | CRUD API with OpenAPI, ETags, and contract tests |
| **D. Realtime when needed** | Understand data direction, SSE reconnect/replay, WebSocket lifecycle and message handling | Either an SSE progress app **or** WebSocket chat app, tested with disconnects |

Readiness signal to advance: you can predict expected statuses/headers/bodies, build a reproducible test, read logs without exposing credentials, and describe how the client reacts to network failures or valid server errors.

## 10. Comprehensive Exercises and Suggested Answers

**Exercise 1 — `204` yet client hits JSON error.** A Java client calls `DELETE /items/7`, server returns `204 No Content`. Code reads the body, parses JSON, and throws EOF. What went wrong?

**Hint:** `204` succeeded with no response body. The client must branch on status and endpoint contract before parsing JSON.

**Exercise 2 — Duplicate POST.** A client's `POST /payments` times out after sending. The client auto-retries and creates two transactions. Why?

**Hint:** A client timeout does not prove the server didn't process it. `POST` is not idempotent by default; you need **server-enforced** idempotency keys, request tracking, and reconciliation for uncertain outcomes.

**Exercise 3 — `304` with no JSON.** You manually add `If-None-Match` in `curl` and the server returns `304`. Is this a server bug?

**Hint:** No. `304` is a bodyless cache-validation response; a stored representation is needed to reuse. Manual `curl` commands do not manage a local cache.

**Exercise 4 — Client sends JSON yet server returns `415`.** The request has a valid JSON body, yet `Content-Type` is `text/plain`. What do you fix?

**Hint:** Declare `Content-Type: application/json` when the API expects JSON. `Accept: application/json` does not replace `Content-Type`.

**Exercise 5 — Redirect loses body.** A login POST hits a `302` redirect and a client switches to GET, dropping the request body. What do you inspect?

**Hint:** Check redirect status, `Location`, client follow-redirect behavior, and endpoint compatibility. For redirects requiring method/body preservation, `307`/`308` provide the right semantics; never forward credentials to unfamiliar hosts.

**Exercise 6 — Dashboard needs progress updates every 2 seconds.** Users only watch progress, while clicking "Start" submits once. Is WebSocket mandatory?

**Hint:** No. `POST` to start the task plus SSE or polling for progress can be simpler. Consider WebSockets when frequent bidirectional messaging or interactive control is needed.

**Exercise 7 — SSE drops at event #40.** On reconnect, the client starts receiving event #45. What is needed so events 41–44 are not lost?

**Hint:** Event IDs plus server-side event storage/replay; client deduplication and snapshot reconciliation. Reconnecting alone does not automatically replay missed events.

**Exercise 8 — WebSocket connected yet no `HTTP 200` per message.** Is HTTP broken?

**Hint:** No. After the handshake, messages travel as WebSocket frames. Applications define their own acks/errors/message IDs if needed; HTTP statuses apply only during protocol establishment.

## 11. End-of-Module Self-Assessment

Check off when you can **explain and demonstrate with examples**, not merely recite definitions:

- [ ] I separate DNS/connection/TLS failures from HTTP responses carrying `4xx`/`5xx` statuses.
- [ ] I read URL, method, status, headers, and body, and know HTTP/2/3 preserve HTTP semantics despite different wire transport than HTTP/1.1.
- [ ] I distinguish safe, idempotent, and safely retryable business operations.
- [ ] I know when `Accept`, `Content-Type`, and `Content-Encoding` apply, and explain how `406` differs from `415`.
- [ ] I distinguish `Cache-Control`, `ETag`, `If-None-Match`, `Vary`, and the meaning of `304`.
- [ ] I inspect each redirect hop and understand method-switching and credential-leakage risks.
- [ ] I configure timeouts/redirects in a Java HTTP client and read `statusCode()`, `headers()`, and `body()`.
- [ ] I inspect requests with `curl`/Network/logs without leaking tokens, cookies, or personal data.
- [ ] I understand REST concerns resource design and HTTP semantics, not merely JSON.
- [ ] I can choose SSE for server → client streams or WebSocket for bidirectional streams, with appropriate reconnect/recovery plans.
- [ ] I can build a minimal experiment to prove a claim rather than guessing from a single log line.

**Learning conclusion:** The foundation of client–server integration is a chain of verifiable decisions: **the client builds a semantically valid request → the connection delivers it → the server builds an appropriate response → the client handles status/headers/body accurately → caching, redirects, timeouts, and retries are controlled**. Once this chain is solid, REST, SSE, and WebSockets become tools selected for concrete needs rather than buzzwords chosen by trend.
