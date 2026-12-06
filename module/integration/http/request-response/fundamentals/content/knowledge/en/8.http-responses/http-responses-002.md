# Informational (Interim) Responses and Final Responses

Sending a single HTTP request does not necessarily produce only **one response header block**. The server may send one or more **informational (interim) responses** (`1xx` class) while still processing the request, before sending a **final response** to report the outcome. A special case is `101 Switching Protocols`: once the protocol upgrade is accepted, the connection switches to another protocol and does not continue with a conventional HTTP response.

Across the HTTP request–response journey—from URL, method, headers, and body to connections and HTTP versions—distinguishing these two response types helps the client:

- Avoid mistaking `100 Continue` or `103 Early Hints` for task completion/success.
- Know **when to proceed with sending the request body** if using `Expect: 100-continue`.
- Understand why multiple response codes may appear for the same request in logs.
- Handle caching, redirects, content negotiation, and transport errors based on the **final code**, except in the `101` protocol-switch case.
- Detect situations where a stream is interrupted after an interim response **before any final result arrives**.

## 1. One Request, Multiple Responses: Message Ordering

In a standard HTTP exchange:

1. The client sends a request to a URL with a method and request headers. Depending on the method, the request may include a body.
2. The server **may** send `1xx` responses, each carrying a status code and optionally headers, but **no response content/body**.
3. The server sends a final response with a status code **outside the `1xx` class** (typically `2xx`, `3xx`, `4xx`, or `5xx`).
4. The client processes the status, headers, and body of the final response according to the method and HTTP semantics. If the connection remains usable, it can serve another request.

```mermaid
sequenceDiagram
    participant C as HTTP client
    participant S as HTTP server
    C->>S: Request (method, URL, headers)
    opt Server has interim information
        S-->>C: 1xx + headers, no body
        S-->>C: Additional 1xx (if any)
    end
    S-->>C: Final status (2xx/3xx/4xx/5xx) + headers
    opt Final response permits and has content
        S-->>C: Response content
    end
    Note over C,S: 101 Switching Protocols is an exception: switches protocol
```

Here, **final response** means *the final outcome of a specific request*. It does not necessarily mean success: `404 Not Found` and `503 Service Unavailable` are still final responses. `302 Found` is also the final response to the initial request; if the client follows the redirect, it sends a **new request** to a different URI and receives a separate response for that new request.

> Log-reading rule: do not treat the **first** status code that appears as the request's outcome. Identify the response that concludes the HTTP exchange, or detect a `101` protocol switch.

## 2. What Is an Informational Response?

An **informational response** is a response with a status code from `100` to `199`. It provides early signals such as "ready to receive body," "processing," or "subresource hints." The client normally must continue waiting for the final response after an interim message.

| Code | Name | What does it signal? | What should the client do? |
|---|---|---|---|
| `100 Continue` | Continue | The server received the initial part of the request and permits sending the intended content | Send the rest of the request body, then wait for the final response |
| `101 Switching Protocols` | Switching Protocols | The server agrees to switch protocols via the upgrade mechanism | Transition connection handling to the new protocol; **do not wait for a conventional final HTTP response** |
| `102 Processing` | Processing | Extension status previously used in WebDAV to indicate an operation is still in progress | If encountered, keep waiting for the result; rare in general HTTP |
| `103 Early Hints` | Early Hints | The server sends early metadata, typically `Link`, so the client can preload resources | May act on the hints, but still wait for the final response to determine the outcome |

Not every server emits `1xx`, and not every HTTP client exposes them in high-level APIs. A simple transaction typically sees only `200 OK` or another final code. **The absence of `1xx` does not indicate an error.**

Key properties:

- **No response body:** in HTTP/1.1, each `1xx` header block ends with a blank line (`CRLF CRLF`); the next bytes belong to the subsequent exchange stage, not a body of the `1xx`.
- **Multiple interim responses are possible:** e.g., early hints and continue processing before the final response. Never assume at most one `1xx` exists.
- **Does not guarantee a successful outcome:** `100 Continue` can precede `422 Unprocessable Content`, and `103 Early Hints` can precede `404 Not Found`.
- **Does not close the connection on its own:** ordinary `1xx` messages are in-progress signals. They do not mean the request is finished.
- **`101` exception:** this response belongs to `1xx` but marks the transition point to another protocol rather than waiting for a conventional final HTTP response.

## 3. `100 Continue` and the `Expect: 100-continue` Mechanism

### 3.1. The Problem: Large Bodies and Early Rejection

Suppose a client plans to upload a large file via `POST /files`. If the server could reject the request based solely on the request headers, sending the entire file before knowing the outcome wastes bandwidth and time. The client can add:

```http
POST /files HTTP/1.1
Host: upload.example.test
Content-Type: application/octet-stream
Content-Length: 1048576
Expect: 100-continue

```

In this example, the client sends the **request line and headers first**, pausing before sending the 1,048,576 bytes of content. If the server accepts proceeding to the content-sending phase, it may reply:

```http
HTTP/1.1 100 Continue

```

The client then sends the 1,048,576-byte request body, and the server processes it and returns the outcome, for example:

```http
HTTP/1.1 201 Created
Location: /files/7ac9
Content-Length: 0

```

Sequence diagram:

```mermaid
sequenceDiagram
    participant C as Client
    participant S as Server
    C->>S: POST /files + headers + Expect: 100-continue
    S-->>C: 100 Continue
    C->>S: Send request body
    S-->>C: 201 Created + Location (final)
```

`100` confirms the server permits **continuing transmission of the request content**; it does **not** guarantee the file is valid, that the server will store it, or that the final result will be `2xx`. After receiving the full content, the server can still return `400`, `409`, `413`, `415`, `422`, or `5xx`.

### 3.2. The Server Can Send a Final Response Before Receiving the Body

If the request is rejected right from the headers, the server can return a **final** response instead of `100`:

```http
HTTP/1.1 413 Content Too Large
Content-Type: text/plain; charset=utf-8
Connection: close

Upload exceeds limit.
```

This example uses `Connection: close` to show the server closing the connection after responding in HTTP/1.1. Upon receiving an early final response, the client should not blindly continue sending the full body. Depending on the protocol, transfer state, and connection policy, the client/server must also handle any unsent or unread content to keep connection handling safe.

If the server does not support the expectation sent, it may reply `417 Expectation Failed`. A client cannot assume **every** server will return `100`: a server might send a final response directly, and a client may proactively send content after a timeout to avoid stalling if a server stays silent. Exact timeouts and behavior depend on the HTTP library.

### 3.3. Common Misconceptions About `100`

| Wrong inference | Correct understanding |
|---|---|
| "Seeing `100` means the upload succeeded." | Not yet; you must wait for the final response, such as `201` or `422`. |
| "The client only sends the body once it has definitely received `100`." | Many clients enforce a wait timeout; a server might not send `100`, and the client must avoid waiting forever. |
| "The server received the entire file before returning `100`." | `100` is normally sent **before** receiving the request body. |
| "Getting `100` guarantees the request reached the origin server." | A proxy/gateway may handle it; determining the response source requires inspecting the full path. |

In HTTP/1.1, when a request carries `Expect: 100-continue` and content, the client can hold back the body briefly. On persistent connections, deciding who reads/sends the remaining body is part of framing and connection reuse management.

## 4. `103 Early Hints`: Guiding the Client to Prepare Early

An HTML page may require CSS, JavaScript, or fonts. While the server prepares the final response, it can notify the client early about resources it **might** need:

```http
GET /dashboard HTTP/1.1
Host: www.example.test
Accept: text/html

HTTP/1.1 103 Early Hints
Link: </assets/app.css>; rel=preload; as=style
Link: </assets/app.js>; rel=preload; as=script

HTTP/1.1 200 OK
Content-Type: text/html; charset=utf-8
Connection: close

<!doctype html>
<html><head><title>Dashboard</title></head><body>...</body></html>
```

This illustrates the **message ordering** for clarity: the client sends `GET`, the server sends `103` first, then sends `200` with the HTML. In practice, each HTTP/1.1 response header block ends with a blank line. `Connection: close` in the example clarifies delimiting the body via connection close in HTTP/1.1.

If the client supports Early Hints, it can proactively fetch the CSS/JS while the server is still generating the HTML. This **may** improve rendering time, though there is no guarantee browsers will act on every hint.

### What `103` Does Not Guarantee

- Does not guarantee the final response will be `200`; the server could subsequently return `302`, `404`, or `500`.
- Is not the page body and must not be rendered as the final HTML.
- Does not replace `Cache-Control`, `Content-Type`, `Set-Cookie`, CORS, or security policies that apply to the **final response**. Hints are tentative information; clients should not treat them as final policy.
- Is not required to appear exactly once. A server may send multiple `103` responses, or none at all.

`103` is especially useful when a server or CDN takes time to assemble a page while already knowing its subresources. Be careful with hints pointing to sensitive or user-specific resources; an HTTP client may begin requesting hinted resources before seeing the final outcome.

## 5. `101 Switching Protocols`: An Important Exception

`101 Switching Protocols` is used when the server accepts a request to **change protocols** on an HTTP/1.1 connection, such as a WebSocket handshake:

```http
GET /chat HTTP/1.1
Host: ws.example.test
Upgrade: websocket
Connection: Upgrade
Sec-WebSocket-Version: 13
Sec-WebSocket-Key: dGhlIHNhbXBsZSBub25jZQ==

HTTP/1.1 101 Switching Protocols
Upgrade: websocket
Connection: Upgrade
Sec-WebSocket-Accept: s3pPLMBiTxaQ9kYGzzhZRbK+xOo=

[WebSocket frames begin here]
```

The `Upgrade`, `Connection`, and `Sec-WebSocket-*` headers belong to that handshake. After the blank line terminating the `101` headers, both sides communicate using the **WebSocket protocol**, without expecting an additional `200 OK` or `204 No Content` for that original HTTP request.

Key points to remember:

- `101` **belongs to `1xx`**, but receives special handling: switching protocols ends the HTTP/1.1 phase of the exchange.
- The upgrade only succeeds if the handshake is valid under the target protocol; `101` alone does not bypass all validation steps of that protocol.
- **HTTP/2 and HTTP/3 do not use `101`** in the HTTP/1.1 upgrade style. For example, WebSocket over HTTP/2 uses an *extended CONNECT* mechanism with its own rules; do not copy HTTP/1.1's `101` handshake verbatim.
- If the server rejects the upgrade and returns `400`, `403`, or another final code, the client handles it as a normal HTTP response.

If monitoring tools lump all `1xx` codes into "waiting for final," they will falsely report timeouts for connections that have validly transitioned to WebSocket. Handle `101` in a separate branch.

## 6. Final Responses: The Outcome of a Specific Request

A final response is the response a client uses to evaluate how the request was handled. It normally has a status code outside `1xx`:

| Final class | Examples | How the client interprets it |
|---|---|---|
| `2xx` Success | `200 OK`, `201 Created`, `204 No Content` | Succeeded under the **specific code's semantics**; `204` has no body |
| `3xx` Redirection / cache conditional | `302 Found`, `307 Temporary Redirect`, `304 Not Modified` | Final outcome of the current request; may require a new request or using cache |
| `4xx` Request-side issue | `400 Bad Request`, `401 Unauthorized`, `429 Too Many Requests` | Check request, authentication, rate limiting |
| `5xx` Server / intermediary error | `500 Internal Server Error`, `503 Service Unavailable`, `504 Gateway Timeout` | Consider logging, bounded retries, and idempotency |

Two distinct milestones must be separated:

**Completion of the current HTTP request:** receiving `307 Temporary Redirect` with `Location: /new-path` means you have the final response for this request. If the client follows the instruction, it sends **another request** to `/new-path`; that new request may itself receive `103` followed by `200`.

**Completion of receiving content:** with `200`, the body may continue arriving after the status and headers. It must be read completely according to framing or stream rules. If the connection drops mid-body, the client has seen the **final code** but has not necessarily received a **complete response**.

### 6.1. A Final Response Does Not Always Have a Body

Several cases have no response content:

- `204 No Content` and `304 Not Modified`.
- Responses to a `HEAD` request.
- Responses with status `205 Reset Content`.
- Successful responses to `CONNECT` when establishing a tunnel under that method's rules.

For `304`, the final response reports that the validator matched and the client may use the cached representation per caching rules. No new body is needed. For `HEAD`, the server can return useful metadata without response content.

### 6.2. A Final Response Can Arrive Immediately

Servers are not required to send `100`, `103`, or any `1xx`. A typical request:

```http
GET /health HTTP/1.1
Host: api.example.test

HTTP/1.1 200 OK
Content-Type: text/plain; charset=utf-8
Content-Length: 2

OK
```

This is a valid exchange consisting of **a single final response**. Conversely, a forbidden request:

```http
GET /admin HTTP/1.1
Host: api.example.test

HTTP/1.1 403 Forbidden
Content-Length: 0

```

`403` is still final even though the server sends no body and no prior informational responses occurred.

## 7. Representation Across HTTP/1.1, HTTP/2, and HTTP/3

HTTP preserves the *informational* and *final* semantics across versions, while changing how messages are encoded on the wire.

| Aspect | HTTP/1.1 | HTTP/2 | HTTP/3 |
|---|---|---|---|
| Status code | Status line, e.g., `HTTP/1.1 103 Early Hints` | `:status` pseudo-header in HEADERS | `:status` in HEADERS over QUIC stream |
| Transmitting `1xx` | One or more header blocks, each with a status line and blank line | HEADERS frames for informational responses preceding final HEADERS | HEADERS frames for informational responses preceding final HEADERS |
| Transmitting body | Byte stream per HTTP/1.1 framing like `Content-Length` or chunked | DATA frames on the stream; stream completes per framing | DATA frames on the request stream; terminates per framing/stream |
| `101 Switching Protocols` | Used in appropriate upgrade mechanisms | `101` is not used | `101` is not used |

**Logical illustration** of HTTP/2 (not raw wire bytes):

```text
HEADERS  stream=5  :status=103
                   link=</app.css>; rel=preload; as=style
HEADERS  stream=5  :status=200
                   content-type=text/html
DATA     stream=5  "<html>..."
END_STREAM stream=5
```

With HTTP/2 and HTTP/3, do not scan text status lines off a socket to detect responses; the protocol library decodes frames and surfaces the corresponding information. Informational responses carry no separate DATA content; the final response's HEADERS begin the final response portion. `Connection: Upgrade` is HTTP/1.1 connection-management syntax and is not carried over directly to HTTP/2/3.

## 8. Proxies, CDNs, and Multi-Hop Exchanges

Along the path client → CDN → reverse proxy → application server, an intermediary may emit or forward informational responses. Therefore:

- Seeing `100 Continue` at the client only confirms **one hop along the path** permitted continuing; it does not prove the application server has received and validated the full body.
- `103 Early Hints` can be emitted at an intermediary so the client starts loading subresources before the backend completes the final response.
- Some proxies, libraries, or infrastructure do not forward or expose all `1xx` responses at the API layer. When analyzing logs, know where the telemetry was captured.
- Redirects across multiple hops create **distinct requests**, each with its own `1xx` and final response. Do not combine a `103` from the first hop with a `200` from the next hop into one transaction.

Two-step redirect example:

```mermaid
sequenceDiagram
    participant C as Client
    participant A as Server A
    participant B as Server B
    C->>A: GET /old
    A-->>C: 302 Found + Location: /new (final for /old)
    C->>B: GET /new
    B-->>C: 103 Early Hints (interim for /new)
    B-->>C: 200 OK + HTML (final for /new)
```

In the diagram, Server B represents where the new request is handled; in practice, the client may send both requests to the same host. The key point is that these are **two separate requests**, not two final responses for the same request.

## 9. When `1xx` Arrived Without a Final Response

This is a common failure-analysis scenario: the client sees an early response from the server but never receives the final outcome.

| Symptom | What is known for sure | What cannot be concluded |
|---|---|---|
| Received `100 Continue`, then timed out | An HTTP hop permitted sending the body | Whether the request succeeded or failed |
| Received `103 Early Hints`, then connection dropped | Early hint metadata arrived | Whether the final status would have been `200`, `404`, or `5xx` |
| Received `102 Processing`, then timed out | Received an in-progress signal | Whether the operation completed or failed |
| Received `200 OK`, but content cut off mid-stream | Final status `200` arrived | Cannot treat the downloaded body as complete |
| Received `101 Switching Protocols`, then WebSocket frames | HTTP handshake switched protocols (if valid) | Should not wait for another final HTTP response for the handshake |

Distinguish two conclusions:

1. **No final status received:** a connection error or timeout may leave the client unaware of the outcome. Do not invent a `500` or `504` code unless an actual HTTP response carrying that code was received.
2. **Final status received, but incomplete body:** the status was sent, yet the exchange failed while transferring content. For file downloads/streaming, verify byte counts, checksums, or protocol framing completion.

Especially for operations with side effects (creating orders, payments, writing data), a timeout after `100` or after sending the request body can happen **after the server already executed the operation**. Retries must account for idempotency and, if supported by the API, idempotency keys to avoid duplicate side effects.

## 10. Observing in Practice with curl and Java

### 10.1. Using curl to View Multiple Response Headers

Illustrative syntax against a test system; substitute a hostname, endpoint, and file in an environment you control:

```bash
# Observe headers and HTTP/1.1 exchange; endpoint may return 100, then final.
curl --http1.1 -v \
  -H 'Expect: 100-continue' \
  -H 'Content-Type: application/octet-stream' \
  --data-binary @large.bin \
  https://upload.example.test/files

# Reveal the redirect step clearly: omit -L to see the 3xx final status.
curl --http1.1 -i https://www.example.test/old

# Follow redirects if you want to inspect the request result at each hop.
curl --http1.1 -v -L https://www.example.test/old
```

In verbose logs, lines starting with `>` generally describe the outgoing request; lines starting with `<` describe the incoming response. If the server sends `100` before `201`, read **both header blocks**. With `-L`, logs may include multiple requests/responses across redirect hops; do not mistake `302` and `200` for two final responses to the same request.

Because not every endpoint emits `100` or `103`, these commands **do not guarantee** observing a `1xx` code. Testing `103` requires a server/CDN configured to emit Early Hints. `-v` can print sensitive headers, so avoid sharing raw logs containing tokens or cookies.

### 10.2. Java HttpClient: High-Level APIs Typically Return the Final Response

Java 11+ example using `expectContinue(true)` so the library can perform the appropriate handshake before sending the file:

```java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.file.Path;

public class ContinueUpload {
    public static void main(String[] args) throws Exception {
        HttpClient client = HttpClient.newBuilder()
                .version(HttpClient.Version.HTTP_1_1)
                .followRedirects(HttpClient.Redirect.NEVER)
                .build();

        HttpRequest request = HttpRequest.newBuilder()
                .uri(URI.create("https://upload.example.test/files"))
                .expectContinue(true)
                .header("Content-Type", "application/octet-stream")
                .POST(HttpRequest.BodyPublishers.ofFile(Path.of("large.bin")))
                .build();

        HttpResponse<String> response =
                client.send(request, HttpResponse.BodyHandlers.ofString());

        System.out.println("Final status: " + response.statusCode());
        System.out.println("Location: " + response.headers()
                .firstValue("Location").orElse("(none)"));
        System.out.println("Final body: " + response.body());
    }
}
```

Most applications call `response.statusCode()` to read the **final outcome**; interim responses like `100 Continue` are usually handled internally by the HTTP client. `send()` does not provide a default callback to inspect each `1xx`. If you need to study the exact timing of early responses, inspect HTTP client traces, proxies, or an appropriate protocol analyzer.

This example focuses on response ordering and therefore omits timeouts, file limits, response content-type checks, and production retry handling. The endpoint is illustrative.

## 11. Checklist for Analyzing Real Traces

When seeing multiple status lines in a trace, verify:

1. **How many requests are there?** Distinguish redirect hops, new requests on the same connection, and responses per request.
2. **Which codes are informational?** `100`, `102`, and `103` are interim signals; `101` is a special protocol-upgrade branch.
3. **Has a final response arrived?** If not, do not assume processing succeeded. Once present, read that status to determine the next step.
4. **When was the request body sent?** With `Expect: 100-continue`, check the wait period, body transmission, and whether the server returned an early final response.
5. **Which response do headers belong to?** `Link` in `103` is a hint; headers in the final response supply the final outcome and representation metadata.
6. **Is there response content?** `1xx` carries no body; the final response may or may not have one depending on status and method.
7. **Was there a network or protocol error?** A timeout after `1xx` differs from an actually received `504 Gateway Timeout`; a connection drop mid-body differs from a completed download.
8. **Which HTTP version is running?** HTTP/1.1 uses status lines, while HTTP/2 and HTTP/3 use `:status` in HEADERS; `101` upgrade is specific to HTTP/1.1.

**Remember:** a request can receive multiple `1xx` notices, yet in a normal HTTP exchange there is only **one final response** determining the request's outcome. `100` assists request-body transmission; `103` provides hints; `101` switches protocols and exits the ordinary HTTP flow. Reading the boundary between them accurately is essential for interpreting logs and handling bodies, redirects, caching, and connection errors properly.
