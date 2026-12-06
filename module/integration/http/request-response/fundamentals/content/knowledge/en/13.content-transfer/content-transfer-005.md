# HTTP/1.1 Responses Delimited by Closing the Connection

## 1. The problem: when a response has no length, how does the client know where the body ends?

An HTTP client sends a request to fetch a report:

```http
GET /v1/reports/R-42 HTTP/1.1
Host: api.shop.example
Accept: text/plain

```

The server returns an illustrative HTTP/1.1 response:

```http
HTTP/1.1 200 OK
Content-Type: text/plain; charset=utf-8
Connection: close

Bao cao thang 11
Tong don: 25
```

This response has **no `Content-Length` or `Transfer-Encoding`**. After the empty line terminating headers, the client has no number N to count and no `0` last chunk to wait for. For an **ordinary response falling under HTTP/1.1 close-delimited rules**, the client continues reading the body **until the connection is closed**.

If the server closes the connection after two lines of data, the client finishes reading the body there. However, another scenario produces the exact same symptom: the server intended to send 20 more lines, yet the process crashed or the link dropped before finishing. **Closing the connection indicates the end of the byte stream observed by the client; by itself it does not prove business content is complete.**

> **Key point:** a close-delimited response is an HTTP/1.1 response whose body length is determined by **closing the connection**, when no other framing applies and it does not belong to the special no-content response group. This is a real framing mechanism, though less capable of detecting truncated data than `Content-Length` or `Transfer-Encoding: chunked`.

This lesson belongs to the **Content Transfer** chapter, in the `INTEGRATION_HTTP_REQUEST_RESPONSE_FUNDAMENTALS` module. The overall goal of the module is to understand the request–response journey across URLs, methods, status codes, headers, bodies, protocol versions, and connections; practicing semantic reading of messages, caching, redirects, content negotiation, and transport errors.

### Intended learning outcomes

After this lesson, you can:

1. Recognize an **HTTP/1.1 close-delimited response** when reading headers and traces.
2. Distinguish **connection EOF**, `Connection: close`, `Content-Length`, and **last chunk**.
3. State the exact framing precedence order for responses to `HEAD`, `1xx`, `204`, `304`, `CONNECT 2xx`, transfer coding, and Content-Length.
4. Explain why requests without a declared length are **not** read until EOF by default.
5. Know when a truncated body cannot be detected from framing alone.
6. Compare HTTP/1.1 with HTTP/2/3 and distinguish socket errors from HTTP statuses.
7. Practice observing a close-delimited response on localhost using Java and `curl`.

## 2. Why does HTTP/1.1 need a boundary-determination rule?

In HTTP/1.1, the request line or status line and header fields are separated by **CRLF**, and an empty CRLF line ends the header section:

```text
status-line CRLF
header-field CRLF
header-field CRLF
...
CRLF
[response body if present]
```

**The empty line only says "headers have ended," not "how long the body is."** Afterward, the client needs a rule to determine body length.

TCP is an **ordered byte stream**. A single `read()` call may receive half a header, the entire body, or just a few bytes. TCP segment/read boundaries do not align with HTTP response boundaries. An HTTP/1.1 connection can also be **reused** across multiple calls, so you cannot simply assume "no bytes seen for a short interval" means the message is finished.

```mermaid
flowchart TD
    A["Client receives bytes over TCP"] --> B["Read status line and headers until CRLF CRLF"]
    B --> C["Apply HTTP/1.1 message framing precedence order"]
    C --> D{"Must response have no content?"}
    D -- "Yes" --> E["Ends at empty line after headers"]
    D -- "No" --> F{"Applicable CL/chunked rule present?"}
    F -- "Yes" --> G["Read exact byte count or last chunk"]
    F -- "No: close-delimited response" --> H["Read until connection closes"]
    G --> I["Response complete per framing"]
    H --> J["Response ends at EOF; check completeness at another layer"]
```

**In HTTP/1.1, framing is decided at the HTTP layer**, before the application parses JSON, CSV, HTML, or binary files. A closing `}` at the end of a JSON object, a CSV newline, or a multipart boundary **must not replace** HTTP framing rules.

## 3. Three common ways HTTP/1.1 response length is determined

| Framing method | Termination signal | Can the same connection be reused after body? | Can missing bytes be detected from framing? |
|---|---|---|---|
| Valid, applicable **`Content-Length: N`** | Read exact N content bytes | **Yes**, if connection and message meet other conditions | **Yes**, if EOF arrives before N bytes are received |
| Valid **`Transfer-Encoding: chunked`** | Read zero-sized last chunk and trailer termination | **Yes**, if conditions permit | **Yes**, if chunk/last chunk is missing |
| **Close-delimited response** | Connection closes after body | **No**, cannot reuse an already-closed connection | **No reliable verification from framing alone**, since EOF may result from failure |

A response can be sent using **one of these methods** depending on context; the server does not "pick randomly" among them. HTTP/1.1 precedence and special cases govern how the receiver interprets it.

### Example 1: explicit size

```http
HTTP/1.1 200 OK
Content-Type: text/plain
Content-Length: 5

hello
```

The body is exactly 5 ASCII bytes `hello`. The client **does not wait for the server to close the connection** to know the body has ended.

### Example 2: chunked

```http
HTTP/1.1 200 OK
Content-Type: text/plain
Transfer-Encoding: chunked

5
hello
0

```

The client decodes chunk `5`, reads the 5 bytes `hello`, and receives last chunk `0`. **Chunk `0`, not EOF, is the message end marker**.

### Example 3: connection close

```http
HTTP/1.1 200 OK
Content-Type: text/plain
Connection: close

hello
```

When neither `Content-Length` nor `Transfer-Encoding` applies, the client reads until EOF. **`Connection: close` expresses the intent to close the connection; the actual completion signal for the body is that the connection has closed**, not the header value alone.

## 4. Following a close-delimited response from start to finish

Observe the following sequence on an HTTP/1.1 connection:

```mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant S as HTTP/1.1 server
    C->>S: GET /v1/reports/R-42
    S-->>C: HTTP/1.1 200 OK + headers, no CL/TE
    Note over C: Headers end; body length unknown
    S-->>C: "Bao cao thang 11" + LF
    S-->>C: "Tong don: 25" + LF
    Note over C: No message end marker yet
    S-->>C: Closes connection after finishing send
    Note over C: EOF: response ends per close-delimited framing
```

For this kind of response, the condition for the application to stop reading is **observing EOF on the connection**. A slow server pausing with no bytes **is not the same as EOF**; the client can only keep waiting or enforce a timeout/cancellation.

### Proper interpretation order

1. Received a valid **status line and header section**.
2. Check whether the response falls under a **no-body** case.
3. Check whether a valid and applicable **`Transfer-Encoding`** is present.
4. Otherwise, check whether a valid and applicable **`Content-Length`** is present.
5. If it is an **ordinary response** and still has no explicit length rule, apply **close-delimited**.
6. Read content bytes until the connection ends; **do not** guess message end from data formats.

Note: if the response is missing bytes due to the sender or a dropped link, seeing EOF **does not tell the client how many bytes "should" still be left** without independent verification metadata.

## 5. "`Connection: close`" and "body ends on close" are not the same thing

The header:

```http
Connection: close
```

is a **connection management** signal: the sender announces the connection will not be kept open for subsequent messages after completing the exchange. It is **not a content-length indicator field**.

Example:

```http
HTTP/1.1 200 OK
Content-Type: text/plain
Content-Length: 5
Connection: close

hello
```

Here the response is **delimited by `Content-Length: 5`**, even though the connection also closes afterward. If the server sends four bytes `hell` and closes, the response is **missing one byte** per CL; EOF must not be used to validate incomplete data.

Conversely:

```http
HTTP/1.1 200 OK
Content-Type: text/plain

hello
```

If this is an ordinary response without CL/TE, **connection close is still the framing end marker**, even if the `Connection: close` header was omitted. However, HTTP/1.1 senders should manage and advertise connections properly; keeping the connection open forever prevents the client from knowing the response finished.

**Conclusion:**

- `Connection: close`: connection lifecycle instruction.
- `Content-Length`: tells body octet count when that rule applies.
- `Transfer-Encoding: chunked`: tells the endpoint via the last chunk.
- **Close-delimited**: length rule using EOF **when no other framing applies**.

## 6. What does closing the connection mean exactly: EOF, TCP FIN, RST, and TLS?

For a normal TCP connection, the sender's **orderly shutdown of the sending half** can cause the receiver to read **EOF** once all bytes have been transported and consumed. In practice:

- **TCP FIN / orderly send-side close:** the receiver can read all bytes preceding FIN and then get EOF. This is the byte-stream signal that a close-delimited body ended.
- **TCP RST / connection error:** may cause read operations to throw an error instead of clean EOF; the client must treat this as a network error rather than valid data completion.
- **Timeout:** the client has not seen EOF before the deadline. Timeout is not a valid body-end marker; handle as failure/cancellation.
- **HTTPS/TLS:** HTTP/1.1 runs over a TLS channel; the TLS layer has session-termination mechanisms such as `close_notify`. TLS termination and truncation errors must be handled by the HTTP/TLS stack; TLS ciphertext bytes or arbitrary disconnects must not be taken as proof of complete content.

### EOF carries no "expected byte count"

Suppose the server intends to return:

```text
Don O-501: paid
Don O-502: paid
Don O-503: pending
```

yet only sends the first two lines before the connection closes. Without length, checksum, complete content structure, or a record count promise from the contract, HTTP framing **cannot deduce on its own that the third line is missing**.

A TCP FIN can confirm the sender orderly closed its write side at the transport layer, yet **does not confirm the server program sent the complete report expected by business logic**. Do not equate "valid transport EOF" with "complete report."

## 7. Why does close-delimited prevent the connection from being reused?

HTTP/1.1 supports **persistent connections**: after response A, the client and server can exchange request B over the same connection unless a mandatory close condition applies.

With `Content-Length`:

```text
Open TCP connection
[response A headers] [body A exact N bytes] [bytes of next response if any]
                                        ^ parser knows exact boundary of A
```

With close-delimited:

```text
TCP connection
[response A headers] [body A extends to EOF]
                                      ^ connection closed: cannot continue using it
```

If the sender sent response A without CL/TE, kept the connection open, and started response B, the client would have no way under close-delimited rules to tell which bytes belong to A and which start B; bytes of B would be interpreted as continuing body A. Therefore **close-delimited bodies are incompatible with continuing to reuse the same connection after that response**.

### Cost comparison

| Criterion | Explicit framing (CL/chunked) | Close-delimited |
|---|---|---|
| Does receiver know end while connection stays open? | Yes | No |
| Can connection be reused after body? | Usually yes, if other conditions fit | No |
| Cost for next exchange | Can avoid new setup | Must establish/select another connection |
| Detects missing body on EOF? | CL/chunked has independent end marker | Cannot verify reliably from framing alone |
| Suitable for streaming? | Chunked is usually better in HTTP/1.1 | Can send incrementally, yet must close connection to end |

Close-delimited is not always "invalid." The issue is that it has **practical limitations**, particularly when clients need data integrity verification or when systems want connection reuse.

## 8. HTTP/1.0 and the history of ending responses on close

In many classic HTTP/1.0 models, connections typically closed after a single request–response turn; thus **closing the connection** became the natural signal for response body end when no other length was provided.

HTTP/1.1 places greater emphasis on **connection reuse** and added `Transfer-Encoding: chunked`, so close-delimited responses, while still supported, are usually **less suitable** for modern API design.

| What to understand | Point to remember |
|---|---|
| HTTP/1.0 often closed after response | Historical/common behavior, not an assertion that every HTTP/1.0 response lacks CL |
| HTTP/1.1 often keeps connections open | Default under permitted conditions, not a guarantee every connection is kept alive |
| HTTP/1.1 has chunked | Can terminate an unknown-length body without closing the connection |
| Servers can still send close-delimited in HTTP/1.1 | Yes, per response framing rules |

**Do not infer from version alone.** Inspect the **status/method, `Transfer-Encoding`, `Content-Length`, and connection behavior** of the specific message.

## 9. Framing precedence order: missing Content-Length does not automatically mean read to EOF

HTTP/1.1 has a precedence order for determining message body length. When receiving a response, **check exceptions before considering EOF**.

```mermaid
flowchart TD
    A["Read corresponding status/method and header section"] --> B{"Response to HEAD or status 1xx/204/304?"}
    B -- "Yes" --> Z["No body: ends at header section"]
    B -- "No" --> C{"2xx response to CONNECT?"}
    C -- "Yes" --> T["Switch to tunnel, not an HTTP response body"]
    C -- "No" --> D{"Transfer-Encoding present?"}
    D -- "Yes" --> E{"Final transfer coding is chunked?"}
    E -- "Yes" --> F["Read chunked until last chunk/trailers"]
    E -- "No, is response" --> G["Close-delimited per rules"]
    D -- "No" --> H{"Valid Content-Length?"}
    H -- "Yes" --> I["Read exact N bytes"]
    H -- "No field" --> J["Close-delimited response"]
    H -- "Invalid or conflicting" --> K["Framing error; do not guess EOF"]
```

This diagram is for **learning guidance**, not a complete HTTP parser implementation. For conflicting inputs (especially `Transfer-Encoding` and `Content-Length` appearing together), implementations must follow security/precedence rules and may reject the message rather than guessing.

### Decision table

| Condition | How to interpret message body |
|---|---|
| Response to `HEAD` | **No body**, even if CL describes corresponding GET |
| Response with status `1xx`, `204`, or `304` | **No body** |
| Successful `2xx` response to traditional `CONNECT` in H1 | Switches to tunnel after headers |
| Valid `Transfer-Encoding`, final coding is `chunked` | Chunked framing |
| Valid `Transfer-Encoding`, final coding is **not** `chunked`, and is response | Until connection close |
| No TE, valid `Content-Length: N` | Exact N bytes |
| Ordinary response with neither TE nor CL | Until connection close |
| Invalid CL or multiple conflicting CLs | Framing error; do not "fix" by reading to EOF |

**This ordering matters:** not seeing CL in a `204` or `304` response does **not** make it a close-delimited response. Those two statuses **have no body**, so the message ends right after headers.

## 10. Special case 1: HEAD responses

`HEAD` requests metadata similar to `GET` yet **receives no response content**.

```http
HEAD /v1/products/P-42 HTTP/1.1
Host: api.shop.example

```

```http
HTTP/1.1 200 OK
Content-Type: application/json
Content-Length: 120
ETag: "p42-v9"

```

Here the client **does not read 120 body bytes**. `Content-Length: 120`, when used properly on HEAD, only describes the content length of a corresponding `GET` response that the server could have sent.

Even if a HEAD response has no `Content-Length` and no `Transfer-Encoding`, it still **does not fall back to close-delimited**: the response ends immediately after the header section.

**Lesson:** boundaries depend on the **original request method** and response status, not solely on the two length headers.

## 11. Special case 2: 1xx, 204, 304, and 205

### `1xx Informational`

A `1xx` response provides provisional information; it **has no message body**. For instance, `100 Continue` may appear before the final response. Do not read bytes of the next response as the body of `100`.

### `204 No Content`

```http
HTTP/1.1 204 No Content
Cache-Control: no-store

```

`204` indicates success with no response content. The message ends at the header section, **without** waiting for EOF or chunk `0`.

### `304 Not Modified`

```http
HTTP/1.1 304 Not Modified
ETag: "p42-v9"
Cache-Control: private, max-age=30

```

`304` is a cache validation response; it carries no new body. The cache can reuse the stored representation rather than waiting for the server to close the connection to finish a "`304` body."

### `205 Reset Content`

`205` also has the semantic **must not generate content**, yet expressing body length has specific requirements/mechanisms and **must not be mechanically lumped** into the entire `HEAD/1xx/204/304` framing exception group. When implementing a server, use the framework to send no-content responses per rules; clients must not assume every `2xx` has a JSON body.

### Check question

The server returns `HTTP/1.1 304 Not Modified`, with no CL/TE, and **keeps the TCP connection open**. Must the client wait for the connection to close to finish the response? **No.** `304` ends at the header section; connection close plays no part in determining body length in this case.

## 12. Special case 3: successful CONNECT switches to a tunnel

With traditional `CONNECT` over HTTP/1.1:

```http
CONNECT example.org:443 HTTP/1.1
Host: example.org:443

```

If the proxy accepts and returns:

```http
HTTP/1.1 200 Connection Established

```

then after the header section, the connection switches to a **tunnel byte stream** between client and target. Subsequent bytes **are not a close-delimited HTTP response body** under normal GET response logic.

In this case the server must not send `Content-Length`/`Transfer-Encoding` framing fields per `CONNECT 2xx` rules; the client must ignore them if present.

**Do not mechanically apply HTTP/1.1 tunnel rules to HTTP/2/3.** Those versions have their own CONNECT mechanisms and stream framing.

## 13. Transfer-Encoding present yet final coding is not chunked

A rare yet theoretically important HTTP/1.1 case: a response uses `Transfer-Encoding` where **the final coding is not `chunked`**.

Conceptual example:

```http
HTTP/1.1 200 OK
Content-Type: application/octet-stream
Transfer-Encoding: gzip
Connection: close

[content bytes with transfer coding gzip applied]
```

**The line in square brackets is descriptive only**, not real gzip bytes. For a valid HTTP/1.1 response whose final transfer coding is not chunked, **body length is determined by connection close**, because there is no last chunk to indicate the end.

Note:

- This example **illustrates a framing rule**, not a common practical choice; compatibility with HTTP clients/proxies must be verified.
- `Transfer-Encoding: gzip` is a **transfer coding**, **different** from `Content-Encoding: gzip` (content coding for a representation).
- An HTTP/1.1 request with `Transfer-Encoding` whose final coding is **not** chunked is **invalid framing**.
- HTTP/2 and HTTP/3 **do not allow chunked transfer coding** and have their own stream framing.

Do not create responses like this just to "compress data." For ordinary APIs, use `Content-Encoding: gzip` when appropriate and let the HTTP stack pick valid CL or chunked framing.

## 14. HTTP/1.1 requests do not default to ending on connection close

This is a point to memorize because it is easily confused with the response rule.

```http
POST /v1/orders HTTP/1.1
Host: api.shop.example
Content-Type: application/json

```

In HTTP/1.1, if a request has neither `Transfer-Encoding` nor `Content-Length`, **the request message body length is determined to be 0**. The server **must not** assume the client is sending an arbitrary-length body until the client closes the connection.

What happens if the server reads to EOF anyway?

1. The client may keep the connection open waiting for a response.
2. The server waits for the client to close the connection.
3. Both sides may **deadlock waiting on each other** until timeout.
4. If there is a subsequent request on the same connection, the parser may mistakenly consume its bytes as the previous request's body.

### Comparison table

| HTTP/1.1 message | No CL and TE, not an exception | Default length |
|---|---|---|
| **Request** | Yes | **0 body bytes** |
| **Ordinary response** | Yes | **Until connection close** |
| **HEAD/1xx/204/304 response** | Exception | **0 body bytes; ends at headers** |

If you need to send a request body of unknown length over HTTP/1.1, the application can use **chunked transfer coding** via a supported HTTP client library/contract rather than trying to emit a close-delimited request.

## 15. Streaming: incremental sending is possible yet EOF remains the end marker

A close-delimited response does not require the server to buffer all content before sending. It can send incrementally and then close the connection:

```mermaid
sequenceDiagram
    participant S as Server
    participant P as HTTP/TCP/TLS/proxy
    participant C as Client
    S->>P: 200 headers, no CL/TE
    P->>C: Headers
    S->>P: Data part A
    P->>C: Content A
    S->>P: Data part B
    P->>C: Content B
    S->>P: Close write side/connection
    P->>C: EOF
    Note over C: Close-delimited body ends
```

However:

- A single `write()` or `flush()` **does not** guarantee the client immediately receives a matching buffer.
- Proxies, compression, TLS, and the OS can buffer or coalesce data.
- If the client waits for the whole body before parsing JSON, streaming benefits may diminish.
- If the server only sends part of a report before closing, close-delimited HTTP framing **does not automatically detect missing records**.

### SSE and long-lived responses

Server-Sent Events uses `Content-Type: text/event-stream` and can keep an HTTP response open for a long time. SSE events are separated per **SSE syntax**, such as blank lines between events, **not HTTP response end markers**.

In HTTP/1.1, such a stream usually uses chunked when infrastructure supports it. A close-delimited response can also emit bytes over time and then close, yet **has no body-end boundary independent of EOF**; reconnects, heartbeats, and resource limits must be designed.

**Do not confuse event end with message end:** receiving one complete SSE event does not mean the HTTP response has finished.

## 16. Receiving status 200 differs from receiving a complete body

A Java or JavaScript application can receive status/headers before the body finishes being read.

```mermaid
sequenceDiagram
    participant C as Client
    participant S as Server
    C->>S: GET /v1/reports/R-42
    S-->>C: HTTP/1.1 200 OK + headers (no CL/TE)
    Note over C: Status = 200 known
    S-->>C: "Dong 1" + LF
    S-->>C: "Dong 2" + LF
    S--xC: Server errors/closes connection before remaining lines
    Note over C: EOF or error; framing alone cannot tell if full report arrived
```

There are **three completion levels**:

| Level | What is actually known |
|---|---|
| **Headers complete** | Response status, media type, and framing rule known |
| **HTTP body ended per framing** | Seen N bytes, last chunk, or valid EOF depending on framing |
| **Business logic complete** | Content verified sufficient by schema, line count, checksum, trailer/signature, or contract |

With close-delimited, level 2 can occur even when level 3 is false. **Never use `response.status === 200` as proof you have the entire file** while the body is still being read.

### JavaScript `fetch()`

```javascript
async function readReport() {
  const response = await fetch("/v1/reports/R-42", {
    headers: { Accept: "text/plain" }
  });

  if (!response.ok) throw new Error("HTTP " + response.status);

  // Response headers arrived; next step reads body until end/error.
  const content = await response.text();
  console.log("Received text:", content.length, "UTF-16 code units");
  return content;
}
```

The browser handles HTTP framing automatically. JavaScript does not need and should not guess whether the origin used close-delimited from `content.length`. Even if `response.text()` succeeds at the HTTP layer, if the server closed early in a close-delimited response, the text **may still be missing business portions** undetected by the HTTP layer.

## 17. Truncation detection: how do CL/chunked and close-delimited differ?

Suppose the server expects to send **1,000 bytes**.

| Framing | Server sends only 600 bytes then closes | What can the receiver tell? |
|---|---|---|
| `Content-Length: 1000` | EOF with 400 bytes missing | **Detects 400 missing bytes** per framing |
| `Transfer-Encoding: chunked` | Missing last chunk `0` | **Detects incomplete body** |
| **Close-delimited** | EOF after 600 bytes | **Cannot tell from framing** that 400 more bytes were expected |

This does not say every close-delimited response is **definitely wrong**, rather that **the receiver lacks a completion signal independent of connection close to verify enough bytes arrived**.

### So how can the application verify?

- **Formats with valid end markers:** a JSON document may require closing braces checked by the parser; yet valid JSON **does not guarantee** all expected business records arrived.
- **Declaring record counts in independent metadata:** after parsing, check that the count matches expectations.
- **Checksums/digests/signatures:** verify integrity when an expected value is obtained through a trusted channel/contract.
- **Resource identifier + validator:** re-fetch with ETag/version to compare content.
- **APIs using explicit framing:** `Content-Length` or `chunked` whenever possible, enabling better transfer-end verification.

For example, `{"orders":[...]}` can be valid JSON even if it omits orders the server failed to append to the array; the JSON parser only checks **syntax**, not business data completeness.

## 18. Common errors: EOF, timeout, reset, gateway error

| Observation at client | HTTP response/status present? | Interpretation |
|---|---|---|
| `200 OK` then EOF on close-delimited response | **Yes** | Framing ended via close; must check business completeness |
| `200 OK` + CL=1000, EOF after 600 bytes | **Yes**, yet body errored | Message truncated per CL |
| `200 OK` + chunked missing last chunk | **Yes**, yet body errored | Incomplete chunked message |
| DNS/TLS handshake failed before headers | **Not necessarily** | Transport error; do not automatically call it HTTP `500` |
| TCP reset mid-body | May have received headers | May report I/O error; do not treat as successful EOF |
| Client timeout while waiting for EOF | May have received headers | Timeout/cancellation, not a complete message |
| Gateway returns `502 Bad Gateway` | **Yes** | Gateway reports error communicating with upstream |
| Gateway returns `504 Gateway Timeout` | **Yes** | Gateway waited too long for upstream |

**`504 Gateway Timeout` differs from client timeout.** `504` is an actual status sent by a gateway; a client timeout may have no HTTP status at all. Likewise, TCP RST or TLS failure does not automatically produce `500 Internal Server Error`.

### What if the server fails after already sending headers?

If the server already sent `200 OK` and part of a close-delimited body, it normally **cannot change the status line to `500`** mid-way through the same response. It may close the connection, log the error, or use another content/stream convention if designed upfront.

This makes close-delimited hard to observe: the client sees `200` then EOF, while the server errored. Log generation state, emitted byte counts, trace IDs, and business task status.

## 19. Gateways and reverse proxies: framing can change between hops

In a multi-tier system:

```mermaid
flowchart LR
    C["HTTP client"] --> G["Reverse proxy / gateway"]
    G --> O["Origin server"]
    O -->|"Close-delimited response on upstream"| G
    G -->|"May buffer, convert to CL/chunked, or close downstream"| C
```

The origin may send a close-delimited response; the gateway reads it until the upstream closes, and then **chooses how to frame the downstream response**. The gateway can:

1. **Buffer completely** and send `Content-Length` calculated over the final content bytes (and variant/encoding).
2. **Stream** to the client using `Transfer-Encoding: chunked` if speaking HTTP/1.1.
3. **Continue close-delimited** downstream and close the connection to finish.
4. Speak HTTP/2 or HTTP/3 with the client, using version-specific stream framing instead of chunked.

**Those choices depend on configuration and infrastructure**, not an automatic rule that close-delimited upstream implies close-delimited downstream. When debugging, know the HTTP version and headers **on the exact hop being observed**.

### Proxies must handle upstream failures safely

If the upstream closes early, the gateway needs to distinguish explicit I/O errors from normal EOF and avoid committing to a complete body without basis. With close-delimited, **the proxy may also lack information to know whether the server sent all business data**. Never add `Content-Length` based on an unverified expected size.

An HTTP intermediary must never leave conflicting `Content-Length` or `Transfer-Encoding` when translating framing across hops; such mismatches can cause request/response desynchronization or request smuggling risks.

## 20. Caching: can a close-delimited response be cached?

HTTP caches must consider **status, headers, cacheability, freshness, validators, and representation completeness**. Never simply see `200 OK` and immediately store all bytes read.

With a close-delimited response, a cache can only regard the received content as ended at the framing layer when a **corresponding connection close** occurs. Even then, the cache **must not infer** that business data is "missing no records" if the server closed early before finishing report generation.

Example:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: private, max-age=30
ETag: "p42-v9"
Connection: close

{"id":"P-42","price":120000}
```

If the response truly is close-delimited, EOF completes reading the message at the framing layer. Caching rules also evaluate `private`, freshness, and validators; **never assume caches always store** or that the browser always hits the origin every time.

### When revalidating cache

```http
GET /v1/products/P-42 HTTP/1.1
Host: api.shop.example
If-None-Match: "p42-v9"

```

```http
HTTP/1.1 304 Not Modified
ETag: "p42-v9"
Cache-Control: private, max-age=30

```

`304` **has no body**. It ends after headers even while the connection may remain open. **Do not** apply "missing CL and TE means wait for EOF" to `304`.

**`no-cache` is not `no-store`**: `no-cache` allows storing yet requires revalidation before use, whereas `no-store` forbids storing. Neither directive determines body end.

## 21. Redirects and content negotiation: each response has its own boundary

### Redirect produces one response turn and potentially another request

```http
HTTP/1.1 307 Temporary Redirect
Location: https://api.shop.example/v2/reports/R-42
Content-Length: 0

```

The `307` response in the example **has CL=0**, so it does not need connection close to mark an empty body. If the client decides to follow `Location`, it sends **a new request**. `307` preserves method and body when following the redirect; `303` typically directs using `GET`. `304` is not a redirect.

A redirect response may also carry an explanatory body; in that case, **the framing of the redirect response itself** must be handled properly before reusing the connection.

### Content negotiation can change body size

```http
GET /v1/reports/R-42 HTTP/1.1
Host: api.shop.example
Accept: text/csv
Accept-Encoding: gzip

```

The server may select CSV and `Content-Encoding: gzip`. If the response is close-delimited, it sends **gzip-encoded content bytes** until EOF. The application decompresses to read CSV after the HTTP stack handles framing.

| Header/mechanism | What question does it answer? | Is not... |
|---|---|---|
| `Content-Type` | Is the body JSON, CSV, HTML...? | A body-end signal |
| `Content-Encoding` | Was content gzip/br-encoded...? | A chunk/EOF mechanism |
| `Accept` / `Accept-Encoding` | Which type/encoding does the client want? | Response byte count |
| `Vary` | Which request headers affect representation selection for cache keying? | A length header |
| `Content-Length` / chunked / close | Body boundary per HTTP/1.1 | Business format |

**Do not use finishing parsing one CSV row to end a close-delimited response.** CSV newlines are content; HTTP response end is decided by framing.

## 22. Range requests, integrity checking, and resuming downloads

For large files, clients may want to download partially using `Range`:

```http
GET /v1/files/F-42 HTTP/1.1
Host: api.shop.example
Range: bytes=100-199

```

A `206 Partial Content` response may contain `Content-Range: bytes 100-199/1000`. The contract indicates the **byte positions within the representation**, independently of whether the current HTTP message uses `Content-Length`, chunked, or close-delimited.

**Important point:** if a close-delimited response closes early, the client **does not automatically know whether it received the entire requested range**, unless it can verify the expected byte count from Range/Content-Range/contract metadata or corresponding verification values.

For resuming downloads:

- Persist the **exact verified byte offset**, not decoded character counts.
- Verify a sufficiently strong validator such as ETag when using `If-Range` per contract.
- Never stitch ranges belonging to **two different versions** of a resource.
- Check that the resource actually supports ranges and that the response has matching status/Content-Range; if the server returns `200` instead of `206`, do not blindly append to the old file.

Close-delimited framing does not forbid range downloads, yet requires greater care in verifying **full byte count** and **same data version**.

## 23. Java practice: producing a close-delimited response on loopback

To verify without external network dependencies, we create a **single-turn** HTTP/1.1 server on `127.0.0.1`. The example intentionally sends status and headers **without `Content-Length` and without `Transfer-Encoding`**, writes content, and **closes the socket**.

This is **practice code using the Java standard library**, not a production HTTP server. Do not expose it to the Internet; do not write similar HTTP parsers to handle untrusted input.

```java
import java.io.EOFException;
import java.io.InputStream;
import java.io.OutputStream;
import java.net.InetAddress;
import java.net.ServerSocket;
import java.net.Socket;
import java.nio.charset.StandardCharsets;

public class CloseDelimitedDemoServer {
    public static void main(String[] args) throws Exception {
        try (ServerSocket server = new ServerSocket(
                8090, 1, InetAddress.getByName("127.0.0.1"))) {
            System.out.println("Listening on http://127.0.0.1:8090/report");

            // Serve only one simple GET request to observe framing.
            try (Socket socket = server.accept()) {
                socket.setSoTimeout(5000);
                InputStream in = socket.getInputStream();

                // Skip test example request headers until CRLF CRLF.
                // Do not use this logic as a production HTTP parser.
                int[] marker = {13, 10, 13, 10};
                int matched = 0;
                int count = 0;
                while (matched < 4 && count < 16384) {
                    int b = in.read();
                    if (b == -1) throw new EOFException("Request interrupted");
                    matched = (b == marker[matched]) ? matched + 1
                        : (b == marker[0] ? 1 : 0);
                    count++;
                }
                if (matched != 4) {
                    throw new IllegalArgumentException("Request headers too long");
                }

                String headers =
                    "HTTP/1.1 200 OK\r\n" +
                    "Content-Type: text/plain; charset=utf-8\r\n" +
                    "Cache-Control: no-store\r\n" +
                    "Connection: close\r\n" +
                    "\r\n";
                OutputStream out = socket.getOutputStream();
                out.write(headers.getBytes(StandardCharsets.US_ASCII));
                out.write("Dong 1\n".getBytes(StandardCharsets.UTF_8));
                out.write("Dong 2\n".getBytes(StandardCharsets.UTF_8));
                out.flush();
            } // Closing Socket: server ends close-delimited response.
        }
    }
}
```

### Why is this example close-delimited?

- The response starts with `HTTP/1.1 200 OK`.
- The header section ends with `\r\n\r\n`.
- There is no `Content-Length` and no `Transfer-Encoding`.
- This is an ordinary `200` response to `GET`, not part of the special no-body group.
- After writing `Dong 1\nDong 2\n`, the server closes the socket and the client sees EOF.

**Two `out.write()` calls do not create two HTTP messages, two chunks, or two business records under the protocol.** Here there is only **one response**, whose content is a text string. No `0` chunk-size is generated.

### How to run in a learning test environment

Save as `CloseDelimitedDemoServer.java` in a dedicated test environment and run:

```bash
javac CloseDelimitedDemoServer.java
java CloseDelimitedDemoServer
```

The server handles one connection and exits. To run a second curl command, **restart the server**. These commands are presented solely as practice steps; do not run them while authoring docs.

## 24. Observing the response with curl

While the loopback server from the previous section is running, call:

```bash
curl --http1.1 -i http://127.0.0.1:8090/report
```

Expected output:

```http
HTTP/1.1 200 OK
Content-Type: text/plain; charset=utf-8
Cache-Control: no-store
Connection: close

Dong 1
Dong 2
```

Restart the server and run:

```bash
curl --http1.1 -v http://127.0.0.1:8090/report
```

`-v` lets you see request/response metadata and connection information. The body on stdout alone does not say whether it was CL, chunked, or close-delimited; **you must inspect headers and EOF behavior**.

With Windows PowerShell 5.1, `curl` may be an alias for `Invoke-WebRequest`. If you want the installed curl utility, use:

```powershell
curl.exe --http1.1 -i http://127.0.0.1:8090/report
```

**Note:** the example is unencrypted loopback HTTP with no sensitive data. Never send real credentials over unencrypted HTTP; with HTTPS, `curl -v` may print headers containing tokens/cookies that must be redacted before sharing logs.

## 25. Java HttpClient: reads the body until end, yet cannot know if business content is complete

Java 11+ can call the practice server using `java.net.http.HttpClient`:

```java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;

public class CloseDelimitedDemoClient {
    public static void main(String[] args) throws Exception {
        HttpClient client = HttpClient.newBuilder()
            .version(HttpClient.Version.HTTP_1_1)
            .connectTimeout(Duration.ofSeconds(3))
            .build();
        HttpRequest request = HttpRequest.newBuilder()
            .uri(URI.create("http://127.0.0.1:8090/report"))
            .timeout(Duration.ofSeconds(10))
            .GET()
            .build();

        HttpResponse<String> response = client.send(
            request, HttpResponse.BodyHandlers.ofString());

        System.out.println("HTTP version: " + response.version());
        System.out.println("Status: " + response.statusCode());
        System.out.println("Body:\n" + response.body());
    }
}
```

Run the server then invoke the client once:

```bash
javac CloseDelimitedDemoClient.java
java CloseDelimitedDemoClient
```

`BodyHandlers.ofString()` collects the body and returns it to the application as text. For a close-delimited response, the HTTP library reads until it receives the appropriate connection/stream termination signal.

### What if using `ofInputStream()`?

`HttpResponse<InputStream>` lets application code read the body incrementally. Receiving `HttpResponse` **can happen before the body has finished being read**; you must read and close the stream, handle IOException/timeout, and cap data size:

```java
HttpResponse<java.io.InputStream> response = client.send(
    request, HttpResponse.BodyHandlers.ofInputStream());

try (java.io.InputStream body = response.body()) {
    byte[] buffer = new byte[4096];
    int n;
    while ((n = body.read(buffer)) != -1) {
        // Process exact n bytes just received; do not treat one read as one record.
        System.out.println("Received bytes: " + n);
    }
}
```

This is an illustrative snippet assuming `client` and `request` are already declared. **The read loop hitting EOF in a close-delimited response only confirms the boundary observed by the HTTP parser.** It cannot verify how many report lines the server intended to send.

## 26. Security, request smuggling, and resource limits

Close-delimited framing interacts with parser, proxy, and connection safety:

| Risk | What must be done |
|---|---|
| Client waits forever for EOF because server keeps connection open | Proper timeouts, deadlines, and request cancellation |
| Response lacks CL/TE yet server wants to reuse connection | Never reuse a connection when the body only ended by close |
| CL response declares 1,000 yet server closes after 600 bytes | Report incomplete body; never substitute EOF for CL |
| Chunked response lacks last chunk | Report truncation; never substitute EOF for `0` |
| Conflicting `Content-Length` headers or paired with `Transfer-Encoding` | HTTP stack enforces precedence/safety, never guesses a length |
| Proxy and origin disagree on HTTP message boundaries | Update parsers, reject ambiguous inputs; prevent request/response desynchronization |
| Response body oversized or unbounded stream | Limit bytes/buffers, rate, timeouts, memory |
| Compressed content expands too large after decoding | Limit both received bytes and post-decompression data |
| Caching an incomplete response mistakenly | Caches/downloads must enforce completeness and policy |

### Request smuggling differs from valid close-delimited responses

**HTTP request smuggling** generally involves components interpreting **request framing** differently, such as conflicting `Content-Length`/`Transfer-Encoding` headers. That **does not mean** every close-delimited response is an attack.

Conversely, if someone writes a custom parser treating a **request** without CL/TE as "read to EOF," they have misapplied a response rule to requests, risking infinite waits or boundary confusion. That is why standard HTTP parsers, consistent across all hops, are necessary.

Do not generate or test ambiguous framing messages on production systems or unauthorized networks.

## 27. HTTP/2 and HTTP/3: closing the connection is not the normal way to end a response

HTTP/2 and HTTP/3 preserve request, response, method, status, header, and body semantics, yet have **stream framing** distinct from HTTP/1.1.

| Question | HTTP/1.1 close-delimited | HTTP/2 | HTTP/3 |
|---|---|---|---|
| Content carrier | HTTP/1.1 connection byte stream | DATA frames on an HTTP/2 stream | DATA frames on a QUIC request stream |
| Normal response end | **Connection EOF** when no other framing applies | `END_STREAM` on the stream | Valid QUIC stream termination |
| Must close whole connection to end one response? | **Yes** for H1 close-delimited | **No** | **No** |
| Uses `Transfer-Encoding: chunked`? | Not in close-delimited; H1 can use chunked instead | **No** | **No** |
| Multiple concurrent streams on one connection? | No H2/H3-style multiplexing | Yes | Yes |
| Connection dropped abnormally | May look like EOF in close-delimited or report I/O error | Can fail multiple streams, not a normal end | Can fail multiple QUIC streams, not a normal end |

```mermaid
sequenceDiagram
    participant C as HTTP/2 client
    participant S as HTTP/2 server
    C->>S: HEADERS: GET /v1/reports/R-42, END_STREAM
    S-->>C: HEADERS: :status=200
    S-->>C: DATA frame: part A
    S-->>C: DATA frame: part B + END_STREAM
    Note over C: Response stream ends; connection can remain open
```

In HTTP/2, `END_STREAM` completes one direction of a stream without closing TCP. In HTTP/3, QUIC provides protocol-level stream termination rather than closing the entire QUIC connection to signal body end. Therefore **do not carry H1 close-delimited rules over into H2/H3 delimitation rules**.

`Content-Length` can still appear in H2/H3 with content-length consistency rules, yet **does not replace stream framing**. When a gateway translates HTTP/2–3 to HTTP/1.1, it must choose valid H1 framing and handle content bytes accurately.

## 28. Common mistakes

| Statement | True or False? | Explanation |
|---|---|---|
| "An HTTP/1.1 response without CL always reads until EOF." | **False** | Must check HEAD/1xx/204/304/CONNECT and TE first |
| "`Connection: close` is itself Content-Length." | **False** | It describes connection lifecycle, does not count bytes |
| "If CL and `Connection: close` are present, EOF overrides CL." | **False** | Valid, applicable CL determines body length |
| "A chunked response ends when the connection closes." | **False** | Validly ends at last chunk and trailers |
| "A close-delimited response is always invalid." | **False** | HTTP/1.1 defines this framing rule |
| "Close-delimited detects missing content because it has EOF." | **False** | EOF does not reveal how many more bytes the server meant to send |
| "HTTP 200 means the report delivered completely." | **False** | Body can be truncated or missing data |
| "A request without CL/TE reads to EOF just like a response." | **False** | Request body defaults to 0 bytes |
| "Server can send a next response on a close-delimited connection." | **False** | Client cannot separate boundaries without closing |
| "A HEAD response without CL/TE waits for connection close." | **False** | HEAD has no response content |
| "304 is a redirect to a new resource." | **False** | `304` is cache validation with no body |
| "JavaScript can determine framing from `text.length`." | **False** | String length does not tell wire framing or bytes |
| "EOF is always a connection error." | **False** | EOF can be a valid boundary in close-delimited responses |
| "One socket read always returns one message." | **False** | TCP and HTTP parsers have separate boundaries |
| "HTTP/2 also uses TCP EOF to end each response." | **False** | HTTP/2 uses END_STREAM |

## 29. Scenario exercises and suggested answers

### Exercise 1 — basic close-delimited response

The server returns `HTTP/1.1 200 OK`, `Content-Type: text/plain`, no CL/TE, sends `hello`, and closes the connection. How does the client know the body ended?

**Answer:** EOF/connection close per close-delimited response rules.

### Exercise 2 — `Connection: close` with CL

A response has `Content-Length: 5` and `Connection: close`. The server sends only `hell` and closes. Is it complete?

**Answer:** No. CL requires 5 bytes, only 4 bytes arrived; EOF does not replace CL.

### Exercise 3 — connection remains open

The server returns `200 OK` without CL/TE, sends `hello`, and keeps the connection open indefinitely. Does the client know the body has ended?

**Answer:** No. For a close-delimited response, the client needs EOF, or must timeout/cancel if the server never closes.

### Exercise 4 — HEAD

A response to `HEAD` has no CL/TE. Does the client wait for EOF?

**Answer:** No. A HEAD response has no body and ends at the header section.

### Exercise 5 — 204

A `204 No Content` response has no CL/TE, yet the server keeps the connection open for reuse. Is it missing a body?

**Answer:** No. `204` semantically has no content; it finishes right after headers.

### Exercise 6 — 304

The server returns `304 Not Modified` and `ETag`, and the connection does not close. Must the cache wait for a JSON body until EOF?

**Answer:** No. `304` has no body; the cache reuses the stored representation per rules.

### Exercise 7 — CONNECT 200

A proxy returns `200 Connection Established` to a `CONNECT` request. What are the bytes after headers?

**Answer:** Tunnel bytes, not a close-delimited body of an HTTP response.

### Exercise 8 — request without CL/TE

An HTTP/1.1 `POST` has neither CL nor TE, and headers have ended. Should the server wait for the client to close the socket to read a JSON body?

**Answer:** No. Default request body length is 0; if business logic needs JSON, the request failed to provide content under valid framing.

### Exercise 9 — chunked missing last chunk

A chunked response received all chunk data `hello`, yet the connection closes before `0\r\n\r\n`. Can it be treated as complete like close-delimited?

**Answer:** No. When chunked framing applies, missing the last chunk means the message is incomplete.

### Exercise 10 — close-delimited cut mid-report

The server meant to send 100 lines, sent 60 lines, and closed normally. The client has only HTTP headers without CL/TE and the text lines; can it prove 40 lines are missing?

**Answer:** Not from HTTP framing alone. Only if the contract has a reliable line count, checksum, or end marker can the application detect it.

### Exercise 11 — HTTP/2

An HTTP/2 server sends DATA and `END_STREAM` yet keeps the TCP connection open. Has the response ended?

**Answer:** Yes, if the stream ended validly. HTTP/2 uses stream framing and does not wait for connection close.

### Exercise 12 — gateway

The origin sends close-delimited to a gateway; the gateway buffers full content and sends CL to the client. Is the final client reading a close-delimited response?

**Answer:** Not necessarily. On the client–gateway hop, the response was framed with CL; framing is a per-hop property.

### Exercise 13 — TLS

A client reading a close-delimited HTTPS response hits a TLS error / abnormal disconnect before a valid end is confirmed. Can the content be called complete just because no more bytes are on the socket?

**Answer:** No. Follow the TLS/HTTP library result, treat it as error/truncation, and verify content if business logic requires.

### Exercise 14 — POST timeout

A client sends `POST /orders`, the server creates the order, yet the close-delimited response drops before finishing. Should the client immediately resend with a new idempotency key?

**Answer:** No. Must query status or retry under an API-supported idempotency mechanism; changing the key risks creating a duplicate order.

### Exercise 15 — cache and redirect

A browser receives a `304` response and later a `200` response from another request. Can the two responses be treated as one close-delimited body?

**Answer:** No. Each HTTP response has its own framing and status; `304` has no body, and `200` on the next request is a separate exchange.

## 30. Practical checklist when investigating close-delimited responses

1. **Version:** Are you observing HTTP/1.1 or HTTP/2/3? Is there a gateway translating protocols?
2. **Method/status:** Is the response for HEAD, 1xx, 204, 304, or CONNECT 2xx?
3. **Headers:** Is a valid, applicable `Transfer-Encoding` or `Content-Length` present?
4. **Framing precedence:** Were exceptions evaluated before concluding close-delimited?
5. **Connection:** Did it actually close after the body, or has the client simply not received new bytes yet?
6. **`Connection: close`:** Did you distinguish the lifecycle directive from message length rules?
7. **TCP/TLS errors:** How do valid EOF, timeout, RST, and TLS errors differ?
8. **Body completeness:** Is there a way to verify total size, checksum, schema, or record count?
9. **Streaming:** Does the app read to EOF or abandon waiting on timeout/cancellation; is there backpressure?
10. **Reuse:** Was a connection accidentally reused after a close-delimited response?
11. **Proxy/gateway:** Which hop's headers and framing are you viewing; can upstream and downstream differ?
12. **Cache:** Was the response fully received and cacheable; was `304` mistakenly read as having a body?
13. **Redirect:** Was each `3xx` response properly terminated before the next request?
14. **Compression/charset:** Did you confuse `Content-Encoding`/`Content-Type` with message-end mechanisms?
15. **Retry:** If a POST response was lost, might the server have committed and require lookup/idempotency?
16. **Observability:** Do server logs, request IDs, byte counts, timings, and error codes help separate valid EOF from errors?

**Key takeaway:** in **HTTP/1.1**, an **ordinary response** with neither `Transfer-Encoding` nor `Content-Length` applicable can use **connection close** to signal body end. However, **never apply that rule to every response missing CL/TE**: HEAD, 1xx, 204, 304, and CONNECT 2xx have their own handling. `Connection: close` describes connection lifecycle, not replacing `Content-Length` or a last chunk. Close-delimited framing does not allow reusing the same connection afterward and **makes detecting truncated content hard at the HTTP layer alone**. When designing APIs, prefer explicit framing when possible, verify business data independently, and handle network errors and retries semantically.
