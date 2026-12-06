# Drawing a Request–Response Diagram from a Browser or Java Application to a Server

A single button click in a browser or a call to `HttpClient.send(...)` in Java can trigger multiple events: domain name resolution, connection setup, sending an HTTP request, server processing and returning an HTTP response, the browser/application reading the body, and potentially sending additional requests due to redirects, cache revalidation, or loading subresources.

In this hands-on exercise, you will **collect evidence from a real transaction**, then **draw a request–response diagram** rather than merely memorizing `GET` and `200 OK` syntax. The diagram must accurately show the participants, message ordering, URL/method, status code, important headers, body, HTTP version, and the role of the connection. You can follow the **browser (DevTools)** track, the **Java HttpClient** track, or do both to compare.

This is a **capstone hands-on practice** within the scope of HTTP request–response fundamentals: from URLs, methods, status codes, headers, bodies, HTTP/1.1–HTTP/3, and connections to caching, redirects, content negotiation, and transport errors. The examples use a **self-hosted local server**, so you can perform the exercises in a test environment without modifying data on a real website.

## 1. Objectives, Deliverables, and Passing Criteria

After completing this exercise, you need to produce:

1. **A trace table** recording at least one real HTTP request–response pair: timestamp or sequence order, method, URL/path, status, headers, body, and HTTP version when observable.
2. **A sequence diagram** from the browser or Java client to the server, distinguishing the **connection phase** from the **HTTP phase**.
3. **An extended diagram** for at least one scenario: cache/`304`, redirect/`302`, or HTTP error/`503`.
4. **A short explanation** confirming where the request starts and ends, which side decides the status, which data belongs in the body, and which points are only assumptions.
5. **A checklist** ensuring the diagram matches the observed evidence; do not invent servers/CDNs/DNS if the trace does not prove their presence.

| Level | Expected Outcome |
| --- | --- |
| Basic | Correctly draws `Client → Server: GET` and `Server → Client: 200 + body` |
| Intermediate | Distinguishes request line/status line, header/body; includes accurate URL and method |
| Proficient | Includes connection, cache/redirect, HTTP version, and distinguishes HTTP errors from transport errors |
| Advanced | Shows multiple requests over the same connection/stream, proxy if observed, and explains conditional branches |

**Safety note:** Only interact with test servers or websites/APIs you are authorized to access. Do not include `Authorization` values, login session cookies, API tokens, URLs with secret parameters, or personal data in your submission.

## 2. Distinguishing Layers Before You Start Drawing

A diagram easily goes wrong when everything is lumped together into an "HTTP request." In reality, the following steps belong to **different layers**.

| Step | Participants | Which Layer? | What to Show |
| --- | --- | --- | --- |
| URL parsing | Browser/Java client | Application | Scheme, host, port, path, query |
| Domain name resolution | Client, DNS resolver (if needed) | DNS | Hostname → IP address; may already be cached |
| TCP connection setup | Client, server | Transport | May reuse an existing connection |
| TLS setup when using HTTPS/TCP | Client, server | Security | Encryption and server authentication |
| QUIC/TLS setup when using HTTP/3 | Client, server | Transport/security | Do not draw as a TCP handshake |
| Sending HTTP request | Client → server | HTTP | Method, target, fields, content if any |
| Processing request | Server/backend application | Server-side application | Locate resource, check permissions, select representation |
| Returning HTTP response | Server → client | HTTP | Status, fields, body if any |
| Consuming data | Browser/Java client | Application | Render JSON/HTML, update UI, handle errors |
| Redirect/cache/subresources | One or more components | HTTP and application | May generate additional requests |

**Drawing rule:** The `GET /...` arrow is an HTTP message; arrows for "TCP handshake", "TLS handshake", and "DNS lookup" are **not** HTTP requests. With `http://127.0.0.1:8080` in the lab, **there is no TLS**, and the client **does not need to perform a DNS lookup for a hostname** because the URL already contains an IP address.

### 2.1. What Does a Concrete URL Carry?

Example with a URL:

```text
https://shop.example.test:443/api/items/42?lang=vi
|-----|   |---------------| |-| |-----------| |-----|
 scheme           host       port    path       query
```

- **Scheme `https`** indicates communication over HTTPS, not plaintext HTTP.
- **Host** is the name used for routing and may require DNS; **port** is explicitly specified or inferred from the scheme if omitted.
- **Path `/api/items/42`** identifies the target path; **query `lang=vi`** is part of the target URI.
- **Method** such as `GET` **is not part of the URL**; it is a property of the request.
- A fragment such as `#details` belongs on the client side and **is not sent in the HTTP request target**.

If the URL is `http://127.0.0.1:8080/api/items/42`, then the scheme is `http`, the host is the loopback IP, the port is `8080`, there is no query, and no TLS is established.

## 3. Reading the Shape of an HTTP/1.1 Pair Before Drawing

Example **request** to an API:

```http
GET /api/items/42 HTTP/1.1
Host: 127.0.0.1:8080
Accept: application/json

```

Example **response**:

```http
HTTP/1.1 200 OK
Content-Type: application/json; charset=utf-8
ETag: "item-42-v1"
Cache-Control: private, no-cache
Content-Length: 23

{"id":42,"name":"Book"}
```

This is a **simplified example**; it does not mean a real trace contains only these exact fields or in that exact order. The JSON body contains **23 ASCII bytes**. An HTTP server may automatically add `Date` or other fields; use the actual values from your runtime environment when submitting.

| Position | Request | Response |
| --- | --- | --- |
| Start line (HTTP/1.1) | `GET /api/items/42 HTTP/1.1` | `HTTP/1.1 200 OK` |
| Header/field section | `Host`, `Accept` | `Content-Type`, `ETag`, `Cache-Control`, `Content-Length` |
| Blank line | Separates headers and body | Separates headers and body |
| Content/body | This `GET` request has no body | 23 bytes of JSON |
| Semantics | Client requests a representation | Server selects and provides a representation |

In HTTP/1.1 on the wire, each header line ends with **CRLF** (two bytes `\r\n`). The blank line after the headers ends the header section; the body is determined by message framing rules. **Do not** count Java `String.length()` characters instead of UTF-8 bytes if there are Vietnamese or multibyte characters.

### 3.1. A Request May Have No Body

The `GET` in the example **carries no request content**, yet it still has an HTTP response carrying JSON. Do not draw an arrow sending JSON from the client if the client actually only sends `GET`. If you switch to `POST`/`PUT`, the request may carry a body and you need to draw the corresponding arrow.

### 3.2. A Status May Have No Body

`304 Not Modified` and `204 No Content` **have no response content**. Do not draw "empty JSON" alongside those two statuses. Conversely, `404` or `503` **may** have a response body describing the error, depending on the server.

## 4. Preparing the Lab Environment

You only need:

- **JDK 11 or newer** if doing the lab with the Java server and the Java HttpClient track.
- **A browser with DevTools/Network** if choosing the browser track.
- **A terminal** to run the Java program and optionally `curl`.
- An unused local port, such as `8080`.

| Component | In This Lab |
| --- | --- |
| Server | Java `HttpServer` built into the JDK `jdk.httpserver` module |
| Resource URL | `http://127.0.0.1:8080/api/items/42` |
| Redirect URL | `http://127.0.0.1:8080/redirect` |
| HTTP error URL | `http://127.0.0.1:8080/error` |
| JSON response | `{"id":42,"name":"Book"}` |
| Validator | `ETag: "item-42-v1"` |
| HTTP version | The lab server serves HTTP/1.1; no TLS/HTTP/2/HTTP/3 |

You can **skip running the server yourself** and use an authorized test endpoint, though the statuses and headers may differ from the examples. Record the **actual trace**, and do not alter measurements to "match the sample."

## 5. Creating a Minimal HTTP Server to Observe

Create `TraceServer.java` in **your own lab directory** and enter the following code. This is learner-run code for practice, requiring no frameworks or external dependencies.

```java
import com.sun.net.httpserver.HttpExchange;
import com.sun.net.httpserver.HttpServer;
import java.io.IOException;
import java.io.OutputStream;
import java.net.InetSocketAddress;
import java.nio.charset.StandardCharsets;

public class TraceServer {
    private static final String ETAG = "\"item-42-v1\"";
    private static final byte[] BOOK =
            "{\"id\":42,\"name\":\"Book\"}"
                    .getBytes(StandardCharsets.UTF_8);

    static void sendJson(HttpExchange exchange, int status, String json)
            throws IOException {
        sendJson(exchange, status, json.getBytes(StandardCharsets.UTF_8));
    }

    static void sendJson(HttpExchange exchange, int status, byte[] bytes)
            throws IOException {
        exchange.getResponseHeaders().set(
                "Content-Type", "application/json; charset=utf-8");
        exchange.sendResponseHeaders(status, bytes.length);
        try (OutputStream out = exchange.getResponseBody()) {
            out.write(bytes);
        }
    }

    static void handle(HttpExchange exchange) throws IOException {
        String method = exchange.getRequestMethod();
        String path = exchange.getRequestURI().getPath();
        String validator = exchange.getRequestHeaders()
                .getFirst("If-None-Match");

        System.out.printf("%s %s, If-None-Match=%s%n",
                method, path, validator);

        try {
            if (!"GET".equals(method)) {
                exchange.getResponseHeaders().set("Allow", "GET");
                sendJson(exchange, 405,
                        "{\"error\":\"method_not_allowed\"}");
                return;
            }

            if ("/api/items/42".equals(path)) {
                exchange.getResponseHeaders().set(
                        "Cache-Control", "private, no-cache");
                exchange.getResponseHeaders().set("ETag", ETAG);

                // Demonstrates exact matching of a single ETag only.
                if (ETAG.equals(validator)) {
                    exchange.sendResponseHeaders(304, -1);
                    return;
                }

                sendJson(exchange, 200, BOOK);
                return;
            }

            if ("/redirect".equals(path)) {
                exchange.getResponseHeaders().set(
                        "Location", "/api/items/42");
                exchange.sendResponseHeaders(302, -1);
                return;
            }

            if ("/error".equals(path)) {
                exchange.getResponseHeaders().set("Retry-After", "5");
                sendJson(exchange, 503,
                        "{\"error\":\"demo_unavailable\"}");
                return;
            }

            sendJson(exchange, 404, "{\"error\":\"not_found\"}");
        } finally {
            exchange.close();
        }
    }

    public static void main(String[] args) throws IOException {
        HttpServer server = HttpServer.create(
                new InetSocketAddress("127.0.0.1", 8080), 0);
        server.createContext("/", TraceServer::handle);
        server.start();
        System.out.println("Open http://127.0.0.1:8080/api/items/42");
    }
}
```

**Intentional limitations of the learning server:** The `If-None-Match` branch only performs an **exact match against a single ETag string**; it does not implement full weak comparison, validator lists, wildcards, authorization, cache storage, or content negotiation per RFC 9110. Do not use this code as a production HTTP server.

### 5.1. Compile and Start

In the directory containing the file:

```bash
javac --add-modules jdk.httpserver TraceServer.java
java --add-modules jdk.httpserver TraceServer
```

Keep the server terminal window running during your experiments. If port `8080` is already in use by another application, change the port number **consistently in both the code and the URL**, then run it again. If you cannot use the JDK, you can still complete the browser track using an authorized test API.

### 5.2. Quick Check with curl (Optional)

```bash
curl -i -v http://127.0.0.1:8080/api/items/42
```

Expected **semantics**, not exact response bytes: status `200`, body `{"id":42,"name":"Book"}`, ETag `"item-42-v1"`, and JSON `Content-Type`. The ordering and formatting of other headers may be determined by the HTTP server library.

## 6. Track A: Recording Traces Directly in the Browser

### 6.1. Open Network Before Navigating

1. Open your browser and open Developer Tools (e.g., `F12` or the developer menu).
2. Select the **Network** tab to view requests.
3. Enable **Preserve log** if you want to observe multiple steps, especially redirects.
4. For the cache exercise, **leave "Disable cache" unchecked**; if cache is completely disabled, you might not observe `304` revalidation.
5. Enter the URL `http://127.0.0.1:8080/api/items/42` and load the page.

The browser may generate **subrequests** such as favicon, browser extensions, or other resources. **Select only the target request** (path `/api/items/42`) when building the basic table and diagram.

### 6.2. Where to Look in Network

| Display Section | Information to Record | Question for Drawing |
| --- | --- | --- |
| General / Headers | Request URL, method, status | Which URI did the client call, and what status did the server return? |
| Request Headers | `Accept`, `Host`/authority, `If-None-Match` if present | Which representation did the client request, and was it conditional? |
| Response Headers | `Content-Type`, `ETag`, `Cache-Control`, `Location` if present | How did the server describe the content or request a redirect? |
| Response / Preview | Current JSON or HTML | Is there actual response content? |
| Timing | Queueing, DNS, connect, SSL, waiting, download phases **if shown by the tool** | Is there evidence of a new connection or a reused one? |
| Protocol / Version | HTTP/1.1, h2, or h3 **if provided by the tool** | How is it represented on the wire? |
| Remote address | Connected peer address **if visible** | Is the connection going through a proxy/CDN or not? |
| Initiator | Navigation, script, stylesheet... | What triggered the request? |

**If an item is not displayed**, record "not observed"—do not fabricate a DNS/TLS duration or assume the protocol is HTTP/2. Applications may connect through a proxy, service worker, or cache that is not visible from a single row.

### 6.3. Creating the Initial Trace Table

Fill in the table using the results from your machine:

| Order | Sender → Receiver | HTTP Message / Event | Observable Evidence |
| --- | --- | --- | --- |
| 1 | Browser → local server | `GET /api/items/42` | Network: method, Request URL |
| 2 | Local server → browser | `200 OK` | Network: status |
| 3 | Local server → browser | `ETag`, `Content-Type`, JSON body | Response Headers and Response |
| 4 | Browser | Render/display JSON | Page content or Preview |

Connection steps such as DNS/TCP/TLS should **only be added to the table if applicable and supported by evidence**. With the loopback URL `http://127.0.0.1:8080`, there is no TLS. If Network displays "DNS" time as 0 or shows no data, that is not evidence of an actual DNS query crossing the network.

### 6.4. Drawing the First Diagram

Copy the Mermaid template and replace labels with your trace data:

```mermaid
sequenceDiagram
    autonumber
    actor U as User
    participant B as Browser
    participant S as Local HTTP server
    U->>B: Navigate to /api/items/42
    Note over B,S: Plaintext HTTP over loopback TCP; no TLS
    B->>S: GET /api/items/42
    Note right of B: Accept / request headers
    S-->>B: 200 OK + Content-Type + ETag
    Note over S,B: Body: {"id":42,"name":"Book"} (23 bytes)
    B-->>U: Display representation
```

**Reading the diagram:** A solid arrow pointing toward the server is a **request**; a dashed arrow returning is a **response**. The response includes status, metadata, and body. Do not draw three separate responses just because status, headers, and body appear in different tabs.

## 7. Track B: Java HttpClient Sending and Logging HTTP Request–Response

If choosing the Java track, create `TraceClient.java` in the lab directory. The example uses **Java 11+ HttpClient**, requiring no dependencies outside the JDK. The client sends a normal GET, then a GET with `If-None-Match`, and tests a redirect.

```java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;

public class TraceClient {
    static void log(String label, HttpResponse<byte[]> response) {
        System.out.println("=== " + label + " ===");
        System.out.println("Request URL: " + response.uri());
        System.out.println("Protocol: " + response.version());
        System.out.println("Status: " + response.statusCode());
        System.out.println("Content-Type: " + response.headers()
                .firstValue("Content-Type").orElse("(none)"));
        System.out.println("ETag: " + response.headers()
                .firstValue("ETag").orElse("(none)"));
        System.out.println("Location: " + response.headers()
                .firstValue("Location").orElse("(none)"));
        System.out.println("Body bytes: " + response.body().length);
        System.out.println("Body text: " + new String(
                response.body(), StandardCharsets.UTF_8));
    }

    public static void main(String[] args) throws Exception {
        URI item = URI.create("http://127.0.0.1:8080/api/items/42");
        URI redirect = URI.create("http://127.0.0.1:8080/redirect");

        HttpClient client = HttpClient.newBuilder()
                .followRedirects(HttpClient.Redirect.NEVER)
                .build();

        HttpRequest first = HttpRequest.newBuilder(item)
                .header("Accept", "application/json")
                .GET()
                .build();
        System.out.println("SEND GET " + item);
        HttpResponse<byte[]> firstResponse = client.send(
                first, HttpResponse.BodyHandlers.ofByteArray());
        log("First GET", firstResponse);

        String etag = firstResponse.headers()
                .firstValue("ETag").orElse(null);
        if (etag != null && firstResponse.statusCode() == 200) {
            HttpRequest conditional = HttpRequest.newBuilder(item)
                    .header("Accept", "application/json")
                    .header("If-None-Match", etag)
                    .GET()
                    .build();
            System.out.println("SEND GET " + item
                    + " with If-None-Match=" + etag);
            HttpResponse<byte[]> checked = client.send(
                    conditional, HttpResponse.BodyHandlers.ofByteArray());
            log("Conditional GET", checked);
            if (checked.statusCode() == 304) {
                System.out.println("Reuse prior body: "
                        + new String(firstResponse.body(),
                                StandardCharsets.UTF_8));
            }
        }

        HttpRequest redirectRequest = HttpRequest.newBuilder(redirect)
                .GET()
                .build();
        System.out.println("SEND GET " + redirect);
        HttpResponse<byte[]> redirectResponse = client.send(
                redirectRequest, HttpResponse.BodyHandlers.ofByteArray());
        log("Redirect with NEVER policy", redirectResponse);

        // Another client is allowed to follow redirects automatically.
        HttpClient following = HttpClient.newBuilder()
                .followRedirects(HttpClient.Redirect.NORMAL)
                .build();
        HttpResponse<byte[]> finalResponse = following.send(
                redirectRequest, HttpResponse.BodyHandlers.ofByteArray());
        log("Final response after redirect", finalResponse);
    }
}
```

Compile and run while the server is still running:

```bash
javac TraceClient.java
java TraceClient
```

### 7.1. Expected Results for the Java Track

| Request | Typical Status in Lab | What Is Observed |
| --- | --- | --- |
| First GET | `200` | **23-byte** JSON body, server-issued ETag |
| GET with `If-None-Match` from first run | `304` | **0-byte response body**, application retains prior JSON |
| GET `/redirect` with `Redirect.NEVER` | `302` | `Location: /api/items/42`, does not follow redirect automatically |
| GET `/redirect` with `Redirect.NORMAL` | Final response usually `200` | Client automatically sends an additional request following `Location` |

The program prints **status, protocol, select response fields, and body bytes**; it does not directly expose every wire header byte or the DNS/TCP handshake. With the local server, the protocol is typically HTTP/1.1; when working with a real server supporting HTTP/2 or HTTP/3, version negotiation depends on the client and connection, not merely on the API name.

### 7.2. Java Client Diagram

```mermaid
sequenceDiagram
    autonumber
    participant J as Java HttpClient
    participant S as Local HTTP server
    J->>S: GET /api/items/42
    S-->>J: 200 + ETag "item-42-v1" + 23-byte JSON
    Note over J: Store body and ETag
    J->>S: GET /api/items/42 + If-None-Match
    S-->>J: 304 Not Modified, no body
    Note over J: Reuse retained body
    J->>S: GET /redirect
    S-->>J: 302 + Location: /api/items/42
    Note over J: Redirect.NEVER: stop at 302
```

If `Redirect.NORMAL` is enabled, add **a new GET request** after the `302` response. Do not draw `Location` as if the server automatically sends the body of the new URI without the client issuing a second request.

## 8. Complete Diagram for an HTTPS Request over the Internet

The local lab uses plaintext HTTP, whereas an Internet model may involve DNS, TCP/TLS, a proxy, or a CDN. When describing an HTTPS request **over TCP** (HTTP/1.1 or HTTP/2) with a new connection, you can use this conceptual template:

```mermaid
sequenceDiagram
    autonumber
    actor U as User
    participant B as Browser / Java client
    participant D as DNS resolver
    participant S as HTTPS origin
    U->>B: Open https://shop.example.test/api/items/42
    opt Hostname resolution needed
        B->>D: DNS query shop.example.test
        D-->>B: IP address
    end
    opt No suitable existing connection
        B->>S: TCP setup (not HTTP)
        B->>S: TLS handshake (not HTTP)
    end
    B->>S: GET /api/items/42 + HTTP request fields
    S-->>B: 200 OK + response fields + content
    B-->>U: Display / process representation
    Note over B,S: Connection may be reused for subsequent requests
```

This is a **conceptual** diagram, not a capture of DNS or TLS packets. In practice:

- DNS may be **cached in the application/OS/resolver**, so not every HTTP request triggers a DNS query.
- TCP/TLS may be **reused**; a second request does not necessarily open a new connection.
- There may be a **proxy, CDN, service worker, connection pool**, or multiple backends. Only add a component when the architecture is known or observed in the trace.
- Browsers may fetch **HTML and multiple subresources** over separate requests/streams. Draw all of them if the task scope covers the whole page; if analyzing only the main API call, state the scope clearly.
- HTTP/3 uses **QUIC integrated with TLS**, not a separate TCP handshake as in this diagram; how to distinguish them is covered later.

### 8.1. If There Is a Reverse Proxy or CDN

```mermaid
sequenceDiagram
    participant C as Browser / Java client
    participant P as Proxy / CDN (if actually present)
    participant O as Origin
    C->>P: GET /api/items/42
    alt Valid cache hit
        P-->>C: 200 + stored content
    else Cache needs to query origin
        P->>O: GET or conditional GET
        O-->>P: 200 + new body or 304 + metadata
        P-->>C: Response matching client request
    end
```

**Note:** The origin may return `304` to the proxy, while the proxy can still return **`200` with a stored body** to the client if the client's request was unconditional and the cache is allowed to use the validated copy. The two HTTP hops **do not have to share the same status**.

## 9. Extended Scenario 1: Cache and 304 Not Modified

The lab server returns:

```http
ETag: "item-42-v1"
Cache-Control: private, no-cache
```

`private` restricts which caches may store the response; `no-cache` **is not `no-store`**. Under cache semantics, a stored response may need to be **revalidated before reuse**.

The Java client in Section 7 explicitly sends:

```http
GET /api/items/42 HTTP/1.1
Host: 127.0.0.1:8080
If-None-Match: "item-42-v1"

```

The lab server returns:

```http
HTTP/1.1 304 Not Modified
ETag: "item-42-v1"
Cache-Control: private, no-cache

```

There is no body after the blank line. The server does not retransmit the 23 bytes of JSON. The client uses its **existing representation**; in a standards-compliant HTTP cache, the stored response also has its metadata updated per RFC 9111 when appropriate.

### 9.1. Draw Both Request Rounds Instead of Only the Second

```mermaid
sequenceDiagram
    participant C as Client
    participant O as Origin
    C->>O: GET /api/items/42
    O-->>C: 200 + ETag v1 + 23-byte JSON
    Note over C: Store representation and validator
    C->>O: GET + If-None-Match "item-42-v1"
    O-->>C: 304 Not Modified + metadata, no body
    Note over C: Reuse matching stored representation
```

**Do not** draw `304` as a response containing `{}` or `null`. In browsers, caching may show results differently in DevTools; do not claim every reload sends a conditional request when cache modes, policies, or browsers differ.

### 9.2. If the ETag Does Not Match

To observe a normal response, you can try:

```bash
curl -i \
  -H 'If-None-Match: "some-other-version"' \
  http://127.0.0.1:8080/api/items/42
```

The lab server will return `200` with the current body because the sample value does not match the validator. **Do not infer that the resource changed** just because you intentionally sent a non-matching ETag; you changed the request condition, not the underlying data.

## 10. Extended Scenario 2: Redirect Generates an Additional Request–Response Pair

Open in the browser:

```text
http://127.0.0.1:8080/redirect
```

The server returns `302 Found` with `Location: /api/items/42`. Browsers typically follow redirects for GET navigation and issue a new request to the target URL.

```mermaid
sequenceDiagram
    participant B as Browser
    participant S as Server
    B->>S: GET /redirect
    S-->>B: 302 Found + Location: /api/items/42
    Note over B: Resolve target URL from Location
    B->>S: GET /api/items/42
    S-->>B: 200 OK + 23-byte JSON
```

If DevTools only shows the final request, enable **Preserve log** and repeat the test. In Java, `HttpClient`'s default redirect policy is `NEVER`; the sample code demonstrates both stopping at `302` and following with `Redirect.NORMAL`.

**Do not conflate status semantics arbitrarily:** `301`, `302`, `303`, `307`, and `308` are all redirect statuses but have different method/semantic rules. For the `GET` track in the lab, following `302` leads to another `GET`; do not assume the same applies unchanged to every `POST`/`PUT`.

## 11. Extended Scenario 3: HTTP Error Differs from Connection Error

Open `http://127.0.0.1:8080/error` while the server is running. The server intentionally returns **`503 Service Unavailable`** with an error JSON and `Retry-After`:

```mermaid
sequenceDiagram
    participant C as Client
    participant S as Lab server
    C->>S: GET /error
    S-->>C: 503 Service Unavailable + Retry-After: 5
    Note over C: Valid HTTP response and error body received
```

Distinguish between:

| Observation | Complete HTTP Response Received? | How to Draw? |
| --- | --- | --- |
| `404 Not Found` | Yes, if the server returned a status | Response arrow `404` |
| `503 Service Unavailable` | Yes, if the server returned a status | Response arrow `503` and body if present |
| Connection refused when server is not running | **No** HTTP response from server | Failed connection arrow; **do not invent `503`** |
| DNS lookup failure on wrong hostname | **No** HTTP response from origin | Record name resolution error, do not draw `404` |
| TLS certificate error | **Not necessarily** an HTTP request to origin | Record TLS error, do not draw as an HTTP status |
| Timeout/stream reset | May have no complete HTTP response | Mark where it stopped; processing state is uncertain |

`Retry-After: 5` in the example **suggests a delay in seconds** before retrying when appropriate; clients should not retry endlessly or generate heavy load. For a write request that times out, reconcile whether the operation already took place before resending automatically.

## 12. Content Negotiation and Vary in Diagrams

A single URL can return different representations based on request fields. Theoretical example:

```http
GET /manual HTTP/1.1
Host: docs.example.test
Accept: application/json
Accept-Language: vi

```

The response might have:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Content-Language: vi
Vary: Accept, Accept-Language
Content-Length: 16

{"title":"HTTP"}
```

If the client changes `Accept: text/html`, the server might select HTML. If it changes `Accept-Language: en`, the server might select English. `Vary` tells caches which fields participate in **selecting a stored response**. Validators like `ETag` apply within the scope of the **selected representation** and do not imply that all variants are identical.

**Note:** The local server in Section 5 **does not implement negotiation**; it returns the same JSON regardless of `Accept`. Only draw separate JSON/HTML branches when you are actually using a server/API with that mechanism or explicitly label it as a **"hypothetical scenario."**

```mermaid
sequenceDiagram
    participant C as Client
    participant S as Negotiating server (illustrative)
    C->>S: GET /manual + Accept: application/json
    S-->>C: 200 + Content-Type: application/json
    C->>S: GET /manual + Accept: text/html
    S-->>C: 200 + Content-Type: text/html
    Note over C,S: Two selected representations may differ
```

## 13. Same Semantics, Different Transport in HTTP/1.1, HTTP/2, and HTTP/3

| Criterion | HTTP/1.1 | HTTP/2 | HTTP/3 |
| --- | --- | --- | --- |
| Method and target | Request line, `Host` | Pseudo-headers `:method`, `:scheme`, `:authority`, `:path` | Similar pseudo-headers |
| Header fields | CRLF-terminated text lines | HEADERS frames, HPACK | HEADERS frames, QPACK |
| Response status | `HTTP/1.1 200 OK` | `:status: 200` | `:status: 200` |
| Content data | Body per HTTP/1.1 framing | DATA frames on HTTP/2 streams | DATA frames on QUIC streams |
| Underlying transport | TCP | TCP | **QUIC**, does not use TCP |
| Typical security | Plaintext HTTP or HTTPS/TLS | Usually TLS when used in browsers | QUIC integrates TLS |
| Reuse/concurrency | Connections can be reused; a connection does not multiplex like h2/h3 | Multiplexes streams | Multiplexes streams over QUIC |
| GET/200/304/302 semantics | Per RFC 9110 | **Unchanged** | **Unchanged** |

If the browser reports the protocol as `h2` or `h3`, DevTools may still display **"request headers" and "response headers"** in a human-readable format. **Do not** assume those lines appear literally on the wire like HTTP/1.1.

### 13.1. Logical Diagram for HTTP/2 or HTTP/3

```text
REQUEST HEADERS:
  :method: GET
  :scheme: https
  :authority: shop.example.test
  :path: /api/items/42
  accept: application/json

RESPONSE HEADERS:
  :status: 200
  content-type: application/json
RESPONSE DATA:
  {"id":42,"name":"Book"}
```

This is a **logical description**, not captured packet bytes. HTTP/2 and HTTP/3 use different framing; pseudo-headers do not exist in an HTTP/1.1 request line.

### 13.2. How to Draw HTTP/3

```mermaid
sequenceDiagram
    participant C as HTTP/3 client
    participant S as HTTP/3 server
    opt New connection needed
        C->>S: QUIC + TLS handshake
    end
    C->>S: HEADERS: :method GET, :path /api/items/42
    S-->>C: HEADERS: :status 200
    S-->>C: DATA: representation content
    Note over C,S: HEADERS/DATA over stream, no TCP
```

With the same HTTP semantics, `GET` is still GET, `200` is still success, and `304` still has no response content. **Do not draw two TCP handshakes or a new connection per stream** if the actual protocol is HTTP/3.

## 14. Trace Collection Template to Avoid Missing Components

Fill in your own values:

| Field to Record | Your Result | Evidence Source |
| --- | --- | --- |
| Client | Browser / Java HttpClient | Tool/program name |
| Scheme, host, port | … | Request URL |
| Path, query | … | URL or request target |
| Method | … | Request Headers / Java request |
| Protocol | HTTP/1.1 / h2 / h3 / not visible | DevTools / `response.version()` |
| Actual DNS lookup? | Yes / no / unverified | Timing or relevant log |
| New connection? | Yes / reused / unclear | Timing / connection info |
| TLS/QUIC | Yes / no / unclear | Scheme and actual protocol |
| Notable request headers | … | Trace |
| Request body | None / type and byte count | Trace |
| Response status | … | Response |
| Notable response headers | … | Trace |
| Response body | … bytes / none | Response / Java byte array |
| Redirect/cache/error? | … | Status, `Location`, `ETag`, timing |
| Second request generated? | Yes / no, why | Network log / Java program |

**Principle:** "Unverified" is a better answer than **fabricating fake measurements**. Timing and protocol can vary depending on browser, OS, proxy, and configuration.

## 15. Common Diagram Mistakes and How to Fix Them

| Diagram Mistake | Why Is It Wrong? | How to Fix |
| --- | --- | --- |
| Drawing a DNS query for every request | DNS may be cached; IP URLs do not need hostname resolution | Put DNS step in an "if needed" branch |
| Drawing TLS for `http://127.0.0.1` | Plaintext HTTP has no TLS | Only draw TLS when the connection actually uses appropriate security |
| Drawing HTTP/3 running over TCP | HTTP/3 uses QUIC | Show QUIC/TLS, not TCP |
| Every request has a TCP handshake | Connection pooling/keep-alive may reuse connections | Add a "new connection if needed" branch |
| GET request carries JSON when code sends no body | Confusing request body with response body | The 23-byte JSON belongs to the `200` response |
| `304` sends fresh JSON | `304` has no response content | Retain body from an appropriate stored response |
| `302` has only one request followed by the target page | Redirects require the client to make a new request when following | Draw two requests and two responses |
| Calling `503` a TCP timeout | The server already returned an HTTP status | Distinguish HTTP errors from transport errors |
| Using the same status for origin–proxy and proxy–browser | The two hops may have different responses | Draw each hop clearly |
| Setting `Content-Length` equal to Java character count | UTF-8 has multibyte characters | Count bytes using the actual encoding |
| DevTools shows h2 but diagram writes raw HTTP/1.1 | H2 uses HEADERS/DATA and pseudo-headers | Use logical descriptions if no packet trace is available |
| Writing fabricated DNS/TLS timings | No evidence in trace | Mark as not observed |
| Dropping query from target URI | Query can affect the response | Write the full URL/path/query |
| Treating `Vary` as the response body | Vary is a response field used for cache selection | Place it in metadata |
| Inventing a new ETag by incrementing version | ETag is an opaque validator issued by the origin | Use the actual value from the server |

## 16. Graduated Practice Exercises

### Exercise 1 — Basic Single-GET Diagram

**Prompt:** Use a browser or Java to call `/api/items/42`. Record one request/response pair and draw the diagram.

**Required:** Client, server, method, path, status, `Content-Type`, and body (23 bytes in the lab). Distinguish a bodyless request from a response with a body.

**Self-check:** Count the HTTP arrows between client and server. For a normal GET, there must be **at least one request and one response**; the "render/display" step is client-side, not a third request.

### Exercise 2 — Diagram with Conditional Request and 304

**Prompt:** Use the Java client or `curl`:

```bash
curl -i \
  -H 'If-None-Match: "item-42-v1"' \
  http://127.0.0.1:8080/api/items/42
```

**Required:** First GET to obtain the ETag, second GET with `If-None-Match`, `304` response, and reusing the old body **if an appropriate stored response exists**.

**Model answer:** The diagram in Section 9 is the template. Do not draw 304 containing 23 bytes of JSON.

### Exercise 3 — Redirect Diagram

**Prompt:** Call `/redirect` and observe the request chain when the client **is allowed to follow redirects**.

**Required:** `GET /redirect → 302 Location → GET /api/items/42 → 200`.

**Model answer:** That is **two HTTP request–response pairs**. If the Java client is configured with `Redirect.NEVER`, there is only the first pair; note the configuration clearly in the diagram.

### Exercise 4 — Distinguishing HTTP Errors and Transport Errors

**Prompt:** Compare calling `/error` with calling `127.0.0.1:8080` when the server is stopped.

**Required:** The first case has response status `503`; the second case usually has **no HTTP response** from the local server, likely connection refused.

**Model answer:** Do not draw `503` for connection refused. A status must come from an actual HTTP response.

### Exercise 5 — Conditional HTTPS or HTTP/3 Model

**Prompt:** Capture an HTTPS trace you are authorized to observe. Draw the positions of DNS/TLS/TCP or QUIC **according to the actual protocol**. If DevTools provides no evidence of a step, note "possible/not observed."

**Required:** One HTTP request–response pair, method, path, protocol, and connection section **without overclaiming**.

**Model answer:** The diagram in Section 8 fits HTTPS over TCP when creating a new connection; the diagram in Section 13 fits HTTP/3, though both are **conceptual templates** that must be verified against evidence.

### Exercise 6 — Content Negotiation and Cache

**Prompt:** Against another server that supports negotiation, send two requests to the same URI with different `Accept` or `Accept-Language` headers; record actual `Content-Type`, `Vary`, and ETag.

**Required:** Two separate requests, different selected representations if applicable, and a note explaining why caches must not serve the wrong variant.

**Model answer:** The template in Section 12 shows JSON and HTML can be two different representations; **do not claim the local lab server supports negotiation**.

## 17. Diagram Self-Grading Rubric (100 Points)

| Component | Points | Criteria |
| --- | ---: | --- |
| Correct client, server, and arrow order | 20 | Request/response arrows not reversed; post-redirect request not omitted |
| URL, method, status | 20 | Accurately identifies scheme/host/path/query, method, and actual status |
| Headers and body | 20 | Correctly identifies `ETag`/`Location`/`Content-Type` and body presence/absence |
| DNS/TCP/TLS/QUIC layer and protocol | 15 | Separates connection from HTTP; does not fabricate steps missing from trace |
| Cache/redirect/error branch | 15 | Includes at least one extended scenario with accurate semantics |
| Evidence and explanation | 10 | Clear trace table, assumptions marked, no sensitive data exposed |
| **Total** | **100** | Passing requires core details to match the trace |

**Encouraged:** If actual results differ from the sample, record the difference and a verifiable reason—for example, the browser served from disk cache without sending a new HTTP request, or Java `HttpClient` did not follow redirects automatically. A right diagram is one that **reflects actual behavior**, not one forced to look like 200 in every case.

## 18. Quick Check Questions and Answers

**Q1.** Are a DNS lookup and a TLS handshake two HTTP requests?

**Answer:** No. They belong to name resolution and security/connection setup; an HTTP request only begins when the client sends an HTTP message.

**Q2.** The URL is `http://127.0.0.1:8080/api/items/42`. Should you draw a TLS handshake?

**Answer:** No. This is plaintext HTTP. The URL already uses the loopback IP address, so there is no need to draw a hostname DNS query across the network.

**Q3.** The browser receives `200` with a JSON body. Which direction does the JSON arrow go?

**Answer:** **Server → browser** in the response. The example GET request sends no JSON body.

**Q4.** Does a `304` response carry the body `{"id":42,"name":"Book"}`?

**Answer:** No. `304` has no response content; the client/cache uses the matching previously stored representation if available.

**Q5.** When receiving `302 Location`, is a new request needed to fetch the target URL's content?

**Answer:** Yes, if the client decides to follow the redirect. Draw a new request–response pair; `Location` itself is not the target page's content.

**Q6.** How do `503` and connection refused differ?

**Answer:** `503` is an **HTTP response** from the server; connection refused occurs when an appropriate connection cannot be established, with **no HTTP `503` response**.

**Q7.** Does HTTP/2 have a raw request line `GET /... HTTP/1.1` on the wire?

**Answer:** No. HTTP/2 uses pseudo-headers, HEADERS/DATA frames, and streams; DevTools may render a human-friendly view.

**Q8.** Does HTTP/3 use a TCP handshake like HTTP/1.1?

**Answer:** No. HTTP/3 runs over **QUIC**, which integrates TLS and does not use TCP.

**Q9.** A response has `Content-Length: 23` and Java receives a 23-character string; is the byte count guaranteed to be 23?

**Answer:** Only guaranteed for single-byte characters in the corresponding encoding, like the ASCII JSON in the example. With Vietnamese UTF-8, the byte count can be **greater than** `String.length()`.

**Q10.** Does every button click open a new TCP connection?

**Answer:** No. Clients can reuse connections or streams. Check protocol, connection pool, and trace.

**Q11.** If a URI has both JSON and HTML representations, can a cached JSON body be served for an `Accept: text/html` request?

**Answer:** Not by default. Caches must respect metadata like `Vary` and stored response selection rules.

**Q12.** When the browser automatically fetches a favicon, should it be included in the main API request diagram?

**Answer:** Not necessary if the scope is only the main API request. If drawing the **full page load journey**, draw the favicon as a separate request and state the scope clearly.

## 19. Pre-Submission Checklist

- [ ] Lesson name, context, and practice URL are clearly stated.
- [ ] Diagram has the correct **client** and **server**; request/response arrows are not reversed.
- [ ] Method, path/query, and status come from the trace, not guesses.
- [ ] Important headers are included, and body **presence**, **absence**, or **0 bytes** is clearly indicated.
- [ ] DNS/connection/TLS/QUIC are separated from HTTP messages.
- [ ] Protocol is noted when observed; HTTP/2/3 are not depicted as raw HTTP/1.1 on the wire.
- [ ] Redirects include the follow-up request if the client follows `Location`.
- [ ] `304` has no response body and references an appropriate stored representation source if reuse is drawn.
- [ ] `503` is distinguished from timeout/connection refused.
- [ ] Any unobserved proxy, CDN, DNS query, or timing is marked as an assumption.
- [ ] No cookies, tokens, or sensitive data are included in the submission.
- [ ] Includes trace table, at least two diagrams (basic and extended), explanation, and self-grading.

## Key Takeaways

- An **HTTP request–response pair** consists of method/target/fields/content (if any) from client → server and status/fields/content (if any) in the opposite direction.
- **DNS, TCP, TLS, and QUIC are not HTTP requests**. Only draw steps consistent with the URL, protocol version, and observed evidence.
- **Cache hits, conditional GET/`304`, redirects, and subresources** can make the flow differ from the "one action = one GET + one 200" model.
- **`304` and `204` have no response content**; `302` only points the client to another URI, requiring a new request if followed; `503` is an HTTP status, unlike a connection error.
- **HTTP/1.1, HTTP/2, and HTTP/3 preserve method/status/field semantics**, while differing in request line/pseudo-headers, message framing, and TCP/QUIC.
- A diagram is only valuable when it **matches the real trace**. Unobserved steps must be marked as assumptions or optional.

### References

- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110): URL/target resource, methods, status codes, representation metadata, conditional requests, and content negotiation.
- [RFC 9111 — HTTP Caching](https://www.rfc-editor.org/rfc/rfc9111): stored responses, freshness, cache validation, ETag, and `Vary`.
- [RFC 9112 — HTTP/1.1](https://www.rfc-editor.org/rfc/rfc9112): request line, status line, CRLF, headers, body/framing, and persistent connections.
- [RFC 9113 — HTTP/2](https://www.rfc-editor.org/rfc/rfc9113): HEADERS/DATA frames, pseudo-headers, streams, and HPACK.
- [RFC 9114 — HTTP/3](https://www.rfc-editor.org/rfc/rfc9114): HTTP semantics over QUIC, streams, and QPACK.
- [Java 11 HttpClient — Java SE API](https://docs.oracle.com/en/java/javase/11/docs/api/java.net.http/java/net/http/HttpClient.html): sending requests, reading status/headers/body, and redirect policies.
- [Java HttpServer — JDK API](https://docs.oracle.com/en/java/javase/11/docs/api/jdk.httpserver/com/sun/net/httpserver/HttpServer.html): minimal HTTP server for local practice.
