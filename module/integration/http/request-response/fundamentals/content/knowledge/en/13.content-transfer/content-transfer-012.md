# Trailer Fields and Library or Intermediary Support Limits

## 1. The problem: wanting to send information known only after the body has been transmitted

An order-report export API at `GET /v1/reports/R-42/download` may stream data continuously without knowing the full content, total query duration, or integrity verification value upfront. The server wants to send **content immediately** while also publishing certain metadata **after all content has been sent**.

Conceptual example:

- Initial response headers state `Content-Type: application/octet-stream`, status `200 OK`, and how the body is delimited.
- While streaming the file, the server computes a digest over the content bytes.
- **After the content section**, the server sends a `Content-Digest` trailer field holding the computed digest.
- The client only accepts the data once **the body ends cleanly** and, when applicable, the trailer digest passes verification.

In HTTP, the section holding fields that appear **after content** is typically called the **trailer section**; the name–value pairs inside it are called **trailer fields**. Their names look like HTTP header fields, yet **their position, timing, and conditions of permitted use differ**.

> **Key point:** trailer fields are not trailing payload lines of JSON/CSV, and they are not a mechanism to replace initial status/headers. They are only useful if **the HTTP protocol, sender, receiver, and every involved intermediary can process them**; if metadata is required for security or business correctness yet could be dropped, design an explicit fallback or mandatory contract.

This lesson belongs to the **Content Transfer** chapter of the `INTEGRATION_HTTP_REQUEST_RESPONSE_FUNDAMENTALS` module. The module's overall goal is understanding the HTTP request–response journey across URLs, methods, status codes, headers, bodies, versions, and connections; practicing message inspection, caching, redirects, content negotiation, and transport errors so client–server communication stays semantically sound.

### Goals after this lesson

1. Distinguish **header section**, **content**, **trailer section**, and business data.
2. Read HTTP/1.1 `chunked` trailer syntax; explain why `Content-Length` cannot replace chunked when using H1 trailers.
3. Describe HTTP/2 and HTTP/3 trailers via trailing HEADERS, without H1 chunk-sizes.
4. Distinguish `Trailer` (field announcing expected names upfront) and `TE: trailers` (receiver capability) from actual trailer fields.
5. Know which field groups **should not or must not** be moved to trailers, and understand the limits of `Content-Digest`, timing metadata, and gRPC statuses.
6. Analyze risks of trailers being dropped, merged improperly, or mishandled during reframing/transcoding across client libraries, CDNs, reverse proxies, and API gateways.
7. Practice using a local loopback Java server, Java `HttpClient`, `curl`, and recognize when an API lacks official trailer-reading support.
8. Design fallbacks, byte/trailer limits, stream-completion checks, and safe retries/idempotency.

## 2. Where do header fields and trailer fields differ?

An HTTP response can have three logical regions:

```text
HTTP response
├── Status + header section: 200 OK, Content-Type, ...
├── Content: body bytes of the representation
└── Trailer section (if present and allowed by version)
    ├── Content-Digest: ...
    └── Server-Timing: ...
```

The **header section** precedes content, letting the receiver decide how to process the body, status, caching, and policies. The **trailer section** can only be delimited after content when HTTP framing permits it.

| Aspect | Header section | Trailer section |
|---|---|---|
| Time received | Before content | After content |
| Purpose | Early metadata; drives how response is handled | Metadata computable only after streaming the body |
| Can dictate how incoming message is parsed? | Contains fields governing framing | **Must not be used to alter already-executed framing** |
| Sends HTTP status? | Has status line/pseudo-header before content | No; trailers are not a new response status |
| Broadly supported by caches/proxies/clients? | Widely | Unevenly; may be ignored |
| Transformed/stripped when gateway switches HTTP version? | Handled hop-by-hop per standard | May be preserved, translated, or lost along the path |
| Requires reading entire body first? | No | Yes |

**Terminology note:** `Content-Type` and `Content-Encoding` normally serve as metadata of the selected representation from the start; `Content-Digest` can be a suitable field for end-of-stream digest info if the implementation and that field's specification permit use in trailers. Not every header field can arbitrarily be moved to the end.

## 3. When do trailers provide real practical value?

### 3.1. Digests known only after streaming content

The server is streaming a large set of bytes from a database or object storage. While emitting incrementally, it updates a hash. Only after the last byte does the server know the full digest value. Rather than buffering everything to emit an upfront header, a trailer can work **when the receiving side supports it**.

### 3.2. Processing timings finished only when the response ends

The server can report internal operation timings at the end, such as `Server-Timing` when supported by implementations and hops. However, for production latency measurement, combine with server metrics/tracing because trailers are not guaranteed to reach every client.

### 3.3. Final status of protocols layered over HTTP

A real-world example is **gRPC** over HTTP/2: fields like `grpc-status` and `grpc-message` can appear in trailing metadata. HTTP status `200` is **not enough** to know whether the business RPC succeeded; gRPC clients must interpret RPC status per gRPC's protocol.

### 3.4. Unsuitable when metadata is needed upfront

Do not use trailers to decide:

- HTTP status (e.g., trying to "change 200 to 500 at the end").
- How **many body bytes** the receiver will read.
- Which media type the content uses before parsing.
- Authentication/authorization checks needed **before reading content**.
- Cache policies / redirect targets needed before the body is consumed.

If processing depends on that metadata **before data is consumed**, compute it upfront, buffer/stage, return a link to a job resource, or use another application protocol.

## 4. HTTP/1.1: trailers follow the last chunk

In HTTP/1.1, trailer fields accompany **chunked transfer coding**. An illustrative response with content `hello` and a trailer:

```http
HTTP/1.1 200 OK
Content-Type: text/plain; charset=utf-8
Transfer-Encoding: chunked
Trailer: Server-Timing

5
hello
0
Server-Timing: db;dur=12

```

The listing above uses **visible line breaks**, whereas raw HTTP/1.1 uses **CRLF** in the right places. The transfer-coded body in escaped notation is:

```text
5\r\nhello\r\n0\r\nServer-Timing: db;dur=12\r\n\r\n
```

Part-by-part breakdown:

1. `5\r\n`: chunk size in **hexadecimal**, equal to 5 bytes.
2. `hello\r\n`: exact 5 bytes of content `hello` followed by CRLF ending the chunk.
3. `0\r\n`: last chunk, size 0.
4. `Server-Timing: db;dur=12\r\n`: one **trailer field line**.
5. Final `\r\n`: ends the trailer section and the entire chunked message.

**The content handed to the application is solely the 5 bytes `hello`.** Chunk-size lines, framing CRLFs, and trailer field lines **do not belong to the content body**.

### To check framing, there are two length layers

| Component | Byte count in example |
|---|---|
| Text content `hello` | **5** |
| Chunked body without trailer: `5\\r\\nhello\\r\\n0\\r\\n\\r\\n` | **15** |
| Chunked body with Server-Timing trailer | **15 bytes + variable field line and CRLF length** |

In HTTP/1.1, `Content-Length` does not count chunk framing/trailer bytes because **senders must not construct a message with both `Transfer-Encoding` and `Content-Length`**. Never add trailer bytes into a manually constructed Content-Length value.

## 5. Role of the `Trailer` field in the initial header section

Example:

```http
HTTP/1.1 200 OK
Transfer-Encoding: chunked
Trailer: Content-Digest, Server-Timing
Content-Type: application/octet-stream

[chunked content and trailer section following]
```

`Trailer` in the **header section** names **the fields expected to appear in the trailer**. It **holds no trailer values**, does not generate trailers itself, and does not mean the client actually received those values.

| Field | Where does it live? | Interpretation |
|---|---|---|
| `Trailer: Content-Digest` | Header section | Announces intention to send a field named `Content-Digest` in trailers |
| `Content-Digest: sha-256=:...:` | Trailer section (example) | Digest value appearing after content |
| `Server-Timing: db;dur=12` | Trailer section (example) | Timing metadata at end of response |
| `Transfer-Encoding: chunked` | H1 header section | Message delimitation method; required for H1 trailers |

**Never treat `Trailer` as a strong enough guarantee for security decisions.** A response may lack the trailer due to connection errors, intermediary changes, implementation behavior, or incomplete messages. Applications need clear rules: if a digest is **mandatory** yet missing, fail the operation rather than silently succeeding.

### Must names be announced beforehand?

In HTTP/1.1, senders **should** declare expected trailer names upfront with `Trailer` when known; announcing helps receivers prepare. Not every implementation or flow guarantees announcing or preserving fields across proxies. **Actual trailer receipt must be tested end-to-end.**

## 6. `TE: trailers` is not a trailer field

The **request** `TE` field conveys the receiver's willingness/capability to handle transfer codings or trailer sections in the applicable context.

In an HTTP/1.1 request, for example:

```http
GET /v1/reports/R-42/download HTTP/1.1
Host: api.shop.example
TE: trailers
Connection: TE

```

Here:

- `TE: trailers`: client signals it is ready to accept trailers.
- `Connection: TE`: marks `TE` as a **hop-by-hop field** in HTTP/1.1; proxies must not forward it verbatim as end-to-end info.
- `TE: trailers` **does not prove the response will definitely carry trailers**.
- `TE: trailers` is not `Transfer-Encoding: chunked`, and certainly not `Content-Encoding: gzip`.

### Special rule in HTTP/2 and HTTP/3

HTTP/2 and HTTP/3 **forbid** connection-specific fields in general, including `Connection` and `Transfer-Encoding`. There is a special exception for `TE`: the permitted value in requests is **`trailers`**, not arbitrary transfer codings.

Example H2 header semantics:

```text
:method: GET
:scheme: https
:authority: api.shop.example
:path: /v1/reports/R-42/download
te: trailers
```

This is **logical notation**, not a byte-level HTTP/2 frame dump. **Never** add `connection: te` or `transfer-encoding: chunked` in H2/H3.

## 7. `Trailer`, `TE`, `Transfer-Encoding`, and `Content-Encoding`: four different concepts

| Field | What does it convey? | Typically appears |
|---|---|---|
| `Trailer` | **Field names** expected in the trailer section | Header section before body |
| `TE: trailers` | Client capability/willingness to accept trailers (version-specific rules) | Request header section |
| `Transfer-Encoding: chunked` | Actual HTTP/1.1 **transfer framing** | H1 message header section |
| `Content-Encoding: gzip` | **Content coding** applied to representation | Header section; body must be decoded later |
| `Content-Type: application/json` | Media type of representation | Header section |
| `Content-Digest` | Digest metadata per separate specification | Header or trailer if allowed and supported |

An HTTP/1.1 response can **be gzipped, chunked, and carry trailers all at once**:

```text
JSON/CSV bytes
    → Content-Encoding: gzip
    → Transfer-Encoding: chunked
    → trailer section with metadata computed afterward
```

The receiver works in reverse:

```text
HTTP parser dechunks + reads trailers
    → gets encoded content bytes
    → decompresses gzip
    → parses JSON/CSV
    → validates trailer fields per defined semantics
```

**Never take a digest value from a trailer and assume it was computed over decoded text** without reading the digest field's specification. With `Content-Digest`, the hashed data is **HTTP content octets** per the field definition, not arbitrarily a JSON string parsed by a framework.

## 8. HTTP/1.1 cannot "append trailers to a Content-Length response"

**Invalid** example:

```http
HTTP/1.1 200 OK
Content-Length: 5
Trailer: Server-Timing

hello
Server-Timing: db;dur=12
```

This is **not a valid way to emit an H1 trailer**. With CL=5, the HTTP parser treats exact five bytes `hello` as the end of the message body; the `Server-Timing: ...` line following it **does not turn into a trailer**. On a reused connection, those trailing bytes can even corrupt the boundary of the next message.

To emit H1 trailers, the server must use **chunked transfer coding** with valid syntax and **must not send CL**. If you want to use CL because the entire body and metadata are already known upfront, put the required metadata in the header section instead of trying to force trailers.

### Trailers also cannot fix a wrong Content-Length

If the sender writes `Content-Length: 1000`, emits only 600 bytes, and closes the connection, a trailer declaring `Actual-Bytes: 600` **cannot legitimize** the missing 400 bytes. HTTP framing must succeed before the application uses trailers.

## 9. HTTP/2: trailers live in trailing HEADERS

HTTP/2 uses HEADERS and DATA frames along with stream termination. **There is no H1 chunk-size.**

```mermaid
sequenceDiagram
    participant C as HTTP/2 Client
    participant S as HTTP/2 Server
    C->>S: HEADERS request + END_STREAM
    S-->>C: HEADERS :status=200, content-type=application/octet-stream
    S-->>C: DATA frame 1
    S-->>C: DATA frame 2
    S-->>C: trailing HEADERS (content-digest), END_STREAM
    Note over C: Trailers exist only after content and stream end
```

In H2:

- Status is represented by the `:status` pseudo-header in **initial response headers**.
- **Trailing HEADERS** carry trailer fields after DATA.
- Trailing pseudo-headers must not be used to alter `:status`, `:path`, or routing metadata.
- Trailing HEADERS can terminate the response stream using the `END_STREAM` flag.
- If the stream hits `RST_STREAM`/connection error before trailers arrive, the receiver **has no valid trailers to verify**.

**Important:** HTTP/2 can end a response with `END_STREAM` on the last DATA frame **without trailers**. Trailers are **optional**, not a mandatory part of every HTTP/2 response.

## 10. HTTP/3: trailing HEADERS and QUIC request stream termination

HTTP/3 likewise uses **HEADERS frames** for initial headers and trailing fields, while DATA frames carry content. Messages travel inside the corresponding **QUIC stream**; the stream must terminate validly.

```text
HTTP/3 response, logical representation:

HEADERS:
  :status: 200
  content-type: application/octet-stream
DATA:
  [content bytes part 1]
DATA:
  [content bytes part 2]
HEADERS (trailing):
  content-digest: sha-256=:...:
QUIC stream FIN
```

**This is a diagram**, not a QUIC packet trace. H3 does not use `Transfer-Encoding: chunked`; there is no H1 last chunk `0\\r\\n\\r\\n`. Requirements on which fields are permitted as trailers still follow HTTP semantics and HTTP/3 rules.

If the QUIC stream resets, the connection fails, or trailing HEADERS never arrive, the client cannot treat an expected `Content-Digest` as verified. **H3 stream FIN is only framing termination**; an application may also need JSON/CSV/gRPC status parsing or a business data contract.

### Do not confuse header compression with body digests

HTTP/2 uses **HPACK** and HTTP/3 uses **QPACK** to encode header blocks. Neither is `Content-Encoding: gzip/br`, neither changes media type, and neither gives the client access to trailers if the library exposes no matching API.

## 11. Comparing trailers across the three HTTP versions

| Feature | HTTP/1.1 | HTTP/2 | HTTP/3 |
|---|---|---|---|
| Body carrier | Bytes per H1 framing | DATA frames | DATA frames on QUIC request stream |
| Trailer carrier | **Trailer section after last chunk** | **Trailing HEADERS** | **Trailing HEADERS** |
| Must use H1 chunked for trailers? | **Yes** in H1 messages with body/trailers | N/A | N/A |
| Has `Transfer-Encoding: chunked`? | Yes | **No** | **No** |
| End marker | Last chunk + trailer section end | Valid `END_STREAM` | Valid QUIC stream termination |
| Can cancel mid-content? | Connection close/reset | `RST_STREAM` | QUIC stream reset |
| Can carry trailers when content is compressed? | Yes, with valid coding/framing | Yes | Yes |
| Trailers guaranteed visible to client app? | **No** | **No** | **No** |

**Trailers on the wire do not mean trailers in the application API.** An HTTP stack may read and validate trailers yet not expose their values to the framework, browser, or HTTP client the developer uses.

## 12. Which fields belong in trailers?

Not just any `Name: value` string is valid as a trailer. Check the **field definition**: whether the field is permitted in a trailer section, and whether placing it at the end corrupts message processing.

### Groups relatively suitable when permitted by specification

| Metadata group | Example | Why it may be needed at the end |
|---|---|---|
| Content digest | `Content-Digest` per current definitions | Computed after all content bytes finish |
| Processing timing | Certain `Server-Timing` values | Measurements only complete when work finishes |
| Application status over HTTP | `grpc-status`, `grpc-message` in gRPC | RPC needs status after stream finishes |
| Custom metadata with spec/contract | Fields defined to allow trailers | Value determined after body is generated |

**Condition:** verify the field specification and concrete implementation support. For example, gRPC does not mean an ordinary JSON HTTP client will understand `grpc-status`.

### Groups that must not be relied upon in trailers

- **Framing:** `Content-Length`, `Transfer-Encoding`, or any field governing HTTP message boundaries.
- **Routing/authority:** `Host`, authority/target info, or conditions used to select origin.
- **Status:** status code and `:status`, `:method`, `:path` pseudo-headers.
- **Media/content processing needed upfront:** `Content-Type`, `Content-Encoding` when the receiver must pick a decoder/parser before reading content.
- **Authentication/authorization or policies needed early:** never put credentials, access validation, or security decisions at the end.
- **Cache/policy fields needed before content:** avoid relying on trailers to change `Cache-Control`, `Location`, cookies, or early validators.

Not every field in the warning list is **prohibited by the exact same normative rule** in every standard/version. The practical rule is: trailers **must not alter processing that already occurred**, and many intermediaries may strip or ignore trailers. Check exact per-field requirements instead of appending arbitrary headers at the end.

## 13. `Content-Digest`: end-of-stream integrity verification

Suppose content is ASCII `hello`, exact **5 bytes**. A valid SHA-256 value for those content bytes is:

```text
Content-Digest: sha-256=:LPJNul+wow4m6DsqxbninhsWHlwfp0JecwQzYpOLmCQ=:
```

The value above uses structured-field digest syntax (a byte sequence wrapped in colons) for `Content-Digest`; do not treat it as an arbitrary string or confuse it with the legacy `Content-MD5` field.

HTTP/1.1 example:

```http
HTTP/1.1 200 OK
Content-Type: text/plain; charset=utf-8
Transfer-Encoding: chunked
Trailer: Content-Digest

5
hello
0
Content-Digest: sha-256=:LPJNul+wow4m6DsqxbninhsWHlwfp0JecwQzYpOLmCQ=:

```

This is a **human-readable display**, whereas raw wire uses CRLFs. The hashed content is still solely the `hello` bytes; chunk-size lines and trailing header lines **must not be fed into the hash input**.

### Sensible verification flow

1. Receive body and trailers per **HTTP framing**.
2. Compute digest over **exact content octets per specification**.
3. Once trailers arrive and the stream ends cleanly, extract `Content-Digest`.
4. Validate supported algorithm, syntax, and digest value.
5. Compare computed value against trailer per application policy.
6. Publish data as complete only if **HTTP**, **digest**, and **business rules** all pass.

### A digest alone is not origin authentication

If a party can modify both content and the digest field, it can generate a new digest matching the modified content. **A digest by itself checks consistency, not a digital signature or sender proof.** HTTPS protects the channel between two HTTP peers; when end-to-end guarantees across intermediaries or business auditability are required, consider appropriate authentication/signatures and trust models.

### Compressed content must be hashed on the exact bytes

If `Content-Encoding: gzip`, HTTP-layer content bytes are gzipped. Never take a JSON string after the framework decompressed it and blindly compare against a `Content-Digest` computed over encoded content. `Content-Digest` and `Repr-Digest` have distinct semantics; verify the **field definition** and hashed bytes before concluding a mismatch.

## 14. Digest header vs. digest trailer: trade-off between buffering and late verification

Both approaches can make sense depending on traffic:

| Option | Sender flow | Advantage | Limitation |
|---|---|---|---|
| Digest in initial header | Compute/know digest **before** sending body | Client sees value early; wider support | May require precomputing, buffering, or pre-stored metadata |
| Digest in trailer | Hash **while** streaming body and send digest at end | Reduces need to know whole body upfront | Requires end-to-end trailer support; verification only after download |
| Digest in separate metadata endpoint | Client fetches stored metadata/hash then downloads content | Fits versioned files/jobs | Requires version sync and an extra request |
| Digest/end marker in business format | E.g., NDJSON footer with count/hash | Easy with line-oriented parsers | Must define/validate format; not an HTTP trailer |

**Never move results to `READY` state before verifying the trailer** if a digest is mandatory. For streaming record-by-record processing with side effects, use staging/rollback or idempotent design because the digest is only known **after the end of the body**.

## 15. gRPC: business status can live in HTTP trailers

In gRPC over HTTP/2, HTTP status and RPC status are two separate layers. A response can have initial headers and DATA holding message frames; **trailing metadata** carries the final status:

```text
Initial HTTP/2 response headers:
  :status: 200
  content-type: application/grpc

DATA frames:
  [gRPC messages]

Trailing HEADERS:
  grpc-status: 0
  grpc-message: ...
  END_STREAM
```

This is a structural example, not complete gRPC frame contents. `grpc-status: 0` normally indicates RPC success; non-zero values indicate protocol-defined gRPC errors. **HTTP `200` does not automatically mean gRPC success.**

### What happens if a proxy drops trailers?

- The gRPC client may fail to receive the `grpc-status` it needs.
- The RPC may be flagged as a protocol/unknown/incomplete error even though prior DATA frames arrived.
- A gateway that lacks gRPC trailer support or downgrades to an incompatible HTTP mode can break RPC semantics.
- Translation protocols such as **gRPC-Web** have different framing and support, and must not be equated with native HTTP/2 gRPC.

**Never replace gRPC trailers with a JSON field inside an HTTP body** unless changing the entire protocol contract. With gRPC, use gRPC-aware clients/gateways and test status/trailers end-to-end.

## 16. HTTP trailers differ from footers or final events inside the body

For NDJSON:

```text
{"type":"record","id":"O-501"}
{"type":"record","id":"O-502"}
{"type":"end","count":2}
```

`{"type":"end","count":2}` is **a content line** per the NDJSON contract, not an HTTP trailer field. If the server uses chunked, all three lines remain inside the body content.

| Feature | HTTP trailer | NDJSON footer |
|---|---|---|
| Location | After content in HTTP metadata area | Inside content, typically at end of file/stream |
| Parser | HTTP client/protocol stack | Application NDJSON parser |
| Can an intermediary drop it separately? | Yes depending on support/policy | An intermediary preserving content cannot drop the footer alone without altering the body |
| Written to downloaded content file? | **No** | **Yes** when saving raw NDJSON stream |
| Can carry count/checksum? | If field spec and stack support | If defined by API contract |
| How to verify | After trailer/stream end | After parsing end record and body completion |

**Never use "the last line of JSON" as proof replacing HTTP framing.** A server could write the footer and then drop the connection **before the last chunk**; seeing a trailer or content footer also cannot fix an incomplete HTTP message.

## 17. Can trailers appear in both requests and responses?

Yes, at the protocol level both **request messages** and **response messages** can carry trailers where permitted by HTTP version and field definitions. For example, uploading a large body with a digest computed as the client sends incrementally.

```text
Client POST upload (H1):
  Initial headers:
    POST /v1/uploads HTTP/1.1
    Transfer-Encoding: chunked
    Trailer: Content-Digest

  Chunks:
    [encoded content bytes...]
    0
  Trailer section:
    Content-Digest: ...
```

This is a diagram, not a complete raw request. **Implementation catch:** many HTTP client libraries have no API to emit request trailers; servers/gateways may buffer uploads, reject unsupported codings, or drop trailers. Never try to create a request by concatenating strings "at the end" hoping the HTTP library will understand.

### Why shouldn't request trailers carry authorization either?

The server may need to evaluate permissions and limits before accepting/reading many MB of body. If authorization appears only after upload completion, the server cannot enforce early access control. Authentication/authorization must be performed via appropriate mechanisms **before** consuming untrusted content.

## 18. A sender may emit trailers yet the receiver does not necessarily see them

Break down a multi-hop path:

```mermaid
sequenceDiagram
    participant O as Origin
    participant G as API Gateway
    participant P as CDN / Reverse Proxy
    participant C as Client
    O-->>G: H1 chunked content + Content-Digest trailer
    Note over G: Does it support reading and forwarding trailers?
    G-->>P: H2 DATA + trailing HEADERS, if supported
    Note over P: Does it forward trailers to egress client?
    P-->>C: Response bytes
    Note over C: Does the HTTP library expose a trailer API?
```

Trailers can be lost or invisible at **three layers**:

1. **HTTP sender implementation:** computes metadata yet lacks an API to emit actual trailers.
2. **Intermediary:** receives trailers yet fails to forward them, fails to translate them across version changes, or buffers and strips them.
3. **Client library/API:** HTTP stack receives them yet hands only the body to the application without a reliable trailer accessor.

**Therefore, seeing trailers in origin logs does not prove the client application saw them.** Test the final receiver with the actual library, version, HTTP negotiation, and production topology.

## 19. What happens when a proxy translates HTTP versions

An API gateway might speak H1 with the origin, H2 with the CDN, and H3 with the browser. Each hop has its own framing, so **trailers must also be translated per version** rather than copied as raw bytes.

| Translation | Content handling | Conceptual correct trailer handling |
|---|---|---|
| H1 chunked → H2 | **Dechunk**, send bytes in DATA frames | Put permitted trailer fields into **trailing HEADERS**, if stack supports |
| H1 chunked → H3 | Dechunk, send DATA on QUIC stream | Convert into H3 trailing HEADERS |
| H2 → H1 | DATA stream to H1 content | If keeping trailers, use **H1 chunked** and emit trailers after last chunk; **no CL** |
| H3 → H2 | Preserve matching content | Map trailing metadata to H2 HEADERS |
| H2 → body-only client | Can stream content | Trailers may be dropped/unexposed; app must know limits |
| Upstream has trailers yet gateway buffers whole body | Gateway knows content + trailers after reading all | Move to initial headers only if **field semantics permit**; never disguise arbitrary trailers as normal headers |

### Reframing vs. transcoding

**Reframing:** converting H1 chunked to H2 DATA **without changing content bytes**. A `Content-Digest` hash over content can remain valid if bytes truly stay unchanged and field semantics match.

**Transcoding:** gateway decompresses gzip and sends identity, or converts gzip to br. Now **content bytes have changed**, so the old `Content-Digest` may **no longer be valid** if that field covered the previous variant's encoded bytes. Recompute digest per definition, and update `Content-Encoding`, `Content-Length` if used, and validator/cache/range metadata.

**Common bug:** a gateway receives `Trailer: Content-Digest`, forwards the **field name** in initial headers, yet drops the **trailer value** at the end. The client sees "a digest is coming" yet never receives the digest needed to verify.

## 20. Trailer capability reference across HTTP libraries and runtimes

Trailer send/receive support is **uneven** across languages, library versions, adapters, and protocol backends. The table below is **implementation guidance**, not a promise that every existing release supports it:

| Environment | What can usually be done | What must be checked before relying on it |
|---|---|---|
| **Java JDK 11 `java.net.http.HttpClient`** | Read body and initial response headers | Do not assume a standard `HttpResponse.trailers()` exists in Java 11; verify actual JDK/API version |
| **JDK `com.sun.net.httpserver.HttpServer`** | Send fixed-length or chunked responses via `sendResponseHeaders` | Do not assume `getResponseHeaders().set(...)` after starting body emits trailers; needs explicit supported API |
| **Netty / Reactor Netty / servlet containers** | May have low-level metadata/trailing header handling | Feature support depends on version, HTTP/1.1 or H2 backend, and adapter |
| **Node.js HTTP/1.x** | Has APIs to send/receive trailers at the HTTP layer | Must use proper request/response APIs and ensure chunked/framing |
| **Go `net/http`** | Has trailer field mechanisms on requests/responses | Declaration order, timing after reading full body, proxy and protocol-specific behavior |
| **Browser `fetch`** | Browser handles HTTP framing and returns content | Never design business correctness around a portable trailer-access API across all browsers |
| **Browser `EventSource`** | Parses SSE event-streams | Never turn HTTP trailers into SSE events or vice versa |
| **gRPC native HTTP/2 client** | Handles gRPC status/trailing metadata per protocol | Gateway must properly support gRPC trailers and version/proxy mode |
| **gRPC-Web client** | Uses separate protocol/gateway for browsers | Trailing status delivery differs from native H2; do not treat as generic Fetch |
| **CDN/reverse proxy** | Can preserve, translate, buffer, or strip trailers | Test configuration, version, streaming mode, cache path, edge behavior |
| **curl / HTTP diagnostic tools** | Can inspect wire/trailers during tests | Display depends on version, options, and decoding mode |

**No static table replaces end-to-end integration tests.** Even if a server framework has a "trailers" API, if the client SDK or edge CDN strips them, the contract fails.

### Four questions to ask before choosing trailers

1. **Sender:** does the library truly emit trailing fields **after content bytes**?
2. **HTTP version:** does H1 use chunked, and do H2/H3 use trailing HEADERS?
3. **Intermediaries:** does every hop preserve/translate properly without unexpected buffering/dropping?
4. **Consumer:** does the application API expose those values **after body completion** and distinguish when they are missing?

If any question lacks proof, **do not make trailers the sole mechanism for a mandatory decision**.

## 21. Why might an HTTP client read the body without exposing a trailer accessor?

A library may execute the following steps:

```mermaid
flowchart TD
    A["Receive H1 chunked / H2-H3 frames"] --> B["HTTP parser validates framing"]
    B --> C["Deliver content bytes to BodyHandler/ReadableStream"]
    B --> D["Read trailer section/trailing HEADERS at stream end"]
    D --> E{"Does public API expose trailers?"}
    E -- "Yes" --> F["Application can read values after body end"]
    E -- "No" --> G["Trailers are hidden/ignored at application layer"]
    C --> H["Application parses JSON/CSV..."]
```

Reasons vary:

- **API design:** BodyHandler returns String, byte array, or stream, with no place to attach trailing metadata.
- **Version capability:** trailer support was added in newer library/runtime versions, while older SDKs omit it.
- **Early close/optimization:** the reader stops early, cancels, or fails to consume the full body so trailers never arrive.
- **Proxy transformation:** an intermediary stripped framing without forwarding trailing fields.
- **Security and semantics:** the library intentionally discards fields disallowed in trailers.

### Why aren't initial headers enough?

Calls like `response.headers()` usually return the **initial header section**. Never assume a field arriving at the end of the stream automatically merges into that same map for immediate reading. Some implementations provide a separate post-completion accessor; others do not.

**Read the API documentation and test your exact runtime**, especially if your code needs digests or final RPC statuses.

## 22. If the body is not fully read, where are the trailers?

Trailers arrive **only after all content has been sent/received** per framing. If the client:

- Calls `InputStream.read()` once and closes the stream.
- Reads half the response and calls `AbortController.abort()`.
- Stops due to a byte limit or validation error.
- Loses connection before the last chunk / trailing HEADERS.

... then the client has **no basis** to treat a mandatory trailer as received or verified.

```mermaid
sequenceDiagram
    participant C as Consumer
    participant S as Sender
    S-->>C: Initial response headers
    S-->>C: Content bytes 1
    Note over C: Partial processing; trailers not yet seen
    S-->>C: Content bytes 2
    S-->>C: Last chunk / trailing HEADERS
    Note over C: Trailers available only when stream completes
    Note over C: Verify digest / gRPC status / contract
```

### Impact on streaming side effects

If the client inserts each record into a database as it arrives and only discovers a digest mismatch at the end of the stream, **it is too late to treat those already-written records as trustworthy** without transactions/staging/compensation. Safe design:

1. Parse and validate each record within bounds.
2. Write to **staging** or `PENDING` state.
3. Wait for framing completion and mandatory trailers to arrive.
4. Verify digest or application status per contract.
5. Only then commit/publish results.

If a stream is very long or indefinite, an end-of-stream trailer may **never appear while the session remains open**. For long-lived SSE, use event IDs/heartbeats/checkpoints per contract instead of waiting for a trailer to confirm each event.

## 23. Truncated bodies and truncated trailers: which errors occur?

An HTTP/1.1 chunked message is incomplete without its last chunk or a properly terminated trailer section.

| Observation | Conclusion at HTTP layer | Consequence for application |
|---|---|---|
| Full data bytes of a chunk received yet missing `0` | **Incomplete** | Do not use as complete representation |
| Received `0\\r\\n` yet trailer field cut before CRLF | **Incomplete/malformed** | Do not accept trailer |
| Received `0\\r\\n\\r\\n` with no fields | **H1 framing complete** | If app requires digest yet none arrived → application failure |
| `Trailer: Content-Digest` upfront yet no digest at end | Framing **may be complete** | App contract missing digest; do not silently accept |
| H2 trailing HEADERS fully received and `END_STREAM` | Framing complete | Verify fields and business semantics next |
| H2 `RST_STREAM` before trailers | Incomplete stream | Do not assume gRPC/digest success |
| H3 reset before trailing HEADERS | Incomplete stream | Transport/stream error; do not use phantom trailer |
| Receiver intentionally cancels after 1 MiB | Client did not read all | Intentional cancel; do not claim sender sent short |

**Important:** a trailer announced upfront via `Trailer` that never appears at the end **does not necessarily make HTTP framing invalid** if the chunked stream still terminates cleanly. However, if the application protocol treats that field as mandatory, it is an **application contract error** requiring data rejection.

### Never use `Content-Digest` to mask bad CL/TE

If an HTTP/1.1 sender emits a wrong `Content-Length` or mixes `Transfer-Encoding` and `Content-Length`, a "matching" trailer digest **cannot fix framing**. The HTTP layer must reject/handle ambiguity per rules first.

## 24. Caching, redirects, content negotiation, and trailers

### Caching

Trailers do not replace `Cache-Control`, `ETag`, `Vary`, or headers needed upfront for cache decisions. Caches may ignore trailers when storing representations; never build a caching strategy relying solely on "ETag appears at the end of the body" unless the entire path guarantees support.

If a response is cut off before a digest trailer, caches must never disguise a stored partial response as a complete representation. Cache semantics for partial responses have their own rules; retaining a valid partial range in some cases **does not mean it can be served as complete**.

### Redirects

A `307` and a subsequent `200` are **two different responses**. Trailers on the 200 response **do not belong** to the 307 response; never use trailers to communicate a redirect target that was needed before downloading the body.

### Content negotiation

`Accept: application/json` and `Accept-Encoding: gzip, br` can produce different selected representations. When a digest field is computed over **content bytes**, determine the exact variant/coding and hashed bytes. Example:

```text
Variant A: identity JSON bytes → digest A
Variant B: gzip bytes of same JSON → digest B (typically differs from A)
```

Never infer gzip digest B from JSON digest A simply because both decompress to the same object. When a gateway changes coding, re-evaluate digest, Content-Encoding, validators, and `Vary: Accept-Encoding`.

### Byte ranges

`Range: bytes=...` operates on bytes of the **selected representation** per HTTP semantics. A `206` partial response has its own metadata; never use a trailer digest over an arbitrary range to claim the entire resource is verified unless the digest contract explicitly supports that.

## 25. Why shouldn't status, auth, or cache policy live in trailers?

### HTTP status cannot change after sending content

The server already sent `HTTP/1.1 200 OK` and streamed the body. Sending `X-Status: 500` in a trailer at the end **does not turn the response into `500 Internal Server Error`**. If an error happens after headers are sent, the application needs a **protocol-level error mechanism**, a standardized trailer field (like gRPC), or stream cancellation.

### Auth must be enforced before data

If authorization lived only in trailers, the server/proxy would have to read the entire upload before knowing whether processing is allowed — unsuited for early control and risky for resource exhaustion. Auth must run before granting resource access or executing side effects.

### Cache/routing decisions already happened

The gateway needs route/origin and caching policies from the start. A `Cache-Control: no-store` trailer arriving **after data has already been forwarded or cached** can be ignored, making any design relying on it unreliable.

### Content-Type and Content-Encoding are needed by parsers

If a parser starts decoding bytes assuming identity JSON and only sees a `Content-Encoding: gzip` trailer at the end of the body, everything processed earlier was wrong. Send accurate media type/coding in **initial headers** so the receiver handles them properly from byte one.

## 26. Java localhost: emitting H1 trailers with `ServerSocket` to observe the wire

JDK `com.sun.net.httpserver.HttpServer` is simple and helpful for many HTTP lessons, yet **you should not assume** adding a field to `HttpExchange.getResponseHeaders()` after the response begins will emit a trailer. To demonstrate the exact raw wire position of H1 trailers, the example below uses a **Java `ServerSocket` on loopback** and writes a predetermined response.

### Four scenarios on the same server

| Endpoint | Content | HTTP framing | Expectation |
|---|---|---|---|
| `/with-trailer` | `hello` + valid Content-Digest | Chunked + complete trailer | HTTP complete; digest verifiable if client exposes it |
| `/missing-trailer` | `hello` | Valid chunked end yet no Content-Digest | HTTP complete; **contract fail** if digest is mandatory |
| `/broken-trailer` | `hello` + truncated trailer field | No trailer section end | **HTTP incomplete/malformed** |
| `/wrong-digest` | `hello` + digest computed from `world` | Valid chunked/trailer end | HTTP complete; **integrity verification fail** |
| `/plain` | `hello` | Content-Length: 5 | HTTP complete, no trailers |

### Self-contained Java code for local demo

```java
import java.io.BufferedReader;
import java.io.IOException;
import java.io.InputStreamReader;
import java.io.OutputStream;
import java.net.InetAddress;
import java.net.ServerSocket;
import java.net.Socket;
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.util.Base64;

public class TrailerWireDemoServer {
    private static final int PORT = 8112;

    public static void main(String[] args) throws Exception {
        try (ServerSocket server = new ServerSocket(
                PORT, 16, InetAddress.getByName("127.0.0.1"))) {
            System.out.println("http://127.0.0.1:" + PORT);
            while (true) { // Stop manually with Ctrl+C.
                try (Socket socket = server.accept()) {
                    socket.setSoTimeout(4000);
                    handle(socket);
                } catch (IOException error) {
                    System.err.println(
                        "Local demo connection failed: " +
                        error.getClass().getSimpleName());
                }
            }
        }
    }

    private static void handle(Socket socket) throws Exception {
        BufferedReader in = new BufferedReader(
            new InputStreamReader(
                socket.getInputStream(),
                StandardCharsets.US_ASCII));
        String requestLine = in.readLine();
        if (requestLine == null) return;

        // Illustrates GET only, one request/connection.
        int headers = 0;
        String line;
        while ((line = in.readLine()) != null && !line.isEmpty()) {
            if (++headers > 50) {
                throw new IOException("Too many request headers");
            }
        }
        if (line == null) return;

        OutputStream out = socket.getOutputStream();
        if (!requestLine.startsWith("GET ")) {
            ascii(out, "HTTP/1.1 405 Method Not Allowed\r\n" +
                "Allow: GET\r\nContent-Length: 0\r\n" +
                "Connection: close\r\n\r\n");
            return;
        }

        String path = requestLine.split(" ")[1];
        if ("/plain".equals(path)) {
            ascii(out, "HTTP/1.1 200 OK\r\n" +
                "Content-Type: text/plain; charset=utf-8\r\n" +
                "Content-Length: 5\r\nConnection: close\r\n\r\n");
            ascii(out, "hello");
            out.flush();
            return;
        }

        if (!path.equals("/with-trailer") &&
            !path.equals("/missing-trailer") &&
            !path.equals("/broken-trailer") &&
            !path.equals("/wrong-digest")) {
            ascii(out, "HTTP/1.1 404 Not Found\r\n" +
                "Content-Length: 0\r\nConnection: close\r\n\r\n");
            return;
        }

        ascii(out, "HTTP/1.1 200 OK\r\n" +
            "Content-Type: text/plain; charset=utf-8\r\n" +
            "Transfer-Encoding: chunked\r\n" +
            "Trailer: Content-Digest, Server-Timing\r\n" +
            "Connection: close\r\n\r\n");

        // Hex chunk size 5, 5 content bytes; then last chunk 0.
        ascii(out, "5\r\nhello\r\n0\r\n");

        if (path.equals("/missing-trailer")) {
            ascii(out, "\r\n");
        } else if (path.equals("/broken-trailer")) {
            // Intentionally cut mid-field line without terminating CRLF.
            ascii(out, "Content-Digest: sha-256=:");
        } else {
            String input = path.equals("/wrong-digest")
                ? "world" : "hello";
            byte[] hash = MessageDigest.getInstance("SHA-256")
                .digest(input.getBytes(StandardCharsets.US_ASCII));
            String base64 = Base64.getEncoder().encodeToString(hash);
            ascii(out, "Content-Digest: sha-256=:" +
                base64 + ":\r\n" +
                "Server-Timing: db;dur=12\r\n\r\n");
        }
        out.flush();
        // Socket closes when returning to main loop.
    }

    private static void ascii(OutputStream out, String value)
            throws IOException {
        out.write(value.getBytes(StandardCharsets.US_ASCII));
    }
}
```

### Things to understand before trying

- Listens only on `127.0.0.1:8112`; never use against the Internet or endpoints outside your testing authority.
- `/with-trailer` computes a **dynamic SHA-256 digest over `hello` bytes**, avoiding assuming an unverified hash string.
- `/wrong-digest` computes the digest over `world` while the body is `hello`; **HTTP framing is still complete**, only integrity checking **must fail if the client checks it**.
- `/missing-trailer` has `Trailer: ...` header yet emits no actual field. For **framing**, last chunk/trailer section still terminates validly; apps requiring the digest must treat it as missing.
- `/broken-trailer` intentionally closes the socket before the trailer field line finishes; used to observe parser failure in an isolated environment.
- Server request parsing is intentionally **very simplified**, lacking request-line length checks, smuggling checks, multi-request keep-alive, concurrency, TLS, or authentication. **Never use in production.**
- HTTP/1.1 clients do not promise to expose trailers in application APIs; to inspect raw bytes use diagnostic tools in an appropriate mode.

### Distinguish demo program failures from HTTP failures

A client may throw an exception on `/broken-trailer`, though exact exception/log details depend on the HTTP implementation. On `/wrong-digest`, a client **may report no error at all if it never verifies the digest**. Therefore distinguish "HTTP parser finished receiving" from "application verified integrity."

## 27. Java `HttpClient`: reading the body does not mean trailers were read

The Java 11+ example below connects to the local demo using `BodyHandlers.ofInputStream()`:

```java
import java.io.IOException;
import java.io.InputStream;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;
import java.nio.charset.StandardCharsets;

public class TrailerBodyClient {
    public static void main(String[] args) throws Exception {
        HttpClient client = HttpClient.newBuilder()
            .version(HttpClient.Version.HTTP_1_1)
            .connectTimeout(Duration.ofSeconds(3))
            .build();

        HttpRequest request = HttpRequest.newBuilder()
            .uri(URI.create(
                "http://127.0.0.1:8112/with-trailer"))
            .timeout(Duration.ofSeconds(8))
            .GET()
            .build();

        HttpResponse<InputStream> response = client.send(
            request, HttpResponse.BodyHandlers.ofInputStream());

        byte[] content;
        try (InputStream body = response.body()) {
            if (response.statusCode() != 200) {
                throw new IOException(
                    "Unexpected status " + response.statusCode());
            }
            content = body.readAllBytes(); // 5-byte demo; do not use for large bodies.
        }

        System.out.println("HTTP status: " + response.statusCode());
        System.out.println("Content bytes: " + content.length);
        System.out.println(new String(
            content, StandardCharsets.UTF_8));
        System.out.println("Initial headers: " +
            response.headers().map());

        // This example does NOT prove Content-Digest trailer
        // was exposed or verified via the HttpResponse API.
        System.out.println(
            "Digest trailer verification: NOT PERFORMED");
    }
}
```

### Lessons from the code

- When status `200` appears, the body **may still be mid-read**; with a streaming handler, you must read to completion to know the HTTP stack finished.
- Initial headers may contain `Trailer: Content-Digest, Server-Timing`. That is only **expected names**, not the digest itself.
- Java's `HttpResponse.headers()` in this usage is **not proof** of an accessor for trailing fields.
- On **Java 11**, do not write `response.trailers()` as if it were an existing standard method. To use trailers in an app, **verify your JDK/runtime/library** and pick an HTTP client with an appropriate trailing-metadata API.
- If the application requires verifying a digest trailer yet the current stack does not expose it, **do not claim the operation passed that policy**; use another library or change the data contract.

### Why not concatenate strings into `HttpRequest`?

Appending `"0\\r\\nContent-Digest: ..."` into a high-level HTTP client's body publisher does not turn it into an HTTP trailer. With normal body APIs, that string becomes **content bytes**; the HTTP stack manages framing itself. Sending request trailers requires an actual supporting API or protocol-level implementation.

## 28. `curl`: observing trailers and testing paths

Compile and run the Java test server in a separate learning environment:

```bash
javac TrailerWireDemoServer.java
java TrailerWireDemoServer
```

In another terminal, use `curl`:

```bash
# H1 raw mode: view chunk-size lines and trailer after body.
curl --http1.1 --raw -i \
  -H 'TE: trailers' \
  -H 'Connection: TE' \
  http://127.0.0.1:8112/with-trailer

# Expected digest yet no actual trailer field.
curl --http1.1 --raw -i \
  http://127.0.0.1:8112/missing-trailer

# Trailer cut off before final CRLF.
curl --http1.1 --raw -i \
  http://127.0.0.1:8112/broken-trailer

# Complete framing yet digest mismatches content.
curl --http1.1 --raw -i \
  http://127.0.0.1:8112/wrong-digest

# Compare a CL response with no trailers.
curl --http1.1 -i http://127.0.0.1:8112/plain
```

### Important observation notes

| Option | Role | What must not be inferred |
|---|---|---|
| `--http1.1` | Requests H1 to see chunked | Does not prove H2/H3 lack trailers |
| `--raw` | Disables curl's auto-decoding of transfer/content coding | Raw output may hold **chunk metadata**, not clean text content |
| `-i` | Prints status/headers with output | Does not promise every trailer prints separately like initial headers |
| `-v` | Request, response, connection info | May print sensitive headers; use only in safe environments |
| `-D -` | Writes header info to stdout | Trailer handling varies by curl version |
| `-o FILE` | Writes output to file | With raw, file may include chunk framing |

With plain `curl -i`, curl normally performs HTTP transfer decoding and prints content `hello`; how trailers are **displayed or retained** depends on curl version and options. With H1 `--raw`, the goal is **seeing chunked bytes clearly**, not proving every application has a trailer accessor.

### Windows PowerShell

In Windows PowerShell 5.1, `curl` may be an alias for `Invoke-WebRequest`. Use `curl.exe` to invoke the curl binary:

```powershell
curl.exe --http1.1 --raw -i -H "TE: trailers" -H "Connection: TE" http://127.0.0.1:8112/with-trailer
curl.exe --http1.1 --raw -i http://127.0.0.1:8112/broken-trailer
```

**Never run these malformed/truncated tests against public or third-party systems** without explicit authorization. All exercises use a loopback endpoint you own.

## 29. Browser `fetch`: reading the body does not mean trailers are usable

A browser may receive an HTTP/2 or HTTP/3 response containing trailing HEADERS. JavaScript `fetch()` provides a **high-level web API**; do not assume a portable, reliable trailer method like `response.headers.get("Content-Digest")` exists across browsers.

Example:

```javascript
async function readBodyButDoNotAssumeTrailer(url) {
  const response = await fetch(url, {
    headers: { Accept: "application/octet-stream" }
  });
  if (!response.ok) {
    throw new Error("HTTP status " + response.status);
  }

  // These headers are what Fetch exposes; NOT a reliable
  // trailer accessor across all browsers.
  const announced = response.headers.get("Trailer");
  const content = await response.arrayBuffer();
  console.log("Trailer announced:", announced);
  console.log("Body bytes delivered to JS:", content.byteLength);

  // NEVER log "digest verified" if the app has not
  // actually accessed and verified the digest.
  return content;
}
```

### Two misconceptions to avoid

1. **Header `Trailer: Content-Digest` is not the digest value itself.** The browser returning that name in the header map (if readable) does not prove the trailing field arrived.
2. **`response.arrayBuffer()` resolving does not automatically verify `Content-Digest`.** The browser checks HTTP framing/decoding per implementation, yet a business policy mandating digest verification needs a dedicated verification step.

In **cross-origin requests**, CORS also restricts which response headers JavaScript can read. Trailer behavior can also vary by HTTP version, Service Workers, caches, and proxies. **Never make trailers a hard dependency in browser UIs** without verifying exact supported environments.

### If you must protect file downloads in the browser

Choose methods that do not require a browser trailer accessor:

- Server publishes the digest **in an initial header** when known upfront.
- Use a metadata endpoint pairing the digest with the file's **version/ETag**.
- Download the file, fetch the digest via a trusted channel/contract, and use Web Crypto to check the exact bytes.
- Use a signed manifest/metadata where authenticity is required, not just a self-asserted hash.

Never hash decompressed text and compare it against a digest computed on compressed content. Align **byte representation**, content coding, and version.

## 30. Examples of trailing metadata APIs in other runtimes: understand limits rather than copying blindly

Some runtimes **do** support HTTP/1.x trailers. Conceptual example with Node.js `node:http`:

```javascript
const http = require("node:http");

const server = http.createServer((req, res) => {
  res.writeHead(200, {
    "Content-Type": "text/plain; charset=utf-8",
    "Trailer": "Server-Timing"
  });
  res.write("hello");
  res.addTrailers({ "Server-Timing": "db;dur=12" });
  res.end();
});

server.listen(8113, "127.0.0.1");
```

This is a **runtime-specific HTTP/1.x pattern**, not how every Java/JavaScript framework works. Node must use framing allowing trailers without setting a conflicting `Content-Length`. Node HTTP/1.x receivers have a separate trailing-metadata API; read the exact version's docs to see when fields are populated.

### A Go example of reading trailers at the right time

In Go `net/http`, `Response.Trailer` fields are designed to be accessible **after reading the entire response body**, provided the transport received trailers:

```go
resp, err := http.Get("http://127.0.0.1:8112/with-trailer")
if err != nil {
    return err
}
defer resp.Body.Close()

_, err = io.Copy(io.Discard, resp.Body)
if err != nil {
    return err
}

digest := resp.Trailer.Get("Content-Digest")
if digest == "" {
    return errors.New("required digest trailer missing")
}
// Parse digest field, compute digest over exact content bytes,
// compare, and accept only if matched.
```

This is an **illustrative code snippet**, assuming `errors`, `io`, and `net/http` are imported inside a function returning `error`; it does not yet perform digest verification and **cannot be treated as complete production code**. Behavior through proxies/versions must still be tested.

**Purpose of both examples:** show differing API support across runtimes. Never port Node or Go examples into Java by calling identically named methods that do not exist.

## 31. No-content messages and special cases

HTTP statuses/methods have their own body rules:

| Case | Has HTTP response content? | Should you wait for trailers as if a body always existed? |
|---|---|---|
| Response to `HEAD` | **No** | **No** |
| `1xx Informational` | **No** | **No** |
| `204 No Content` | **No**; CL/TE invalid | **No** |
| `304 Not Modified` | **No** | **No** |
| `205 Reset Content` | Must not generate content | Do not design content body/trailers like a success payload |
| Traditional H1 `2xx CONNECT` | Switches to tunnel | Do not read tunnel bytes as HTTP response trailers |
| `200 OK` with empty content yet valid chunked | Can have zero-byte body with appropriate framing | Trailers depend on field/protocol; never assume always present |

**Do not confuse `HEAD` with GET.** HEAD can send metadata about a corresponding GET's Content-Length yet carries no content. A client running HEAD must not wait for a last chunk or trailing digest as required for a GET file.

**Do not confuse `304` with a redirect.** `304 Not Modified` has no new content; caches use the stored representation per validators/cache semantics. Trailers are not a way to stuff a new body into 304.

### HTTP/1.0

HTTP/1.0 has no H1.1-style chunked transfer coding; legacy clients/chains supporting only HTTP/1.0 **cannot be assumed to support H1.1 trailers**. For broad compatibility, use initial headers or another contract.

## 32. Trailers and security: trust boundaries across hops

Trailers bring distinct risks because **metadata arrives after content**, potentially passing through multiple parsers or filters:

### 32.1. Invalid or ambiguous fields

Never let trailers alter framing, authority, routing, or policies already applied at headers. An HTTP parser must reject malformed messages and avoid arbitrarily combining disallowed/inappropriate fields.

### 32.2. Semantically incorrect header/trailer merging

An intermediary might have a mechanism to **merge** trailer fields into a header map in some scenarios, yet this must not be treated as safe in general for every field. For example, merging an order-sensitive field or one used for authorization after the request was already processed can severely alter behavior.

### 32.3. Trailers stripped without the application noticing

If a digest is considered **mandatory**, a client failing to read the trailer must fail the operation or switch to a verified fallback. **Never** use "if the trailer is absent, let it pass" in an integrity-critical workflow.

### 32.4. A digest is not a digital signature

SHA-256 detects content not matching the declared digest, yet a party able to alter content may also alter the digest. True authenticity requires a trusted channel, signatures, keys, or an appropriate trust model.

### 32.5. Oversized metadata

A trailer section can contain many field lines. Servers/clients/gateways must bound **field count, total header/trailer bytes, line size, read time, and memory**, preventing unbounded trailers after a tiny body.

### 32.6. Invalid message termination

If an H1 trailer line is cut before the final CRLF, H2 trailing HEADERS are reset, or an H3 stream did not finish cleanly, **never** verify a digest on a half-received trailing value.

## 33. When should you skip HTTP trailers and use another pattern?

| Practical requirement | Better or complementary design direction | Why |
|---|---|---|
| Browser must verify download across all supported browsers | Initial digest header or metadata resource/manifest | Trailer APIs are not portable |
| Static file with known hash | Digest/ETag metadata ready in initial response | No need to wait until end to compute |
| Report takes minutes to generate | `202 Accepted` + job resource + download later | Easy to check status/metadata |
| NDJSON streaming needs final count | End marker/count/checksum in **NDJSON contract** | Independent of HTTP client trailer support |
| RPC with specialized final status | gRPC-aware clients and gateways | Trailers are a defined protocol component |
| Long-lived SSE streaming | SSE IDs/events/heartbeats/reconnects | Do not wait for a trailer at the end of a long stream |
| Upload must avoid creating corrupt objects | Staged upload + complete/commit API + checksum | Validate before publishing |
| CDN may convert gzip↔br | Versioned metadata + digest per selected representation | Never keep stale digest after transcoding |
| Middleware lacks trailer support | Use header/footer/metadata endpoint per contract | Never hand-roll H1 wire framing in app code |

### Asynchronous report pattern

```mermaid
sequenceDiagram
    participant C as Client
    participant S as Report service
    participant J as Report job
    C->>S: POST /v1/reports
    S-->>C: 202 Accepted + Location: /v1/jobs/J-42
    S->>J: Generate report + compute digest
    C->>S: GET /v1/jobs/J-42
    S-->>C: READY + download URL + digest/version
    C->>S: GET /v1/reports/R-42/download
    S-->>C: 200 + Content-Length + known digest metadata
    Note over C: Verify file and commit after body completes
```

**When precomputing the digest is feasible**, a job + metadata approach can be far more reliable and compatible than forcing clients to read trailers.

## 34. Single-hop to multi-hop trailer test matrix

Run malformed or truncated cases only on **loopback / authorized test environments**. H2/H3 cases require a harness/framework supporting the exact version; **never** inject H1 chunk-size lines into HTTP/2 to simulate them.

| ID | Test case | Observation / outcome to verify |
|---|---|---|
| T01 | Valid H1 chunked with Content-Digest trailer | Framing complete; digest field arrives and matches if consumer has API |
| T02 | H1 chunked with Server-Timing trailer | Metadata arrives **after** body, not inside content |
| T03 | H1 has `Trailer: Content-Digest` yet no field at end | HTTP framing may complete; **application fails** if digest is mandatory |
| T04 | H1 trailer field line cut before CRLF | Incomplete/malformed; do not verify metadata |
| T05 | H1 chunked missing last chunk `0` | Framing incomplete, even if body parsed |
| T06 | H1 chunk size declares N yet fewer than N bytes arrive | Incomplete chunk data |
| T07 | H1 CL=5 trying to emit trailer after `hello` | Bytes after CL **are not trailers**; reject |
| T08 | H1 sender emits both CL and TE | Invalid/ambiguous message; handle safely |
| T09 | H1 `TE: trailers` + `Connection: TE` | TE handled hop-by-hop; does not guarantee response trailers |
| T10 | Valid H2 trailing HEADERS + END_STREAM | H2-aware receiver can read trailers if API supports |
| T11 | H2 response with only DATA + END_STREAM | Valid response even without trailers |
| T12 | H2 stream reset before trailing HEADERS | Stream error/incomplete; do not assume mandatory digest arrived |
| T13 | H3 trailing HEADERS + QUIC stream FIN | Structurally valid completion; verify metadata |
| T14 | H3 reset mid-body/trailer | Do not treat response as complete |
| T15 | H2/H3 has `Transfer-Encoding: chunked` | Reject/malformed; never copy H1 framing |
| T16 | Gateway H1 chunked → H2 with trailers | Dechunk body; convert trailers to trailing HEADERS if supported |
| T17 | Gateway H2 → H1 keeping trailers | Emit valid H1 chunked; never send CL alongside TE |
| T18 | CDN drops trailers | Consumer detects missing trailer; fallback/fail per contract |
| T19 | Proxy gzip → identity yet keeps old Content-Digest | Verification must catch mismatch or gateway must recompute digest |
| T20 | Cache receives message cut before trailers | Do not serve partial as complete representation |
| T21 | Client reads half body then cancels | Do not mark trailer verified; clean up |
| T22 | `/wrong-digest` in Java demo | Framing complete yet **integrity fails** when checking SHA-256 |
| T23 | gRPC HTTP status 200 yet nonzero `grpc-status` | RPC fails per gRPC semantics |
| T24 | gRPC trailers dropped by proxy | gRPC client treats missing final status per protocol, not success |
| T25 | Browser Fetch reads `Trailer` announcement | Do not infer JavaScript retrieved final Content-Digest |
| T26 | No-body HEAD/204/304 | Do not wait for trailing content metadata as with ordinary GET |
| T27 | Trailer section has excessive fields | Enforce size/count limits; reject safely |
| T28 | Trailer contains framing control field like CL | Never let trailing field alter message length |
| T29 | NDJSON end marker in body yet H1 chunked unfinished | HTTP incomplete; do not publish report |
| T30 | H1 trailer valid yet app only uses `BodyHandlers.ofString()` | Do not treat digest as verified from body text alone |

### Critical assertions

- Record **HTTP_COMPLETED**, **TRAILER_PRESENT**, **TRAILER_VALIDATED**, and **BUSINESS_COMPLETED** separately. Never collapse into one boolean from status 200.
- Run the same request with **proxy path enabled and disabled**, comparing bytes/fields at origin and client.
- Test cases **without an upfront `Trailer` header** that later send trailing fields per implementation, as well as declared-then-missing cases; application policy must be explicit.
- For mandatory digests, cases where the field **never arrives or cannot be read** must fail or use a verified fallback.
- For large files, use streaming/bounded memory; test cancellation and timeouts mid-body.
- For H1 chunked, verify **last chunk + trailer section end**; for H2/H3, verify valid stream end.

## 35. Diagnostic workflow when "server says it sent trailers yet client doesn't see them"

```mermaid
flowchart TD
    A["Client sees no trailer or digest verify fails"] --> B["Identify protocol at client: H1/H2/H3"]
    B --> C{"Did HTTP body/stream complete?"}
    C -- "No" --> D["Investigate CL/chunk/stream reset, timeout, cancel"]
    C -- "Yes" --> E["Did origin emit trailers on the real wire?"]
    E -- "No" --> F["Check sender API, framing, and flush/end"]
    E -- "Yes" --> G["Compare each gateway/CDN hop"]
    G --> H{"Did trailers reach HTTP client stack?"}
    H -- "No" --> I["Proxy dropped, reframed/transcoded, version mismatch"]
    H -- "Yes" --> J{"Does app have a trailer accessor?"}
    J -- "No" --> K["Switch library/contract; do not pretend verified"]
    J -- "Yes" --> L["Check field spec, digest syntax, and exact bytes"]
    L --> M{"Verifier matches and business contract passes?"}
    M -- "No" --> N["Reject/stage/rollback per policy"]
    M -- "Yes" --> O["Accept verified result"]
```

### Step 1 — Distinguish the initial `Trailer` announcement from the trailing field

If you only see:

```http
Trailer: Content-Digest
```

... you only know the **expected name**, not the actual digest. Inspect trailing metadata **after the body**.

### Step 2 — Confirm HTTP framing first

- H1: valid `Transfer-Encoding: chunked`, last chunk, and trailer section end?
- H2: trailing HEADERS sent and stream ended with valid `END_STREAM`?
- H3: trailing HEADERS and QUIC stream end complete?

If framing is incomplete, do not try to verify a partial trailer.

### Step 3 — Compare wire at origin and gateway egress

The origin may emit trailers and the upstream gateway may receive them, yet a downstream proxy transforms the response and drops them. Record the **HTTP version at every hop** and where streaming/buffering occurs.

### Step 4 — Check application API capability

Consult the exact docs for your HTTP client and runtime version: when trailers are fetched, getter/stream lifecycle, whether reading the full body is required, and how body errors propagate.

### Step 5 — Align content coding and digest input

With `Content-Encoding: gzip/br`, the app may see decoded bytes while the digest by semantics covers encoded content. Comparing across the wrong layer mismatches even with zero network errors.

### Step 6 — Finalize business status

If a mandatory digest fails to arrive, mismatches, or gRPC status is missing, **do not report a successful result** per contract. Log distinct error codes/metrics separating trailer loss, digest mismatch, truncated HTTP, and application-invalid states.

## 36. Misconceptions to eliminate

| Incorrect claim | Why it is wrong | Correct understanding |
|---|---|---|
| "Trailers are the last lines of JSON." | Trailers are HTTP metadata, not content | Use HTTP parser; do not split JSON |
| "Seeing `Trailer: X` upfront means value X was received." | Only announces expected name | Wait for actual trailer |
| "`TE: trailers` is `Transfer-Encoding: chunked`." | TE states willingness to receive; TE differs from Transfer-Encoding | Check each field individually |
| "Can use CL and write trailers after H1 body." | H1 CL already fixed body end | H1 trailers require chunked |
| "H2 also has chunk-size 0 before trailers." | H2 uses trailing HEADERS/END_STREAM | Do not use H1 chunked |
| "H3 trailers are TCP FIN + text lines." | H3 uses HEADERS frames in QUIC streams | Trailing HEADERS are protocol frames |
| "Every header field can move to trailers." | Field semantics impose limits | Only permitted fields not affecting early processing |
| "Trailers can turn status 200 into 500." | HTTP status was already sent upfront | Use protocol-specific status or stream error |
| "Authentication can wait until trailers." | Server needs auth before processing | Place auth at the proper early stage |
| "CL counts trailer bytes too." | CL and H1 chunked must not be co-sent | Never count trailers into content |
| "`Content-Digest` trailers are always auto-verified by clients." | HTTP library may neither expose nor verify | App must verify per contract |
| "A digest is a digital signature." | Anyone altering content could alter digest | Separate trust/signature mechanism needed |
| "Server logging trailers means client definitely sees them." | Proxy/SDK can drop them | End-to-end verification |
| "H2 `END_STREAM` means gRPC succeeded." | RPC still carries `grpc-status` | gRPC-aware client must read status |
| "HTTP 200 always equals gRPC success." | HTTP and RPC statuses are distinct layers | Separate the layers |
| "Browser `response.headers` always contains trailers." | Header map is not a universal trailing API | Do not depend on portable Fetch trailers |
| "Adding CRLF to request body creates trailers." | Body publisher writes content bytes | Needs framing API support |
| "With trailers, end-of-stream is unnecessary." | Trailers are only valid in complete messages | Verify framing first |
| "Can trust a digest after reading half the body." | Final digest validates full content | Wait for body and trailer completion |
| "Proxy converting gzip to br keeps the old digest." | Content bytes changed | Recompute per spec |
| "Empty trailer section is always an HTTP error." | Can be valid if framing terminates | Contract may require specific fields |
| "Trailers can change Cache-Control after client cached." | Caches act early and may lack support | Initial policy must be right |
| "No need to limit trailers because they are always small." | Attackers can send huge field counts/sizes | Enforce header/trailer limits |

## 37. Self-check exercises and suggested answers

### Exercise 1 — field location

An H1 chunked response sends `Content-Digest` **after** the last chunk. Is this field content or a trailer?

**Answer:** A trailer field. It is not content bytes and does not belong to the JSON/CSV file.

### Exercise 2 — meaning of `Trailer`

Does `Trailer: Server-Timing` in initial headers mean the client already knows `db;dur=12`?

**Answer:** Not yet. It only names a field expected to appear after content.

### Exercise 3 — H1 last chunk

How many content bytes are in `5\\r\\nhello\\r\\n0\\r\\nServer-Timing: db;dur=12\\r\\n\\r\\n`?

**Answer:** **5 bytes** `hello`. Chunk framing and Server-Timing trailer are not content.

### Exercise 4 — trailers with Content-Length

An H1 sender emits `Content-Length: 5`, `hello`, and then `Content-Digest: ...`. Does that create a valid trailer?

**Answer:** No. CL already fixed body length; H1 trailers require chunked transfer coding.

### Exercise 5 — TE vs. Trailer

Client sends `TE: trailers`. Must the server return trailers?

**Answer:** No. TE expresses capability/willingness to accept; the sender must also support them with permitted fields.

### Exercise 6 — HTTP/1.1 hop-by-hop

Why does an H1 request with `TE: trailers` usually also include `Connection: TE`?

**Answer:** `TE` is hop-by-hop information; `Connection: TE` marks the field to be consumed at the current hop rather than forwarded verbatim.

### Exercise 7 — HTTP/2

In H2, do trailers follow a zero-sized HTTP chunk or travel in trailing HEADERS?

**Answer:** **Trailing HEADERS**; H2 does not use H1 chunked.

### Exercise 8 — HTTP/3

Does HTTP/3 carry `Transfer-Encoding: chunked` when sending trailing metadata?

**Answer:** No. Uses H3 trailing HEADERS on the QUIC stream.

### Exercise 9 — trailing status

Server returned HTTP 200 and body, then sent `X-Status: 500` in trailers. Does HTTP status change?

**Answer:** No. HTTP status stays 200; a custom trailer field does not rewrite the status line.

### Exercise 10 — gRPC status

A gRPC HTTP/2 response has `:status: 200`, `grpc-status: 14` in trailers. Did the RPC succeed?

**Answer:** No under gRPC semantics; grpc-status 14 indicates a gRPC error (UNAVAILABLE).

### Exercise 11 — missing trailer

An H1 response has `Trailer: Content-Digest` yet finishes with the last chunk and an empty trailer section. Is HTTP malformed?

**Answer:** Not necessarily. Framing may be valid; the application **must fail** if digest is mandatory per contract.

### Exercise 12 — incomplete trailer

Last chunk `0` arrived, yet the socket closes before the trailer field gets its terminating CRLF. Is it complete?

**Answer:** No. Trailer section did not terminate validly; the HTTP message is incomplete/malformed.

### Exercise 13 — integrity mismatch

Response body is `hello`, yet the digest was computed from `world`. HTTP framing is valid. How should it be handled?

**Answer:** The HTTP layer may PASS, yet digest verification must FAIL; never publish the content as verified.

### Exercise 14 — signature

Does a SHA-256 digest sent alongside content prove no one tampered with the content?

**Answer:** No, if whoever modified content could also modify the digest. Proper trust/authenticity mechanisms are required.

### Exercise 15 — Java HttpClient

Java 11 code called `HttpResponse.headers().firstValue("Trailer")` and saw `Content-Digest`. Has the digest been verified?

**Answer:** Not yet. That is only the field announcing the expected name; the code has not even accessed the actual trailer value.

### Exercise 16 — browser

`fetch().arrayBuffer()` successfully read the whole body. Can we conclude the Content-Digest trailer was automatically exposed and verified by the browser?

**Answer:** No. Check API support/trust contracts and verify yourself if required.

### Exercise 17 — proxy translation

A gateway receives H2 DATA + trailing HEADERS and converts to H1 while preserving trailers. Which H1 framing should it use?

**Answer:** Valid H1 chunked with trailer section after last chunk; never include CL alongside TE.

### Exercise 18 — CDN drop

Origin emits trailers, yet the CDN returns the body without forwarding trailers. If the client requires a mandatory digest, can the download count as a success?

**Answer:** No. Must fail or use a verified fallback via another channel/metadata.

### Exercise 19 — compression

A gateway decompresses gzip to identity while keeping the old `Content-Digest` computed over gzip bytes. Is it trustworthy?

**Answer:** No. Content bytes changed; must recompute digest per spec or omit invalid metadata.

### Exercise 20 — partially read body

Client reads 10 MiB / 100 MiB and cancels. Can it expect the trailer to have arrived?

**Answer:** No. Trailers at the end of a message are only available after receiving the complete stream; cancellation happened earlier.

### Exercise 21 — inappropriate fields

Should `Content-Length` or upfront authorization info be placed in trailers?

**Answer:** No. Framing/auth decisions must be made at their proper early stage; trailers never replace those headers.

### Exercise 22 — NDJSON footer

Is `{"type":"end","count":2}` an HTTP trailer or a record inside the body?

**Answer:** An NDJSON record inside the **body**, unless the API defines a different mechanism; it is not automatically an HTTP trailer.

### Exercise 23 — tracing

Client sees no trailers. What are the three main places to investigate?

**Answer:** Whether the sender actually emitted them, whether intermediaries preserved/translated them properly, and whether the client library exposes them to the application.

### Exercise 24 — fallback

A browser needs to verify large files yet lacks a portable trailer accessor. What is a suitable alternative?

**Answer:** Precomputed digest in initial metadata or a version-matched endpoint/manifest, then the client hashes and compares against the trusted source.

## 38. Checklist for designing and implementing HTTP trailers

1. **Goal:** Why must metadata appear **after** content? Is precomputing upfront truly impossible?
2. **Field definition:** Is the intended field permitted to appear in trailers?
3. **Processing stage:** Does the trailer affect framing, routing, status, auth, or early parsing? If yes, do not use a trailer.
4. **HTTP/1.1:** Does the sender properly choose chunked without sending both CL and TE?
5. **H1 grammar:** Are chunk sizes, CRLFs, last chunk, and trailer section end all valid?
6. **`Trailer` announcement:** Are expected names declared when known upfront, without mistaking them for real values?
7. **`TE: trailers`:** Does the H1 client declare capability per policy with proper hop-by-hop `Connection: TE`?
8. **H2/H3:** Do you avoid `Transfer-Encoding: chunked` and `Connection`, using trailing HEADERS instead?
9. **End of stream:** Are H2 END_STREAM / H3 QUIC stream FIN clean rather than resets?
10. **No-body semantics:** Are HEAD/1xx/204/205/304/CONNECT handled separately?
11. **Sender API:** Does the library truly support **sending** trailers, not merely setting initial headers?
12. **Receiver API:** Can the application read trailers **after body completion** using a verified API?
13. **Intermediaries:** Do each proxy/CDN/gateway support and forward trailers under policy?
14. **Version translation:** Does H1→H2/H3 dechunk and translate trailers; does H2/H3→H1 emit chunked if preserving trailers?
15. **Buffering/transcoding:** When content coding changes, are digests/validators/metadata recomputed?
16. **Field loss:** If a mandatory trailer is dropped/missing, does the operation fail or fall back safely?
17. **Digest input:** Do you know which exact bytes the digest field hashes, before vs. after content coding?
18. **Digest verification:** Does the app actually parse/verify the field using the right algorithm and syntax?
19. **Authenticity:** Is a signature/trust model needed rather than a plain hash?
20. **gRPC semantics:** If using gRPC, do clients/gateways handle grpc-status/trailing metadata properly?
21. **Body read lifecycle:** Does the app read to end and close/cancel streams properly on errors?
22. **Partial side effects:** Are staging/rollback/idempotent commits used if trailers are verified only at the end?
23. **Timeouts/cancellations:** Are errors mid-body or mid-trailer classified properly rather than marked successful?
24. **Caching:** Do you avoid replacing needed initial cache fields with trailers?
25. **Redirects:** Do you avoid combining trailers/bytes across two separate HTTP responses?
26. **Limits:** Are field line counts/sizes, total trailer bytes, and read times bounded?
27. **Security:** Do you avoid putting auth, tokens, or unnecessary sensitive data in trailers/logs?
28. **Observability:** Do you distinguish body complete, trailer present, trailer verified, and business complete?
29. **Tests:** Have you tested valid, missing, truncated, wrong-digest, and gateway-dropped trailer cases locally?
30. **Browser support:** Do you avoid making Fetch trailers a hard dependency without verification?
31. **Production design:** Is there a fallback via initial digest headers, metadata resources, manifests, or end markers when needed?
32. **Readiness:** Tested across H1, H2/H3, and real hops under production-equivalent configs?

**Key takeaway:** trailer fields are **HTTP metadata arriving after content**, useful for values known only at stream end such as digests, timings, or RPC statuses. HTTP/1.1 places trailers after the **last chunk of chunked transfer coding**, while HTTP/2–3 use **trailing HEADERS**. An upfront `Trailer` field only announces **expected names**; `TE: trailers` only states willingness to receive, never guaranteeing actual metadata arrives. Many libraries, browsers, and intermediaries do not consistently expose or forward trailers, so relying on them for integrity requires verifying **end-to-end support, framing completeness, and digest verification**; otherwise use upfront metadata or an application contract with an explicit fallback.
