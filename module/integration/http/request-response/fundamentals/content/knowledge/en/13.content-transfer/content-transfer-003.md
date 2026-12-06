# Transfer-Encoding: chunked in HTTP/1.1

## 1. The problem: how to end an HTTP message when the total body length is unknown?

Suppose the server is generating a CSV report from thousands of records. As soon as the first row is ready, the server wants to send it to the client instead of waiting to generate the entire file. Yet the HTTP client needs to know **where the response body ends**, so it does not mistake bytes of a subsequent response for the current content.

If the server already knows the exact number of content bytes, it can use `Content-Length` in HTTP/1.1. When the total length is not yet known and it still wants to keep the connection reusable, an important option is:

```http
HTTP/1.1 200 OK
Content-Type: text/plain; charset=utf-8
Transfer-Encoding: chunked

5
hello
6
 world
0

```

The body the application receives after **chunked decoding** is `hello world`, not a string containing `5`, `6`, and `0`. Those numbers are **framing metadata**: they tell the receiver the size of each part and when the message ends.

> **Core definition:** `Transfer-Encoding: chunked` is an **HTTP/1.1 transfer coding**, in which content is transmitted as a sequence of chunks each declaring its own size; a **zero-sized last chunk** together with trailer termination marks the end of the message. It is not a JSON data type, not gzip compression, and not a TCP packet-splitting mechanism.

This lesson belongs to the **Content Transfer** chapter of the `INTEGRATION_HTTP_REQUEST_RESPONSE_FUNDAMENTALS` module, helping learners understand the HTTP request–response journey across URLs, methods, statuses, headers, bodies, protocol versions, and connections; from there analyzing caching, redirects, content negotiation, and transport errors semantically.

### Learning objectives

After this lesson, you can:

1. Explain why HTTP/1.1 needs message framing on long-lived TCP connections.
2. Correctly read **hexadecimal chunk sizes**, data bytes, CRLFs, **last chunk**, and **trailers**.
3. Calculate content bytes and wire-transmitted bytes when using chunked.
4. Distinguish `Transfer-Encoding` from `Content-Encoding`, `Content-Type`, and `Content-Length`.
5. Recognize invalid framing, truncated messages, request smuggling, and proxy errors.
6. Know when chunked must not be used, especially with HTTP/2 and HTTP/3.
7. Observe HTTP/1.1 streaming with Java and `curl` without writing a production parser yourself.

Examples use the domain `api.shop.example` and fictitious data; the local server practice will use `127.0.0.1` so you can test on your own machine.

## 2. From a TCP stream to a clearly delimited HTTP message

TCP provides an **ordered byte stream**. It does not guarantee one write by the sender equals one read by the receiver, nor does it mark "this is the end of an HTTP response."

```mermaid
flowchart TD
    A["Application produces body incrementally"] --> B["HTTP/1.1 sender frames content"]
    B --> C["TCP byte stream: may be split/coalesced on any read"]
    C --> D["HTTP/1.1 receiver reads chunk sizes and data"]
    D --> E{"Encountered last chunk and trailer termination?"}
    E -- "No" --> D
    E -- "Yes" --> F["Body complete; can process subsequent bytes"]
```

In HTTP/1.1, a TCP connection can be **reused** for multiple request–response turns. If the receiver only relied on socket closure, the server would have to terminate the connection after every response without an explicit length. Chunked solves the problem of **ending a body without closing the connection**.

Three common framing choices in HTTP/1.1:

| Case | How does the receiver know the body ended? | Consequence |
|---|---|---|
| Valid and applicable `Content-Length: N` | Read exact **N bytes** | Must know byte count before sending headers |
| Valid `Transfer-Encoding: chunked` | Read up to **last chunk 0**, trailer section, and final empty line | Can generate content incrementally without knowing total upfront |
| Certain close-delimited responses | Server **closes connection** | Hard to distinguish normal completion from connection drop when content is incomplete |

**Do not confuse:** chunked is not "a protocol for sending multiple HTTP responses inside one response." It is a way to transmit **one message body** in multiple parts of explicit length.

## 3. Exact structure of a chunked message body

A normal chunk consists of:

```text
chunk-size [;chunk-extension...] CRLF
chunk-data                 CRLF
```

Where:

- **`chunk-size`** is a **hexadecimal** integer indicating the number of bytes in `chunk-data` immediately following the size line.
- **`CRLF`** is the two bytes `\r\n`: carriage return and line feed.
- **`chunk-data`** is the exact number of octets declared; it can contain newline characters, binary bytes, or bytes that look like HTTP headers.
- After `chunk-data`, there must be a **CRLF** confirming the chunk's data portion has ended.

Following the ordinary chunks are the zero-sized **last chunk** and an optionally empty **trailer section**:

```text
chunk-size CRLF
chunk-data CRLF
chunk-size CRLF
chunk-data CRLF
...
0 CRLF
[trailer-field CRLF] ...
CRLF
```

**The `0 CRLF ... CRLF` sequence is not application data.** It is the framing termination signal.

### Steps the receiver must perform

1. Parse the request/status line and headers up to the empty line.
2. If framing rules dictate chunked, read the **chunk-size line**.
3. Convert the hex number into a valid non-negative byte count `N`.
4. If `N > 0`, read **exact N bytes of data**, then verify CRLF; repeat.
5. If `N = 0`, read **trailer fields if present** up to the terminating empty line.
6. Mark the message body complete; subsequent bytes no longer belong to the body just read.

This is an **educational model**, not a production parser; a real parser needs size limits, integer-overflow protection, field-grammar checks, and full HTTP/1.1 rules.

## 4. Decoding byte-by-byte in the `hello world` example

Revisit the response:

```http
HTTP/1.1 200 OK
Content-Type: text/plain; charset=utf-8
Transfer-Encoding: chunked

5
hello
6
 world
0

```

In the display above, every line break in **HTTP/1.1 syntax** represents **CRLF**, not just LF as Markdown text might render. The actual transmitted body can be written explicitly:

```text
5\r\nhello\r\n6\r\n world\r\n0\r\n\r\n
```

Counting bytes for **only the transfer-coded body**, excluding status line and headers:

| Part | Length |
|---|---:|
| `5\r\n` (1 hex digit + CRLF) | 3 bytes |
| `hello` | 5 bytes |
| `\r\n` ending first chunk | 2 bytes |
| `6\r\n` | 3 bytes |
| ` world` (including leading space) | 6 bytes |
| `\r\n` ending second chunk | 2 bytes |
| `0\r\n\r\n` (last chunk, empty trailer) | 5 bytes |
| **Total transfer-coded body bytes** | **26 bytes** |
| **Total content after dechunking** | **11 bytes** |

The numbers **26** and **11** do not conflict: the **15-byte difference** is framing metadata, consisting of chunk-size lines and CRLFs. `Content-Length` is not used to declare 26 bytes on this chunked response.

**Point to distinguish:** the application wants to read `hello world`; the HTTP parser must read the extra metadata bytes to reconstruct the exact 11 content bytes.

## 5. Chunk size is hexadecimal, not decimal

A chunk-size can be `A` or `10`:

| Chunk-size on wire | Decimal value | Data bytes to read |
|---|---:|---:|
| `0` | 0 | Last chunk: starts termination section |
| `1` | 1 | 1 byte |
| `9` | 9 | 9 bytes |
| `A` | 10 | 10 bytes |
| `F` | 15 | 15 bytes |
| `10` | 16 | 16 bytes |
| `1F` | 31 | 31 bytes |
| `100` | 256 | 256 bytes |

Valid example with 16 ASCII bytes:

```text
10\r\n
0123456789ABCDEF\r\n
0\r\n
\r\n
```

When reassembled into a byte stream, the body is `0123456789ABCDEF`, consisting of 16 bytes. The line `10` means **16 decimal**, not 10.

### Must each chunk align with one line of data?

No. A chunk may hold half a CSV line, multiple JSON Lines records, part of an image, or any sequence of bytes. Chunk boundaries belong to the **HTTP/1.1 transport layer** and do not automatically form application record boundaries.

With UTF-8, a chunk can **split right through the bytes of a single character**. The receiver must remove chunking first and then use a streaming UTF-8 decoder; it must not parse each chunk independently as a complete Unicode string.

For example, `Sổ` in UTF-8 has 4 bytes: `53 E1 BB 95`. They can be split into a 2-byte chunk and another 2-byte chunk and still yield valid content when reassembled. Decoding the first chunk alone can produce replacement characters because the UTF-8 sequence is split mid-character.

## 6. Chunked is not data compression

Three concepts to keep separate:

| Layer | HTTP field or concept | Purpose |
|---|---|---|
| **Media type** | `Content-Type: application/json` | States the content is represented in JSON format |
| **Content coding** | `Content-Encoding: gzip` | Compresses/transforms the representation content |
| **Transfer coding** | `Transfer-Encoding: chunked` | Frames content on HTTP/1.1 during transmission |

A response can combine gzip compression and chunked:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Content-Encoding: gzip
Transfer-Encoding: chunked

[chunked framing wrapping compressed gzip bytes]
```

**The line in square brackets is only a comment**, not a valid chunked body on the wire. A real message will have chunk-size, chunk-data, and last chunk per syntax.

Receiver flow:

```mermaid
flowchart LR
    W["Bytes on HTTP/1.1 connection"] --> A["HTTP parser: dechunk"]
    A --> B["Content bytes with gzip applied"]
    B --> C["Decompress per Content-Encoding"]
    C --> D["JSON bytes"]
    D --> E["Decode characters and parse JSON per schema"]
```

If the order is reversed, the application could feed compressed bytes or chunk-size lines to the JSON parser and get an error.

### When Transfer-Encoding has multiple transfer codings

In HTTP/1.1, a semantically valid case is `Transfer-Encoding: gzip, chunked` if the corresponding codings are supported: content is processed through the sequence of transfer codings, and **chunked must be the final transfer coding in a chunked message body**. The receiver removes them in reverse order: dechunk first, then decode transfer coding `gzip`.

This is **transfer coding gzip**, not identical to `Content-Encoding: gzip`; the two mechanisms have different metadata semantics. In practical APIs, compression is typically expressed via `Content-Encoding`, while chunked handles framing.

## 7. `Content-Length` and `Transfer-Encoding: chunked` must not be declared together

The following is an **invalid** example if constructed by a sender:

```http
POST /v1/orders HTTP/1.1
Host: api.shop.example
Content-Length: 27
Transfer-Encoding: chunked

[body]
```

An HTTP/1.1 sender **MUST NOT** send both `Content-Length` and `Transfer-Encoding` in one message. The reason is that the two mechanisms can cause components to process framing **differently**, especially when proxies and origins have inconsistent parsers or policies.

When a receiver encounters both, HTTP/1.1 framing rules give `Transfer-Encoding` precedence over `Content-Length`, yet such a request **may be an attack indicator** and the server may reject it. If an intermediary still forwards the message, it must strip the received `Content-Length` and ensure valid outbound framing.

| What does the request/response have? | Proper design-level handling |
|---|---|
| Valid `Content-Length: N`, no TE | Read N bytes when this rule applies |
| `Transfer-Encoding: chunked`, no CL | Decode chunks up to the valid last chunk |
| Both CL and TE | Sender is wrong; receiver/proxy must handle safely, preventing parsers across hops from diverging |
| Multiple conflicting CLs | Invalid framing; do not guess a value |
| Chunked ended yet extra bytes remain | Extra bytes **do not belong to the completed body**; apply connection/next-message rules |

**Do not use a standard HTTP library to try to "force" both framing headers at once.** Let the library choose CL or chunked based on the byte publisher and HTTP version.

## 8. Last chunk: why must `0\r\n\r\n` be present?

Chunked does not end when "the server paused writing" or when "the receiver sees no bytes for 1 second." It ends when the parser receives the **last chunk** along with the terminating trailer section.

With an empty trailer:

```text
0\r\n\r\n
```

These are 5 ASCII bytes:

1. `0`: chunk-size equal to 0.
2. `\r\n`: ends the last-chunk line.
3. `\r\n`: ends the empty trailer section.

Immediately after this sequence, the message body is complete. On an HTTP/1.1 connection eligible for reuse, subsequent bytes can belong to the next message rather than the current body.

### What if cut off before the last chunk?

Suppose the sender emits:

```text
5\r\nhello\r\n
```

and then the connection drops. The client has the 5 data bytes, yet **no last chunk**. It must treat the chunked message as **incomplete**, and must not treat connection close as valid completion of chunked.

This differs from a **close-delimited response**: in close-delimited framing, EOF itself is the end signal, making it harder to distinguish normal completion from abnormal network drops.

## 9. Trailer fields: information appearing after content

Chunked allows a sender to add a **trailer section** after the last chunk. Example:

```http
HTTP/1.1 200 OK
Content-Type: text/plain
Transfer-Encoding: chunked
Trailer: Example-Checksum

5
hello
0
Example-Checksum: abc123

```

In the example:

- Application content is `hello`.
- `0` signals the end of chunk data.
- `Example-Checksum: abc123` is an **extension field for illustration**, not a standard checksum verified by every HTTP client.
- The final empty line terminates the trailer section and chunked body.
- `Trailer: Example-Checksum` in the headers is an announcement/declaration that the trailer field may be sent; it does not make the trailer part of a JSON body.

A trailer can carry metadata known only after generating the content. However, **you must not place framing/routing directives or essential content-control fields in trailers** in ways that force the receiver to change how it interprets the already-received message, such as sending `Content-Length` or `Transfer-Encoding` in a trailer.

### Varying trailer support

Some proxies/clients may ignore or fail to forward every trailer extension. In an HTTP/1.1 request, the `TE: trailers` header indicates the client is willing to accept trailer fields under the applicable rules; `TE` is **different** from `Transfer-Encoding`.

If data is required to complete business logic — such as an order ID or payment status — do not rely on a custom trailer unless all hops are controlled and verified.

### Why shouldn't a trailer be treated as the final JSON record?

Trailers live in **HTTP metadata**, not inside representation content. An ordinary JSON parser must receive the JSON body **after the HTTP client has processed transfer coding**; trailer lines should not be fed into the JSON string.

## 10. Chunk extensions and parser limits

A chunk-size line may contain **chunk extensions**:

```text
5;source=demo\r\n
hello\r\n
0\r\n
\r\n
```

The data size is still **5 bytes**. `;source=demo` is the extension part and does not increase the length of `hello`. Chunk extensions are rarely needed in ordinary applications; the receiver must parse syntax properly and typically ignores unrecognized extensions per protocol policy.

**Resource-protection limits:** a production parser needs limits on chunk-size line length, total extension length, trailer size, and total content bytes, because a client could send countless tiny chunks or oversized headers/trailers to exhaust CPU/memory.

Inputs that should not be accepted:

| Input | Why it is invalid |
|---|---|
| Size `G` | `G` is not a hexadecimal digit |
| Negative size such as `-1` | Chunk-size cannot be negative |
| Oversized value exceeding parser integer range | Risk of overflow or unreasonable resource allocation |
| Chunk-size 5 yet only 3 data bytes before EOF | Incomplete chunk |
| Missing CRLF after chunk-data | Invalid chunk syntax |
| Missing last chunk 0 / trailer termination | Incomplete chunked message |

Do not "rescue" framing by reading up to a `}` character, a CSV newline, or a multipart delimiter. Those markers belong to **application formats** and do not replace HTTP boundaries.

## 11. Can an HTTP/1.1 request use chunked?

**Yes.** Chunked is not only for responses. A client can send a request body whose length is unknown at the start of an upload or stream. Example:

```http
POST /v1/events HTTP/1.1
Host: api.shop.example
Content-Type: text/plain
Transfer-Encoding: chunked

5
hello
6
 world
0

```

The server must apply an HTTP parser to dechunk and deliver content `hello world` to the endpoint. The endpoint may still reject the media type or schema per contract; valid framing **does not guarantee** business acceptance of the payload.

### When does a request have no body?

In HTTP/1.1, if a request is not a special case and has **neither `Transfer-Encoding` nor `Content-Length`**, the body length is **0 bytes**. The server must not default to reading until the client closes the connection, because the connection may be kept open for other requests.

### Do all servers support chunked uploads?

HTTP/1.1 defines chunked rules, yet an endpoint, reverse proxy, or application infrastructure may still impose limits, buffering, or policies rejecting streaming uploads in certain situations. Never deduce "the API definitely accepts chunked" just because the server speaks HTTP/1.1. Check endpoint capabilities and contracts, especially for large uploads.

## 12. Special no-body responses: do not wait for a last chunk

Not every response has content. **Status/method semantics can dictate there is no message body**, before considering ordinary framing header fields.

| Case | How response content ends |
|---|---|
| Response to `HEAD` | **No content body**, ends at header section |
| Status `1xx Informational` | **No content body**, a final response may follow |
| Status `204 No Content` | **No content body** |
| Status `304 Not Modified` | **No content body**, validates cached representation |
| `2xx` response to traditional `CONNECT` in HTTP/1.1 | After headers is a **tunnel**, not an HTTP response body |

`304` example:

```http
HTTP/1.1 304 Not Modified
ETag: "p42-v8"
Cache-Control: private, max-age=30

```

The client does not need — and must not — wait for a `0` last chunk of a non-existent body. HTTP rules allow certain transfer-coding descriptive metadata on `HEAD` or `304` responses under appropriate conditions, yet **having that metadata does not create a content body**.

Senders must not emit `Transfer-Encoding` in `1xx`, `204`, or successful `2xx` responses to `CONNECT`. For `HEAD`/`304`, such fields indicate what **would apply** to a corresponding GET if permitted, without creating a new chunk stream.

## 13. Transfer coding chains and body framing precedence order

To read HTTP/1.1 properly, the receiver does not merely check "is chunked present." It must classify the message and apply the precedence order:

```mermaid
flowchart TD
    A["Request/status line and headers parsed"] --> B{"Response has no body per rules?"}
    B -- "HEAD / 1xx / 204 / 304" --> X["Ends at header section"]
    B -- "No" --> C{"2xx response to CONNECT?"}
    C -- "Yes" --> Y["Switch to tunnel"]
    C -- "No" --> D{"Transfer-Encoding present?"}
    D -- "Yes" --> E{"Final transfer coding is chunked?"}
    E -- "Yes" --> F["Dechunk to last chunk and trailers"]
    E -- "No, response" --> G["Close-delimited response"]
    E -- "No, request" --> H["Invalid request framing"]
    D -- "No" --> I{"Valid Content-Length?"}
    I -- "Yes" --> J["Read exact N bytes"]
    I -- "Request without CL" --> K["Body length = 0"]
    I -- "Response without CL" --> L["Close-delimited body"]
    I -- "Invalid/conflicting value" --> M["Framing error"]
```

The diagram above **simplifies validation**. Senders must not construct messages with both TE and CL; when receivers see both, they must follow framing precedence properly and consider rejecting suspicious requests. Standard parsers need to handle duplicate fields, syntax, and all HTTP/1.1 conditions.

### What if the final transfer coding is not chunked?

In an **HTTP/1.1 response**, a `Transfer-Encoding` sequence not ending in `chunked` can use **connection close** as the boundary per rules. In a **request**, a final transfer coding other than `chunked` is invalid framing because the server cannot safely know where the request body ends.

### Why is message length not the resource size?

Content length in HTTP/1.1 and chunked-framing byte counts are responsible for **delimiting the current message**. A `206 Partial Content` response may send only part of a file; a gzip representation has a different size from the uncompressed version; a chunked response includes metadata beyond content. Do not use file size on disk or JSON character count to decide when chunked reading is finished.

## 14. Chunked and persistent connections: one request does not swallow the next

Imagine a server receiving two requests on a reusable HTTP/1.1 connection:

```text
[POST /events + chunked headers]
[5\r\nhello\r\n0\r\n\r\n]
[GET /products/P-42 + headers]
```

When the server reads `0\r\n\r\n`, it knows **the POST body has ended**. The next byte is fed to the parser for the next message, rather than continuing to be "swallowed" into the POST body.

```mermaid
sequenceDiagram
    autonumber
    participant C as HTTP/1.1 client
    participant S as Server
    C->>S: POST /events (chunked) + chunk(s) + last chunk
    Note over S: HTTP parser marks POST body complete
    S-->>C: 204 No Content
    C->>S: GET /products/P-42 on reused connection
    S-->>C: 200 OK + GET body
```

HTTP/1.1 does not allow arbitrarily interleaving bytes of two different messages like two independent streams; HTTP/2 and HTTP/3 solve concurrency with separate streams.

**Do not equate chunked with HTTP/1.1 pipelining.** Chunked delimits **one** body; pipelining is a mechanism for sending multiple consecutive requests before receiving earlier responses, which has ordering limitations and is not widely used. Even with pipelining, the parser must still recognize where each request ends.

## 15. Streaming: chunked allows early sending, does not guarantee early app delivery

A server can produce content as a stream:

```mermaid
sequenceDiagram
    autonumber
    participant A as Server application
    participant H as HTTP/1.1 stack
    participant P as Proxy / network
    participant C as HTTP client
    A->>H: Generate data part A
    H->>P: Chunk(s) of part A
    P->>C: Content bytes when forwarded
    A->>H: Generate data part B
    H->>P: Chunk(s) of part B
    P->>C: Content bytes when forwarded
    A->>H: Close output stream
    H->>C: Last chunk and trailers if any
```

However, do not assume a single server `write()` **creates exactly one chunk** or `flush()` **guarantees immediate user delivery**. The HTTP stack may coalesce writes, proxies may buffer, TLS buffers, the network exerts backpressure, and the client may only display data after enough arrives or is decompressed.

### When streaming helps

- Returning incrementally generated data without buffering the entire file in RAM.
- Reducing time before the client receives the first content byte.
- Supporting long responses and event streams in HTTP/1.1 when infrastructure permits.

### Additional requirements

- **Backpressure:** throttle producer speed to match client consumption capacity rather than buffering endlessly.
- **Timeouts/heartbeats:** handle long connections and vanished clients.
- **Size limits:** streaming still needs CPU, RAM, and total-byte protection.
- **Cancellation/truncation:** abnormal termination differs from valid completion via last chunk.
- **Proxy buffering:** configure compatibly with early-delivery needs.

**A chunk boundary is not an event boundary.** With SSE, the body also uses `text/event-stream` syntax to separate events; with JSON Lines, newlines separate application records; those rules **live inside the dechunked content**.

## 16. Relationship between chunked and caching, redirects, and content negotiation

Chunked only answers **"where does the HTTP/1.1 message body end?"** Other mechanisms have their own responsibilities:

| Mechanism | What does it control? | Interaction with chunked |
|---|---|---|
| **Content negotiation** | Which JSON/HTML/language/compression the client wants | Different representations may be streamed into different chunks |
| **Content-Encoding: gzip** | Content is compressed with gzip | Gzip bytes can be sent under chunked transfer coding |
| **Cache-Control and ETag** | When a representation is reused/revalidated | Caches store representations/metadata per policy, not chunk sizes as app data |
| **Redirect and Location** | Whether to call a different URI | Each redirect response is a separate message with its own framing |
| **Status code** | HTTP processing outcome of the request | `204`/`304` have no content body to dechunk |
| **HTTP version** | How messages are framed/exchanged | HTTP/2/3 use different framing, not chunked |

### Conditional GET example

```http
GET /v1/products/P-42 HTTP/1.1
Host: api.shop.example
If-None-Match: "p42-v8"

```

If the representation has not changed:

```http
HTTP/1.1 304 Not Modified
ETag: "p42-v8"
Cache-Control: private, max-age=30

```

The client/cache receives no new body; it must not wait for a last chunk just because an earlier GET response used chunked. **`no-cache` allows storing yet requires revalidation before use**, unlike `no-store` which forbids storing; caching rules operate at the representation layer, not on chunk-size lines.

### Redirect example

```http
HTTP/1.1 307 Temporary Redirect
Location: https://api.shop.example/v2/products/P-42
Content-Length: 0

```

The illustrative response above **uses CL=0, not chunked**. If the client follows the redirect, it creates a new request to the URL in `Location` per `307` semantics (preserving method/body). The redirect response body and the target response body have **separate boundaries**.

## 17. HTTP/2 and HTTP/3 do not use `Transfer-Encoding: chunked`

HTTP/2 and HTTP/3 inherit **HTTP semantics**: URLs, methods, statuses, headers, content negotiation, and caching still exist. However, how bodies are framed changes:

| Criterion | HTTP/1.1 | HTTP/2 | HTTP/3 |
|---|---|---|---|
| Wire transmission | Textual syntax over TCP | Binary frames over TCP | HTTP/3 frames over QUIC |
| How body end is known | CL, chunked, or certain close-delimited responses | `END_STREAM` flag on stream | Valid QUIC stream termination |
| Uses `Transfer-Encoding: chunked`? | **Yes** | **No** | **No** |
| Can have `Content-Length`? | Yes per framing rules | Yes, checked for consistency | Yes, checked for consistency |
| One connection holds multiple concurrent streams? | No multiplexed message streams in H2 style | Yes | Yes |

HTTP/2 illustration:

```mermaid
sequenceDiagram
    participant C as HTTP/2 client
    participant S as HTTP/2 server
    C->>S: HEADERS :method=GET, :path=/v1/products/P-42, END_STREAM
    S-->>C: HEADERS :status=200, content-type=application/json
    S-->>C: DATA frame: content part A
    S-->>C: DATA frame: content part B + END_STREAM
    Note over C: Response stream ends; no chunk 0 needed
```

With HTTP/3, `HEADERS` and `DATA` travel over a QUIC request stream; **stream termination** marks completion rather than a `0\r\n\r\n` line. HTTP/2/3 can carry trailer metadata per their own rules, yet do not carry chunk-size lines.

### Watch out for two similarly named headers

- **`Transfer-Encoding`:** an HTTP/1.1 transfer coding; **must not be forwarded verbatim into HTTP/2/3** as if they supported chunked.
- **`TE: trailers`:** a request field regarding willingness to accept trailer fields; newer versions have specific rules allowing only the `trailers` value. `TE` is not synonymous with `Transfer-Encoding`.

When a gateway receives HTTP/2 on the client side and sends HTTP/1.1 upstream, it can **re-select framing**, such as emitting `Content-Length` when length is known or using chunked when streaming. The gateway must keep content bytes and boundaries consistent during translation; **never copy framing headers verbatim across different versions**.

## 18. Truncated framing: receiving status `200` can still fail

Suppose a server sends the response:

```http
HTTP/1.1 200 OK
Content-Type: text/plain
Transfer-Encoding: chunked

5
hello
```

and the socket drops **before sending `0\r\n\r\n`**. The client received `200 OK` headers and the chunk data `hello`, yet **did not receive the complete chunked message**. `hello` must not be treated as a complete response.

| Case | Status |
|---|---|
| Received full chunk data, CRLF, last chunk, and trailer end | Message complete per framing |
| Chunk-size declared 10 yet only 8 bytes arrived before EOF | Incomplete message |
| Received all chunk data yet no chunk 0 | Incomplete message |
| Last chunk has trailers yet trailer section lacks terminating empty line | Incomplete message |
| Got `200 OK` yet body interrupted mid-way | Status arrived, content still failed |
| Saw only connection close during chunked | Cannot substitute EOF for a missing last chunk |

**Body read errors** can occur **after the client has already received headers**. In JavaScript `fetch()`, the Promise may have resolved to a `Response` object, yet `response.text()`/`response.json()` can still reject if the body is interrupted. In Java, the body handler can complete exceptionally when reading stops short of framing completion.

### What if a POST request is interrupted?

If a client sends a POST to create an order and does not receive a complete response, **it cannot be sure the order was not created**. The server may have committed before the response broke mid-way. Retrying POST requires an idempotency policy/status lookup per the API contract; switching to chunked does not solve this by itself.

## 19. Proxies, load balancers, and request smuggling risks

Framing is foundational to security because **two layers disagreeing on where a request ends** can misalign boundaries across multiple requests sharing a connection.

```mermaid
flowchart LR
    C["Client"] --> P["Front proxy: parser A"]
    P --> O["Origin: parser B"]
    O --> X["Risk of boundary misalignment if A and B disagree"]
```

Indicators to manage:

- Requests carrying both `Content-Length` and `Transfer-Encoding`.
- Multiple differing CL values, invalid TE syntax, or malformed chunk-sizes.
- Proxies accepting whitespace/line endings differently from the origin.
- An intermediary dechunking and forwarding while **leaving the old framing header intact**.
- HTTP/2 ↔ HTTP/1.1 translation corrupting body length or message boundaries.
- Custom servers/parsers guessing body ends from JSON, newlines, or socket close.

**Defensive direction:** use updated standard HTTP parsers/gateways; reject ambiguous framing; normalize consistently per rules; enforce limits on total body/chunks/trailers; handle timeouts; close unsafe connections; and test version-translation paths. Do not send messages with conflicting CL/TE headers into production to experiment.

Inside a gateway, `Transfer-Encoding` describes the **current HTTP/1.1 hop**; when the gateway decodes transfer coding and passes the message to another hop, it must reconstruct valid framing rather than forcing downstream apps to read chunk-size numbers as data.

## 20. Java practice: producing a chunked response stream in HTTP/1.1

The following example uses the **built-in JDK HTTP server** (module `jdk.httpserver`), listening only on loopback so no service is exposed externally. Calling `sendResponseHeaders(200, 0)` with JDK `HttpServer` in this case causes the server to use **chunked transfer encoding** for the HTTP/1.1 response.

```java
import com.sun.net.httpserver.HttpServer;
import java.io.OutputStream;
import java.net.InetSocketAddress;
import java.nio.charset.StandardCharsets;

public class ChunkedDemoServer {
    public static void main(String[] args) throws Exception {
        HttpServer server = HttpServer.create(
            new InetSocketAddress("127.0.0.1", 8088), 0);

        server.createContext("/stream", exchange -> {
            try {
                if (!"GET".equals(exchange.getRequestMethod())) {
                    exchange.sendResponseHeaders(405, -1);
                    return;
                }
                exchange.getResponseHeaders().set(
                    "Content-Type", "text/plain; charset=utf-8");
                exchange.getResponseHeaders().set(
                    "Cache-Control", "no-store");

                // 0 means stream response of unknown length
                // in JDK HttpServer API, NOT CL=0.
                exchange.sendResponseHeaders(200, 0);
                try (OutputStream out = exchange.getResponseBody()) {
                    out.write("hello".getBytes(StandardCharsets.UTF_8));
                    out.flush();
                    out.write(" world".getBytes(StandardCharsets.UTF_8));
                } // Closing output: HTTP stack writes last chunk.
            } finally {
                exchange.close();
            }
        });

        server.start();
        System.out.println("Listening: http://127.0.0.1:8088/stream");
    }
}
```

### How to run in a test environment

Save the example as `ChunkedDemoServer.java` **in your own learning environment**, compile, and run with an appropriate JDK:

```bash
javac --add-modules jdk.httpserver ChunkedDemoServer.java
java --add-modules jdk.httpserver ChunkedDemoServer
```

The server keeps running to accept requests and can be stopped with Ctrl+C. These run commands are for **your practice environment**, not to be executed while authoring docs.

### Important observations

- Calling GET `/stream`: the representation content is `hello world`.
- JDK HttpServer decides **chunk boundaries**. **There is no guarantee each `out.write(...)` call corresponds to one chunk on the wire**, even with `flush()`.
- `sendResponseHeaders(200, 0)` has a JDK HttpServer API-specific meaning in this example; it does **not** mean HTTP header `Content-Length: 0`.
- The HTTP stack manages framing headers, chunk-sizes, CRLFs, and last chunk; the application simply writes content bytes.
- The server binds to loopback to reduce risk; do not treat the sample as a production server (lacks timeouts, resource controls, graceful shutdown, and full logging).

## 21. Observing with `curl`: dechunked vs. raw form

While the Java example is running, use `curl` or `curl.exe` depending on your environment. The commands below are convenient single-line forms:

```bash
curl --http1.1 -i http://127.0.0.1:8088/stream
curl --http1.1 --raw -i -N http://127.0.0.1:8088/stream
curl --http1.1 -v http://127.0.0.1:8088/stream
```

On Windows PowerShell 5.1, `curl` may be an alias for `Invoke-WebRequest`. To invoke the installed curl utility, call **`curl.exe`**:

```powershell
curl.exe --http1.1 -i http://127.0.0.1:8088/stream
curl.exe --http1.1 --raw -i -N http://127.0.0.1:8088/stream
```

| Option | Observation |
|---|---|
| `--http1.1` | Requests HTTP/1.1 communication |
| `-i` | Shows response status/headers along with the body |
| `--raw` | Disables curl's internal decoding of transfer/content coding, letting you observe raw chunked bytes when chunked is actually used |
| `-N` / `--no-buffer` | Tells curl not to buffer output at the tool level |
| `-v` | Displays request, response headers, and connection details |

An ordinary call usually shows the body `hello world` because **curl has already dechunked it**. With `--raw`, you can see chunk-size lines and the last chunk (depending on how the server splits chunks). **Do not expect to see literally `5` then `6`**: the JDK and network stack decide how chunks are split. If you need to verify exact CRLF bytes, use a byte/hex inspection tool in a controlled test environment.

With HTTPS, headers and content also travel over TLS. `curl -v` output is not necessarily identical to a raw packet capture; always redact tokens/cookies before sharing.

## 22. Java HttpClient reading chunked: the application receives content, not chunk-sizes

A Java client can use `BodyHandlers.ofInputStream()` to read a response as a stream. The HTTP client handles HTTP/1.1 framing; the application **never parses chunk-size lines itself**.

```java
import java.io.InputStream;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;
import java.time.Duration;

public class ChunkedDemoClient {
    public static void main(String[] args) throws Exception {
        HttpClient client = HttpClient.newBuilder()
            .version(HttpClient.Version.HTTP_1_1)
            .connectTimeout(Duration.ofSeconds(3))
            .build();

        HttpRequest request = HttpRequest.newBuilder()
            .uri(URI.create("http://127.0.0.1:8088/stream"))
            .timeout(Duration.ofSeconds(10))
            .GET()
            .build();

        HttpResponse<InputStream> response = client.send(
            request, HttpResponse.BodyHandlers.ofInputStream());

        System.out.println("HTTP status: " + response.statusCode());
        try (InputStream in = response.body()) {
            byte[] contentBytes = in.readAllBytes();
            System.out.println(new String(
                contentBytes, StandardCharsets.UTF_8));
        }
    }
}
```

Expected output when the sample server is running: `HTTP status: 200` and content `hello world`. `readAllBytes()` is only suitable for **small bodies in practice exercises**; for large streams, read buffer by buffer, enforce size limits, handle mid-stream errors, and always close the stream.

**Note:** receiving `HttpResponse<InputStream>` can occur before the entire body is read. If the connection drops mid-way through a chunked message, an error may surface while reading `InputStream`. Status `200` does not by itself confirm complete content.

### What about a client sending a streamed body?

`HttpRequest.BodyPublishers.ofInputStream(...)` can supply a body whose size is unknown upfront; over HTTP/1.1, the HTTP stack may choose framing such as chunked. Do not manually set both `Transfer-Encoding` and `Content-Length`. For HTTP/2–3, the library uses stream-specific framing.

## 23. State-machine parser model to self-check logic

We can study chunked via a state machine instead of writing a custom socket parser:

```mermaid
stateDiagram-v2
    [*] --> ReadSize
    ReadSize --> ReadData: size > 0, valid hex value
    ReadData --> ExpectCRLF: Exact size bytes received
    ExpectCRLF --> ReadSize: Valid CRLF
    ReadSize --> ReadTrailers: size = 0
    ReadTrailers --> Complete: Empty line terminates trailers
    Complete --> [*]
    ReadSize --> Error: Invalid / oversized size
    ReadData --> Error: EOF or timeout with missing bytes
    ExpectCRLF --> Error: Missing CRLF
    ReadTrailers --> Error: Invalid trailer / EOF
```

In the `ReadData` state, it must read the **exact number of declared bytes**. It must **not** stop early upon seeing a newline inside data, nor consume extra bytes belonging to the CRLF or next chunk. Upon reaching `ReadTrailers`, the parser must enforce rules for trailer fields and resource limits.

### A conceptual test table

| Chunked body byte stream | Expected outcome |
|---|---|
| `0\r\n\r\n` | Empty content; complete |
| `5\r\nhello\r\n0\r\n\r\n` | Content `hello`; complete |
| `A\r\n0123456789\r\n0\r\n\r\n` | 10-byte content; complete |
| `5\r\nhello\r\n` | Incomplete: missing last chunk |
| `5\r\nabc\r\n0\r\n\r\n` | Invalid: 5-byte chunk does not match boundaries |
| `G\r\nabc\r\n0\r\n\r\n` | Invalid: size is not hex |
| `3\r\nabc\r\n0\r\nX: y\r\n\r\n` | Content `abc`; trailer field `X` (if valid per contract/limits) |

These are **learning scenarios**, not an exhaustive test suite for an HTTP parser. A real implementation must handle extension grammar, integer limits, trailer field constraints, connection state, and other malformed cases.

## 24. Common misconceptions

| Misconception | Why it is wrong | Correct understanding |
|---|---|---|
| "One HTTP chunk is one TCP packet." | TCP can split or coalesce bytes per network conditions | Chunks are defined by HTTP/1.1 transfer coding |
| "Chunk size uses decimal." | Size is written in hex | `A` = 10, `10` = 16 |
| "A newline in the body ends the chunk." | Data may contain newlines | Read exact N bytes then check framing CRLF |
| "Chunk size is always the count of text characters." | UTF-8 has multi-byte characters | Size counts bytes |
| "Each `out.write()` creates one chunk." | HTTP stack can buffer, coalesce, or split | Do not rely on write call counts |
| "Chunked automatically compresses JSON." | It delimits data, not compression | Use `Content-Encoding` to describe gzip |
| "With `Transfer-Encoding: chunked`, add total CL." | Senders must not send both TE and CL | Choose one valid framing mechanism |
| "Reading one chunk means the response is complete." | More chunks and last chunk remain | Wait for `0` and trailer end |
| "Connection close substitutes for the last chunk." | Chunked is incomplete without termination | Report incomplete body error |
| "HTTP/2 still has the `0\r\n\r\n` line." | HTTP/2 uses frames/END_STREAM | Do not use chunked in H2/H3 |
| "Trailers are the end of the JSON." | Trailers are HTTP metadata | JSON parser only receives content |
| "SSE event boundary = HTTP chunk boundary." | One event can span multiple chunks | Parse SSE after dechunking |
| "Status 200 means the body is complete." | Body can fail after headers arrive | Check stream completion |
| "Switching to chunked prevents POST timeout issues." | Server may have processed before response dropped | Idempotency/status lookup per contract |

## 25. Exercises with suggested answers

### Exercise 1 — hex or decimal?

Chunk-size is `1F`. How many data bytes must the receiver read?

**Answer:** 31 bytes, because `1F` in base 16 = 1 × 16 + 15.

### Exercise 2 — content and framing

Body byte stream is `5\r\nhello\r\n0\r\n\r\n`. How many bytes are content, and how many bytes are in the entire transfer-coded body?

**Answer:** Content 5 bytes `hello`; transfer-coded body 3 + 5 + 2 + 5 = **15 bytes**.

### Exercise 3 — two chunks

How many content bytes and how many total bytes are in `5\r\nhello\r\n6\r\n world\r\n0\r\n\r\n`?

**Answer:** Content **11 bytes**, total transfer-coded body **26 bytes**.

### Exercise 4 — missing chunk 0

The server sends a full 20-byte chunk and the connection drops before sending the last chunk. Can the response be recorded as complete?

**Answer:** No. The chunked message is **incomplete** per framing.

### Exercise 5 — Unicode

UTF-8 content is `Sổ` (4 bytes). Should chunk-size be `2`, `3`, or `4` if sending the entire content in one chunk?

**Answer:** `4`. Chunk size counts **UTF-8 bytes**, not character count.

### Exercise 6 — TE and Content-Length

A client-generated HTTP/1.1 request has both `Transfer-Encoding: chunked` and `Content-Length: 11`. Is it valid?

**Answer:** No. Senders must not send both; receivers must handle per standard/safety and may reject the ambiguous request.

### Exercise 7 — HEAD

A response to `HEAD` has `Transfer-Encoding` as metadata under permitted conditions. Does the client need to read until the last chunk?

**Answer:** No. A HEAD response has no body; metadata does not generate content.

### Exercise 8 — HTTP/2

An HTTP/2 response has HEADERS, three DATA frames, and END_STREAM. Is a `0` chunk-size line required?

**Answer:** No. HTTP/2 uses stream framing, not chunked transfer coding.

### Exercise 9 — gzip

The server uses `Content-Encoding: gzip` and `Transfer-Encoding: chunked`. Which bytes should the JSON parser receive?

**Answer:** Content bytes that have been **dechunked** and **gzip-decompressed**, then character-decoded per the appropriate media type/charset.

### Exercise 10 — trailer

In `0\r\nExample-Checksum: abc123\r\n\r\n`, does `Example-Checksum` belong to the text body `hello`?

**Answer:** No. It is HTTP trailer metadata, not text content.

### Exercise 11 — proxy

A gateway receives a chunked request and wants to forward it upstream using `Content-Length`. What must it do?

**Answer:** Decode transfer coding to obtain content bytes, compute exact byte length, generate valid HTTP/1.1 framing for the upstream hop, remove inappropriate TE/CL headers, and check for errors/truncation; never copy both headers.

### Exercise 12 — body error after status 200

Java `HttpClient` receives `200 OK` headers, yet `InputStream` fails while reading because the last chunk never arrived. Can the body be saved as a complete response?

**Answer:** No. Must report error/truncation and not cache an incomplete representation. For write operations, check business state before retrying.

## 26. Checklist when working with chunked HTTP/1.1

1. **Version:** Does the actual message use HTTP/1.1 or H2/H3? Chunked only applies to H1.
2. **Message type:** Which request/response is it; does it fall under HEAD, 1xx, 204, 304, or CONNECT 2xx?
3. **Header:** Is `Transfer-Encoding: chunked` valid and the final transfer coding? Is there a conflicting CL?
4. **Chunk-size:** Are hex parsing, numeric bounds, extensions, and CRLF handled properly?
5. **Data:** Are exact N bytes read regardless of JSON, Unicode, or newline contents?
6. **Termination:** Have last chunk `0`, trailer section, and final CRLF all been received?
7. **Trailers:** Are there invalid fields or reliance on metadata stripped by proxies?
8. **Content coding:** If gzip/br is present, does the app receive bytes after dechunking and decompression in the right order?
9. **Streaming:** Are backpressure, memory, timeouts, cancellation, and proxy buffering managed?
10. **Intermediary:** Does the gateway rebuild proper framing for upstream without leaving a CL/TE conflict?
11. **Security:** Does the parser reject ambiguous messages and enforce limits on total bytes, chunk count, extensions, and trailers?
12. **Truncation:** Are a missing last chunk or mid-data EOF treated as errors rather than success?
13. **Observation:** Are `curl --raw`, headers, and HTTP version read accurately without inferring from UI text?
14. **Business logic:** If a POST response is lost, is there idempotency or status lookup before retrying?

**Key takeaway:** in **HTTP/1.1**, `Transfer-Encoding: chunked` allows content to be transmitted in multiple chunks without knowing total length upfront. The receiver reads **hex chunk-size → exact N data bytes → CRLF**, repeating until the **zero-sized last chunk** and trailer termination. It is a way to delimit a message on a reusable connection — **not compression, not TCP segmentation, and not JSON/SSE record boundaries**. HTTP/2 and HTTP/3 use their own stream framing. When programming, let the HTTP stack handle chunking, verify content completeness, and reject ambiguous framing to protect both correctness and security in client–server communication.
