# HTTP/2: Binary Frames, Streams, and Connection Multiplexing

A browser can simultaneously load a product list, notifications, and images over **a single HTTP/2 connection**. The response for a small image can complete before the response of a slow API query, even if the image request was sent later. That does not mean HTTP/2 changed the meaning of `GET`, `200 OK`, or JSON. The crucial change lies in **how messages are represented as binary frames** and **how multiple streams are multiplexed over a single connection**.

In HTTP/1.1, clients commonly reuse a TCP connection for multiple **sequential** requests, or may send *pipelining* where responses on the same connection **must follow request order**. HTTP/2 introduces the **stream identifier** concept to distinguish each request–response and allow frames from different streams to interleave. HTTP/2 thereby resolves one form of *head-of-line blocking* at the HTTP layer, yet it **still runs over TCP** and remains subject to transport limits, flow control, and server processing capacity.

This lesson belongs to the **Connections and Versions** chapter in the **HTTP request–response fundamentals** module. We will read from URL/method/headers/body/status through frame structure, streams, HPACK, flow control, timeouts, proxies, caching, and Java/`curl` tools. The goal is to understand **how an HTTP request retains its old semantics while being transmitted and observed differently over HTTP/2**.

## 1. Objectives and Concept Map

After this lesson, you can:

1. Distinguish **logical request**, **HTTP/2 stream**, **binary frame**, and **TCP/TLS connection**.
2. Explain the **9-byte frame header** structure, stream ID, frame types, and flags such as `END_STREAM`, `END_HEADERS`.
3. Read HTTP/2 requests–responses with **pseudo-header fields** `:method`, `:scheme`, `:authority`, `:path`, and `:status`.
4. Describe multiplexing, frame ordering within **each stream**, and why responses can complete **out of request order**.
5. Understand **HPACK** for compressing header fields, **flow control** at stream/connection levels, and differences from **TCP congestion control**.
6. Distinguish HTTP/1.1 pipelining HOL, HTTP/2 TCP-level HOL, and HTTP/3 QUIC stream behavior.
7. Properly handle proxies changing HTTP versions, caching/revalidation, redirects, content negotiation, and `RST_STREAM`/`GOAWAY` errors.
8. Use **Java 17 `HttpClient`**, `curl`, and browser DevTools to inspect observable versions without guessing upstream hops.

### Four-Layer Model

```mermaid
flowchart TB
    A["HTTP semantics\nURL, method, status, headers, body"] --> B["HTTP/2 message mapping\nPseudo-headers, header sections, DATA"]
    B --> C["HTTP/2 binary framing\nHEADERS, DATA, SETTINGS, ..."]
    C --> D["Streams and multiplexing\nMultiple request–responses on one connection"]
    D --> E["TCP connection\nTLS common with HTTPS"]
```

- **Semantics:** `GET` is a resource read request; `404` means not found; `Cache-Control` governs caching.
- **Message mapping:** request/response components are translated into header fields and body on a stream.
- **Frame:** a binary unit of transmission with a header and payload; one HTTP message can span **multiple frames**.
- **Stream:** an identified bidirectional sequence; normally **each HTTP request–response belongs to one stream**.
- **Connection:** one HTTP/2 connection holds many streams, usually over **one TCP connection** and TLS if HTTPS.

**Not** one frame = one HTTP request, one stream = one TCP socket, or one TCP connection = one user session.

## 2. Keeping HTTP Semantics, Changing Wire Representation

Suppose a client wants to retrieve product details:

```text
https://api.example.test/v1/products/42?locale=vi
```

In HTTP/1.1 form to examine the message easily:

```http
GET /v1/products/42?locale=vi HTTP/1.1
Host: api.example.test
Accept: application/json
Accept-Language: vi

```

Corresponding HTTP/1.1 response:

```http
HTTP/1.1 200 OK
Content-Type: application/json; charset=utf-8
Cache-Control: public, max-age=60
ETag: "product42-v7"
Vary: Accept-Language

{"id":42,"name":"Bình giữ nhiệt"}
```

If the client → endpoint hop uses HTTP/2, **equivalent semantics** still apply, yet it does not send the literal start line `GET ... HTTP/1.1` or status line `HTTP/1.1 200 OK` over TCP. Instead, HTTP/2 represents them with **pseudo-header fields** and **HEADERS/DATA frames**.

| Question | Unchanged HTTP Semantics |
| --- | --- |
| Which resource is requested? | URI with scheme, authority, path, and query |
| Which operation? | `GET`, `HEAD`, `POST`, `PUT`, `DELETE`... |
| What response does the client want? | `Accept`, `Accept-Language`, `Accept-Encoding` |
| What result did the server return? | `200`, `201`, `304`, `401`, `404`, `429`, `502`, `504`... |
| What is the body? | JSON, PDF, HTML, streaming bytes... described by `Content-Type` and metadata |
| Is it cacheable? | `Cache-Control`, `ETag`, `Vary`, `Age`, and HTTP caching rules |
| Is there a redirect? | `3xx` and `Location`; client may create a new request |

**What is new** is not how business endpoints are written. It is **how messages are carried across multiple streams of a single connection**.

## 3. Binary Framing: HTTP/2 Transmits Frames Instead of HTTP/1.1 Text

HTTP/2 defines a **binary framing layer**. Every frame has a **9-byte header**, followed by a payload of the length recorded in that header.

```text
+-----------------------------------------------+
| Length (24 bits)                              |
+---------------+---------------+---------------+
| Type (8 bits) | Flags (8 bits)| R (1 bit)     |
+---------------+---------------+---------------+
| Stream Identifier (31 bits)                   |
+-----------------------------------------------+
|                 Frame Payload                  |
|                 (Length bytes)                 |
+-----------------------------------------------+

Total frame size = 9 header bytes + Length payload bytes.
```

This diagram is a **conceptual model**; on the wire, `R` is a reserved bit sharing the 32-bit field with the stream identifier, not a standalone byte.

### 3.1. Meaning of Frame Header Fields

| Field | Size | Meaning |
| --- | --- | --- |
| **Length** | 24 bits | Number of **payload bytes** in the frame, excluding the 9 header bytes |
| **Type** | 8 bits | Frame type, e.g., `DATA`, `HEADERS`, `SETTINGS` |
| **Flags** | 8 bits | Type-specific flags, e.g., `END_STREAM` or `END_HEADERS` |
| **R** | 1 bit | Reserved bit per protocol rules |
| **Stream Identifier** | 31 bits | Stream to which the frame belongs; **0** is used for certain connection-level frames |
| **Payload** | Per Length | Data, header block fragments, configuration, or control details... |

The default maximum payload size per frame is **16,384 bytes** (adjustable via `SETTINGS_MAX_FRAME_SIZE` within protocol-allowed bounds). Therefore, a JSON response of tens of KB can be split across **multiple DATA frames**, rather than a single DATA frame.

### 3.2. Do Not Confuse Binary Framing with Business Data Encoding

HTTP/2 **framing is binary**, yet the API body can still be UTF-8 JSON, HTML, JPEG images, or PDF files. Binary framing does not automatically turn JSON into Protocol Buffers, nor does it compress bodies automatically.

Example:

```text
HTTP/2 frame:
  Type       = DATA
  Stream ID  = 1
  Payload    = bytes of {"id":42}

HTTP response field:
  content-type = application/json

=> JSON is still JSON; the frame merely transports bytes.
```

If a server uses `Content-Encoding: gzip`, that is **representation/body compression**, completely separate from binary framing and from HPACK header field compression.

## 4. Important Frame Types

HTTP/2 has several frame types. Beginners do not need to memorize every numeric code, but should know **which frames carry message content and which manage the connection/stream**.

| Frame | Role | Stream ID / Notes |
| --- | --- | --- |
| **DATA** | Carries bytes of request/response body | On a stream; can span multiple frames |
| **HEADERS** | Opens/continues a header section with fields, including pseudo-headers | Tied to a stream; may finish the header block right away or continue with CONTINUATION |
| **CONTINUATION** | Carries continuation of a header block | Must directly continue the same header block sequence per framing rules |
| **SETTINGS** | Exchanges connection configuration | On stream **0**; acknowledged per rules |
| **WINDOW_UPDATE** | Increases flow-control window allowance | Can apply to a specific stream or the connection (stream 0) |
| **RST_STREAM** | Signals a stream is aborted/cannot continue | **Does not automatically close the whole connection** |
| **PING** | Checks connection liveness/measures round-trip time | On stream **0**, has ACK |
| **GOAWAY** | Announces graceful termination / no new streams accepted on connection | On stream **0**, supports graceful shutdown/retry |
| **PUSH_PROMISE** | For the historical server push mechanism | Optional feature, now rarely supported by browsers and should not be relied upon |
| **PRIORITY** | Legacy prioritization mechanism | Original priority model has been updated/deprecated in extensions; not a scheduling guarantee |

Frame names describe **the protocol**, not HTTP status codes. For example, `RST_STREAM` is not a `500` response; `GOAWAY` is not `503`.

### 4.1. Control on Stream 0

**Stream ID = 0** is reserved for **connection-level** information, such as `SETTINGS`, `PING`, and `GOAWAY`. Never send a `GET` request or `DATA` of an ordinary HTTP message on stream 0.

### 4.2. One Frame Is Not Necessarily One Message

A response may travel across:

```text
Stream 1:
  HEADERS  (:status=200, content-type=application/json)
  DATA     (body part 1)
  DATA     (body part 2)
  DATA     (body part 3, END_STREAM)

=> One logical final HTTP response, multiple HTTP/2 frames.
```

Likewise, one HEADERS frame may carry only **part of a header block**; when incomplete, it is continued by CONTINUATION frames before that header section can be processed.

## 5. What Is a Stream? Identifiers and Lifecycle

An **HTTP/2 stream** is a **bidirectional** logical sequence of frames between client and server within the same connection. For ordinary HTTP messages, the client uses a stream to send a request and the server uses **the same stream ID** to return the response.

### 5.1. Stream ID

- Stream IDs are positive 31-bit integers; **ID = 0 does not represent an HTTP request**.
- In the traditional HTTP/2 model, **client-initiated** streams carry **odd IDs** (1, 3, 5, ...).
- **Server-initiated** streams carry **even IDs** where permitted, tied to historical server push.
- New IDs must advance monotonically per rules; **never reuse a previously used stream ID on the same connection**.
- A connection can manage many streams in various states, yet **concurrent stream count is not infinite**.

Example of three client requests:

```text
TCP/TLS connection A
  Stream 1 -> GET /v1/products/42
  Stream 3 -> GET /v1/products/43
  Stream 5 -> GET /v1/notifications

The streams are separate logical transactions sharing connection A.
```

**Stream IDs are not account numbers, business transaction IDs, or cross-system request IDs for logs.** With proxies, the HTTP/2 stream ID can change when a request moves to another connection.

### 5.2. Stream Lifecycle

HTTP/2 has typical stream states: **idle**, **open**, **half-closed (local)**, **half-closed (remote)**, and **closed**. Several **reserved** states relate to optional server push. These are protocol states, not user sessions.

```mermaid
stateDiagram-v2
    [*] --> Idle
    Idle --> Open: HEADERS opens stream
    Open --> HalfClosedLocal: Client sends END_STREAM
    Open --> HalfClosedRemote: Peer sends END_STREAM
    HalfClosedLocal --> Closed: Server ends response direction
    HalfClosedRemote --> Closed: Client ends request direction
    Open --> Closed: RST_STREAM / applicable error
    Closed --> [*]
```

This diagram is **simplified for common request–response flows** and does not cover every transition or server-push exception. Core points:

1. The client can **end the request-sending direction** while still waiting for a response.
2. The server can end the **response direction** without closing the entire TCP connection.
3. One stream can close while **other streams on the same connection stay active**.

### 5.3. END_STREAM Differs from END_HEADERS

These two flags are easily confused:

- **`END_HEADERS`**: the current **header block** is complete; no more CONTINUATION frames are needed for that block.
- **`END_STREAM`**: the sender has **ended the stream in its direction** per message mechanics.
- One HEADERS frame can carry **both flags** if the request has no body and the header block is complete.
- A response with a body can have `END_HEADERS` on HEADERS, followed by DATA frames, with `END_STREAM` on the final DATA frame.
- A response with **trailers** can send a trailing HEADERS frame at the end and mark stream end there per rules.

```text
Example GET without request body:
  Client stream 1:
    HEADERS [END_HEADERS, END_STREAM]  GET /v1/products/42

Example response with JSON body:
  Server stream 1:
    HEADERS [END_HEADERS]              :status=200
    DATA                               body part A
    DATA [END_STREAM]                  body part B

Example response without body:
  Server stream 3:
    HEADERS [END_HEADERS, END_STREAM]  :status=204
```

**Ending the header block does not mean the request/response has ended.** The client must read stream framing properly to receive the full body.

## 6. Pseudo-Header Fields: Replacing Request Line and Status Line

HTTP/2 does not transmit an HTTP/1.1 start line like `GET /path HTTP/1.1`. Instead, request/response components are represented using **pseudo-header fields** prefixed with `:`.

### 6.1. HTTP/1.1 Request and HTTP/2 Equivalent

HTTP/1.1 form:

```http
GET /v1/products/42?locale=vi HTTP/1.1
Host: api.example.test
Accept: application/json
Accept-Language: vi

```

**Logical** description of the HTTP/2 header section:

```text
:method         GET
:scheme         https
:authority      api.example.test
:path           /v1/products/42?locale=vi
accept          application/json
accept-language vi
```

This is a **field table for learning**, not literal text on the wire. On the wire, the header section is compressed/encoded via **HPACK** and placed in **HEADERS/CONTINUATION frames**.

### 6.2. HTTP/2 Response

HTTP/1.1:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: public, max-age=60

{"id":42}
```

HTTP/2 model:

```text
Stream 1, response:
  HEADERS:
    :status        200
    content-type   application/json
    cache-control  public, max-age=60
  DATA:
    {"id":42}
  END_STREAM
```

`:status` holds **the numeric HTTP code**, with no reason phrase `OK` on the wire like the HTTP/1.1 status line. JSON data remains a regular body.

### 6.3. Pseudo-Header Rules to Know

- Pseudo-header fields must obey specified syntax and positioning; they are **not** arbitrary custom headers.
- Regular requests use `:method`, `:scheme`, `:authority`, and `:path`; **special rules apply to CONNECT** and protocol-defined request forms.
- Responses use `:status`.
- HTTP header field names in HTTP/2 must be **lowercase** on the wire. For example, `content-type`, not `Content-Type` in the actual field representation.
- `:authority` typically carries the authority information HTTP/1.1 expresses via `Host` in ordinary requests; proxies must preserve/normalize consistently when translating.
- Invalid header fields or malformed pseudo-headers must be handled per protocol, **not ignored just to force routing a request**.

### 6.4. Connection-Specific Fields Must Not Be Carried into HTTP/2

HTTP/1.x connection-specific header fields like the following **are invalid in ordinary HTTP/2 messages**:

```http
Connection: keep-alive
Connection: close
Keep-Alive: timeout=30
Proxy-Connection: keep-alive
Transfer-Encoding: chunked
Upgrade: h2c
```

This list merely illustrates **fields that must not be copied verbatim into HTTP/2**; it is not a valid request to send in HTTP/2. `TE` has an exception rule **`TE: trailers`** when applicable, but this **does not** permit sending `Transfer-Encoding: chunked`.

In HTTP/2, bodies are delimited by **DATA frames and END_STREAM**, not HTTP/1.1 chunked transfer coding. Blindly copying hop-by-hop headers when converting between proxy and origin can cause framing errors, desynchronization, and security issues.

## 7. Multiplexing: Interleaving Frames of Multiple Streams

This is HTTP/2's signature strength. A client opens one connection and can send requests on **multiple streams**, with the server replying on the corresponding streams. Frames from different streams **can interleave** while obeying framing rules.

### 7.1. Example of Three Concurrent GETs

```mermaid
sequenceDiagram
    autonumber
    participant C as HTTP/2 client
    participant S as HTTP/2 server

    Note over C,S: One TCP/TLS connection A
    C->>S: Stream 1 HEADERS: GET /slow
    C->>S: Stream 3 HEADERS: GET /fast
    C->>S: Stream 5 HEADERS: GET /image
    S-->>C: Stream 3 HEADERS: :status=200
    S-->>C: Stream 3 DATA: body + END_STREAM
    S-->>C: Stream 5 HEADERS: :status=200
    S-->>C: Stream 5 DATA: body + END_STREAM
    S-->>C: Stream 1 HEADERS: :status=200
    S-->>C: Stream 1 DATA: body + END_STREAM
    Note over C,S: Stream 3 finishes before stream 1 despite opening later
```

Difference from HTTP/1.1 pipelining: on **the same HTTP/2 connection**, stream 3's response **can finish before** stream 1's. There is no rule returning responses in request order like HTTP/1.1 pipelining.

### 7.2. Frames Can Truly Interleave

```text
Logical byte stream of HTTP/2 connection A:

  HEADERS(stream 1, GET /slow)
  HEADERS(stream 3, GET /fast)
  HEADERS(stream 5, GET /image)

  HEADERS(stream 1, :status=200)
  HEADERS(stream 3, :status=200)
  DATA   (stream 1, part A)
  DATA   (stream 3, complete, END_STREAM)
  DATA   (stream 1, part B, END_STREAM)
  HEADERS(stream 5, :status=200)
  DATA   (stream 5, complete, END_STREAM)

=> Inspect stream ID to reassemble each frame into its transaction.
```

Data within **the same stream** is reassembled in valid sequence. Bytes from stream 1 must never bleed into stream 3's body just because they share the same TCP connection.

### 7.3. Important Exception: A Header Block Cannot Be Interrupted Arbitrarily

When a `HEADERS` frame **has not** ended the header block (`END_HEADERS` not yet set), it must be followed by `CONTINUATION` frames per rules. You cannot arbitrarily insert a frame from another stream in the middle of the frame sequence needed to finish a header block.

```text
Conceptually valid:
  HEADERS(stream 1, without END_HEADERS)
  CONTINUATION(stream 1, END_HEADERS)
  DATA(stream 3, ...)

Invalid:
  HEADERS(stream 1, without END_HEADERS)
  DATA(stream 3, ...)
  CONTINUATION(stream 1, END_HEADERS)
```

So "HTTP/2 frames always interleave freely" is an overstatement. **Multiplexing still obeys frame ordering, header block, and stream state rules.**

### 7.4. Concurrent Streams Are Bounded

`SETTINGS_MAX_CONCURRENT_STREAMS` lets a peer advertise the limit on **concurrent streams** it permits per rules. Clients and servers are also constrained by CPU, RAM, socket buffers, flow control, and deployment policies.

Do not conclude "HTTP/2 has one connection so it can open a million concurrent requests". Requests being queued or unable to open new streams at the limit can still occur.

## 8. HPACK: Compressing Header Fields, Not JSON Bodies

In web/APIs, requests frequently repeat header fields:

```text
:scheme = https
:authority = api.example.test
accept = application/json
user-agent = ...
cookie = ...
```

Sending all of these strings verbatim on every request can add considerable overhead. **HPACK** gives HTTP/2 a mechanism to encode/compress **header field sections** using techniques such as static tables, dynamic tables, and string coding.

### 8.1. Dynamic Table Concept

Suppose the client first sends:

```text
stream 1:
  :authority = api.example.test
  accept = application/json
  accept-language = vi
```

A subsequent header block can use encoding referencing entries already placed in the appropriate compression context, rather than repeating each string literally. Table usage and which fields are indexed are decided by the encoder per HPACK rules.

**The dynamic table belongs to a connection/direction compression context**, not a business cache. Never turn the HPACK dynamic table into a session store, never use it to track logged-in accounts, and never assume two requests with the same `accept` must have the same representation body.

### 8.2. HPACK Is Not Content-Encoding

| Mechanism | Purpose | Where Does It Apply? |
| --- | --- | --- |
| **HPACK** | Encode/compress HTTP/2 header field sections | Header metadata at the HTTP/2 framing layer |
| **`Content-Encoding: gzip`** | Encode/compress representation body | JSON/HTML/response body; works in HTTP/1.1, HTTP/2, HTTP/3 |
| **`Accept-Encoding`** | Client negotiates content codings | Request semantics |
| **TLS** | Protects connection data | Transport security |
| **HTTP cache** | Stores and reuses response representations | Browser/CDN/intermediaries per HTTP caching rules |

**A body does not automatically become gzipped just because HTTP/2 uses HPACK.** If a response sends `Content-Encoding: br`, that is Brotli content coding independent of header compression.

### 8.3. Header Compression Still Needs Bounds and Security

Compression reduces bytes on the wire, yet systems must limit decoded header section sizes and memory allocation. Headers containing secrets such as `Authorization` or session cookies require encoding/compression policies mindful of side-channel threats.

Applications must not place bearer tokens, cookies, or personal data into URLs/traces for debugging. **HPACK is not a secret-protection mechanism**, and TLS does not replace resource authentication/authorization.

### 8.4. QPACK Belongs to HTTP/3, Not HTTP/2

HTTP/3 uses **QPACK** instead of HPACK because QUIC streams progress differently from TCP. Do not call every header compression scheme in newer versions HPACK.

## 9. Flow Control: Stream Window and Connection Window

Multiplexing allows multiple streams to send data, yet a sender cannot blast unbounded bytes when the receiver lacks buffer/processing capacity. HTTP/2 defines **flow control** for **DATA frames**:

1. **Per-stream flow-control window:** each stream has a quota of DATA bytes that can be sent before the receiver grants more.
2. **Per-connection flow-control window:** total DATA frames across the connection are also subject to a shared window.
3. **`WINDOW_UPDATE`:** the receiver grants additional allowance at the stream or connection level.
4. **`SETTINGS_INITIAL_WINDOW_SIZE`:** informs the peer of the initial window size for streams per protocol mechanisms.

### 9.1. Illustrating the Two Windows

```mermaid
flowchart TD
    C["HTTP/2 connection A\nConnection window"] --> S1["Stream 1\nOwn window"]
    C --> S3["Stream 3\nOwn window"]
    C --> S5["Stream 5\nOwn window"]
    S1 --> D1["DATA of response /video"]
    S3 --> D3["DATA of response /products"]
    S5 --> D5["DATA of response /notifications"]
```

If stream 1 is downloading a large file, it can consume both its own stream allowance and the connection window. If the receiver stops reading the body or fails to send appropriate WINDOW_UPDATE frames, data transmission can **stall** even while the TCP socket remains open.

### 9.2. Understanding Default Numbers Accurately

In HTTP/2, the **initial** flow-control window size is **65,535 octets** for streams and connections per protocol rules; windows can be adjusted via SETTINGS/WINDOW_UPDATE as appropriate.

These are **initial protocol values**, not the maximum size of a response body or the total bytes a session is ever allowed to transfer. Windows can **be replenished as data is consumed**. Each side must enforce limits and check for overflow per rules.

### 9.3. Flow Control Differs from Congestion Control

| Control | Whose / Which Rule? | What It Protects |
| --- | --- | --- |
| **HTTP/2 stream window** | HTTP/2 peer per stream | Prevents sender from overflowing one stream's receiver buffer |
| **HTTP/2 connection window** | HTTP/2 peer for whole connection | Limits total in-flight DATA at the HTTP/2 layer |
| **TCP receive window** | TCP stack | Controls byte volume the peer can receive at transport layer |
| **TCP congestion control** | TCP stack and network path state | Adjusts send rate based on congestion/packet loss |
| **HTTP rate limit** | Gateway/application | Request quota/rate per tenant/client/policy |

A response can be slow because an HTTP/2 flow-control window exhausted, because of TCP congestion, because the server is running SQL, or because the client is waiting in a queue. **Do not blame every delay on HTTP/2 multiplexing** without metrics.

### 9.4. WINDOW_UPDATE Is Not a Business Request/Response

`WINDOW_UPDATE` is a control frame replenishing receive data allowance. It carries no JSON and does not mean `200 OK`. Similarly, `PING` is a control frame checking connection responsiveness, **not an HTTP GET health check** proving the database and business logic are healthy.

## 10. How Does HTTP/2 Handle Head-of-Line Blocking?

Two kinds of head-of-line blocking are easily conflated.

### 10.1. HOL in HTTP/1.1 Pipelining

```mermaid
sequenceDiagram
    participant C as HTTP/1.1 client
    participant S as HTTP/1.1 server
    C->>S: GET /slow
    C->>S: GET /fast (pipelined)
    Note over S: /fast can finish earlier
    S-->>C: Final response /slow
    S-->>C: Final response /fast
```

On the same pipelined connection, the server must return **final responses strictly in request order**. A fast response behind cannot overtake a slow response ahead.

### 10.2. HTTP/2 Removes FIFO Ordering Across Streams

```mermaid
sequenceDiagram
    participant C as HTTP/2 client
    participant S as HTTP/2 server
    C->>S: Stream 1: GET /slow
    C->>S: Stream 3: GET /fast
    S-->>C: Stream 3: 200 + complete body
    S-->>C: Stream 1: 200 + complete body
```

Thanks to stream IDs and frames, HTTP/2 does not enforce **final response ordering matching request order across streams**. That improves experience under many concurrent workloads.

### 10.3. Yet HTTP/2 Still Runs Over TCP

HTTP/2 typically runs over a single **ordered TCP byte stream**. When a TCP segment is lost, the receiver may have to wait to recover the missing bytes before passing subsequent bytes up to the HTTP/2 framing layer. Since frames of multiple streams travel on **the same TCP byte stream**, this gap can temporarily pause **multiple streams**.

```text
HTTP/2 streams:       1        3        5
                       \       |       /
TCP connection:     one ordered byte stream
                           |
                    Lost TCP segment
                           |
            Data of multiple streams may wait
```

This is **transport-level HOL**, not HTTP/1.1's response FIFO constraint.

### 10.4. HTTP/3 Handles It Differently via QUIC

HTTP/3 uses **QUIC over UDP** with multiple QUIC streams, instead of multiplexing HTTP streams over one TCP byte stream. Losing data on one stream **does not necessarily** block delivering complete data of another stream solely for shared TCP byte ordering.

However, HTTP/3 **does not eliminate** all forms of slowness: congestion control, flow control, slow backends, CDN MISSes, and database queries still exist. Picking a version is only one part of system optimization.

## 11. Establishing HTTP/2: TLS/ALPN, Preface, and SETTINGS

HTTP/2 framing does not itself make an endpoint secure. On the web, HTTP/2 is commonly used over **HTTPS over TCP/TLS** with the `h2` protocol negotiated via **ALPN** during the TLS handshake.

### 11.1. A Common HTTPS Connection Flow

```mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant S as HTTPS endpoint

    C->>S: Establish TCP connection
    Note over C,S: TLS handshake + ALPN negotiates h2 if supported
    C->>S: HTTP/2 connection preface
    C->>S: SETTINGS frame
    S-->>C: SETTINGS frame
    C->>S: SETTINGS ACK per rules
    S-->>C: SETTINGS ACK per rules
    C->>S: Stream 1: HEADERS GET /v1/products/42
    S-->>C: Stream 1: HEADERS + DATA + END_STREAM
```

This diagram illustrates an ALPN outcome choosing `h2`; SETTINGS/ACK exchanges and sending requests can **overlap in timing** per protocol rules—do not treat the illustrated order as requiring all ACKs before stream 1 may be sent.

### 11.2. HTTP/2 Client Connection Preface

For HTTP/2 **over TCP after h2 is selected**, the client connection preface starts with a fixed sequence:

```text
PRI * HTTP/2.0\r\n\r\nSM\r\n\r\n
```

This string consists of those exact bytes and CRLF characters on the wire, not an HTTP `PRI` method for applications to route like `GET`. The preface also includes SETTINGS per rules. Its purpose is identifying an HTTP/2 connection and initializing protocol state.

**Do not send a raw preface using `curl -H` or a Java HttpRequest header.** The HTTP stack handles framing, preface, and settings.

### 11.3. HTTP/2 Does Not Strictly Require TLS in Every Context

HTTP/2 has a **cleartext** mechanism over TCP (often called `h2c`) in certain environments via protocol-defined setup flows. However, **HTTPS + ALPN h2** is standard for browsers on the internet. Never assume "HTTP/2 = TLS in every deployment" or "HTTP/2 = its own payload encryption"—TLS and HTTP framing are distinct layers.

### 11.4. What Does SETTINGS Exchange?

Connection-level settings include, for example:

- `SETTINGS_MAX_CONCURRENT_STREAMS`: hint/constraint on concurrent streams as defined by the protocol.
- `SETTINGS_INITIAL_WINDOW_SIZE`: initial flow-control window value for streams.
- `SETTINGS_MAX_FRAME_SIZE`: frame payload limit accepted by the peer.
- `SETTINGS_HEADER_TABLE_SIZE`: info relating to the HPACK dynamic table.
- `SETTINGS_MAX_HEADER_LIST_SIZE`: header field section size limit per relevant semantics.

Peers must handle SETTINGS and ACKs per rules. **Do not turn SETTINGS into HTTP response headers** or put these parameters in `Cache-Control`.

## 12. An End-to-End HTTP/2 Request–Response

Consider an API request with a JSON body:

```http
POST /v1/orders HTTP/1.1
Host: api.example.test
Content-Type: application/json
Accept: application/json

{"productId":42,"quantity":1}
```

In HTTP/2, one stream can be pictured as follows (**logical** level, not exact frame bytes):

```mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant O as Origin HTTP/2 server

    Note over C,O: Stream 1, same connection
    C->>O: HEADERS: :method=POST, :path=/v1/orders, content-type=application/json
    C->>O: DATA: JSON request body
    C->>O: DATA [END_STREAM] or final HEADERS/DATA per framing
    Note over O: Validate, auth, transaction, business logic
    O-->>C: HEADERS: :status=201, location=/v1/orders/123
    O-->>C: DATA: JSON response
    O-->>C: DATA [END_STREAM]
```

END_STREAM flags can sit **directly on the last HEADERS/DATA frame**, without needing a separate empty DATA frame; the diagram separates steps to highlight **ending the request direction** and **ending the response direction**.

### 12.1. Some Things Do Not Change

- `POST` can still create an order and is **not idempotent by default**.
- `201 Created` and `Location` retain normal HTTP semantics.
- `Content-Type: application/json` still describes the media type.
- Identity/authorization must still be checked per request; connection multiplexing does not grant permissions automatically.
- If the server commits and the response is lost, the client must still handle the possibility that **side effects already happened**.

### 12.2. HTTP/2 Does Not Use HTTP/1.1 Chunked

Requests with bodies are sent in DATA frames, with stream boundaries marked by framing/flags. **Do not use `Transfer-Encoding: chunked`** simply to "indicate a streaming body" in HTTP/2.

`Content-Length` may appear when appropriate, yet if present its value must match the actual body byte count per rules; it **does not replace END_STREAM** in protocol framing.

### 12.3. Streaming Still Requires Backpressure

For large bodies or download streams:

- The sender can split the body across multiple DATA frames.
- The receiver consumes the body incrementally, and flow control governs how much more data may be sent.
- The client can cancel the stream; the server must release resources rather than holding onto database/file handles unnecessarily.
- HTTP/2 supports many streams per connection yet **does not remove out-of-memory risk** if an application buffers entire bodies in RAM.

## 13. Stream Errors and Connection Errors: RST_STREAM vs GOAWAY

HTTP/2 provides error signaling at both **stream scope** and **connection scope**. This lets one request fail without necessarily tearing down all other requests.

### 13.1. RST_STREAM

`RST_STREAM` reports that a given stream is terminated/cannot continue with an applicable error code.

```mermaid
sequenceDiagram
    participant C as HTTP/2 client
    participant S as HTTP/2 server

    C->>S: Stream 1: GET /download
    C->>S: Stream 3: GET /status
    S-->>C: Stream 1: HEADERS :status=200
    Note over C,S: Reason to abort stream 1
    S-->>C: Stream 1: RST_STREAM
    S-->>C: Stream 3: HEADERS :status=200 + DATA END_STREAM
    Note over C,S: Connection can continue serving other streams
```

If stream 1 received `:status=200` but reset before the body finished, **do not treat the body as complete**. An HTTP/2 stream reset is not an HTTP `500` response, unless the server had actually sent an appropriate HTTP response beforehand.

### 13.2. GOAWAY

`GOAWAY` lets a peer announce it **is stopping use of this connection for creating new streams** per rules. This frame carries **Last-Stream-ID** to help identify which streams may or may not have been processed in the context of the peer sending GOAWAY.

```mermaid
sequenceDiagram
    participant C as HTTP/2 client
    participant S as HTTP/2 server

    C->>S: Stream 1: GET /a
    C->>S: Stream 3: GET /b
    Note over S: Server preparing graceful shutdown
    S-->>C: GOAWAY with Last-Stream-ID limit
    Note over C: Do not open new streams on draining connection
    S-->>C: Complete allowed in-flight streams
    Note over C,S: Close connection when appropriate
    C->>S: (on a new connection) GET /c
```

The final arrow illustrates a **new connection**, not another request on the draining connection. In practice, GOAWAY handling includes specific sequences to achieve graceful shutdown; do not assume GOAWAY automatically guarantees every running request succeeds.

### 13.3. HTTP/2 Error Codes Are Not HTTP Statuses

| Observation | Necessarily an HTTP Response Status? | How to Handle |
| --- | --- | --- |
| `:status = 404` in HEADERS | **Yes** | Handle HTTP `404` per contract |
| `:status = 503` | **Yes** | Check overload/`Retry-After` if present |
| `RST_STREAM` | **No** | Stream aborted/errored; determine if body/side effects occurred |
| `GOAWAY` | **No** | Connection lifecycle; inspect affected streams and retry policy |
| TCP reset | **No** | Transport failure potentially affecting many streams |
| TLS handshake failure | **No** | Security/connection failure before any HTTP response |
| Gateway sends `504` | **Yes**, if matching response sent | Gateway timeout; trace upstream cause |

When a gateway encounters an upstream stream error, it may **generate an HTTP status** on the client hop per policy. However, that is **gateway behavior**, not because every `RST_STREAM` inherently carries status `502` or `504`.

## 14. Retries, REFUSED_STREAM, and Business Side Effects

HTTP/2 supports identifying certain streams rejected before processing. For instance, error code `REFUSED_STREAM` indicates the stream was refused **prior to any application processing** per protocol rules. An HTTP client stack can rely on this signal when considering retries, instead of guessing from a generic `IOException`.

**Never equate every stream reset with REFUSED_STREAM.** If a stream fails after the origin received the request, the business outcome may be uncertain. Respect the specific error code meaning and API contract.

### 14.1. Example: POST Committed Before Client Lost Response

```mermaid
sequenceDiagram
    participant C as Client (HTTP/2)
    participant G as Gateway
    participant O as Order Service
    participant D as Database

    C->>G: Stream 1: POST /v1/orders
    G->>O: Forward request
    O->>D: COMMIT order #123
    D-->>O: Succeeded
    Note over C,G: Connection/stream failed before response reached client
    O-->>G: 201 Created + Location
    Note over C: Business outcome uncertain
```

Even with HTTP/2 multiplexing, if a response is lost after commit, resending `POST` **can create a duplicate order**.

### 14.2. Idempotency Is Not a Feature of the Frame Layer

An order-creation API may support:

```http
POST /v1/orders HTTP/1.1
Host: api.example.test
Content-Type: application/json
Idempotency-Key: order-create-001

{"productId":42,"quantity":1}
```

In HTTP/2, `Idempotency-Key` is still just a regular header field per API contract, **not a special frame type**. The server must design key validation, parameter checks, and consistent result return; HTTP/2 will not deduplicate `POST` automatically.

## 15. One HTTP Request Can Be HTTP/2 on One Hop and HTTP/1.1 on Another

```mermaid
sequenceDiagram
    autonumber
    participant C as Browser
    participant E as CDN / Edge
    participant G as API Gateway
    participant O as Origin Service

    Note over C,E: Hop 1: HTTP/2 (TLS/TCP)
    C->>E: Stream 1: GET /v1/products/42
    C->>E: Stream 3: GET /v1/categories
    Note over E,G: Hop 2: HTTP/2 or HTTP/1.1
    E->>G: Forward both requests
    Note over G,O: Hop 3: HTTP/1.1 connection pool
    G->>O: GET /v1/products/42 (HTTP/1.1)
    G->>O: GET /v1/categories (HTTP/1.1)
    O-->>G: HTTP/1.1 responses
    G-->>E: Mapped responses
    E-->>C: Stream 1: response for matching resource
    E-->>C: Stream 3: response for matching resource
```

Upstream arrows represent **logical requests**, not a claim that all requests share one upstream TCP connection. If the gateway uses multiple HTTP/1.1 connections, upstream results may finish out of order, yet the gateway must still **map** each response back to the right client HTTP/2 stream.

### 15.1. Translating Framing Between HTTP Versions

| HTTP/2 Side | HTTP/1.1 Side |
| --- | --- |
| `:method`, `:scheme`, `:authority`, `:path` | Request line, Host, appropriate URI semantics |
| `:status` | Status line `HTTP/1.1 200 OK` |
| HEADERS + HPACK | Header fields in HTTP/1.1 syntax |
| DATA frames + END_STREAM | Body delimited by Content-Length/chunked/appropriate rules |
| `RST_STREAM`/`GOAWAY` | No 1:1 frame equivalent; proxy applies transport/error logic |
| Multiple streams on one connection | Potentially multiple HTTP/1.1 connections for concurrency |

**Do not copy `Transfer-Encoding: chunked` or `Connection: keep-alive`** from HTTP/1.1 into HTTP/2. Hop-by-hop fields must be handled properly at each hop; parser/framing mismatches between proxy and origin can cause desynchronization or request smuggling risks.

### 15.2. TLS Termination at the Edge

HTTP/2 typically uses TLS/ALPN to the edge, yet the edge can open a **new TLS connection** or use another internal transport to the gateway/origin. **HTTP/2 does not mean end-to-end TLS across every proxy.**

The origin sees the gateway peer, not necessarily the client's IP. For `Forwarded`/`X-Forwarded-For` info, trust only what **trusted proxies normalize**, never unverified header strings forged by internet clients.

### 15.3. One Connection Can Carry Multiple Users

HTTP/2 multiplexing can carry requests from multiple contexts in the same connection depending on client/proxy, and gateway connection pools can reuse upstream sockets across many accounts. Therefore, **never bind business permissions to stream ID or TCP connection ID**; applications must authenticate/authorize every request individually.

## 16. Caching, Redirects, and Content Negotiation in HTTP/2

HTTP/2 changes the transport, **not HTTP semantics rules**.

### 16.1. Cache HIT/MISS and ETag

Response from origin:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: public, max-age=60
ETag: "product42-v7"
Vary: Accept-Language

{"id":42}
```

In HTTP/2, this is still `:status=200` with those header fields in appropriate form and DATA carrying the body. A CDN can cache the response if policy permits; a cache HIT can **avoid calling the origin** for that turn.

```mermaid
sequenceDiagram
    participant C as Client
    participant E as CDN HTTP cache
    participant O as Origin
    C->>E: Stream 1 GET /v1/products/42
    alt Stored entry still fresh
        E-->>C: Stream 1 HEADERS :status=200 + DATA from cache
        Note over O: Receives no request this turn
    else Cache stale, has ETag
        E->>O: Conditional GET + If-None-Match
        O-->>E: 304 Not Modified (no body)
        E-->>C: Stream 1 :status=200 + stored body
    else Cache MISS
        E->>O: GET /v1/products/42
        O-->>E: 200 + representation
        E-->>C: Stream 1 :status=200 + body
    end
```

`304 Not Modified` **carries no response body**. If the client itself sends a conditional request, it can receive `304` directly per contract; in this example the CDN revalidates and returns `200` to a client that sent no precondition.

`Cache-Control: no-cache` may **store yet requires revalidation**; `no-store` forbids HTTP caches from storing; `private` restricts shared caches. Never publicly cache private order/account data just because HTTP/2 multiplexes.

### 16.2. Redirects Still Create New Requests

An HTTP/2 stream may receive:

```text
Stream 1 response HEADERS:
  :status = 308
  location = /v2/products/42
  END_STREAM
```

If the client follows the redirect, it can create a **new HTTP request on a different stream** and can use **the same connection** if destination, policy, and connection state permit.

`307`/`308` require preserving method/body when auto-following; `303` typically transitions to GET except HEAD; `301`/`302` have historical behaviors for POST in some clients. Never send bearer tokens or sensitive cookies to untrusted hostnames.

### 16.3. Content Negotiation and Vary

```text
HTTP/2 request (model):
  :method         GET
  :path           /v1/reports/7
  accept          application/pdf
  accept-language vi
  accept-encoding gzip, br
```

The server can pick the Vietnamese PDF with `content-type: application/pdf` and `content-language: vi`. When the representation varies by request fields, the response needs appropriate `vary` metadata so caches choose the right variant.

- **`Accept`:** desired response media type.
- **`Content-Type`:** actual body media type.
- **`Accept-Language`:** language preference.
- **`Accept-Encoding`/`Content-Encoding`:** body content coding, not HPACK.
- **`Vary`:** request fields affecting representation selection.

Cases such as `406 Not Acceptable`, `415 Unsupported Media Type`, `401`, `403`, or `429` still retain **the same HTTP status semantics as before**.

## 17. Java 17 HttpClient Example: Requesting HTTP/2 and Checking Actual Results

JDK 17's `java.net.http.HttpClient` supports HTTP/1.1 and HTTP/2. Examples create **one client** for multiple GETs, configure HTTP/2 preference, and print **the response version observed by the client**.

Suppose a real test HTTPS API exists at `https://api.example.test`; this is an **illustrative hostname**, which must be replaced with an active endpoint you are authorized to access.

### 17.1. A Single HTTP/2 Request

```java
import java.io.IOException;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;
import java.util.Locale;

public final class Http2SingleRequest {
    public static void main(String[] args)
            throws IOException, InterruptedException {

        HttpClient client = HttpClient.newBuilder()
            .version(HttpClient.Version.HTTP_2)
            .connectTimeout(Duration.ofSeconds(3))
            .followRedirects(HttpClient.Redirect.NEVER)
            .build();

        HttpRequest request = HttpRequest.newBuilder()
            .uri(URI.create(
                "https://api.example.test/v1/products/42"))
            .timeout(Duration.ofSeconds(5))
            .header("Accept", "application/json")
            .GET()
            .build();

        HttpResponse<String> response = client.send(
            request,
            HttpResponse.BodyHandlers.ofString()
        );

        System.out.println("Actual HTTP version: " + response.version());
        System.out.println("HTTP status: " + response.statusCode());

        String contentType = response.headers()
            .firstValue("Content-Type")
            .orElse("")
            .toLowerCase(Locale.ROOT);
        if (response.statusCode() == 200
                && contentType.startsWith("application/json")) {
            // Demo: production applications must parse/validate JSON.
            System.out.println("Body: " + response.body());
        }
    }
}
```

Explanation:

1. `Version.HTTP_2` is the **preferred/requested version in the library API**, not proof the server will definitely use h2.
2. `response.version()` tells you the **version actually used on the Java client hop** for that response; if environment/server lacks support, the client may use HTTP/1.1 via applicable mechanisms.
3. `statusCode()` reads the normal HTTP status, not an HTTP/2 error code.
4. `BodyHandlers.ofString()` reads the body as a string; it does not turn JSON into a Java domain object or validate schemas.
5. `Redirect.NEVER` lets you observe `3xx` status rather than having the library follow redirects automatically.
6. `connectTimeout` and `request.timeout` do not guarantee the origin has not processed the request if the client times out.
7. The HTTP client stack handles ALPN, frames, HPACK, WINDOW_UPDATE, and stream IDs; applications do not manually insert pseudo-headers via request builders.

### 17.2. Multiple Concurrent Requests with sendAsync()

```java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;
import java.util.List;
import java.util.concurrent.CompletableFuture;

public final class Http2ConcurrentRequests {
    public static void main(String[] args) {
        HttpClient client = HttpClient.newBuilder()
            .version(HttpClient.Version.HTTP_2)
            .connectTimeout(Duration.ofSeconds(3))
            .build();

        List<String> urls = List.of(
            "https://api.example.test/v1/products/42",
            "https://api.example.test/v1/products/43",
            "https://api.example.test/v1/notifications"
        );

        List<CompletableFuture<HttpResponse<String>>> calls =
            urls.stream()
                .map(url -> {
                    HttpRequest request = HttpRequest.newBuilder()
                        .uri(URI.create(url))
                        .timeout(Duration.ofSeconds(6))
                        .GET()
                        .build();
                    return client.sendAsync(
                        request,
                        HttpResponse.BodyHandlers.ofString()
                    );
                })
                .toList();

        CompletableFuture.allOf(
            calls.toArray(new CompletableFuture[0])
        ).join();

        for (int i = 0; i < calls.size(); i++) {
            HttpResponse<String> response = calls.get(i).join();
            System.out.println(
                urls.get(i) + " -> " + response.statusCode()
                + " via " + response.version()
            );
        }
    }
}
```

**Reading the example accurately:**

- Three `sendAsync` calls create **three asynchronous HTTP requests** on the application side.
- If the endpoint and stack use HTTP/2, those requests **can** be multiplexed into streams on one connection.
- **There is no guarantee** all three requests strictly used the same TCP connection. Connection pools, limits, proxies, TLS, and network conditions still govern this.
- `CompletableFuture.allOf` waits for all calls to finish, while the `for` loop merely **prints in URL order**, **not proving wire response order**.
- Real applications need per-future error handling, cancellation, total deadlines, JSON parsing, and bounded concurrency; this example focuses on version/multiplexing mechanics.

### 17.3. Does an HTTP/2-Capable Server Need Different Controllers?

Not necessarily. With Spring Boot 3/Java 17 and a properly configured HTTP/2-capable server/container, business controllers usually handle method/path/headers/body just like in HTTP/1.1:

```java
import java.util.Map;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RestController;

@RestController
class ProductController {
    @GetMapping("/v1/products/{id}")
    Map<String, Object> getProduct(@PathVariable long id) {
        return Map.of("id", id, "name", "Product " + id);
    }
}
```

The **HTTP runtime** handles frame parsing, stream mapping, HPACK, and flow control; the **controller** handles resources and JSON representations. Serving h2 over HTTPS still requires proper TLS/ALPN/connector configuration or placing an HTTP/2-capable gateway in front. Merely having `@GetMapping` does not enable HTTP/2.

## 18. Using curl and DevTools to Observe HTTP/2

### 18.1. Checking What Your curl Build Supports

```bash
curl --version
```

The Features line can indicate whether curl was built with **HTTP2**. If unsupported, `--http2` may fail; do not conclude the server lacks h2 support just because your local curl binary lacks the feature.

### 18.2. Comparing HTTP/1.1 and HTTP/2

```bash
# Replace example hostname with a real HTTPS endpoint you are permitted to test.
curl --verbose --http1.1 \
  https://api.example.test/v1/products/42

curl --verbose --http2 \
  https://api.example.test/v1/products/42

# Print actual version/status if curl build supports the corresponding format variable.
curl --silent --show-error --output /dev/null \
  --write-out 'status=%{http_code} version=%{http_version}\n' \
  --http2 https://api.example.test/v1/products/42
```

For HTTPS, `--http2` asks curl to attempt HTTP/2 via stack-supported mechanisms (typically ALPN). **Always verify the actual negotiated protocol** in output/verbose logs instead of assuming the flag forced h2 in every environment.

### 18.3. h2c Over Cleartext HTTP

In lab environments where a server supports cleartext HTTP/2, tools may provide `h2c` options such as `--http2-prior-knowledge`. However, **use this only when you know the endpoint supports it** and understand connection setup; do not force cleartext h2c against arbitrary HTTP/1.1 servers.

### 18.4. Browser DevTools

In the **Network** tab, browsers can display a Protocol column such as `h2`, `http/1.1`, or `h3` (names/displays vary by browser). That is usually **the version of the browser-to-edge hop**, not what CDN → gateway → origin uses.

If a response comes from browser cache or a Service Worker, network events and the protocol column require careful interpretation. A `200` shown in DevTools **does not prove the origin received the request**; a cache HIT can return data without calling the origin.

### 18.5. Do Not Expose Credentials During Debugging

`curl --verbose` and network traces can contain `Authorization`, cookies, or URLs with sensitive data. Mask secrets before saving or sharing logs. Use `traceparent` or appropriate request IDs to correlate logs; **stream IDs do not replace user IDs or multi-hop request IDs**.

## 19. Reading Error Scenarios by the Right Layer

| Symptom | Where Is It Happening? | What to Check |
| --- | --- | --- |
| Cannot resolve hostname | DNS before HTTP | URL, DNS/resolver, network |
| TLS/ALPN fails to negotiate h2 | Security/protocol choice on client hop | TLS backend, server config, ALPN, fallback |
| HTTP/2 connection has few active streams | Client/server policy, SETTINGS, or pool | `MAX_CONCURRENT_STREAMS`, queueing, metrics |
| Large download stream stalls | Flow control/backpressure or backend | Stream/connection windows, whether app reads body |
| Many streams slow during packet loss | TCP-level HOL/congestion | Network metrics, retransmissions, congestion |
| One stream gets `RST_STREAM` | Stream error/cancellation | Error code, whether response/body/side effects happened |
| Connection receives `GOAWAY` | Connection-level graceful drain/error | Last-Stream-ID, open another connection, retry policy |
| Client receives `404` | HTTP response received | Route/resource/auth policy, do not blame h2 framing |
| Gateway returns `502` | Gateway received invalid upstream response | Protocol conversion, upstream connect/read logs |
| Gateway returns `504` | Gateway waited too long for upstream | Deadlines, origin/DB latency, stream/connection state |
| Client sees `200` with truncated body | Stream/transport cut mid-way | END_STREAM, DATA bytes, resets, parser |
| Browser shows h2, origin logs HTTP/1.1 | Version per hop | Proxy/gateway protocol config |
| Cache returns wrong language | HTTP caching/content negotiation | `Vary`, cache key, `Accept-Language` |
| Duplicate POST after retry | Business logic/idempotency | Transaction logs, idempotency store, retry amplification |

### 19.1. A Concrete Request Investigation Checklist

1. What **URL, method, headers, and body** did the client send? Were credentials present?
2. Did the client receive a **complete HTTP response**, or only an `IOException`/stream reset?
3. Was the version **on the client hop** truly `h2` or a fallback to `http/1.1`?
4. Which **stream** did the request use on the client connection? Did it share the connection with other requests?
5. Did the stream finish with **END_STREAM** or get `RST_STREAM`?
6. Was `GOAWAY`/connection closure received? What were Last-Stream-ID and the state of incomplete streams?
7. Did the proxy/CDN serve a cache HIT, or forward to the origin?
8. Did proxy → origin use HTTP/1.1, HTTP/2, or another protocol? Were there header conversion errors?
9. Was there a flow-control stall, TCP packet loss, or server queueing?
10. Did the origin **execute/commit business logic**? Is idempotency needed before retrying?
11. Were `Cache-Control`, `ETag`, `Vary`, and `Location` interpreted/forwarded properly?
12. Do logs/traces expose sensitive data? Are reliable correlation IDs and per-hop timestamps available?

## 20. Common Misconceptions

- **"One HTTP/2 frame equals one HTTP request."** False. Requests/responses can consist of multiple HEADERS, DATA, and CONTINUATION frames.
- **"One HTTP/2 stream is one TCP socket."** False. Multiple streams share one HTTP/2 connection over TCP.
- **"HTTP/2 uses UDP/QUIC."** False in the standard model: HTTP/2 uses TCP; HTTP/3 uses QUIC/UDP.
- **"HTTP/2 changes the meaning of GET and 404."** False. HTTP semantics remain unchanged; framing changes.
- **"HTTP/2 always requires TLS in every deployment."** Not absolute. H2 over HTTPS is common; cleartext h2c exists in some contexts.
- **"HTTP/2 sends the request line `GET /path HTTP/2.0`."** No. It uses pseudo-header fields and binary frames.
- **"`END_HEADERS` means the body also ended."** False. END_HEADERS only terminates the header block.
- **"`END_STREAM` is HTTP status 204."** False. One is a stream flag, the other an HTTP status code.
- **"Frames on other streams can interleave between any CONTINUATION frames."** False. Incomplete header blocks follow frame contiguity rules.
- **"Stream ID is a user ID or trace ID."** False. Stream ID only has meaning on that HTTP/2 connection/hop.
- **"HTTP/2 multiplexing guarantees requests never wait on each other."** False. TCP-level HOL, flow control, congestion, and backend queues still exist.
- **"HPACK is JSON compression."** False. HPACK compresses HTTP header field sections; body coding is separate.
- **"`WINDOW_UPDATE` is a response to GET."** False. It is a control frame for DATA flow control.
- **"`PING` proves the business API and database are healthy."** False. PING only checks connection/peer responsiveness, not business logic.
- **"Having 100 stream IDs means 100 unlimited active requests can run."** False. Concurrent stream, flow-control, and resource limits still apply.
- **"One stream RST closes the entire TCP connection."** Not necessarily. Other streams can continue.
- **"`GOAWAY` is status 503."** False. GOAWAY is a connection-lifecycle frame.
- **"Seeing `:status=200` guarantees the body cannot be missing."** False. The stream can reset before END_STREAM or transport can fail mid-transfer.
- **"Enabling HTTP/2 makes POST safe to retry arbitrarily."** False. Idempotency and side effects are API responsibilities.
- **"HTTP/2 in the browser means HTTP/2 at the origin."** False. Each proxy can change the HTTP version.
- **"HTTP cache and HPACK dynamic table are the same cache."** False. One stores representations; the other encodes metadata.
- **"HTTP/1.1's `Connection: keep-alive` is sent verbatim into HTTP/2."** False. Connection-specific headers are invalid in HTTP/2.
- **"CORS or mTLS automatically replaces authorization by orderId."** False. Resource-level authentication/authorization policies are still required.
- **"HTTP/3 is always faster than HTTP/2."** You cannot conclude this from version names alone; measure across network, load, and infrastructure.

## 21. Self-Check Exercises

**Scenario A.** A client sends three GETs close together using one HTTP/2 TCP/TLS connection. How many HTTP requests are there? Must there be three TCP connections?

**Scenario B.** Stream 1 holds `GET /slow`, and stream 3 holds `GET /fast`. Can the server return stream 3's complete response before stream 1's? Why does this differ from HTTP/1.1 pipelining?

**Scenario C.** An HTTP/2 client receives HEADERS with `END_HEADERS` but without `END_STREAM`. Can it conclude the response has finished?

**Scenario D.** A HEADERS frame lacks `END_HEADERS`; an implementation wants to send DATA from another stream before CONTINUATION. Is that valid?

**Scenario E.** Stream 5 is a GET with no body. Why can request HEADERS carry both `END_HEADERS` and `END_STREAM`, yet the server still returns a response on stream 5?

**Scenario F.** An origin returns `200` with a JSON payload larger than 16 KB. Must the entire response fit in a single DATA frame?

**Scenario G.** A response has `Content-Encoding: gzip`, and its header block is HPACK-encoded. Which mechanism compresses the JSON body, and which compresses the metadata?

**Scenario H.** A client sees only one stream stall during a large download; how do connection and stream windows differ when finding the cause?

**Scenario I.** HTTP/2 has multiplexing, yet a lost TCP packet slows down multiple streams. Is there a contradiction?

**Scenario J.** A client receives `RST_STREAM` for stream 1 while stream 3 still gets a complete `200`. Must the entire connection be closed?

**Scenario K.** A server sends `GOAWAY`. Has the client received an HTTP `503` response for all unfinished requests?

**Scenario L.** Java `HttpClient` is configured with `Version.HTTP_2`, yet `response.version()` shows HTTP/1.1. Did the `GET` method change semantics?

**Scenario M.** Browser DevTools reports `h2`, while the origin logs HTTP/1.1. Describe an architecture where both observations are true.

**Scenario N.** A CDN holds a fresh cached entry and returns `200` for `GET /v1/products/42`. Can we confirm the origin just received an HTTP/2 stream for it?

**Scenario O.** A conditional request with `If-None-Match` returns `304 Not Modified`. Does this response carry a JSON body? How does a cache end up returning `200` with a body?

**Scenario P.** A client sends `POST /v1/orders` on an HTTP/2 stream; the origin commits, but the response is lost due to stream reset. What issue can an immediate retry cause?

**Scenario Q.** A gateway translates an HTTP/1.1 upstream response containing `Connection: close` to an HTTP/2 client. May it copy that header verbatim into HTTP/2 HEADERS?

**Scenario R.** An HTTP/2 server returns `:status=308` and `location=/v2/products/42`. What happens if the client automatically follows the redirect? Is a new TCP connection mandatory?

### Suggested Answers

1. **A:** Three logical HTTP requests, which can be three streams on **one connection**; three TCP sockets are not required.
2. **B:** Yes. Stream IDs allow returning responses according to each stream's progress, without enforcing FIFO like HTTP/1.1 pipelining on the same connection.
3. **C:** Not yet. `END_HEADERS` only indicates the header block is complete; the stream may still carry DATA/trailers up to END_STREAM.
4. **D:** No. The CONTINUATION sequence of an incomplete header block must follow contiguity rules without interleaving DATA from another stream.
5. **E:** The client ended its **request-sending direction** on that stream; the server can still send the response in the reverse direction.
6. **F:** No. DATA frames have payload size limits; the body can be split across multiple DATA frames, governed by flow control.
7. **G:** `gzip` compresses the representation/body; HPACK encodes/compresses the header field section.
8. **H:** The stream window limits DATA for that individual stream; the connection window limits total DATA across the connection. If either exhausts without a matching WINDOW_UPDATE, the sender must wait.
9. **I:** No. HTTP/2 eliminates HTTP-layer response FIFO constraints, yet still suffers TCP-level HOL on packet loss.
10. **J:** Not necessarily. `RST_STREAM` aborts stream 1; other streams on the same connection can proceed.
11. **K:** No. `GOAWAY` is a connection-control frame, not an HTTP `503` status. The client must inspect state/Last-Stream-ID and retry policy.
12. **L:** No. Fallback may occur due to endpoint, TLS/ALPN, or config; GET/status semantics remain intact.
13. **M:** Browser ↔ CDN uses h2, CDN/gateway ↔ origin uses HTTP/1.1; the proxy translates framing between hops.
14. **N:** No. A CDN cache HIT can return the response without forwarding the request to the origin.
15. **O:** `304` has no body. A cache with a matching stored copy can revalidate with the origin to get `304`, then return `200` with its stored body to a client that sent no precondition.
16. **P:** POST is not idempotent by default; retrying can create a duplicate order. A server-supported idempotency key or state reconciliation is required.
17. **Q:** No. `Connection` is an HTTP/1.x hop-by-hop header, invalid in HTTP/2 messages; the proxy must handle it per hop.
18. **R:** The redirect creates a **new HTTP request**, potentially on a new stream of the same HTTP/2 connection if destination/policy permit; a new TCP connection is not mandatory.

---

**Remember:** **HTTP/2 is still HTTP semantically**, yet transmits requests–responses using **binary frames** (with a 9-byte header) over **distinctly identified streams** sharing a **TCP connection**. Thanks to multiplexing, multiple requests progress concurrently and responses can finish **out of request order**, free from HTTP/1.1 pipelining's FIFO constraint. **HPACK** compresses header metadata; **flow control** via windows/WINDOW_UPDATE regulates DATA; **RST_STREAM/GOAWAY** manage errors and lifecycles at distinct scopes. HTTP/2 remains subject to TCP-level HOL, resource limits, and business side effects; when debugging, pinpoint **which stream, which frame, which connection/hop, whether a complete HTTP response arrived, and how far the origin processed** before retrying or blaming the protocol.
