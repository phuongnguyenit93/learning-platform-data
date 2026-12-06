# 100 Continue, 101 Switching Protocols, and 103 Early Hints: Identifying Their Purpose

In the **HTTP request–response** journey, a client does not always send all its data and immediately receive a single final response. A server sometimes needs to send an **informational response (class `1xx`)** before the exchange concludes. The three codes `100 Continue`, `101 Switching Protocols`, and `103 Early Hints` serve distinct purposes: coordinating **sending the request body**, **switching to another protocol**, or **hinting at early resource loading**.

This is a deep dive in the **Status Codes** chapter of foundational client–server HTTP communication. When reading the examples, always identify **method, URL, request headers, response headers, body, HTTP version, and connection state**: these factors determine the actual meaning of the same message.

## 1. What Is a `1xx` Response?

HTTP status codes have three digits; the leading digit `1` places the response in the **Informational** class. Normally, a `1xx` response is an **interim notification**: it does not itself assert that the request succeeded and does not replace a final response such as `200 OK`, `201 Created`, `401 Unauthorized`, or `503 Service Unavailable`.

An HTTP/1.1 example can look like this:

```http
HTTP/1.1 103 Early Hints
Link: </assets/site.css>; rel=preload; as=style

HTTP/1.1 200 OK
Content-Type: text/html; charset=utf-8

<!doctype html><html><head></head><body>Home page</body></html>
```

These are **two consecutive response header blocks** for a single request: `103` arrives first, and `200` carries the final result. With `1xx`, what follows the blank line is **not a response body**; some final response types also have no body, though for different reasons. In HTTP/2 and HTTP/3, status codes are conveyed via the `:status` pseudo-header rather than a literal `HTTP/1.1 103 Early Hints` line.

**Important exception:** `101 Switching Protocols` also belongs to `1xx`, but after the upgrade handshake succeeds, the connection **switches to the new protocol**; the client does not wait for an HTTP `200` response for that upgrade request itself.

| Code | Question the Code Solves | Who Does What Next? | Common Scenario |
|---|---|---|---|
| **`100 Continue`** | "Is the server ready for me to send a large request body?" | The client can proceed to send the body and then wait for the final response. | Uploading with `Expect: 100-continue`. |
| **`101 Switching Protocols`** | "Does the server accept changing protocols on this HTTP/1.1 connection?" | Both sides begin speaking the newly agreed protocol. | Upgrading HTTP/1.1 to WebSocket. |
| **`103 Early Hints`** | "Are there resources the client can start preparing to load before the main page is ready?" | The client can begin preloading/preconnecting while waiting for the final response. | Optimizing loading of CSS, JavaScript, fonts, or connections. |

Do not lump all three codes together as "the server is processing." `100` coordinates the **client → server direction**; `103` assists the **server → client direction and subsequent resource requests**; `101` changes the **connection's protocol**.

## 2. `100 Continue`: Coordinating Request Body Transmission

### Problem to Solve

Suppose a client wants to send a 200 MiB file. If, just from the request headers, the server already sees that the token is invalid or the size exceeds the limit, transmitting the entire body would waste bandwidth and time. HTTP allows the client to send headers first with:

```http
Expect: 100-continue
```

The client signals that it wants to know whether the server is ready to receive the body. The server can reply with `100 Continue` so the client **proceeds to send the body**, or reply immediately with **a final code** such as `401`, `413`, or `417` as appropriate. `100` **does not guarantee that the upload or resource storage will succeed**: errors can still happen after the body is sent.

### Request–Response Flow

```mermaid
sequenceDiagram
    participant C as Client
    participant S as Server
    C->>S: POST /uploads + headers (Expect: 100-continue)
    Note over C: Pause briefly before sending large body
    S-->>C: 100 Continue
    C->>S: Request body (file data)
    S-->>C: 201 Created (final response)
```

An HTTP/1.1 exchange can proceed as follows. **Step 1 — send headers, without sending the body yet:**

```http
POST /uploads HTTP/1.1
Host: files.example.test
Content-Type: application/octet-stream
Content-Length: 5242880
Expect: 100-continue

```

**Step 2 — the server permits continuing:**

```http
HTTP/1.1 100 Continue

```

**Step 3 — the client sends the 5 MiB request body**, matching the declared byte count; this is the pending payload of the same request, **not a new HTTP request**.

**Step 4 — the server processes and returns the final result:**

```http
HTTP/1.1 201 Created
Location: /uploads/abc123
Content-Length: 0

```

`201 Created` indicates that the resource has been created. The two responses `100` and `201` have different roles; do not mark the operation as succeeded as soon as you only see `100`.

### Server Early-Rejection Branch

After inspecting headers, if the declared size exceeds the limit, the server can reply directly with:

```http
HTTP/1.1 413 Content Too Large
Content-Type: application/problem+json
Connection: close

{"title":"Upload exceeds limit","status":413}
```

Because it has not received `100`, the waiting client can avoid sending the large body. However, this is **not an absolute guarantee that the client has sent zero bytes**: to prevent waiting indefinitely, HTTP clients and libraries may set a timeout and start transmitting the body on their own. The server may also have already received part of the body when detecting the error. Implementations must safely handle these timing overlaps.

Key takeaways about `100`:

- Common for requests **with a body**, especially `POST` or `PUT` with large payloads; `Expect: 100-continue` belongs in **request headers**, not response headers.
- `100` only says "go ahead and send," **not** that the request is business-valid, that the user has write permission, or that the system has saved the file.
- If the server sends a **final response** instead of `100`, the client must handle that response; `417 Expectation Failed` may appear when the server cannot satisfy the expectation in `Expect`.
- There is no need to use `Expect` for every small request: waiting can add latency. Many HTTP clients decide on their own when to use this mechanism.
- Not every tool displays interim responses; check HTTP-level logs or verbose mode when you need to verify them.

## 3. `101 Switching Protocols`: Confirming a Connection Upgrade

### Problem to Solve

HTTP/1.1 allows a client to ask the server to **upgrade the protocol on the active connection** using headers such as `Upgrade` and `Connection`. If the server agrees, it returns `101 Switching Protocols`; after the headers of this response, both sides switch to communicating under the **rules of the chosen protocol**.

The classic example is **WebSocket**: a browser initiates an HTTP/1.1 handshake, and then both sides exchange continuous WebSocket frames over the same connection. This fits chat, real-time status updates, or bidirectional interactive applications.

### Example: WebSocket Handshake Over HTTP/1.1

The client sends:

```http
GET /chat HTTP/1.1
Host: chat.example.test
Upgrade: websocket
Connection: Upgrade
Sec-WebSocket-Key: dGhlIHNhbXBsZSBub25jZQ==
Sec-WebSocket-Version: 13

```

The server accepts with the response:

```http
HTTP/1.1 101 Switching Protocols
Upgrade: websocket
Connection: Upgrade
Sec-WebSocket-Accept: s3pPLMBiTxaQ9kYGzzhZRbK+xOo=

```

`Upgrade: websocket` identifies the target protocol. `Connection: Upgrade` marks the upgrade on the **current HTTP/1.1 connection**; this is a hop-by-hop header, not a directive forwarded verbatim across every proxy. The `Sec-WebSocket-Key` and `Sec-WebSocket-Accept` pair is part of the WebSocket handshake check, confirming that the server is executing the handshake properly; the example above uses WebSocket's standard illustrative values.

```mermaid
sequenceDiagram
    participant C as Client
    participant S as Server
    C->>S: HTTP/1.1 GET /chat + Upgrade: websocket
    S-->>C: 101 Switching Protocols
    Note over C,S: HTTP/1.1 handshake phase ends
    C->>S: WebSocket frame
    S-->>C: WebSocket frame
    C-->>S: Subsequent frames
```

After the blank line of the `101` response, the ensuing data consists of **WebSocket frames**, not an HTTP JSON body and not a pending `HTTP/1.1 200 OK` waiting to follow. Code `101` proves that the **protocol upgrade** succeeded; it does **not** mean every subsequent chat message will be sent or processed successfully.

### How Does `101` Differ from `100`, `103`, Redirects, and TLS?

- `100` and `103` normally precede **a final HTTP response**. After `101` upgrades successfully, the **communication protocol has changed**, so there is no additional final HTTP response for that handshake itself.
- Redirects `301`/`302`/`307`/`308` direct the client to a different URL; `101` **changes the protocol on the connection**, not the URL.
- `426 Upgrade Required` is a response where the server wants the client to use a different protocol, **not** an indication that the protocol has already changed. `101` is what confirms the upgrade under the HTTP/1.1 mechanism.
- Negotiating **HTTP/2 via TLS ALPN** happens during TLS establishment, without using HTTP/1.1's `101`. WebSocket over HTTP/2 or HTTP/3 has its respective **extended CONNECT** mechanism, rather than the `Connection: Upgrade` / `101` pattern shown in the HTTP/1.1 example.
- `101` is not the status normally used for **Server-Sent Events (SSE)**: SSE typically keeps HTTP communication and returns a final `200 OK` response with `Content-Type: text/event-stream`.

A server that does not support upgrading can continue responding with normal HTTP or reject according to the request's semantics. Therefore, applications should not arbitrarily interpret the **absence of `101`** as a network error.

## 4. `103 Early Hints`: Hinting at Resources Before the Final Response

### Problem to Solve

When a server needs time to generate dynamic HTML, the client may not yet know which CSS, JavaScript, or critical resources the page will use. If it waits until the HTML completes before discovering those resources, page loading can be slower. `103 Early Hints` lets the server send **early hints**, typically `Link` headers, while continuing to prepare the final response.

A client (such as a browser) **may** act on the hints to start preloading resources or preconnecting to an origin. `103` does not contain the page's HTML, does not guarantee the final status will be `200`, and does not force the browser to act on every hint.

### Example: Sending Hints Before HTML Is Ready

```mermaid
sequenceDiagram
    participant B as Browser
    participant S as Main Page Server
    participant A as Asset Server
    B->>S: GET /dashboard
    S-->>B: 103 Early Hints (Link: preload CSS/JS)
    par Can load assets early
        B->>A: GET /assets/site.css
        A-->>B: 200 OK (CSS)
    and Server still builds the page
        Note over S: Render HTML
    end
    S-->>B: 200 OK (Final HTML)
```

Example messages on the connection to the main page server:

```http
GET /dashboard HTTP/1.1
Host: www.example.test
Accept: text/html

```

```http
HTTP/1.1 103 Early Hints
Link: </assets/site.css>; rel=preload; as=style
Link: </assets/app.js>; rel=preload; as=script

```

Once rendering completes, the server sends the final response:

```http
HTTP/1.1 200 OK
Content-Type: text/html; charset=utf-8
Cache-Control: private, no-store

<!doctype html>
<html lang="en">
  <head>
    <link rel="stylesheet" href="/assets/site.css">
    <script src="/assets/app.js" defer></script>
  </head>
  <body>Dashboard</body>
</html>
```

In this example, the **two `Link` headers in the `103` response** let the browser learn about critical resources ahead of time; the `200` response still determines the final HTML document. There can be **multiple** informational responses before the final response. The `/assets/...` paths here are subresource URLs, not a redirect URL for the `/dashboard` page.

### What Are the Limitations of `103`?

1. **Only a hint:** browsers, proxies, or CDNs may not support or forward `103`, or the browser may choose not to initiate preloading. In that case, the request must still work properly based on the final response.
2. **No commitment to final status:** a server can emit `103` and then return `200`, `302`, `404`, or another final code. Early hints can occasionally lead to fetching resources that end up unneeded.
3. **Not server push:** `103` sends metadata so the client decides whether to make subsequent requests; the server **does not proactively push CSS/JS as the body of a `103` response**.
4. **Hint the right variant:** if HTML varies by `Accept-Language`, login state, or other *content negotiation* headers, the server should avoid hinting the wrong resources or leaking private information before authorization checks run.
5. **Does not replace caching:** `Cache-Control`, `ETag`, `Vary`, and final statuses like `200` or `304` still govern how representations are stored and reused; do not use `103` to validate a cached entry.

`Link` in `103` can combine relations such as `preload` or `preconnect`; effectiveness depends on browser support, resource types, access permissions, and security policies. Only hint genuinely critical resources to avoid wasting bandwidth.

## 5. Comparing the Three Codes by Position in the HTTP Flow

| Criterion | `100 Continue` | `101 Switching Protocols` | `103 Early Hints` |
|---|---|---|---|
| **Primary goal** | Permit continuing to send the request body | Approve switching protocols | Provide early-loading optimization info |
| **Typical initiator** | Client sends `Expect: 100-continue` | Client proposes via `Upgrade` | Server proactively sends hints while preparing the result |
| **Timing** | After request headers, before/during body transmission | After upgrade proposal, before using the new protocol | After request, before final response |
| **Typical headers** | Request: `Expect` | Request/response: `Upgrade`, `Connection`; WebSocket adds `Sec-WebSocket-*` | Response: `Link` |
| **Has a response body?** | No | No HTTP body for `101` | No |
| **Client's usual next step** | Send the remaining body | Send/receive data using the new protocol | Possibly preload, continue waiting for final response |
| **Followed by a final HTTP response?** | Normally yes | **No**, after a successful upgrade | Yes |
| **Indicates business success?** | No | No | No |

### Quick Trace Recognition

```text
Case A — sending a large file
Client: POST headers + Expect: 100-continue
Server: 100 Continue
Client: request body
Server: 201 Created

Case B — WebSocket chat over HTTP/1.1
Client: GET + Connection: Upgrade + Upgrade: websocket
Server: 101 Switching Protocols
Both sides: exchange WebSocket frames

Case C — loading a page with preload optimization
Client: GET /dashboard
Server: 103 Early Hints + Link: preload
Client: may send requests for CSS/JS immediately
Server: 200 OK + HTML
```

Just spotting the words **Continue**, **Switching**, or **Hints** gives a quick initial clue; to draw an accurate conclusion, inspect the headers and final response (if any).

## 6. Observing in Tools and Client Code

### Using `curl` to Observe Informational Responses

`curl -v` prints detailed header sends/receives. The commands below use **illustrative addresses**: replace them with a real server that supports the behavior you want to inspect.

```bash
# Upload with a request to wait for 100 Continue; prepare payload.bin before running.
curl --http1.1 -v \
  -H 'Expect: 100-continue' \
  -H 'Content-Type: application/octet-stream' \
  --data-binary @payload.bin \
  https://files.example.test/uploads

# Observe a page that may send 103 before the final response if supported by the server.
curl --http1.1 -v https://www.example.test/dashboard
```

If the server sends `100`, verbose output usually shows a line like `HTTP/1.1 100 Continue`, followed by uploading the body and then `HTTP/1.1 201 Created` or another final result. If the server supports `103`, you may see `HTTP/1.1 103 Early Hints` with `Link` before the final status. **Do not expect every endpoint to return `100` or `103`**; seeing no interim codes can be completely normal.

For **WebSocket**, use the browser WebSocket API or a dedicated WebSocket client to perform and observe a standard handshake. In DevTools, check the **Network → WS** tab (or WebSocket filter) to inspect `101` and subsequent frames. Standard `curl` can view HTTP/1.1 headers, but it does not replace a client that understands WebSocket frames.

### HTTP/2 and HTTP/3: Don't Look for an HTTP/1.1 Status Line

In HTTP/2 and HTTP/3, informational responses can be represented by header blocks with the `:status` pseudo-header (e.g., `:status: 103`), and the final response has its own header block. There is no `Early Hints` reason phrase or text status line transmitted directly in these protocols.

Specifically, `101` is tied to the **HTTP/1.1 Upgrade** mechanism. When using WebSocket over HTTP/2 or HTTP/3, read up on the **extended CONNECT** mechanism instead of expecting the server to return `101`; the active protocol and connection setup are part of the picture, not just the status code.

### Why Might Application APIs Only See the Final Status?

Many HTTP libraries handle `100`/`103` **at the protocol layer** and only hand the final response back to application code. For instance, code like:

```js
const response = await fetch('/dashboard');
console.log(response.status); // Usually the final status (e.g. 200), not 103.
```

You cannot rely on `fetch`'s `response.status` to prove the server never sent `103`. Similarly, the `100-continue` exchange is usually handled by the HTTP client before the call returns. For WebSocket, `new WebSocket('wss://...')` uses its own handshake flow; the application interacts via `open`, `message`, `error`, and `close` events rather than reading a JSON response from `101`.

If a **DNS, TCP, TLS, timeout, or connection reset error occurs before receiving an HTTP response**, there may be **no HTTP status code at all**. Do not attribute those transport errors to `100`, `101`, `103`, or `500` when no actual response was received.

## 7. Common Misconceptions

| Misconception | Correct Understanding |
|---|---|
| "Seeing `100` means the upload succeeded." | `100` only permits continuing to send the body; wait for the final status to know the outcome. |
| "If `Expect` is set, the server always returns `100`." | The server may return a final error code, or the client may start sending the body after a timeout. |
| "`101` is a redirect to a new WebSocket URL." | `101` confirms a **protocol switch on the connection** after an HTTP/1.1 handshake. |
| "Once `101` is received, read an HTTP response body containing messages." | After a successful `101`, subsequent data follows the **new protocol**, such as WebSocket frames. |
| "WebSocket over HTTP/2 also returns `101`." | WebSocket over HTTP/2/3 uses the extended CONNECT mechanism, not HTTP/1.1's `101`. |
| "`103` is the final status of the request." | `103` is an early hint; you must still handle the final response such as `200` or `404`. |
| "`103` always makes the page faster." | Clients may ignore hints or over-fetch unneeded resources; measure with real data. |
| "`103` pushes CSS/JS directly to the browser." | `103` only sends **hints**; the client decides whether to initiate resource requests. |

## 8. Self-Check Scenarios

**Scenario 1:** An upload API receives `Expect: 100-continue`, returns `100 Continue`, and then upon reading the data detects invalid content format and returns `422 Unprocessable Content`. Did the upload succeed?

**Explanation:** No. `100` is a coordination signal, while `422` is the final status indicating the server could not process the received content.

**Scenario 2:** A client uses WebSocket over HTTP/1.1, receives `101 Switching Protocols`, and then sees bytes that cannot be parsed as an HTTP JSON response. Is the server producing malformed HTTP?

**Explanation:** Not necessarily. After a successful handshake, the bytes on the connection are **WebSocket frames**, which must be decoded according to the WebSocket protocol.

**Scenario 3:** A browser receives `103 Early Hints` containing a CSS preload `Link`, but the final response is `302 Found`. Must the browser use the preloaded CSS?

**Explanation:** No. `103` does not constrain the final result; the preloaded asset might go unused if the page redirects or if the client chose to ignore the hint.

**Scenario 4:** Backend logs only show `200 OK`, while a reverse proxy trace shows an additional `103 Early Hints`. Is this a contradiction?

**Explanation:** No. `103` may be emitted at the proxy/protocol layer to optimize timing, while backend code or the HTTP library only logs the final response.

## 9. Summary: Choosing the Right Meaning

When reading an HTTP trace containing `1xx`, ask in order:

1. **What did the client send first?** `Expect: 100-continue` points to **`100`**; `Upgrade: websocket` points to **`101`**; a page-load request while the server is still rendering HTML may be accompanied by **`103`**.
2. **What do the response headers contain?** `101` pairs with `Upgrade` and a protocol handshake; `103` typically contains `Link`; `100` needs no body or navigation instructions.
3. **What happens immediately afterward?** `100` → continue sending the body; `101` → exchange data over the new protocol; `103` → optionally preload while still waiting for the final response.
4. **What is the final result?** `100`/`103` do not determine business success or failure. `101` concludes the HTTP/1.1 upgrade phase, and subsequent exchange results belong to the upgraded protocol.

Understanding these three codes accurately prevents confusing **permission to send data**, **protocol switching**, and **early resource preparation** — three behaviors with distinct effects on methods, headers, bodies, HTTP versions, connections, and client–server programming.

### References

- [RFC 9110 — HTTP Semantics: Informational 1xx](https://www.rfc-editor.org/rfc/rfc9110.html#section-15.2) and [Expect](https://www.rfc-editor.org/rfc/rfc9110.html#section-10.1.1): semantics of `100`, `101`, `103` and the `100-continue` mechanism.
- [RFC 8297 — An HTTP Status Code for Indicating Hints](https://www.rfc-editor.org/rfc/rfc8297.html): the `103 Early Hints` code, `Link` header, and usage constraints.
- [RFC 6455 — The WebSocket Protocol](https://www.rfc-editor.org/rfc/rfc6455.html): WebSocket handshake over HTTP/1.1 and WebSocket message framing.
- [RFC 8441 — Bootstrapping WebSockets with HTTP/2](https://www.rfc-editor.org/rfc/rfc8441.html) and [RFC 9220 — Bootstrapping WebSockets with HTTP/3](https://www.rfc-editor.org/rfc/rfc9220.html): WebSocket via extended CONNECT.
