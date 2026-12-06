# HTTP/1.0, HTTP/1.1, HTTP/2, and HTTP/3: Shared Semantics, Different Transport Mechanisms

When a client calls `GET https://api.example.test/v1/products/42`, the goal is still to **retrieve a representation of an HTTP resource**, whether the communication hop uses HTTP/1.0, HTTP/1.1, HTTP/2, or HTTP/3. The client must still understand URLs, methods, status codes, headers, and bodies; the server must still determine whether the request is valid, whether the resource exists, and what response is appropriate. What changes significantly between versions is **how messages are encoded, transmitted, how connections are managed, and how multiple concurrent requests are handled**.

This is the core point of the **Connections and Versions** chapter: HTTP has **shared semantics** but multiple **transport mechanisms (wire formats and transports)**. HTTP/2 should not be understood as a new API, nor HTTP/3 as a "3rd-generation GET method". Conversely, one should also not assume that all versions send `GET / HTTP/1.1` text lines over a socket.

After this lesson, you will be able to:

- Distinguish **HTTP semantics**, **message framing**, **transport**, **TLS**, and **connection lifecycle**.
- Read the same request–response in HTTP/1.x form and its equivalent representation in HTTP/2–HTTP/3.
- Explain `Host`, persistent connections, chunked transfer, multiplexing, HPACK, QPACK, TCP, and QUIC.
- Understand **head-of-line blocking (HOL)** limitations at each layer, without equating HTTP/2 and HTTP/3.
- Analyze caching, redirects, content negotiation, timeouts, and transport errors when hops use different versions.
- Practice checking the version on the **observable client hop** using `curl` and Java `HttpClient`.

## 1. Three-Layer Model: Meaning, Representation, and Transport

Before comparing versions, let's separate three conceptual layers:

1. **HTTP semantics:** `GET`, `POST`, resource/URI meaning, `200`/`404`/`503` statuses, header fields such as `Accept`, `Content-Type`, `Cache-Control`, `If-None-Match` preconditions, and bodies. These core rules generally **do not change just because the HTTP version changes**.
2. **Message representation and framing:** bytes on the wire are organized into start line/headers/body in HTTP/1.x, or into **frames/streams** in HTTP/2 and HTTP/3. This is the area that changes noticeably between versions.
3. **Transport and security:** HTTP/1.x/HTTP/2 usually run over TCP; HTTPS uses appropriate TLS. HTTP/3 runs over **QUIC over UDP**, integrating security based on TLS 1.3. Transport affects handshakes, packet loss, concurrent transmission, and connections.

```mermaid
flowchart TB
    S["Shared HTTP semantics\nURI, method, status, fields, representation"] --> V{"Version on this hop?"}
    V --> A["HTTP/1.0, HTTP/1.1\nTextual message framing"]
    V --> B["HTTP/2\nBinary frames + streams + HPACK"]
    V --> C["HTTP/3\nQUIC streams + frames + QPACK"]
    A --> T1["TCP\nHTTPS adds TLS"]
    B --> T2["TCP\nHTTPS adds TLS"]
    C --> T3["QUIC over UDP\nIntegrated TLS 1.3"]
```

A practical question when debugging: **are we talking about a change in HTTP meaning or a change in how that same meaning is carried?** For example, `404 Not Found` does not become a different error code in HTTP/3; on the other hand, HTTP/1.1's `Transfer-Encoding: chunked` is **not** how HTTP/2/3 split data.

## 2. Quick Comparison Table of the Four Versions

| Criterion | HTTP/1.0 | HTTP/1.1 | HTTP/2 | HTTP/3 |
| --- | --- | --- | --- | --- |
| URI, method, status, field semantics | Same HTTP family; some features were added later | Modern HTTP semantics | Preserves HTTP semantics | Preserves HTTP semantics |
| Wire representation | Textual start line and headers | Textual start line and headers | **Binary frames** over streams | **HTTP/3 frames** over QUIC streams |
| Common transport | TCP | TCP | TCP | **QUIC over UDP** |
| Common security | HTTP or HTTPS/TLS | HTTP or HTTPS/TLS | HTTPS/TLS common; cleartext `h2c` cases exist | QUIC integrates TLS 1.3 |
| Default connection behavior | Usually closed after response; keep-alive extensions exist | **Persistent** by default, unless closed per rules | One connection has multiple streams | One QUIC connection has multiple streams |
| Multiple concurrent requests on one connection | No standard multiplexing | Pipelining exists as a mechanism but is rarely used; does not multiplex like HTTP/2 | **Yes**, multiplexing HTTP streams | **Yes**, QUIC streams |
| Header compression | Not built in | Not built in | **HPACK** | **QPACK** |
| Body delimiting | Length or closing connection depending on message | `Content-Length`, chunked, or specific rules | DATA frames and end-of-stream flag | DATA frames/QUIC stream ended per rules |
| HOL blocking | Wait in processing order or must open multiple connections | Response pipelining preserves order; multiple connections can reduce impact | No HOL at HTTP stream ordering layer, but **TCP packet loss** can block the entire connection | QUIC avoids HOL between streams due to transport packet loss; does not eliminate all delays |
| Notable strengths | Simple and readable | Host-based virtual hosting, connection reuse, ubiquitous semantics | Efficient multiplexing, header compression | QUIC stream independence, adaptability on network changes |

This table describes protocol characteristics. **Actual performance** depends on RTT, packet loss rate, server/client configuration, caching, resource size, connection count, and proxy hops. You cannot conclude "HTTP/3 is always faster than HTTP/2" from the version name alone.

## 3. Same API, Same HTTP Semantics

Suppose an API supports:

- `GET /v1/products/42`: retrieve a product.
- `POST /v1/orders`: create an order.
- `GET /v1/products/999`: may return `404 Not Found` if it does not exist.
- `GET /v1/products/42` with `If-None-Match`: may return `304 Not Modified` when the representation has not changed.

An illustrative HTTP/1.1 request:

```http
GET /v1/products/42 HTTP/1.1
Host: api.example.test
Accept: application/json
Accept-Language: vi

```

And the response:

```http
HTTP/1.1 200 OK
Content-Type: application/json; charset=utf-8
Cache-Control: public, max-age=60
ETag: "product42-v7"
Vary: Accept-Language

{"id":42,"name":"Bình giữ nhiệt","priceVnd":250000}
```

Setting aside differences in implementation availability, the **meaning** of the example remains the same across versions:

| Information | Semantics |
| --- | --- |
| URI `https://api.example.test/v1/products/42` | Identifies the target resource via scheme, authority, path; query if present |
| Method `GET` | Requests reading a representation; safe and idempotent per HTTP rules |
| `Accept: application/json` | Client indicates preferred response format |
| `Accept-Language: vi` | Client states language preference |
| `200 OK` | Request succeeded according to HTTP semantics |
| `Content-Type` | Media type of the representation body |
| `Cache-Control` | Rules for caches to reuse the response |
| `ETag` | Validator for the representation |
| `Vary` | Tells caches which request fields affect representation variants |
| JSON body | Returned data, not a protocol frame structure |

**Do not compare versions by asking whether the `GET` method changes into a different QUIC command.** HTTP/2/3 still represent HTTP methods, just carrying them in a different structure.

## 4. HTTP/1.0: Each Connection Usually Serves One Request–Response Exchange

HTTP/1.0 uses textual messages, with a request/status line and headers. Example:

```http
GET /v1/products/42 HTTP/1.0
Accept: application/json

```

```http
HTTP/1.0 200 OK
Content-Type: application/json
Content-Length: 9

{"id":42}
```

The ASCII body `{"id":42}` in this example is exactly **9 bytes**, matching `Content-Length: 9`. In real implementations, **the value must match the exact number of body bytes**; with UTF-8 Vietnamese text, the byte count may differ from the character count.

### 4.1. Connection Characteristics

In the traditional HTTP/1.0 model, each TCP connection typically handles one request/response and then closes:

```mermaid
sequenceDiagram
    participant C as Client
    participant O as HTTP/1.0 server

    Note over C,O: TCP connection #1
    C->>O: GET /a HTTP/1.0
    O-->>C: 200 OK + body
    Note over C,O: Close connection #1

    Note over C,O: TCP connection #2
    C->>O: GET /b HTTP/1.0
    O-->>C: 200 OK + body
    Note over C,O: Close connection #2
```

Reopening TCP incurs handshake and socket management costs. If HTTPS is used, there is also corresponding TLS overhead, although security/connection optimizations at other layers may reduce it.

### 4.2. Two Points Not to Misunderstand

- **HTTP/1.0 does not require every request to omit `Host`.** HTTP/1.0 existed before host-based routing became a widespread requirement; some clients still send `Host` or support extensions. Do not use a short example to conclude that servers strictly accept only IP addresses.
- **Not every HTTP/1.0 implementation closes the connection immediately.** Some systems support `Keep-Alive` extensions and bilateral agreements. However, **persistent connections by default** is a key change in HTTP/1.1, not an identical baseline feature of HTTP/1.0.

When doing practical exercises, distinguish **version rules** from **compatibility extensions of a specific product**.

## 5. HTTP/1.1: Host, Persistent Connections, and Clearer Framing

HTTP/1.1 still has textual request lines/status lines. Example:

```http
GET /v1/products/42 HTTP/1.1
Host: api.example.test
Accept: application/json

```

Unlike typical HTTP/1.0, HTTP/1.1 **requires the `Host` field** in requests under the corresponding rules and defines a persistent connection mechanism by default.

### 5.1. Persistent Connection / Keep-Alive

One TCP connection can carry multiple sequential requests, avoiding opening new connections repeatedly:

```mermaid
sequenceDiagram
    participant C as Client
    participant O as HTTP/1.1 server

    Note over C,O: One TCP connection is reused
    C->>O: GET /a HTTP/1.1
    O-->>C: 200 OK + body of /a
    C->>O: GET /b HTTP/1.1
    O-->>C: 200 OK + body of /b
    C->>O: POST /v1/cart HTTP/1.1
    O-->>C: 201 Created
    Note over C,O: Connection closes upon expiration/request
```

`Connection: keep-alive` is not a directive that **must be sent on every HTTP/1.1 request**; the connection is already persistent by default provided the messages allow it. `Connection: close` announces the intent to close the connection after processing the corresponding response according to the rules.

### 5.2. HTTP/1.1 Pipelining Is Not Multiplexing

HTTP/1.1 has a **pipelining** mechanism whereby a client can send multiple requests before receiving the first response. However, responses on the same connection must be returned **in the exact order of requests**, so a slow response at the front can hold back subsequent responses. For this reason, pipelining did not become widespread in many browsers and infrastructures.

```mermaid
sequenceDiagram
    participant C as Client
    participant O as HTTP/1.1 server
    C->>O: GET /slow
    C->>O: GET /fast (pipelined)
    Note over O: Responses must preserve corresponding order
    O-->>C: 200 for /slow
    O-->>C: 200 for /fast
```

This is a form of **head-of-line blocking at the HTTP message ordering layer**. Browsers can open **multiple parallel TCP connections** to reduce the impact of a slow connection, at the cost of additional connections, TLS, and resources.

**Do not call "persistent connection" "multiplexing".** HTTP/1.1 allows connection reuse, not carrying multiple independent response streams like HTTP/2.

### 5.3. Body Framing in HTTP/1.1

There are ways to know where a response body ends; for example, a message with a known length:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Content-Length: 11

{"ok":true}
```

The body `{"ok":true}` is exactly 11 ASCII bytes in this example, so `Content-Length: 11` matches. When the body is UTF-8 Vietnamese text, the number of **bytes** can differ from the number of characters.

Or use **chunked transfer coding** when appropriate in HTTP/1.1:

```http
HTTP/1.1 200 OK
Content-Type: text/plain
Transfer-Encoding: chunked

5
Hello
6
 World
0

```

The sequence above illustrates chunk structure: hex size line, chunk data, continuing until a chunk of size `0`; on the wire, lines/chunk delimiters must use CRLF per the rules. `5` and `6` are the byte lengths of `Hello` and ` World`. `Transfer-Encoding: chunked` **is an HTTP/1.1 framing mechanism**, not `gzip` compression, and must not be carried over to HTTP/2/3 by keeping this header as-is.

### 5.4. Connection Boundaries and Messages

To keep a connection open safely, the receiver must know where each message ends. A response lacking a way to determine body length may have to rely on **closing the connection** in cases allowed by HTTP/1.x, preventing that connection from serving subsequent responses.

Do not assume every response has a body. Cases such as `HEAD`, `204 No Content`, and `304 Not Modified` have rules specifying no response body. HTTP/1.1 also has `100 Continue` to assist certain request body sending flows, without altering the meaning of the main request.

## 6. HTTP/2: Same HTTP Semantics, Binary Frames, and Multiplexing

HTTP/2 changes the wire representation. Instead of sending free-form text lines delimited by CRLF like HTTP/1.1, HTTP/2 transmits **binary frames** over **streams**. Each HTTP request–response corresponds to a numbered logical stream within the connection.

### 6.1. What Does an HTTP/2 Request Look Like Conceptually?

Example of the same `GET /v1/products/42` request described at a structural level (not raw bytes):

```text
HTTP/2 request on stream N
  HEADERS:
    :method    = GET
    :scheme    = https
    :authority = api.example.test
    :path      = /v1/products/42
    accept     = application/json
  END_STREAM (this request has no body)

HTTP/2 response on the same stream N
  HEADERS:
    :status       = 200
    content-type  = application/json
    cache-control = public, max-age=60
  DATA:
    {"id":42,"name":"Bình giữ nhiệt"}
  END_STREAM
```

Fields starting with a colon are **pseudo-header fields**: `:method`, `:scheme`, `:authority`, `:path`, and `:status` represent information that HTTP/1.1 places in the request/status line and `Host`. They have specific rules for placement, syntax, and special cases; they are not application headers you can name arbitrarily.

**This is a readable representation**, not actual HTTP/2 text sent verbatim over a socket. Real data resides in HEADERS/DATA frames, can span multiple frames, and has metadata compressed according to the protocol.

### 6.2. Multiplexing: Multiple Streams on One TCP Connection

```mermaid
sequenceDiagram
    participant C as HTTP/2 client
    participant O as HTTP/2 server

    Note over C,O: One TCP/TLS connection
    C->>O: Stream 1: GET /a
    C->>O: Stream 3: GET /b
    C->>O: Stream 5: GET /c
    O-->>C: Stream 3: HEADERS + DATA for /b
    O-->>C: Stream 1: HEADERS + DATA for /a
    O-->>C: Stream 5: HEADERS + DATA for /c
    Note over C,O: Frames from streams can be interleaved
```

Unlike HTTP/1.1 pipelining, HTTP/2 can interleave frames of multiple streams and allow responses to **complete in a different order** from requests. Each stream has its own flow control, while the connection also has flow control; implementations must respect both limits.

### 6.3. HPACK: Compressing Headers, Not Compressing JSON Bodies

HTTP requests often repeat headers such as `:authority`, `accept`, and `user-agent`. HTTP/2 uses **HPACK** to reduce the overhead of representing header fields via static/dynamic tables and encoding techniques. This does not mean **JSON bodies** are automatically compressed.

- **HPACK:** compresses/encodes **HTTP header fields** in HTTP/2.
- **`Content-Encoding: gzip` or `br`:** describes **representation/body** compression, usable in HTTP/1.1, HTTP/2, and HTTP/3 when negotiated.
- **TLS encryption:** protects data transmitted over a secure hop, not a media type or content coding.

Certain sensitive fields require appropriate compression policies to mitigate information leakage risks via length/compression variations; do not rely on "having HPACK" as a secret-protection measure.

### 6.4. HTTP/2 Still Uses TCP

Multiplexing removes HTTP/1.1's constraint that responses be returned in order, but **TCP still provides an ordered byte stream for the entire connection**. If a TCP packet is lost, subsequent bytes are not delivered up to the HTTP/2 layer until the lost portion is recovered. That can temporarily block **multiple HTTP/2 streams** sharing the TCP connection.

This is **head-of-line blocking at the transport/TCP layer**, distinct from HOL caused by HTTP/1.1 response ordering.

```text
HTTP/2 streams:   stream A   stream B   stream C
                        \       |       /
TCP connection:       one ordered byte stream
                             |
                       Lost TCP segment
                             |
                 Data for multiple streams waits for recovery
```

Therefore, "HTTP/2 has multiplexing" does **not** mean "never experiences HOL blocking".

## 7. HTTP/3: HTTP over QUIC, Not Using TCP

HTTP/3 continues to preserve HTTP semantics but transports them over **QUIC**. QUIC uses UDP as its foundation, integrates TLS 1.3, and manages connections, congestion control, retransmission, and **multiple independent streams** at the transport layer.

```mermaid
flowchart TB
    H["HTTP/3 semantics\nmethod, status, fields, body"] --> F["HTTP/3 framing + QPACK"]
    F --> Q["QUIC streams + flow/congestion control"]
    Q --> U["UDP datagrams\nInternet network"]
    Q --- T["TLS 1.3 integrated into QUIC"]
```

### 7.1. Each HTTP Request–Response Uses an Appropriate QUIC Stream

HTTP/3 has **HTTP/3 frames** such as HEADERS and DATA, but they are transported over **QUIC streams**, not over a single TCP byte stream. It uses **QPACK** to compress header fields, designed to accommodate QUIC streams progressing independently and arriving out of order.

Conceptual representation:

```text
HTTP/3 request (a request stream)
  HEADERS:
    :method    = GET
    :scheme    = https
    :authority = api.example.test
    :path      = /v1/products/42
    accept     = application/json

HTTP/3 response (same request stream)
  HEADERS: :status = 200; content-type = application/json
  DATA:   {"id":42,"name":"Bình giữ nhiệt"}
```

HTTP/3 is **not** HTTP/2 frames sent verbatim over UDP. Both HTTP/2 and HTTP/3 use similar logical names for HEADERS/DATA/pseudo-headers, but **framing, stream handling, and header compression differ**.

### 7.2. Packet Loss Does Not Necessarily Block Other Streams

In QUIC, losing data belonging to one stream does not force the transport to hold back all already-received data of other streams solely to restore the order of a **shared TCP byte stream**. Other streams can continue delivering complete data to the application when conditions allow.

```mermaid
sequenceDiagram
    participant C as HTTP/3 client
    participant O as HTTP/3 server

    Note over C,O: One QUIC connection over UDP
    C->>O: Request stream A: GET /slow
    C->>O: Request stream B: GET /fast
    Note over C,O: A packet carrying stream A data is lost
    O-->>C: Stream B: response complete
    Note over C,O: Stream A data is retransmitted as needed
    O-->>C: Stream A: response completes later
```

This **reduces HOL between streams at the transport layer**, but does not eliminate network congestion, packet loss, or bandwidth limits. The QUIC connection still has **shared congestion control**, flow control, and resource limits; if the bottleneck is in the database or server, HTTP/3 cannot fix it on its own.

### 7.3. QUIC Connection Migration and 0-RTT

QUIC has **connection IDs** and supports **connection migration** under appropriate conditions, so when a device switches from Wi-Fi to cellular, the connection can continue after path validation rather than being strictly tied to the same address/port pair. This still depends on implementation, policy, and network state; one should not promise "every HTTP/3 call always survives network switching".

QUIC/TLS can leverage prior connection information to reduce handshake overhead, including **0-RTT early data** under supported conditions. 0-RTT data carries **replay** risks: servers and applications must enforce policies accepting only appropriate safe operations. Do not treat 0-RTT as a reason to automatically resend a payment or order `POST`.

### 7.4. HTTP/3 Is Not Guaranteed to Be Selected on Every Network

HTTP/3 support depends on client, server, edge/proxy, UDP/QUIC path, and configuration. If UDP paths are blocked or the client lacks support, the system may **use another HTTP version** based on negotiation capabilities and policy. Falling back does not alter the business contract of `GET` or `POST`, though it can change latency and connection error symptoms.

## 8. Head-of-Line Blocking: Same Name, Different Layers

Three situations should be drawn separately:

| Case | Main cause | Consequence |
| --- | --- | --- |
| HTTP/1.1 pipelining | Responses on the same connection must follow request order | `GET /fast` must wait for the preceding `/slow` response |
| HTTP/2 over TCP | TCP delivers an ordered byte stream; lost TCP segment | Multiple HTTP/2 streams may be delayed even if their frames have no logical dependency |
| HTTP/3 over QUIC | More independent transport streams on packet loss | Avoids HOL **between streams caused by TCP ordered retransmission**, though still subject to congestion/flow control and application slowness |

Why does this matter? If a web page loads many images:

- HTTP/1.1 typically uses multiple connections to increase parallelism.
- HTTP/2 multiplexes many requests onto fewer connections, reducing connection/header overhead, but can encounter TCP-level HOL on packet loss.
- HTTP/3 helps streams depend less on each other's recovery order; benefits can be significant on lossy networks, though real-world measurement is still necessary.

**Do not blame a "slow database query" business bug on HTTP/2 HOL** if traces show the request simply waiting in the handler. Slowness in the application, network, and framing are distinct causes.

## 9. What Stays the Same Across All Four Versions

The core parts most critical for reading request–response semantics accurately do not change merely by changing versions.

### 9.1. URL and Method

- **URL/URI:** scheme, authority, path, and query still identify the target resource. Wire representations differ, but resource meaning does not change.
- **`GET` and `HEAD`:** safe and idempotent per semantics. A `HEAD` response has no body, even when the corresponding `GET` has a body.
- **`POST`:** typically used to process data or create resources; not idempotent by default. Repeating after a timeout can create duplicate side effects.
- **`PUT`, `DELETE`:** idempotent per method semantics; implementations still need consistent handling, authorization, and ancillary side effects.
- **`OPTIONS`:** queries communication capabilities, often appearing in browser CORS preflights; CORS does not replace API authentication.

### 9.2. Status Codes

| Status | Meaning preserved across HTTP/1.x, HTTP/2, HTTP/3 |
| --- | --- |
| `200 OK` | Request succeeded; body depends on method/resource |
| `201 Created` | Resource was created; may include `Location` |
| `204 No Content` | Success with no response body |
| `301` / `302` / `303` / `307` / `308` | Redirect; whether method/body are preserved or changed depends on the code and client behavior |
| `304 Not Modified` | Representation precondition matched; **no body** |
| `400 Bad Request` | Client-side request error, such as invalid syntax |
| `401 Unauthorized` | Valid authentication credentials required; `401` responses follow `WWW-Authenticate` challenge rules |
| `403 Forbidden` | Server understood but refuses to fulfill |
| `404 Not Found` | Not found or refusing to disclose resource existence |
| `405 Method Not Allowed` | Method not allowed; accompanied by `Allow` |
| `429 Too Many Requests` | Rate limit exceeded per policy |
| `500 Internal Server Error` | Unexpected server error |
| `502 Bad Gateway` | Gateway received an invalid upstream response in the given context |
| `503 Service Unavailable` | Temporarily unable to serve, often due to overload/maintenance |
| `504 Gateway Timeout` | Gateway did not receive a timely upstream response |

**An HTTP status is not a transport error.** DNS failures, TLS handshake failures, or connection resets can happen **before any HTTP response exists**. HTTP versions do not turn connection errors into a standard status `0`; some tool APIs use `0` as an internal convention, not an HTTP status code.

### 9.3. Caching and Conditional Requests

Example headers for a public representation:

```http
Cache-Control: public, max-age=60
ETag: "p42-v7"
Vary: Accept-Language
```

Browser or CDN caches still rely on semantics:

- `Cache-Control: max-age=60`: freshness lifetime relative to the response's current age.
- `no-cache`: may be stored, but must be **revalidated before reuse**; not synonymous with `no-store`.
- `no-store`: instructs HTTP caches not to store the corresponding request/response; not a command to purge all other caches.
- `private`: shared caches must not store; private caches may store if valid.
- `ETag` and `If-None-Match`: validators for conditional requests.
- `304 Not Modified`: revalidation without resending the representation body.
- `Vary`: distinguishes variants by request fields such as `Accept-Language`.

```mermaid
sequenceDiagram
    participant C as Client
    participant E as HTTP cache
    participant O as Origin

    C->>E: GET /v1/products/42
    Note over E: Stale stored entry, has ETag
    E->>O: GET + If-None-Match: "p42-v7"
    O-->>E: 304 Not Modified (no body)
    E-->>C: 200 OK + stored body
```

This diagram can operate across hops using different HTTP versions. If the client sends a conditional request itself, the client may also receive `304`; whether the cache returns `200` in the example depends on the client not sending a precondition and the cache holding a suitable representation.

### 9.4. Redirects

A server or proxy may return:

```http
HTTP/1.1 308 Permanent Redirect
Location: https://api.example.test/v2/products/42

```

This is illustrated in HTTP/1.1 notation. In HTTP/2/3, the response has the same `:status = 308` and `location` in that version's representation. It is still an **HTTP redirect**, for the client to consider **making a new request**; it is not a proxy silently forwarding internally.

With `307` and `308`, a client following the redirect must preserve method and body. With `303`, the next request typically uses `GET` except for `HEAD`. `301`/`302` have historical compatibility behavior in some clients, especially with `POST`. Pay attention to credentials when redirecting to another host.

### 9.5. Content Negotiation

A client may send:

```http
Accept: application/json
Accept-Language: vi
Accept-Encoding: gzip, br
```

The origin decides the appropriate representation; proxies/caches must preserve the right variant. In all versions:

- `Accept` states the desired response media type.
- `Content-Type` describes the media type of the body being sent.
- `Accept-Language` suggests language preference.
- `Accept-Encoding` and `Content-Encoding` relate to **content coding** such as gzip/br, not HPACK, QPACK, or TLS.
- `Vary` helps caches distinguish representations depending on request fields.
- `406 Not Acceptable` or `415 Unsupported Media Type` can be used per HTTP semantics and API contract, not because HTTP/3 has new statuses.

## 10. Framing and Headers: Do Not "Copy Raw Wire Bytes" Across Versions

A reverse proxy may receive HTTP/2 on the front hop and send HTTP/1.1 to the origin. It must **translate the message representation**, preserving appropriate semantics rather than forwarding raw binary frames onto upstream TCP.

### 10.1. Request Line and Pseudo-Headers

| Component | HTTP/1.1 | HTTP/2 and HTTP/3 |
| --- | --- | --- |
| Method | `GET /path HTTP/1.1` | `:method = GET` |
| Scheme | Conveyed via target URI/connection context; no pseudo-header | `:scheme = https` |
| Authority | `Host: api.example.test` | Typically `:authority = api.example.test` |
| Path + query | Request target `/path?x=1` | `:path = /path?x=1` |
| Response status | `HTTP/1.1 200 OK` | `:status = 200` |
| Header fields | Text lines | Encoded/framed header field section |
| Body | Byte stream per HTTP/1.1 framing | DATA frames and stream termination |

Certain special requests (e.g., `CONNECT`) have their own pseudo-header rules; this table focuses on ordinary HTTP requests. Do not blindly assign `:path` or `:scheme` as in a GET for all CONNECT forms.

### 10.2. Connection-Specific Fields

`Connection`, `Keep-Alive`, and HTTP/1.x hop-by-hop fields **must not be carried over verbatim into HTTP/2/3**. Those versions use their own connection and framing rules. `Transfer-Encoding: chunked` is not used to split response bodies in HTTP/2/3; data is segmented by frames/streams.

A special case involving `TE` for trailers has specific rules in HTTP/2/3; this is no reason to pass `Transfer-Encoding: chunked` into HTTP/2. When designing a proxy, never casually "copy all headers" while ignoring hop-by-hop semantics and parser rules; framing mismatches can lead to request smuggling or connection errors.

### 10.3. Header Compression and Body Compression Are Two Layers

```text
HTTP/1.1: text header fields ----> no built-in header compression
HTTP/2:   header fields ---------> HPACK ----> HEADERS frames
HTTP/3:   header fields ---------> QPACK ----> HEADERS frames over QUIC

In all three:
Representation body --[Content-Encoding: gzip/br if used]--> body bytes
```

Header compression **does not change** the `Content-Type` of JSON/PDF and does not replace `Cache-Control`. When a proxy transforms or compresses a body, metadata such as `Content-Encoding`, `Content-Length`, `ETag`, and `Vary` must reflect the actual representation so caches and clients interpret it correctly.

## 11. How Is the HTTP Version Chosen?

### 11.1. HTTPS with HTTP/1.1 and HTTP/2

For HTTPS over TCP/TLS, **ALPN (Application-Layer Protocol Negotiation)** during the TLS handshake can select the application protocol, such as `h2` or `http/1.1`, according to both sides' capabilities. If HTTP/2 cannot be negotiated appropriately, client/server may use HTTP/1.1 when policy allows.

Crucially, the version is negotiated for **that connection hop**, without forcing all proxy upstreams to use the same version.

HTTP/2 also has a cleartext mechanism (often called `h2c`) in certain contexts, but **HTTPS with ALPN** is the common deployment on the web. Do not claim all HTTP/2 strictly requires TLS as a sole property of framing.

### 11.2. HTTP/3 and Discovering Server Support

HTTP/3 uses QUIC and its corresponding protocol identifier during security/connection negotiation. A client may learn of HTTP/3 capability via mechanisms such as **`Alt-Svc`** or appropriate DNS/endpoint records, depending on stack and configuration. For instance, a response from an earlier HTTP hop might advertise:

```http
Alt-Svc: h3=":443"; ma=86400
```

This header illustrates the availability of HTTP/3 on port 443 for the advertised duration. It is **not a command forcing every client to switch immediately to HTTP/3**, nor does it mean the response containing it was sent over HTTP/3. The client must consider support, security, policy, and network conditions before choosing.

**Note:** When testing HTTP/3 with `curl`, the binary must be built with HTTP/3/QUIC support. Some default environments only include HTTP/1.1 and HTTP/2. You cannot "enable UDP" in a Java HTTP/1.1 application and expect it to become HTTP/3 automatically.

## 12. One HTTP Journey Can Use Multiple Versions Simultaneously

Suppose a browser requests a public API:

```mermaid
sequenceDiagram
    autonumber
    participant C as Browser
    participant E as CDN edge
    participant G as API gateway
    participant O as Origin service

    Note over C,E: Hop 1: HTTP/3 over QUIC
    C->>E: GET /v1/products/42
    Note over E,G: Hop 2: HTTP/2 over TLS/TCP
    E->>G: GET /v1/products/42
    Note over G,O: Hop 3: HTTP/1.1 over TCP
    G->>O: GET /v1/products/42
    O-->>G: HTTP/1.1 200 + JSON
    G-->>E: HTTP/2 :status=200 + JSON
    E-->>C: HTTP/3 :status=200 + JSON
```

**Three different hop connections/protocols** can serve **one logical request–response** without altering API semantics.

- The client only sees HTTPS to the CDN and does not necessarily know how the CDN connects to the gateway.
- The gateway may preserve meaningful method/path/headers or rewrite them per configuration; hop-by-hop headers must not be treated as end-to-end.
- The origin may return `200`, `404`, or `500`; that status can be carried across hops with their respective framing.
- If the CDN has a cache HIT, the flow stops at the CDN, with no arrows to the gateway/origin on that turn.
- If the gateway times out, the gateway may **generate `504` itself**, even though the browser → CDN connection remains healthy.

Therefore, DevTools showing HTTP/3 on a request **does not prove** the Java application server at the origin is running HTTP/3.

### 12.1. Connections and User Sessions

HTTP version, TCP/QUIC connection, and login session are separate concepts:

- One HTTP/2/3 connection can carry **multiple requests**.
- One session cookie or bearer token can be used across **multiple connections**, even when the client switches networks or a load balancer picks another replica.
- An upstream pooled connection from a gateway can serve requests for **multiple users**. IP/connection ID is not identity.
- A client losing its connection does not automatically log the user out; an expiring session also does not force all connections to close.

## 13. How Do Versions Affect Performance and Errors?

### 13.1. A Request Has Many Sources of Latency

```text
Client
  -> DNS lookup if needed
  -> Establish transport/TLS/QUIC if no connection exists
  -> Send HTTP request
  -> Proxy/gateway route, cache, auth
  -> Origin business/database processing
  -> Receive first response bytes
  -> Receive complete response body
```

To evaluate performance, distinguish:

- **DNS time:** name resolution duration when an actual DNS lookup occurs.
- **Connect/handshake time:** transport/TLS/QUIC setup, depending on whether connection reuse occurred.
- **TTFB (time to first byte):** when the first byte arrives, spanning multiple hops and backend processing; not equal to query time alone.
- **Total time:** until the complete response is received or the request finishes.
- **Upstream time:** how long the gateway waited for the origin, as defined by the gateway's metric.

A newer version can improve some **connection, header compression, or concurrency** overhead, but it cannot fix slow SQL, authorization bugs, wrong cache keys, or an application serializing oversized bodies.

### 13.2. Layered Error Handling Table

| Symptom | Is there an HTTP response? | How does it relate to version/connection? |
| --- | --- | --- |
| DNS fails to resolve host | Usually no | Prior to HTTP communication, not caused by `GET` or status |
| TCP connect refused | Usually no | HTTP/1.x or HTTP/2 hop over TCP may fail |
| TLS certificate error | Usually no | Security setup, not an HTTP status |
| UDP/QUIC blocked | Possibly no when attempting HTTP/3 | May need to try another version if client supports it and policy permits |
| HTTP/2 stream reset | Complete response not guaranteed | Stream/protocol error; check reason and whether side effects occurred |
| HTTP/3 stream/connection error | Complete response not guaranteed | QUIC/HTTP/3 has its own error signaling, not identical to `500` |
| `404 Not Found` | **Yes** | Status semantics are identical across versions |
| `429 Too Many Requests` | **Yes** | Quota/rate limit, not the name of an HTTP/2 error |
| `502 Bad Gateway` | **Yes** | Gateway encountered an invalid upstream error, possibly between two different versions |
| `504 Gateway Timeout` | **Yes** | Gateway waited too long for upstream; root cause may be backend/transport |
| Body truncated after `200` sent | Status and partial body may be received | Stream/connection failed after the response had started |

### 13.3. Timeouts and Retries Must Not Be Decided by Version Alone

Suppose a client sends:

```http
POST /v1/orders HTTP/1.1
Host: api.example.test
Content-Type: application/json
Idempotency-Key: order-demo-42

{"productId":42,"quantity":1}
```

The origin may commit the order while the response is lost due to a connection reset or timeout on any hop. Not seeing `201 Created` on the client **does not prove** the operation did not occur.

HTTP/2 multiplexing or HTTP/3 QUIC streams **do not make `POST` idempotent**. If an API permits safe retries, it requires an idempotency key policy or corresponding reconciliation mechanism, retry limits, and deadlines. Retrying at multiple layers (client, gateway, service) easily amplifies load, especially when the backend is overloaded.

```mermaid
sequenceDiagram
    participant C as Client
    participant G as Gateway
    participant O as Order origin
    participant D as Database

    C->>G: POST /v1/orders
    G->>O: Forward request
    O->>D: COMMIT order #123
    D-->>O: Write succeeded
    Note over C,G: Connection error / lost response
    O-->>G: 201 Created
    Note over C: Request outcome is uncertain
```

Do not draw `G -->> C: 201` in the branch where the client lost the connection before receiving the response. The core issue is **ensuring the business outcome**, not "choosing HTTP/3 so responses aren't lost".

## 14. Java Example: Choosing HTTP/1.1 or Proposing HTTP/2

JDK 17's `HttpClient` can be configured to **prefer HTTP/1.1 or HTTP/2**. It does not provide an HTTP/3 option in the standard API illustrated here. If an application needs HTTP/3, a supporting stack and appropriate infrastructure must be chosen; you cannot simply swap an enum in this example.

```java
import java.io.IOException;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;

public final class HttpVersionDemo {

    static void fetch(String url, HttpClient.Version preferredVersion)
            throws IOException, InterruptedException {

        HttpClient client = HttpClient.newBuilder()
            .version(preferredVersion)
            .connectTimeout(Duration.ofSeconds(3))
            .followRedirects(HttpClient.Redirect.NEVER)
            .build();

        HttpRequest request = HttpRequest.newBuilder()
            .uri(URI.create(url))
            .timeout(Duration.ofSeconds(5))
            .header("Accept", "application/json")
            .GET()
            .build();

        HttpResponse<String> response = client.send(
            request, HttpResponse.BodyHandlers.ofString());

        System.out.println("Preferred: " + preferredVersion);
        System.out.println("Negotiated: " + response.version());
        System.out.println("HTTP status: " + response.statusCode());
        System.out.println("Content-Type: " +
            response.headers()
                .firstValue("Content-Type")
                .orElse("(absent)"));
        System.out.println("Body: " + response.body());
    }

    public static void main(String[] args) throws Exception {
        // Replace with a real HTTPS endpoint you are authorized to test.
        String url = "https://api.example.test/v1/products/42";
        fetch(url, HttpClient.Version.HTTP_1_1);
        fetch(url, HttpClient.Version.HTTP_2);
    }
}
```

Key takeaways:

1. `HttpClient.Version.HTTP_1_1` requests using HTTP/1.1 in the applicable context.
2. `HttpClient.Version.HTTP_2` is a **preferred/requested version**, while the actual protocol used depends on server capability, TLS/ALPN, proxies, and environment; fallback can occur per JDK mechanisms.
3. `response.version()` reports **the response version seen by the Java client**, and does not prove that proxy → origin hops also use that version.
4. `statusCode()` carries the same meaning for `200`/`404`/`503` regardless of response version.
5. `Redirect.NEVER` does not automatically follow `3xx`, allowing inspection of the initial redirect response. When using another redirect policy, review the method and credentials of the new request.
6. `BodyHandlers.ofString()` receives the body as a string; it **does not validate a JSON schema**. In production, parse, check status, and enforce appropriate body limits.
7. `connectTimeout` and request timeout do not guarantee the origin has not processed the request if the client times out; that is why write operations require idempotency.

Testing against `api.example.test` without a real server will yield DNS/connection errors; that is **not** a test showing whether HTTP/1.1 or HTTP/2 succeeds or fails. Replace it with a valid endpoint in your environment.

## 15. Practice with curl: Observing the Client Hop

`curl` lets you request or prefer specific versions. **First check what the binary supports**, since HTTP/2 and especially HTTP/3 depend on how `curl` was built.

```bash
# Inspect features, TLS backend, and protocols supported by curl
curl --version

# Try HTTP/1.0
curl --verbose --http1.0 https://api.example.test/v1/products/42

# Try HTTP/1.1
curl --verbose --http1.1 https://api.example.test/v1/products/42

# Try HTTP/2 if curl supports it
curl --verbose --http2 https://api.example.test/v1/products/42

# Try HTTP/3 if curl supports QUIC/HTTP3
curl --verbose --http3 https://api.example.test/v1/products/42
```

Hosts like `*.example.test` are **illustrative names**. Replace them with endpoints you are permitted to test; do not expect results if the host does not exist.

A way to print the version observed by `curl` (on curl builds supporting this format variable):

```bash
curl --silent --show-error --output /dev/null \
  --write-out 'status=%{http_code} version=%{http_version}\n' \
  --http2 https://api.example.test/v1/products/42
```

**Important interpretation notes:**

- `--http2` must not be interpreted as **proof that the server must serve HTTP/2** in every situation; inspect the negotiated result printed by the tool.
- `--http3` depends on build and network; in some curl configurations it may try another version if HTTP/3 cannot be established. To test strictly HTTP/3-only when supported, use `--http3-only` and read the actual error output.
- `--verbose` can show ALPN, connection details, request headers, and status of **the hop curl communicates on**; it does not reveal the protocol between CDN → gateway → origin.
- Do not share output containing `Authorization`, session cookies, API keys, or personal data.

### 15.1. Inspecting Not Only Version, But Also Semantic Response

```bash
# View status + headers + body
curl --include \
  --header 'Accept: application/json' \
  https://api.example.test/v1/products/42

# Observe conditional GET (assuming matching ETag)
curl --include \
  --header 'If-None-Match: "product42-v7"' \
  https://api.example.test/v1/products/42

# Inspect redirects step by step; follow automatically only when --location is added
curl --include https://api.example.test/old-path
curl --include --location https://api.example.test/old-path
```

Changing the HTTP version does not give `304` a body, nor does it make every redirect preserve the method. **Semantics must still be read independently of connection details.**

### 15.2. Using Developer Tools

In a browser's Network tab, the Protocol column (if present) may show `http/1.1`, `h2`, `h3`, or an equivalent label. This is typically the version of the **browser ↔ server/edge hop** in the tool's context. If a request is served by the browser cache or a Service Worker, the display can differ; inspect transfer/cache details and avoid assuming a new connection was opened.

To know which version the origin received, you need origin or upstream proxy logs/configs, such as access logs at the gateway/origin recording the protocol of the corresponding hop.

## 16. Choosing a Version Based on Operational Goals

There is no "HTTP/3 for everything" choice suitable for every system. When deploying an API, identify **application requirements** and **which layer actually controls the protocol**.

| Context | Direction to consider |
| --- | --- |
| Legacy HTTP/1.1-only API running stably | Keep HTTP/1.1 origin if appropriate, place an HTTP/2/3-capable gateway/edge in front if beneficial |
| Website loading many static assets | Optimize caching/CDN/asset fingerprinting, then measure multiplexing and header compression impact |
| Mobile clients on fluctuating/lossy networks | Evaluate HTTP/3 support at the edge, connection migration, and actually measured QUIC benefits |
| Server-to-server systems on stable internal networks | Either HTTP/2 or HTTP/1.1 may fit depending on libraries, pooling, observability, and upstream support |
| Large streaming services | Focus on streaming, flow control, cancellation, and backpressure, not just the version name |
| Services with payment/order POSTs | Prioritize idempotency contracts, timeouts/retries, and proper transactions; version does not replace safety |
| Services with multiple proxy tiers | Map out the **HTTP version per hop**, TLS termination, header transforms, and timeouts |
| Security/compatibility | Verify certificates/TLS/ALPN, UDP/QUIC policies, WAFs, middleboxes, fallback behavior, and metrics |

### 16.1. Metrics Worth Observing

- **Protocol distribution:** share of requests across HTTP/1.1, h2, h3 on the **measured hop**.
- **Connection and handshake latency:** which hop spends the most time establishing connections.
- **TTFB, total response time:** measure real user-facing impact.
- **Retry/fallback/connection error rate:** check whether a newer version improves or introduces errors on certain networks.
- **Cache HIT/MISS:** avoid confusing version upgrade impact with caching impact.
- **Upstream time, backend queue, database latency:** pinpoint application bottlenecks instead of blaming transport.
- **Error and cancellation rate:** distinguish HTTP `4xx`/`5xx` from network failures/stream resets.

Measure **before and after changes**, segmented by environment and request type. Do not extrapolate results from one page/call to every API.

## 17. Common Misconceptions

- **"HTTP/2 and HTTP/3 change the meaning of `GET`/`POST`."** No. Method/status/representation semantics are preserved; the transport changes.
- **"HTTP/2 is just HTTP/1.1 plus `Connection: keep-alive`."** No. HTTP/2 introduces binary framing, streams, multiplexing, and HPACK.
- **"HTTP/1.1 never reuses connections."** False. Persistent connections are the applicable default in HTTP/1.1.
- **"HTTP/1.0 has no keep-alive whatsoever."** Compatible implementations/extensions exist; however, it is not persistent-by-default like HTTP/1.1.
- **"HTTP/1.1 pipelining is the same as HTTP/2 multiplexing."** False. Pipelined responses must preserve order; HTTP/2 streams can interleave.
- **"HTTP/2 uses QUIC/UDP."** False. HTTP/2 commonly uses TCP, whereas HTTP/3 uses QUIC over UDP.
- **"HTTP/2 has no HOL blocking at any layer."** False. TCP packet loss can stall data from multiple streams.
- **"HTTP/3 solves all latency."** No. It does not make databases, CPUs, queues, or congestion fast.
- **"HPACK/QPACK is `gzip` for JSON."** No. They compress header metadata; `Content-Encoding` compresses the representation/body.
- **"Using HTTP/3 means TLS is unnecessary."** No. QUIC integrates TLS 1.3 for security.
- **"All HTTP/2 must strictly be HTTPS."** Not absolute; cleartext mechanisms exist in some contexts, though HTTPS dominates on the web.
- **"HTTP/3 in the browser means HTTP/3 to the Java origin."** No. Proxies/CDNs can switch versions at each hop.
- **"HTTP/1.1's `Transfer-Encoding: chunked` is sent verbatim into HTTP/2."** No. HTTP/2/3 have their own framing.
- **"Status `504` means QUIC timed out."** No. `504` is an HTTP gateway timeout response; a QUIC error may yield no response at all.
- **"Changing versions makes `POST` safe to retry freely."** No. Idempotency is a semantic/business requirement, not a bonus of multiplexing.
- **"`no-cache` means do not store."** No. It requires revalidation before reusing a cached entry.
- **"One connection corresponds to one HTTP request or one user."** No. Connection reuse/multiplexing exists, and user sessions are independent.

## 18. Self-Check Scenarios

**Scenario A.** An API receives `GET /v1/products/42` over HTTP/1.1 and forwards it over HTTP/2 on another hop. Does the meaning of `GET` or `404 Not Found` change? Which fields replace the HTTP/1.1 request line?

**Scenario B.** Two requests `GET /slow` and `GET /fast` are pipelined on the same HTTP/1.1 connection. Why might the `/fast` response be held back even though it finishes processing first?

**Scenario C.** A browser opens an HTTP/2 connection to load multiple images. When a TCP packet is lost, why can other HTTP/2 streams also slow down?

**Scenario D.** When the same packet loss occurs on HTTP/3, what differs at the QUIC stream level? Does HTTP/3 guarantee requests will no longer be slow?

**Scenario E.** A reverse proxy receives HTTP/3 from the browser and calls the origin over HTTP/1.1. Who must translate the framing, and may `Transfer-Encoding: chunked` be sent verbatim to the browser as an HTTP/3 field?

**Scenario F.** The client sees `200 OK` in DevTools and "Protocol: h3"; the origin has no log of that request. Is the origin's logging necessarily broken?

**Scenario G.** A CDN revalidates with `If-None-Match` and the origin returns `304`. On the outer hop, can the browser receive `200` with JSON? Why?

**Scenario H.** Java `HttpClient` is configured with `Version.HTTP_2` but `response.version()` shows HTTP/1.1. Is the request semantically wrong? What should be checked?

**Scenario I.** A client sees `504 Gateway Timeout` when calling `POST /v1/orders`; the backend already committed the order. Does HTTP/3 prevent duplicate creation on retry?

**Scenario J.** A request includes `Accept-Encoding: gzip, br` and the response has `Content-Encoding: br`. Does this relate to HPACK/QPACK or content compression? Across HTTP/1.1, HTTP/2, and HTTP/3, can body encoding carry the same meaning?

**Scenario K.** A system has browser ↔ CDN over HTTP/3, CDN ↔ gateway over HTTP/2, and gateway ↔ origin over HTTP/1.1. Count the **versions across the hops** and explain why checking only origin access logs is insufficient to conclude which version the browser used.

**Scenario L.** A network blocks UDP/QUIC but allows TCP/TLS. Will HTTP/3 definitely work? If the client supports fallback, how can you tell which version was actually used?

### Suggested Answers

1. **A:** `GET`/`404` semantics do not change. HTTP/2 uses `:method`, `:scheme`, `:authority`, `:path`, and `:status` in a framed message structure.
2. **B:** HTTP/1.1 pipelining requires responses on the same connection to be returned in request order; `/slow` is ahead and holds back the later response.
3. **C:** HTTP/2 multiplexes over a single TCP byte stream; packet loss forces TCP to wait for missing byte recovery before delivering later data to multiple streams.
4. **D:** QUIC has more independent streams, so losing stream A data does not necessarily stall already-received stream B data. However, congestion, flow control, and slow backends can still affect latency.
5. **E:** The HTTP-aware reverse proxy/gateway translates message representations between hops and must not copy HTTP/1.1 chunked headers verbatim into HTTP/3.
6. **F:** Not necessarily. The CDN may have served a cache HIT; `h3` is the browser ↔ CDN version and does not prove the origin ran.
7. **G:** Yes. A shared cache can use its stored body once the origin confirms `304` with no body, returning `200` to a client that sent no precondition.
8. **H:** It may be a fallback due to server/proxy/TLS ALPN/stack support; the `GET` request still has normal semantics. Check configuration and negotiated version.
9. **I:** No. The server may commit before the response is lost; retries require an idempotency key/reconciliation and safe policy.
10. **J:** This is **representation/body** compression with Brotli; HPACK/QPACK compress HTTP header fields. `Content-Encoding` preserves its corresponding meaning across versions.
11. **K:** There are three hops with three different versions. The origin only observes HTTP/1.1 on the gateway → origin hop; logs/client tools at each hop are needed for complete verification.
12. **L:** HTTP/3 will likely not work if UDP/QUIC is blocked. The client may choose HTTP/2 or HTTP/1.1 if policy supports it; observe via logs, DevTools, or `response.version()`/`curl` on the measured hop.

---

**Remember:** HTTP/1.0, HTTP/1.1, HTTP/2, and HTTP/3 share **HTTP semantics** regarding URLs, methods, statuses, fields, and representations, but differ fundamentally in **framing, connections, and transport**: HTTP/1.0 typically uses one request per connection, HTTP/1.1 reuses connections by default, HTTP/2 uses binary frames and multiplexes streams over TCP, and HTTP/3 uses QUIC/UDP with more independent transport streams and QPACK. When reading a request–response, separate the **business outcome** from **how bytes are transported**, identify the protocol **per hop**, and do not use version as a substitute for checking caching, redirects, content negotiation, idempotency, or transport error causes.
