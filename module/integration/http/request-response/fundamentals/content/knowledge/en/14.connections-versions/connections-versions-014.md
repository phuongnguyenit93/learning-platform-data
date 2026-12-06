# Why HTTP/1.1 Connection-Specific Fields Cannot Be Applied Verbatim to HTTP/2 or HTTP/3

A reverse proxy receives an HTTP/1.1 request:

```http
GET /v1/products/42 HTTP/1.1
Host: api.example.test
Connection: keep-alive, X-Internal-Hop
Keep-Alive: timeout=30
X-Internal-Hop: edge-01
Accept: application/json

```

The proxy forwards this request upstream using HTTP/2. If it **copies the fields verbatim** (`Connection`, `Keep-Alive`, and `X-Internal-Hop`) into HTTP/2 HEADERS, the request is no longer a valid translation: HTTP/2 forbids HTTP/1.1-style **connection-specific fields**, and `X-Internal-Hop` was explicitly marked by `Connection` as **meant only for the current hop**.

The semantically valid translation is:

```text
HTTP/2 request field section (decoded representation):
  :method    GET
  :scheme    https
  :authority api.example.test
  :path      /v1/products/42
  accept     application/json

Omitted:
  connection
  keep-alive
  x-internal-hop
```

This is not because "HTTP/2 has no connections"; it has a TCP/TLS connection and **multiple streams**. The point is that **how connections are represented and managed has changed**: instead of sending `Connection` options on each HTTP/1.x message, HTTP/2 and HTTP/3 use dedicated connection/stream/framing/control mechanisms. A field meaningful **only on one HTTP/1.1 hop** cannot be interpreted as end-to-end metadata from client to origin.

This lesson belongs to the **Connections and Versions** chapter of the **HTTP request–response fundamentals** module: tracing the request–response journey through URL, method, status code, headers, body, cache, redirects, content negotiation, and transport errors so that translations between H1.1/H2/H3 are **semantically accurate, do not leak internal hop data, and do not introduce parsing vulnerabilities**.

## 1. Learning Outcomes

After completing this lesson, you will be able to:

1. Distinguish **hop-by-hop** from **end-to-end semantics** and explain why an L7 proxy must construct a new HTTP message on each hop.
2. Accurately interpret the HTTP/1.1 **`Connection` field**, including **field names nominated inside it**, not merely `keep-alive`/`close` values.
3. Identify HTTP/1.x fields that must not be carried verbatim into HTTP/2/3: **`Connection`, `Keep-Alive`, `Proxy-Connection`, `Transfer-Encoding`, `Upgrade`**, and every field nominated by `Connection`.
4. Understand the **one key exception in this group: `TE: trailers` in requests** in HTTP/2/3 per rules; distinguish it from `Transfer-Encoding`, `Trailer`, and trailing field sections.
5. Translate **HTTP/1.1 request line, `Host`, status line, and chunked body** into HTTP/2/3 pseudo-headers, DATA, and message-ending signals.
6. Distinguish **HTTP/2 `END_STREAM`** from **HTTP/3 QUIC stream FIN** and TCP connection close.
7. Understand fields **preserved at the semantic level**, such as `Accept`, `Content-Type`, `Content-Encoding`, `Cache-Control`, `ETag`, `If-None-Match`, `Vary`, and `Location`, when appropriate and valid.
8. Distinguish HTTP/1.x `Upgrade: h2c`/`Upgrade: websocket` from **TLS ALPN** and HTTP/2/3 **extended CONNECT** where supported.
9. Distinguish HTTP/2 **HPACK** and HTTP/3 **QPACK** from `gzip`/`br` representation compression and HTTP caching.
10. Recognize **request smuggling / message framing ambiguity** risks when translating H1↔H2/H3.
11. Practice with `curl`, Java 17 `HttpClient`, gateway/ingress logs, and negative-case testing.
12. Properly distinguish **HTTP statuses** from HTTP/2 stream resets/connection errors and QUIC transport failures; protect retry/idempotency safety.

## 2. Diagram of Three Communication Styles: Same HTTP Semantics, Different Wire Delivery

```mermaid
flowchart LR
    C["Client"] -->|"HTTP/1.1 over TLS/TCP"| E["Edge Proxy"]
    E -->|"HTTP/2 over TLS/TCP"| G["Gateway"]
    G -->|"HTTP/3 over QUIC/UDP"| O["HTTP/3 Origin or upstream"]
```

The diagram illustrates an intentional chain; in practice HTTP/3 often sits at the CDN frontend, though **any hop** whose two endpoints support H3 can use QUIC/H3 depending on architecture.

All versions share basic HTTP semantics:

```text
GET https://api.example.test/v1/products/42
Accept: application/json

Response:
  status = 200
  Content-Type = application/json
  Cache-Control = public, max-age=60
  body = {"id":42}
```

However, serialization differs:

| Component | HTTP/1.1 | HTTP/2 | HTTP/3 |
| --- | --- | --- | --- |
| Common HTTPS transport | TLS/TCP | TLS/TCP | QUIC/UDP + integrated TLS 1.3 |
| Request metadata | Text request line + headers | Pseudo-headers + lowercase field section (HPACK) | Pseudo-headers + lowercase field section (QPACK) |
| Response status | `HTTP/1.1 200 OK` | `:status=200` | `:status=200` |
| Body | Message body per HTTP/1.x framing | DATA frames on stream | DATA frames on QUIC request stream |
| Message termination | Framing: length/chunked/no-body/close | `END_STREAM` | QUIC stream FIN |
| Multiple requests per connection | Persistent, typically sequential reuse (no pipelining) | Multiplexed streams | Multiplexed QUIC streams |
| Connection close/drain | `Connection: close`, TCP close per semantics | H2 `GOAWAY`, TLS/TCP close | H3 `GOAWAY`, QUIC close |
| Per-connection metadata | HTTP/1.x connection options + TCP/TLS | H2 SETTINGS/PING/GOAWAY + TCP/TLS | QUIC transport parameters, H3 SETTINGS, QUIC PING/close |
| `Connection`/`Keep-Alive` headers | Meaningful per HTTP/1.x rules | **Prohibited as connection-specific fields** | **Prohibited as connection-specific fields** |

**What stays unchanged in HTTP meaning**: `GET` remains safe/idempotent per contract, `304` still relates to cache validation, and `401` still relates to authorization. **What changes — wire/framing/connection state** — is why H1.1 fields are not copied verbatim into H2/H3.

## 3. How Does Hop-by-Hop Differ from End-to-End?

A **hop** is a communication leg between two adjacent HTTP participants, e.g., browser → CDN edge. **End-to-end semantics** are the meaning of the request/response for the target resource and final recipient, even across intervening proxies/caches.

```mermaid
flowchart LR
    B["Browser"] -->|"Hop A: H1.1\nConnection A"| E["CDN Edge"]
    E -->|"Hop B: H2\nConnection B"| G["API Gateway"]
    G -->|"Hop C: H1.1\nConnection C"| O["Java Origin"]
```

In this topology:

- The browser can request **closing connection A** using `Connection: close`.
- The CDN can still keep **connection B** to the gateway open.
- The gateway can retain **connection C** to the Java origin per pool policy.
- A semantically translated request path/URL can traverse all three.
- The `Accept: application/json` header can usually be forwarded because it describes the representation the client accepts.
- The `Connection: close` header is **not** an instruction for the origin to close connection C.

### 3.1. Pragmatic Classification Table

| Common field | Typical scope | Notes |
| --- | --- | --- |
| `Connection` | **H1.x connection-specific** | Current hop only, prohibited in H2/H3 |
| `Keep-Alive` | **H1.x connection-specific extension** | HTTP/1.x hint, not forwarded verbatim to H2/H3 |
| `Proxy-Connection` | **Non-standard connection-specific** | Must be removed when translating to H2/H3 |
| `Transfer-Encoding` | **H1.x transfer/message framing** | Do not carry `chunked` verbatim into H2/H3 |
| `Upgrade` | **H1.x protocol switching** | Not used verbatim in H2/H3 |
| `TE` | **H1 transfer-coding negotiation** | H2/H3 only allows the request exception `te: trailers` |
| `Content-Type` | Representation metadata | Preserved if representation does not change |
| `Content-Encoding` | Representation coding | Preserved if body remains coded accordingly |
| `Content-Length` | Representation/message length metadata | Valid in H2/H3 if consistent with actual content |
| `Cache-Control`, `ETag`, `Vary` | HTTP caching semantics | Not banned just because of version translation |
| `Accept`, `Accept-Language` | Content negotiation | Guides representation selection |
| `Authorization` | Origin authentication | Forward only per proper trust/credential scope |
| `Proxy-Authorization` | Proxy authentication | Bound to the receiving proxy, **never blindly forwarded to origin** |
| `Forwarded` / `Via` | Intermediary metadata | Subject to separate trust/rules; not Connection options |

This table does not mean every end-to-end field must be copied **byte-for-byte**: a proxy can still transform representations or fields according to its role, provided HTTP semantics, security policy, and cache rules are honored.

### 3.2. Why Can't a Proxy Simply "Pass Through Header Bytes Verbatim"?

HTTP/1.1 text field lines, HTTP/2 HPACK field sections, and HTTP/3 QPACK field sections **do not share the same wire format**. An L7 proxy must **parse/validate** the message and then **re-serialize** it for the downstream/upstream protocol.

Even aside from casing changes or header compression, a proxy cannot preserve values meaningful only to connection A and force connection B to interpret them like A.

## 4. The `Connection` Field in HTTP/1.1: More Than Just `keep-alive`

In HTTP/1.1, `Connection` can contain a **comma-separated list of connection-options**. A token can be:

1. A special option such as `close`.
2. The name of an HTTP field designated as **connection-specific for the current hop**.

Example:

```http
GET /v1/products/42 HTTP/1.1
Host: api.example.test
Connection: keep-alive, X-Edge-Trace
X-Edge-Trace: hop-a-only
Accept: application/json

```

Explanation:

- `Connection: keep-alive` is not required for persistence in standard HTTP/1.1.
- `Connection: X-Edge-Trace` marks `X-Edge-Trace` as information **relevant only to the current connection**.
- A proxy forwarding to another hop **must strip the nominated field**, not just `Connection` alone.
- It is not the case that any header starting with `X-` must be dropped; **the rule here is driven by the list inside `Connection`**, plus the set of prohibited connection-specific field names.
- Conversely, an arbitrarily named field that is **not** nominated is not automatically safe either; validation/security policy still applies.

### 4.1. Processing Sequence at an HTTP Intermediary

When a proxy receives an HTTP/1.1 message, a conceptually sound flow is:

1. Parse and validate `Connection` syntax (there may be multiple field lines/values, comma-separated tokens, case-insensitive field names).
2. Determine the **set of field names** nominated by `Connection`.
3. **Remove or consume** each nominated field from the forwarded message.
4. **Remove the `Connection` field** of the inbound message.
5. Do not forward inherently connection-specific fields (`Keep-Alive`, `Proxy-Connection`, `Transfer-Encoding`, `Upgrade`, etc.) unsuitable for the target protocol.
6. Emit only **fields valid for the outbound protocol**; if outbound is H1, generate connection-control fields **for the new hop** when truly needed.
7. Validate pseudo-headers, message framing, content length, body/trailers, authority, and outbound security policy.

### 4.2. An Error-Prone Example

```http
GET /v1/orders HTTP/1.1
Host: api.example.test
Connection: X-Debug-Hop
X-Debug-Hop: account=internal-only
Authorization: Bearer <sample-token>

```

You must not keep `x-debug-hop` just because H2 permits arbitrary lowercase names. That field was marked hop-specific by inbound `Connection`.

**Do not use real sample Authorization values in production logs/tests.** That field has its own credential scope and is not treated as "hop-by-hop" merely because it looks sensitive.

### 4.3. Connection Can List Multiple Lines / Mixed Case

```http
Connection: keep-alive, X-Hop-A
Connection: x-hop-b
X-Hop-A: value-a
x-hop-b: value-b
```

HTTP header field names are compared **case-insensitively** at the semantic level. A proxy must parse `Connection` values syntactically and remove both nominated fields; it must not merely search for the literal substring `"Connection: X-Hop-A"` case-sensitively.

**This is a security requirement, not just a cosmetic detail.**

## 5. List of Connection-Specific Fields That Generally Must Be Removed

When encoding an HTTP/2 or HTTP/3 message, the following fields **must not appear** as H1.x-style HTTP fields:

| Field | Why does it exist in H1.x? | Why is it not kept verbatim in H2/H3? |
| --- | --- | --- |
| `Connection` | Declares connection options and hop-only field names | H2/H3 have dedicated connection/stream management; field is prohibited |
| `Keep-Alive` | H1 keep-alive idle/limit informational extension | Not how H2/H3 connection lifetimes are controlled |
| `Proxy-Connection` | Non-standard header historically used by some clients/proxies | Not part of H2/H3 field semantics; prohibited |
| `Transfer-Encoding` | H1.x transfer coding/framing, notably `chunked` | H2/H3 frame DATA and stream endings; no chunked wire format |
| `Upgrade` | HTTP/1.1 protocol switching | H2/H3 use protocol negotiation / extended CONNECT appropriately |
| **Nominated fields** | Field names listed in inbound message's `Connection` | Meaningful only on inbound connection, not forwarded |
| `TE` other than `trailers` | H1 transfer-coding negotiation | H2/H3 allow only the request exception `te: trailers` |

**Do not mistakenly strip `Content-Encoding` or `Content-Type`** by confusing them with `Transfer-Encoding`; those belong to different layers.

### 5.1. Fields Not Prohibited Just Because Their Names Sound "Connection-Related"

For example, `Cache-Control` governs caching, `Alt-Svc` advertises an alternative service, `Forwarded` carries proxy metadata per rules, and `Traceparent`/`traceparent` supports distributed tracing where used. They are **not automatically connection-specific headers** like `Connection`. Still, scope, privacy, cache, and trust policies apply; do not blindly assume all such headers should be forwarded verbatim.

## 6. Why Is `Connection: keep-alive` Not Used to Enable H2/H3 Persistence?

Standard HTTP/1.1 is already **persistent by default** when framing is valid and there is no close request. `Connection: keep-alive` is historical/connection-specific, not a cross-version switch that "upgrades all HTTP versions".

### 6.1. HTTP/1.1: Reuse Over Time

```mermaid
sequenceDiagram
    participant C as H1 Client
    participant S as H1 Server

    C->>S: GET /products/42 (connection A)
    S-->>C: HTTP/1.1 200 + complete body
    Note over C,S: A can stay idle for reuse
    C->>S: GET /products/43 (connection A)
    S-->>C: HTTP/1.1 200 + complete body
```

### 6.2. HTTP/2: One Connection, Multiple Concurrent Streams

```mermaid
sequenceDiagram
    participant C as H2 Client
    participant S as H2 Server

    Note over C,S: One TLS/TCP connection, ALPN h2
    C->>S: Stream 1 HEADERS GET /products/42
    C->>S: Stream 3 HEADERS GET /products/43
    S-->>C: Stream 3 HEADERS :status=200 + DATA + END_STREAM
    S-->>C: Stream 1 HEADERS :status=200 + DATA + END_STREAM
```

HTTP/2 has:

- Stream IDs and stream states.
- `SETTINGS_MAX_CONCURRENT_STREAMS` capping concurrent streams.
- `WINDOW_UPDATE` for DATA flow control.
- `PING`/`GOAWAY` at connection level.
- TLS/TCP keepalive/idle policies **separate from** HTTP/1.x's `Keep-Alive` field.

This does not mean an H2 connection lives forever, nor does each H2 stream need a `Connection: keep-alive` header.

### 6.3. HTTP/3: QUIC Connection, Multiple Request Streams

HTTP/3 runs **QUIC/UDP with integrated TLS 1.3**. QUIC has:

- Client-initiated bidirectional request streams.
- `MAX_STREAMS` credits and `MAX_DATA`/`MAX_STREAM_DATA` flow control.
- QUIC idle timeouts, QUIC `PING`, and `CONNECTION_CLOSE`.
- Corresponding HTTP/3 `GOAWAY`/`SETTINGS`.

```mermaid
flowchart TB
    Q["One QUIC connection\nALPN h3"] --> A["Bidi request stream 0\nGET /products/42"]
    Q --> B["Bidi request stream 4\nGET /products/43"]
    Q --> C["H3 control/QPACK uni streams"]
```

**TCP `SO_KEEPALIVE` does not apply to QUIC/H3**; nor is the HTTP/1.1 `Keep-Alive` field used to replace QUIC idle timeouts.

## 7. `Transfer-Encoding: chunked`: H1 Message Delimiting, Not Content Compression

HTTP/1.1 can delimit message body length via **`Content-Length`**, **chunked transfer coding**, bodyless message rules, or connection closure per rules. The `chunked` mechanism belongs to **message framing on an H1.x byte stream**.

### 7.1. Chunked HTTP/1.1 Response

```http
HTTP/1.1 200 OK
Content-Type: text/plain
Transfer-Encoding: chunked

5
hello
6
 world
0

```

The snippet above simplifies line breaks visually; on the wire, chunked syntax requires spec-compliant **CRLF**, hexadecimal chunk sizes, and a terminating `0` chunk. The logical body is the string `hello world`.

### 7.2. Same Response Over HTTP/2

```text
HTTP/2 stream 1:

HEADERS:
  :status      200
  content-type text/plain

DATA:
  hello

DATA (END_STREAM):
   world
```

HTTP/2 uses **DATA frames** and does not put `Transfer-Encoding: chunked` in HEADERS. `END_STREAM` signals the end of the message on that stream; the **TCP connection can stay open** to serve other streams.

### 7.3. Same Response Over HTTP/3

```text
HTTP/3 QUIC request stream:

HEADERS:
  :status      200
  content-type text/plain

DATA:
  hello

DATA:
   world

QUIC stream FIN:
  response message ends
```

HTTP/3 likewise **does not use chunked transfer coding**. End of the HTTP message corresponds to **QUIC stream FIN**, not closing the entire QUIC connection.

### 7.4. Caution: Chunk Boundaries Are Not Application Records

Applications must not assume each H1 chunk, H2 DATA frame, or H3 DATA frame maps to **one JSON object**, **one socket read**, or **one business transaction**. Framing can split or coalesce data depending on the stack/network.

To stream multiple JSON records, use an explicit application format per contract (NDJSON, JSON-seq, SSE, gRPC messages, etc.) with its corresponding parser.

## 8. `Content-Encoding` Is Not Banned Just Because `Transfer-Encoding` Is Banned

The two fields have similar names yet distinct semantics:

| Field | Example | Meaning |
| --- | --- | --- |
| `Transfer-Encoding` | `chunked` | H1.x message transport coding/framing |
| `Content-Encoding` | `gzip`, `br` | Representation compressed/transformed per coding |
| `Content-Type` | `application/json` | Representation media type |
| `Content-Length` | `42` | Length of content octets per HTTP semantics when used |
| HPACK | H2 | Compresses HTTP header fields, not the body |
| QPACK | H3 | Compresses HTTP header fields, not the body |

H1 example:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Content-Encoding: gzip
Transfer-Encoding: chunked

<chunked bytes of gzip-compressed representation>
```

If a proxy translates to H2 **without decompressing or transforming the representation**, it can retain `content-encoding: gzip` and send the **gzip-compressed bytes** inside H2 DATA frames, while **removing `transfer-encoding: chunked`**, decoding chunked framing on the inbound hop, and serializing the message validly for H2.

If a proxy **decompresses or modifies the body**, it must adjust or remove `Content-Encoding`, `Content-Length`, `ETag`, `Content-Digest`, `Vary`, etc. **according to exact semantics**, rather than copying stale metadata that causes mismatches.

## 9. `Content-Length` in H2/H3: Allowed, But Must Stay Consistent

A misconception: "H2/H3 don't use chunked, so `Content-Length` is banned too."

**Incorrect.** `Content-Length` can still appear in H2/H3 (when valid), though HTTP/2/3 framing does not rely on it alone to determine stream boundaries. If sent, its value must **match the actual number of content octets** per protocol rules; a mismatch can cause the message to be considered malformed.

### 9.1. H1 Receiving Content-Length

```http
HTTP/1.1 200 OK
Content-Type: application/json
Content-Length: 9

{"id":42}
```

The body length in this example is 9 bytes in ASCII.

### 9.2. H2/H3 Equivalent

```text
H2 HEADERS:
  :status         200
  content-type    application/json
  content-length  9

H2 DATA (END_STREAM):
  {"id":42}

H3 HEADERS:
  :status         200
  content-type    application/json
  content-length  9

H3 DATA:
  {"id":42}
QUIC stream FIN
```

`content-length` is valid when matching the actual body. For `HEAD` responses and statuses with no response content (`1xx`, `204`, `304`), specific Content-Length rules still apply.

### 9.3. Simultaneous `Transfer-Encoding` and `Content-Length` in H1 Is a Red Flag

An H1 message carrying both `Transfer-Encoding` and `Content-Length` can cause ambiguity / differential parsing between frontend and backend if mishandled. **Do not arbitrarily pick one field and silently forward both**.

Systems should enforce standard validation/framing precedence and **reject or safely normalize** suspicious structures before forwarding, especially at H1↔H2/H3 boundaries to prevent request smuggling.

## 10. HTTP/1.1 `Upgrade` Must Not Be Copied Verbatim Into H2/H3

`Upgrade` is an HTTP/1.1 mechanism to propose switching protocols per rules, accompanied by `Connection: Upgrade` on H1 messages.

### 10.1. A Traditional WebSocket Upgrade Request

```http
GET /chat HTTP/1.1
Host: ws.example.test
Connection: Upgrade
Upgrade: websocket
Sec-WebSocket-Version: 13
Sec-WebSocket-Key: <valid-base64-value>

```

This is a **structural illustration**, not a ready-to-send handshake using a placeholder. Once accepted, classic WebSocket uses `101 Switching Protocols` in HTTP/1.1.

### 10.2. HTTP/2/3 Have Their Own Models

HTTP/2 and HTTP/3 must not use `Connection: Upgrade`/`Upgrade: websocket` like H1.1. WebSocket over HTTP/2/3, where supported, relies on **extended CONNECT** and protocol-specific negotiation (`:protocol=websocket` per supported mechanism), rather than copying HTTP/1.1 GET/101 headers verbatim.

To implement WebSocket properly over H2/H3, endpoint/client/proxy must support the corresponding protocol/tunnel mapping. **Do not naively replace `GET` with `CONNECT` via string substitution**; extended CONNECT has specific requirements for pseudo-headers, SETTINGS/capabilities, and lifecycle.

### 10.3. HTTP/2 Cleartext h2c via H1 Upgrade

A cleartext H1 request might contain:

```http
GET /v1/products/42 HTTP/1.1
Host: api.example.test
Connection: Upgrade, HTTP2-Settings
Upgrade: h2c
HTTP2-Settings: <valid-encoded-value>

```

That is a mechanism for upgrading **from cleartext H1** when both sides support it, not for placing `Upgrade: h2c` inside HTTP/2 HEADERS after already speaking H2.

**Normal HTTPS/TLS HTTP/2 negotiates via ALPN `h2`; HTTP/3 uses QUIC/TLS 1.3 ALPN `h3`**, never an HTTP/1.1 `Upgrade` header to convert TCP into QUIC.

## 11. `Proxy-Connection` Is Not a Replacement for Connection in HTTP/2

Some historical HTTP/1.x clients/proxies used:

```http
Proxy-Connection: keep-alive
```

This is **not a standard HTTP/2/3 connection-control field** and not a "keep gateway alive" shortcut. When translating H1→H2/H3, strip it rather than lowercasing and forwarding:

```text
Wrong in HTTP/2:
  proxy-connection: keep-alive

Right:
  Omit proxy-connection from H2 HEADERS.
  Manage H2 connection/pool via H2 stack/proxy config.
```

For outbound H1, a proxy applies its **own connection policy** for that hop; nor should it trust or copy `Proxy-Connection` from untrusted clients.

## 12. `TE: trailers` Is an Exception That Must Be Understood Precisely

**`TE` and `Transfer-Encoding` are two different fields.** H1.1 has `TE` to indicate which transfer codings/trailers a client is willing to accept. H2/H3 **forbid arbitrary `TE` values**; the key exception is the **request field `te: trailers`**, which may be sent with a value of **only `trailers`**.

### 12.1. Valid Examples Under the Exception

```text
HTTP/2 request field section:
  :method    GET
  :scheme    https
  :authority api.example.test
  :path      /v1/reports/42
  te         trailers
```

```text
HTTP/3 request field section:
  :method    GET
  :scheme    https
  :authority api.example.test
  :path      /v1/reports/42
  te         trailers
```

Points to remember:

- This is a **request-side exception**, not license to bring back `Connection`/`Keep-Alive` fields.
- Its value must be strictly **`trailers`**, never mixed with `gzip` or other transfer codings.
- `te: trailers` **does not create** trailing fields on its own. It merely indicates support for processing trailers per semantics.
- A proxy translating H1→H2/H3 may **emit a valid `te: trailers` request field when appropriate**, but must not unconditionally copy inbound `TE`/`Connection: TE`.

### 12.2. Invalid Examples When Translating to H2/H3

```text
Wrong:
  te: gzip

Wrong:
  te: trailers, gzip

Wrong:
  transfer-encoding: chunked

Wrong:
  connection: TE
```

### 12.3. The `Trailer` Field and Actual Trailing Fields

`Trailer` (the field name) announces fields expected to appear in the trailer section in certain messages/usages, yet it is **neither synonymous with `TE`** nor HTTP/2 `END_STREAM`.

In HTTP/2, trailers are sent via a **trailing HEADERS frame** (ending the stream per rules); in HTTP/3, trailers are a **trailing HEADERS frame on the request stream** prior to QUIC stream FIN. Do not send trailers by stuffing an H1 `0` chunk inside a DATA frame.

### 12.4. A Trailer Translation Example

HTTP/1.1 response (with simplified CRLFs):

```http
HTTP/1.1 200 OK
Transfer-Encoding: chunked
Trailer: X-Checksum
Content-Type: text/plain

5
hello
0
X-Checksum: abc123

```

Equivalent H2 response:

```text
HEADERS:
  :status      200
  content-type text/plain

DATA:
  hello

Trailing HEADERS (END_STREAM):
  x-checksum   abc123
```

Equivalent H3 response:

```text
HEADERS:
  :status      200
  content-type text/plain

DATA:
  hello

Trailing HEADERS:
  x-checksum   abc123

QUIC stream FIN
```

**Do not conclude H2/H3 ban trailers simply because they ban `Transfer-Encoding: chunked`.** They **permit trailers using their own framing**.


## 13. Pseudo-Headers and Field-Name Syntax: Not Copying Host and Prepending a Colon

HTTP/1.1 uses a **start line**:

```http
GET /v1/products/42?locale=vi HTTP/1.1
Host: api.example.test
Accept: application/json

```

HTTP/2 and HTTP/3 use **pseudo-header fields** in the request field section:

```text
:method     GET
:scheme     https
:authority  api.example.test
:path       /v1/products/42?locale=vi
accept      application/json
```

Pseudo-headers like `:method`, `:scheme`, `:authority`, `:path`, and `:status` have **special semantics and placement** in H2/H3. They are not ordinary HTTP/1.1 headers starting with `:` that you manually prepend into text messages.

### 13.1. Where Do Pseudo-Headers Appear?

- Normal H2/H3 requests: `:method`, `:scheme`, `:authority`, `:path` per applicable requirements.
- H2/H3 responses: `:status`.
- CONNECT has separate rules/pseudo-headers; **do not mechanically apply GET rules** to CONNECT.
- Trailers **must not contain pseudo-header fields**.
- Pseudo-headers must appear before regular fields in a field section, and undefined or misplaced pseudo-headers must not be present.
- An HTTP/1.1 start line must never be turned into a regular field `http-version: HTTP/1.1`.

### 13.2. `Host` vs. `:authority`

In HTTP/1.1, `Host` conveys target authority per rules. In H2/H3, `:authority` is the primary mechanism for request authority.

```text
Request target:
  https://api.example.test:8443/v1/products/42

HTTP/1.1:
  GET /v1/products/42 HTTP/1.1
  Host: api.example.test:8443

H2/H3:
  :method     GET
  :scheme     https
  :authority  api.example.test:8443
  :path       /v1/products/42
```

A proxy should determine the **effective target URI/authority** via parser and protocol rules; if both `Host` and `:authority` are received, handle them per specification and reject contradictions/inconsistencies instead of picking arbitrarily. Avoid creating split routing sources — e.g., edge routing on `:authority` while origin routes on `Host` due to proxy mis-forwarding.

### 13.3. Lowercase Field Names in H2/H3

HTTP/1.1 field names are **case-insensitive** semantically:

```http
Accept: application/json
aCcEpT-Language: vi
CONTENT-TYPE: application/json
```

In H2/H3, **regular field names must be encoded lowercase**:

```text
accept: application/json
accept-language: vi
content-type: application/json
```

Uppercase characters in field names within an H2/H3 field section can render the message **malformed**. Do not naively copy uppercase `Content-Type` from H1 directly into an H2 header block.

**Normalize only field names; do not blindly lowercase all field values.** Values such as `Authorization: Bearer ABCxyz`, `ETag: "AbC-7"`, `Location`, and embedded identifiers have their own rules and can be case-sensitive.

### 13.4. Multi-Line / Duplicate Field Values

A gateway must know which fields can be comma-joined and **which cannot be combined that way**. For instance, `Set-Cookie` must not be unconditionally collapsed into one comma-separated line like generic list headers.

HTTP/2 permits representing `Cookie` across multiple cookie field lines to aid compression; when translating back to H1, they may need proper joining with `"; "` per rules. This is **semantic normalization**, not raw byte copying.

## 14. Response Status and Reason Phrase Differ

HTTP/1.1 response:

```http
HTTP/1.1 304 Not Modified
ETag: "p42-v7"
Vary: Accept-Language

```

HTTP/2 or HTTP/3 field section:

```text
:status 304
etag "p42-v7"
vary Accept-Language
```

HTTP/2 and HTTP/3 **have no HTTP/1.x status line / reason phrase** in their wire format. A proxy can construct a status line when translating H2/H3→H1, but never forwards a regular field called `Reason-Phrase` to "preserve the status line".

Semantics such as **`304` having no content**, **`204` having no content**, **HEAD responses having no body**, `206` partial content, and `3xx Location` still apply.

### 14.1. HTTP Status Is Not a Protocol-Level Connection Event

- `200 OK`: response status; does not guarantee the H1 connection will be reused.
- `408 Request Timeout`: HTTP response if generated by a server; does not mean every TCP idle close is `408`.
- `421 Misdirected Request`: HTTP response regarding unsuitable target authority on a connection.
- `502 Bad Gateway` / `504 Gateway Timeout`: proxy-generated responses when upstream fails.
- HTTP/2 `GOAWAY` / `RST_STREAM`: **protocol frames**, not `5xx` statuses.
- QUIC `CONNECTION_CLOSE`: **transport event**, not an HTTP status.

## 15. Comparing One HTTP Response Across Three Versions

Assume the same resource:

```text
URL: https://api.example.test/v1/products/42
Method: GET
Client Accept: application/json
Representation: {"id":42}
ETag: "p42-v7"
```

### 15.1. HTTP/1.1 Response Using Content-Length

```http
HTTP/1.1 200 OK
Content-Type: application/json
Content-Length: 9
ETag: "p42-v7"
Cache-Control: public, max-age=60

{"id":42}
```

### 15.2. HTTP/2 Response on a Stream

```text
Stream 1 HEADERS:
  :status         200
  content-type    application/json
  content-length  9
  etag            "p42-v7"
  cache-control   public, max-age=60

Stream 1 DATA (END_STREAM):
  {"id":42}
```

### 15.3. HTTP/3 Response on a QUIC Request Stream

```text
Request stream HEADERS:
  :status         200
  content-type    application/json
  content-length  9
  etag            "p42-v7"
  cache-control   public, max-age=60

Request stream DATA:
  {"id":42}

Request stream FIN
```

In all three, the application reads the exact same `200`, JSON content type, ETag, and cache directives. **What differs** is H2/H3 framing and rules on connection-specific fields. If the original H1 response carried `Connection: close`, the H2/H3 proxy **does not forward that field**; it finishes the response on the stream, while the outbound connection maintains its own lifecycle.

## 16. HTTP/1.1 Request Bodies Through a Proxy: More Than Header Filtering

A POST request with a body:

```http
POST /v1/orders HTTP/1.1
Host: api.example.test
Content-Type: application/json
Transfer-Encoding: chunked

1A
{"productId":42,"count":1}
0

```

**Warning:** hex chunk sizes in real wire captures must match exact byte counts. Here the formatting is visual illustration; in real transmission, let the HTTP stack generate framing rather than hand-copying text. The goal is separating body content from H1 framing.

When the proxy translates H1→H2:

```text
H2 request stream:

HEADERS:
  :method       POST
  :scheme       https
  :authority    api.example.test
  :path         /v1/orders
  content-type  application/json

DATA (END_STREAM):
  {"productId":42,"count":1}
```

The proxy must **properly decode H1 message framing** and send the content bytes inside H2 DATA, never sending chunk-size lines as part of the JSON body.

### 16.1. When H1 Content-Length Is Used

If H1 provides a valid `Content-Length` and the proxy does not transform the representation, it can preserve the matching length in H2/H3. If the proxy transforms or re-streams a body whose length is not known upfront, H2/H3 **can omit Content-Length** and terminate the stream cleanly per protocol — never sending `Transfer-Encoding: chunked` instead.

### 16.2. H2/H3→H1: Sometimes New Framing Must Be Created

When upstream is H2/H3 and downstream is H1:

- Include content length if known with certainty and permitted.
- Or use `Transfer-Encoding: chunked` per HTTP/1.1 rules if streaming the response body.
- Or handle bodyless/close-delimited cases cleanly per spec.
- Never copy H2/H3 `END_STREAM`/QUIC FIN verbatim as HTTP/1.1 header text.

For example, a gateway might receive a streaming H2 response and emit an H1 response:

```http
HTTP/1.1 200 OK
Content-Type: text/plain
Transfer-Encoding: chunked

5
hello
0

```

Here **`Transfer-Encoding` is generated by the gateway for the outbound H1 hop**, not "inherited verbatim" from inbound H2.

### 16.3. Intentional Body Transformation

A proxy may compress/decompress/transform bodies per policy when respecting HTTP semantics. When doing so:

- `Content-Encoding` must reflect the actual representation.
- `Content-Length` must be accurate or omitted per rules.
- Validators such as `ETag` and digest metadata may need updating.
- `Vary` must reflect content negotiation affecting the representation.
- `Content-Type` must match the media type.
- Never mix H1 chunked framing with gzip body encoding.

## 17. Conceptual Algorithm for an H1→H2/H3 Gateway

**Protocol translation is a parse–validate–transform–serialize pipeline**, not a simple list of string replacements.

```mermaid
flowchart TD
    A["Receive H1 request bytes"] --> B["Parse request line, fields, body framing"]
    B --> C{"Valid H1 message, clear boundaries?"}
    C -->|"No"| R["Reject/close per policy; do not forward ambiguously"]
    C -->|"Yes"| D["Parse all Connection options"]
    D --> E["Drop Connection and all nominated fields"]
    E --> F["Drop other connection-specific fields"]
    F --> G["Handle TE; emit te: trailers only if valid/needed"]
    G --> H["Determine method/scheme/authority/path safely"]
    H --> I["Normalize regular field names to lowercase"]
    I --> J["Validate CL, body, trailers, authority, and header limits"]
    J --> K["Build H2/H3 pseudo-headers + DATA + stream ending"]
    K --> L["Receive response and translate back to frontend protocol"]
```

### 17.1. Concrete Action Table

| H1 inbound | H2/H3 outbound | Why |
| --- | --- | --- |
| `GET /p HTTP/1.1` | `:method GET`, `:path /p` | Method and target path belong in pseudo-headers |
| `Host: api.example.test` | `:authority api.example.test` per target URI | Avoid conflicting authorities |
| `Connection: keep-alive` | **Drop** | Connection-specific field prohibited |
| `Connection: X-Edge-Hop` | **Drop** `connection` and `x-edge-hop` | Nominated field belongs only to inbound hop |
| `Keep-Alive: timeout=5` | **Drop** | H1 connection lifecycle |
| `Proxy-Connection: keep-alive` | **Drop** | Non-standard connection-specific |
| `Transfer-Encoding: chunked` | **Drop**; decode chunks→DATA | H2/H3 framing differs |
| `TE: gzip` | **Do not forward to H2/H3** | Value disallowed in H2/H3 |
| `TE: trailers` | Can emit `te: trailers` **in requests** per rule | Exact exception |
| `Upgrade: h2c` | **Drop** | H1-specific protocol switch |
| `Accept: application/json` | `accept: application/json` | Preserve semantic value |
| `Content-Encoding: gzip` | `content-encoding: gzip` if body stays gzipped | Representation coding remains meaningful |
| `Cache-Control: no-store` | `cache-control: no-store` | HTTP caching semantics unchanged |
| `If-None-Match: "p42-v7"` | `if-none-match: "p42-v7"` | Conditional GET semantics unchanged |
| `Cookie` / `Authorization` | Per target origin/trust/credential policy | Security: never blindly drop or copy |

### 17.2. Illustrative Pseudocode (Not a Complete HTTP Parser)

```text
function convertHttp1ToHttp2(parsedMessage):
    assert validHttp1Framing(parsedMessage)
    assert unambiguousTargetAuthority(parsedMessage)

    hopNames = caseInsensitiveSet()
    for fieldValue in allValues(parsedMessage, "Connection"):
        hopNames += parseConnectionOptions(fieldValue)
    hopNames += {
        "connection",
        "keep-alive",
        "proxy-connection",
        "transfer-encoding",
        "upgrade"
    }

    outbound = emptyFieldSection()
    outbound.pseudo = derivePseudoHeadersFromValidatedTarget(parsedMessage)

    for field in parsedMessage.regularFields:
        if lowercase(field.name) in hopNames:
            continue

        if lowercase(field.name) == "te":
            # Emit TE: trailers on H2/H3 requests only when truly valid.
            continue

        outbound.add(lowercase(field.name), field.value)

    if requestSupportsAndNeedsTrailers(parsedMessage):
        outbound.add("te", "trailers")

    verifyContentLengthAndBodyConsistency(outbound, parsedMessage.body)
    verifyPseudoHeadersAndSecurityPolicy(outbound)
    sendH2HeadersDataTrailersAndEndStream(outbound, parsedMessage.body)
```

This is **not production code**: you cannot build a secure HTTP parser/proxy from this pseudocode alone. Numerous edge cases exist, including duplicate fields, invalid characters, CONNECT, informational responses, trailers, flow control, backpressure, partial content, content transformations, cancellation, and TLS/authority validation.

**In real systems, prefer well-tested, security-updated standard HTTP stacks/proxies**; use this pseudocode solely to understand the order of responsibilities.

## 18. Security: How Can `Connection` Nomination Be Abused?

An untrusted client might send:

```http
GET /admin HTTP/1.1
Host: api.example.test
Connection: Authorization
Authorization: Bearer <sample-token>

```

Under connection-options semantics, `Authorization` is **nominated hop-by-hop**, so a compliant proxy might strip it when forwarding. If one authorization layer sits at the edge and another at the origin, they could end up with **inconsistent authorization contexts**.

Do not treat nominated `Authorization` as a "harmless way to drop auth": requests like this need **strict gateway validation and policy**, especially across trust boundaries. If clients are not allowed to mark sensitive headers as hop-specific, the gateway can **reject** suspicious requests instead of silently altering message meaning.

### 18.1. Header Stripping Is Not Simply "Delete Connection and Move On"

Example:

```http
Connection: X-Gateway-Mode, Keep-Alive
X-Gateway-Mode: admin
Keep-Alive: timeout=10
```

If a proxy deletes only the literal fields `Connection` and `Keep-Alive` while keeping `X-Gateway-Mode`, it **leaks/passes hop-only metadata to the next hop**. If the backend mistakes `X-Gateway-Mode` for trusted routing/auth input, logic bypass becomes possible.

The right rule: parse nominated names and remove their corresponding fields; simultaneously **strip/overwrite trusted internal headers** at the outer boundary per policy.

### 18.2. Request Smuggling at H1↔H2/H3 Boundaries

Request smuggling commonly exploits **disagreement between two parsers over message boundaries**. For instance, an H1 request containing both `Content-Length` and `Transfer-Encoding` handled inconsistently causes frontend and backend to disagree on where the request body ends.

In H2→H1 conversion, if a proxy **both generates H1 `Transfer-Encoding: chunked` and retains a conflicting `Content-Length`**, or injects/retains invalid HTTP/1.1 connection-specific fields, upstream may parse the request differently.

**Defenses:**

1. Parse H1 framing strictly per RFC; reject malformed/ambiguous messages.
2. Never forward conflicting length/transfer metadata.
3. Forbid H2/H3 connection-specific fields.
4. Validate pseudo-headers and effective authority; prevent `Host`/`:authority` mismatches.
5. Never let untrusted newlines/control characters become HTTP/1.x header injection upon downgrade.
6. Cap header size/count, body size, streams, trailers, and request deadlines.
7. Do not join field lines in ways that break `Set-Cookie`/`Cookie` rules.
8. Isolate trusted proxy metadata from client-supplied values.
9. Test **both translation directions**, especially across different vendors for CDN, gateway, and app server.
10. Keep HTTP parsers/proxies/libraries patched; avoid homegrown split/string-replacement parsers.

This section is **defensive knowledge**. Do not send ambiguous payloads to external services without explicit testing authorization.

### 18.3. `Host` / `:authority` Mismatch: Routing Risk

If the edge routes by `:authority=api.example.test` while the H1 origin receives `Host: admin.internal.example.test` due to faulty proxy translation, the same request can hit a different virtual host or trigger cache poisoning / access-control issues.

Mitigation: resolve a valid target URI/authority at the boundary, distrust conflicting values, and avoid accidentally forwarding differing authorities per hop.

### 18.4. Hop-by-Hop Fields Are Not a Data Security Mechanism

Presence of `Connection` does not replace TLS, auth, or encryption. A proxy might log sensitive headers before stripping them; an application might inject internal metadata onto outbound hops. Enforce logging controls, RBAC, and trust boundaries beyond protocol normalization.

## 19. Why Do Gateways Fail When Receiving Prohibited Fields in H2/H3?

An HTTP/2/3 peer receiving a request with connection-specific fields can treat the message as **malformed** and apply protocol error / stream handling per spec and implementation.

### 19.1. Not Always One Fixed HTTP Status Code

Possible outcomes include:

- Client library **refuses to build the request** before sending.
- Gateway/parser **rejects the malformed request** and returns HTTP `400` if a response can be sent.
- HTTP/2 stream resets with `RST_STREAM` (e.g., protocol error depending on case/stack).
- HTTP/3 request stream resets or connection closes with a protocol error.
- Proxy generates `502` when upstream returns malformed responses or protocol translation fails.
- Logs record `PROTOCOL_ERROR` / `HTTP_MESSAGE_ERROR` with no HTTP status ever reaching the application.

Do not assume "a `Connection` header in HTTP/2 always produces status 400" or "always HTTP 500". Distinguish **HTTP responses** from **transport/protocol-level signals**.

### 19.2. A Case-Sensitive HTTP Field Parser Is a Bug

HTTP/1.x field names are case-insensitive, while H2/H3 field names must be lowercase. A custom bridge filtering only literal `Connection` while missing `connection`/`CONNECTION` is broken. An H2 client emitting uppercase field names also produces malformed messages.

### 19.3. Malformed Messages May Never Reach Business Controllers

If the H2 parser rejects a field set prior to routing, the Spring controller will **have no request log**. Check gateway/h2 connection logs rather than modifying the `@GetMapping` handler method.

## 20. Gateway / Version Translation Testing Strategy

A test suite in an **environment you control** should cover these cases:

| Case | H1 input | Expected H2/H3 |
| --- | --- | --- |
| Normal persistence | No `Connection` | Message translated validly; outbound stack manages reuse |
| Close option | `Connection: close` | No `connection` field; affects inbound hop only |
| Keep-Alive extension | `Keep-Alive: timeout=5` | No `keep-alive` field |
| Legacy proxy | `Proxy-Connection: keep-alive` | No `proxy-connection` field |
| Nominated field | `Connection: X-Hop` and `X-Hop: v` | Neither appears |
| Mixed-case nomination | `Connection: x-HOP` and `X-Hop: v` | Stripped case-insensitively |
| Chunked framing | `Transfer-Encoding: chunked` | Decoded properly → DATA, no `transfer-encoding` |
| Content compression | `Content-Encoding: gzip` | Preserved if still gzipped; not confused with Transfer-Encoding |
| TE exception | `TE: trailers` | Can emit `te: trailers` on valid requests |
| Invalid TE | `TE: gzip` | No `te: gzip` present |
| H1 Upgrade | `Upgrade: h2c` | Never copy Upgrade/HTTP2-Settings verbatim into H2 |
| Redirect | `Location` on `3xx` response | Preserve Location semantics; no connection option attached |
| Caching | `ETag`/`Cache-Control`/`Vary` | Preserve HTTP cache semantics |
| Authority | Valid `Host` | `:authority` matches target |
| Malformed authority | Host/:authority contradiction | Reject/normalize per strict protocol/security rules |
| Body length mismatch | Conflicting CL/framing | Reject; never emit smuggling-prone outbound message |
| Trailers | H1 trailing fields | H2/H3 trailing HEADERS + stream ending |
| Forbidden H2 response header | `connection: close` returned from upstream | Treat malformed response per protocol, do not forward downstream |

### 20.1. Use Lab Protocol Parsers/Traces to Observe

Standard HTTP tools may **prevent** you from deliberately sending prohibited headers on H2/H3; that is a healthy protective feature of clients. For negative testing, use an authorized parser/test harness inside an isolated environment, never against third-party services.

### 20.2. Compare Content, Not Only HTTP Status

A gateway can return status `200` yet **drop cache fields or truncate the body** during translation. Verify:

- Request method/target URI are correct.
- Auth/credential scope was not altered.
- Only appropriate end-to-end fields were retained.
- Body bytes/content encoding match.
- Message is complete and trailers are intact.
- `Content-Length` and frame lengths are consistent when declared.
- Cache `ETag`/`Vary` and redirects remain intact.
- Zero forbidden connection-specific fields appear on H2/H3 hops.
- HTTP/1.1 hops synthesize valid connection/framing fields when needed.

## 21. HTTP/2/3 Header Compression Is Not Shared Across Hops

HTTP/2 uses **HPACK** and HTTP/3 uses **QPACK** to compress field sections. A proxy terminating H2 and opening H3 **cannot copy raw HPACK bytes into H3**.

```mermaid
flowchart LR
    H1["H1 text fields"] --> PARSE["Parse/validate HTTP semantics"]
    H2["H2 HPACK field block"] --> DEC["HPACK decode"]
    H3["H3 QPACK field block"] --> DEQ["QPACK decode"]
    DEC --> PARSE
    DEQ --> PARSE
    PARSE --> SAFE["Canonical semantic field model\n+ hop filtering"]
    SAFE --> E2["Encode H2 via HPACK"]
    SAFE --> E3["Encode H3 via QPACK"]
    SAFE --> E1["Serialize H1 text fields/framing"]
```

- HPACK/QPACK dynamic tables are **per-connection compression state**, not HTTP response caches.
- Header size limits / compression blocking can cause protocol errors; `Connection: keep-alive` will not fix them.
- `Content-Encoding: gzip`/`br` is body representation coding, not HPACK/QPACK.
- When translating H1→H2/H3, field names must be lowercased per protocol, and prohibited fields must be removed **before encoding**.

### 21.1. QPACK Blocked Field Sections Differ from Connection Keep-Alive

HTTP/3 may have to wait for QPACK dynamic entries to decode a field section. That is a **header compression dependency/limits** issue, not a signal to resend a `Keep-Alive` field. Diagnose the right layer before tweaking timeouts or flow control.

## 22. Special Note: CONNECT, Tunnels, and Extended CONNECT

### 22.1. Classic HTTP CONNECT

HTTP `CONNECT` requests establishing a tunnel to a target authority per semantics and protocol-specific rules. A successful H1 CONNECT changes byte semantics after the response because the connection enters **tunnel mode**.

When moving to H2/H3, CONNECT uses stream tunneling / pseudo-headers per rules rather than naive copying:

```http
CONNECT example.test:443 HTTP/1.1
Host: example.test:443

```

into regular fields:

```text
Wrong:
  method: CONNECT
  host: example.test:443
  connection: keep-alive
```

H2/H3 `CONNECT` and extended CONNECT have requirements distinct from ordinary `GET` requests; `:authority` is essential and `:scheme`/`:path` follow special rules depending on CONNECT form. **Use an HTTP stack with compliant support**, rather than reconstructing tunnels using a GET parser.

### 22.2. WebSocket over H2/H3

When both endpoints support WebSocket over H2/H3 via extension, establishment uses **extended CONNECT** rather than sending `Upgrade: websocket` verbatim. Proxies must map handshake semantics, lifecycle, and frame tunneling accordingly. An implementation supporting only WebSocket over H1 will not automatically support H2/H3 merely by renaming headers.

### 22.3. When Is It TCP/TLS Pass-Through?

If an L4 proxy **does not terminate HTTP** and only forwards encrypted TCP bytes, it has no simple visibility or means to edit H1 headers inside TLS. This lesson's hop-by-hop filtering rules apply when an **L7 intermediary parses and forwards HTTP messages**. Distinguish L4 pass-through from L7 gateways to know which component is responsible for sanitizing fields.

## 23. Body Streaming, Backpressure, and Stream Completion

Removing `Transfer-Encoding: chunked` during H1→H2/H3 translation **does not require buffering the entire body in RAM**. A good gateway streams decoded content into H2/H3 DATA frames with **bounded buffering/backpressure**.

### 23.1. When Downstream Is Slow

```mermaid
sequenceDiagram
    participant C as Client H1
    participant G as Gateway H1-to-H2
    participant O as Origin H2

    C->>G: POST /upload chunked body
    G->>O: H2 HEADERS + DATA streaming
    Note over O: Small flow-control window / slow processing
    O-->>G: WINDOW_UPDATE as data is consumed
    Note over G: Pause/throttle reading H1 when buffer hits policy cap
    G->>O: Resume DATA when credit arrives
    O-->>G: H2 :status=201 + END_STREAM
    G-->>C: H1 201 + response framing
```

Note: this diagram omits full duplex interleaving, early responses before request body completion, and abort handling. The key point is that **framing translation and backpressure are distinct responsibilities**; both must be right.

### 23.2. Stream End Differs from TCP/QUIC Connection Close

- A chunked H1 response has a terminating `0` chunk; the socket can remain open for reuse.
- An H2 response sends DATA/HEADERS with `END_STREAM`; the H2 connection can continue serving other streams.
- An H3 response completes at QUIC request stream FIN; the QUIC connection can stay open.
- `Content-Length` (if present) must match the actual body per rules.
- Receiving `:status=200` before body FIN/END_STREAM **does not by itself guarantee transfer completion**.

## 24. HTTP Cache, Vary, and 304 Keep Their Existing Meanings

When a gateway translates H1→H2/H3, `Cache-Control`, `ETag`, `Vary`, and `If-None-Match` remain **HTTP caching semantics**, not H1 connection-specific fields.

### 24.1. Conditional GET

```http
GET /v1/products/42 HTTP/1.1
Host: api.example.test
If-None-Match: "p42-v7"
Accept-Language: vi

```

An H2/H3 gateway can translate this into:

```text
:method          GET
:scheme          https
:authority       api.example.test
:path            /v1/products/42
if-none-match    "p42-v7"
accept-language  vi
```

If unchanged, the origin responds:

```text
:status 304
etag "p42-v7"
vary Accept-Language
```

`304 Not Modified` carries no response body; a cache holding a valid stored representation can reuse it. **Never strip `ETag` just because H2 lacks `Connection`.**

### 24.2. A Cache HIT May Generate No Upstream HTTP Request

```mermaid
sequenceDiagram
    participant B as Browser H3
    participant E as CDN Cache
    participant O as Java Origin H1

    B->>E: H3 GET /products/42
    Note over E: Fresh cache HIT
    E-->>B: H3 :status=200 + DATA
    Note over O: No origin request this turn
```

There is no edge→origin hop on this HIT to attach connection-related fields to. DevTools Protocol can still show frontend h3 when reaching the CDN; browser memory cache HITs may **issue no new network request at all**.

### 24.3. Content Negotiation and Vary

If the server returns PDF for `Accept: application/pdf` and JSON for `Accept: application/json`, caches must separate variants per matching `Vary`.

`Vary: Accept` expresses representation semantics; H1/H2/H3 do not erase content negotiation. The field remains validly encoded across H2/H3 when needed. `Content-Encoding: gzip`/`br` must also match the body and `Vary: Accept-Encoding` when representations differ by coding.

## 25. Redirects and Credentials Are Unrelated to the Connection Header

An HTTP redirect:

```http
HTTP/1.1 308 Permanent Redirect
Location: https://files.example.test/download/42
Content-Length: 0

```

can be translated to an H2/H3 response field section:

```text
:status        308
location       https://files.example.test/download/42
content-length 0
```

A client following the redirect constructs a **new HTTP request** to `Location`. For `307`/`308`, method/body are preserved when automatically followed per semantics; `303` typically switches to GET except HEAD. When switching origins, the client must enforce credential/cookie/Authorization forwarding policy.

**Do not use `Connection: Upgrade` or `Keep-Alive: timeout` to represent redirects.** `Alt-Svc` advertises an alternative service for the same origin per rules; it is **not an HTTP `3xx` redirect**.


## 26. Java 17 HttpClient: Selecting H2, Observing Version, Never Manually Adding Connection Headers

`java.net.http.HttpClient` in JDK 17 supports HTTP/1.1 and HTTP/2. The standard JDK 17 API **does not include HTTP/3**; using H3 requires a separate implementation/library/edge supporting QUIC.

### 26.1. Complete Example: Valid Request, Comparing Version and Semantics

```java
import java.io.IOException;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;

public final class HttpVersionAndFieldsDemo {
    public static void main(String[] args)
            throws IOException, InterruptedException {

        HttpClient client = HttpClient.newBuilder()
            .version(HttpClient.Version.HTTP_2)
            .connectTimeout(Duration.ofSeconds(3))
            .followRedirects(HttpClient.Redirect.NEVER)
            .build();

        HttpRequest request = HttpRequest.newBuilder()
            .uri(URI.create(
                "https://api.example.test/v1/products/42?locale=vi"))
            .timeout(Duration.ofSeconds(6))
            .header("Accept", "application/json")
            .header("Accept-Language", "vi")
            .GET()
            .build();

        HttpResponse<String> response = client.send(
            request,
            HttpResponse.BodyHandlers.ofString()
        );

        System.out.println("Preferred = HTTP_2");
        System.out.println("Actual version = " + response.version());
        System.out.println("HTTP status = " + response.statusCode());
        System.out.println("Content-Type = " +
            response.headers().firstValue("Content-Type")
                .orElse("(absent)"));
        System.out.println("ETag = " +
            response.headers().firstValue("ETag")
                .orElse("(absent)"));
        System.out.println("Alt-Svc = " +
            response.headers().firstValue("Alt-Svc")
                .orElse("(not advertised)"));
    }
}
```

This snippet:

- Uses standard public Java 17 APIs.
- Does not try to add `Connection: keep-alive`, `Transfer-Encoding: chunked`, or `Upgrade` via the request builder.
- Treats `Version.HTTP_2` as a **preference**, not a guarantee that the actual version is always H2; `response.version()` shows the Java client transfer's actual version.
- Does not infer JSON body, caching, or status from the preferred version.
- Uses `Redirect.NEVER` to preserve any `3xx` response so `Location` can be inspected directly.
- Uses `BodyHandlers.ofString()` for small JSON; large bodies require streaming/file handlers with proper resource release.
- Uses `api.example.test` as an **illustrative hostname**, with no guarantee a server exists; substitute a real authorized test endpoint.

### 26.2. Avoid Manually Adding Prohibited Fields

Wrong idea:

```java
// Not how to enable H2 persistence; libraries may block restricted fields.
HttpRequest.newBuilder()
    .uri(URI.create("https://api.example.test/v1/products/42"))
    .header("Connection", "keep-alive")
    .GET();
```

Many HTTP client implementations actively prevent applications from setting restricted fields or manage them internally when picking the protocol. **Never bypass safeguards via internal properties/reflection** to force forbidden connection-specific fields into H2/H3.

**The HTTP client is responsible for serializing requests per protocol; developers control HTTP semantics, not raw connection header hacks.**

### 26.3. Do Not Confuse "No Connection Header Sent" with "No Connection Exists"

`HttpClient.sendAsync` can multiplex H2 requests over one TCP/TLS connection; the Java connection pool still has lifecycle/idle policies. Omitting a regular `Connection` field does not mean TCP/TLS connections aren't held or reused.

## 27. Java Illustration: Stripping Nominated Fields on Already-Parsed Data

The following code serves solely to **illustrate field-name rules**. Input is assumed to be **field names/values already validated by a trusted HTTP/1.1 parser**; it **does not** handle raw HTTP bytes, folded lines, duplicate lengths, invalid tokens, request smuggling, or pseudo-headers. **Do not use this snippet as a production reverse proxy.**

```java
import java.util.ArrayList;
import java.util.HashSet;
import java.util.List;
import java.util.Locale;
import java.util.Set;

public final class HopByHopFieldPolicyDemo {
    record Field(String name, String value) {}

    private static String key(String name) {
        return name.toLowerCase(Locale.ROOT);
    }

    static List<Field> stripHopFields(
            List<Field> alreadyParsedAndValidatedFields) {

        Set<String> remove = new HashSet<>(Set.of(
            "connection",
            "keep-alive",
            "proxy-connection",
            "transfer-encoding",
            "upgrade",
            "te"
        ));

        // Simulate reading Connection options on inbound H1.
        for (Field f : alreadyParsedAndValidatedFields) {
            if (key(f.name()).equals("connection")) {
                for (String token : f.value().split(",")) {
                    remove.add(key(token.trim()));
                }
            }
        }

        List<Field> outbound = new ArrayList<>();
        for (Field f : alreadyParsedAndValidatedFields) {
            String name = key(f.name());
            if (!remove.contains(name)) {
                outbound.add(new Field(name, f.value()));
            }
        }

        // TE: trailers (if desired and valid) must be generated separately
        // per target H2/H3 request rules.
        return outbound;
    }

    public static void main(String[] args) {
        List<Field> inbound = List.of(
            new Field("Connection", "keep-alive, X-Edge-Hop"),
            new Field("Keep-Alive", "timeout=5"),
            new Field("X-Edge-Hop", "only-this-hop"),
            new Field("Accept", "application/json"),
            new Field("ETag", "\"p42-v7\"")
        );

        for (Field f : stripHopFields(inbound)) {
            System.out.println(f.name() + ": " + f.value());
        }
    }
}
```

In this example, output retains `accept` and `etag` (with values unchanged), while removing `connection`/`keep-alive`/`x-edge-hop`.

**Very important limitations:**

1. `String.split(",")` only illustrates a `Connection` option list after parsing/validation; a real proxy must implement full HTTP field parsing and combination rules.
2. This code does not verify token grammar, CRLFs, Content-Length/Transfer-Encoding conflicts, Host/:authority, or framing.
3. The code deliberately drops `te` to avoid emitting invalid H2/H3 values; the **`te: trailers` exception must be decided and generated explicitly** when valid.
4. The code does not build H2/H3 pseudo-headers, transmit DATA/streams, or handle CONNECT/trailers.
5. An inbound H1 field nominated by `Connection` might be a sensitive field; production may need to **reject** it rather than silently strip it under a naive policy.
6. `ETag` in the demo request is just an illustrative name/value field, not implying a regular GET sends `ETag` on its own; the standard conditional GET validator is `If-None-Match`.

### 27.1. Corrected Conceptual Workflow for Production

A real proxy needs to:

1. Use an up-to-date HTTP parser/framework.
2. Validate request target, Host, and authority with allowlisted routes/origins.
3. Enforce strict field-name/token validation and duplicate-field semantics.
4. Handle H1 framing accurately, rejecting ambiguous requests.
5. Strip hop-specific fields, including Connection-nominated names.
6. Generate pseudo-headers, lowercase field names, and encode H2/H3 via the library.
7. Handle the `TE: trailers` request-side exception properly.
8. Stream bodies and trailers with bounded buffering/backpressure.
9. Enforce auth, privacy, cache, redirect, and retry rules.
10. Observe per-hop protocols/logs and log rejected messages with redaction.

## 28. Origin-Side Java Proxy Example: getProtocol Does Not Reveal the Browser's Protocol

A Spring MVC controller behind a reverse proxy may see HTTP/1.1 even though the browser used HTTP/3.

```java
import jakarta.servlet.http.HttpServletRequest;
import java.util.Map;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
class OriginHttpProtocolDiagnostics {
    @GetMapping("/internal/diag/http")
    Map<String, String> diagnostic(HttpServletRequest request) {
        return Map.of(
            "inboundProtocol", request.getProtocol(),
            "schemeHere", request.getScheme()
        );
    }
}
```

**Enable diagnostic endpoints only with access control**, as they can expose topology. Note:

- `request.getProtocol()` is the **inbound version at the Servlet container**, not the browser→CDN version.
- `request.getScheme()` reflects the connector or trusted forwarded metadata if configured; it does not prove browser ALPN `h3`.
- An H3→H2→H1 proxy chain does not carry an H1 `Connection` header over H3; it re-serializes at every hop.
- `Forwarded`/`X-Forwarded-Proto` can be spoofed by clients if the gateway fails to strip/overwrite them per trust policy.

## 29. curl: Comparing H1.1, H2, H3, and Actual Headers

### 29.1. Check the Binary

```bash
curl --version
```

Make sure the build includes **HTTP2** and, if testing h3, **HTTP3/QUIC**. An `--http3-only unsupported` error from the binary does not prove the server lacks H3.

### 29.2. Observe One Request Across Versions

```bash
# api.example.test is an illustrative hostname; replace with a real lab endpoint.
curl --verbose --http1.1 \
  'https://api.example.test/v1/products/42'

curl --verbose --http2 \
  'https://api.example.test/v1/products/42'

# Only when curl supports HTTP3/QUIC:
curl --verbose --http3-only \
  'https://api.example.test/v1/products/42'
```

Inspect the **actual version**, not just the flag:

```bash
curl --silent --show-error --output /dev/null \
  --write-out 'status=%{http_code} version=%{http_version}\n' \
  --http2 \
  'https://api.example.test/v1/products/42'
```

`%{http_version}` describes the **curl→network endpoint transfer**, not the entire CDN→gateway→origin chain.

### 29.3. Test `Connection: close` Only on an H1 Lab

```bash
curl --verbose --http1.1 \
  -H 'Connection: close' \
  'http://127.0.0.1:8080/health'
```

This is an HTTP/1.x connection option. It is **not** TCP `SO_KEEPALIVE` and **not** a way to request H2/H3 GOAWAY.

### 29.4. Do Not Try Sending Malformed H2/H3 Requests to Production

For example:

```bash
# Should not be used as a test against servers outside your control:
curl --http2 -H 'Connection: keep-alive' \
  'https://api.example.test/v1/products/42'
```

Certain curl/TLS/HTTP stacks reject, strip, or handle prohibited fields differently; never infer what actually went onto the H2 wire solely from `-H` flags. If negative testing is needed, use an **authorized lab**, inspect decoder logs, and verify the exact protocol. **Bypassing header validation is discouraged.**

### 29.5. Inspect Request/Response Headers in DevTools

In browser DevTools Network:

1. Enable the Protocol/Version column to see `http/1.1`/`h2`/`h3`.
2. Inspect response status, headers, body, timing, and cache source.
3. Read `Alt-Svc` as an advertised alternative, **not the actual version**.
4. Inspect `Location` on redirects and `ETag`/`Cache-Control` on revalidation.
5. Cross-check CDN/gateway logs for upstream protocols and header normalization.
6. If a response comes from local cache / Service Worker, there may be no new network request.

DevTools displays headers in human-readable format, **not raw HPACK/QPACK bytes**. Never take UI capitalization as evidence of whether wire field lines were uppercase or lowercase.

### 29.6. H2/H3 Tools May Block Manually Setting Connection-Specific Headers

That is proper client-stack behavior, protecting applications from emitting malformed requests. When business logic needs to adjust connection reuse/lifetimes, use **client/server connection managers, HTTP/2 SETTINGS/GOAWAY, QUIC transport options, and timeout policies** instead of forcing regular headers.

## 30. Gateway Observability: Per-Hop, Per-Protocol, Per-Request

A conceptual log structure:

```text
trace_id: 1a2b... (abbreviated)

edge:
  inbound_http_version: HTTP/3
  inbound_alpn: h3
  inbound_transport: QUIC/UDP
  cache_status: MISS
  upstream_http_version: HTTP/2
  forwarded_connection_fields: none

gateway:
  inbound_http_version: HTTP/2
  inbound_alpn: h2
  outbound_http_version: HTTP/1.1
  outbound_connection_option: keep-alive (if used)
  outbound_framing: Content-Length

origin:
  inbound_http_version: HTTP/1.1
  route: GET /v1/products/42
  response_status: 200
```

These field names are **suggested log schemas**, not standard Nginx/Envoy/Apache/Spring config variables.

### 30.1. When Logs Say HTTP/2 Yet Show the Word "Connection"

There are at least four possibilities:

1. "connection" is a **log metric/event name**, not an HTTP field.
2. The proxy log records **inbound H1 headers** while downstream H2 was already normalized.
3. Middleware pretty-printing reconstructs a header list from an internal model rather than raw H2 field sections.
4. Client/proxy genuinely emitted a **malformed H2 field** — inspect H2 decoder/trace logs to confirm.

Do not conclude an H2 violation solely because the string `connection` appears somewhere in a log line.

### 30.2. When No Origin Request Exists

- A CDN cache HIT can bypass upstream completely.
- An H2/H3 parser may reject malformed headers before business routing.
- A pool acquire/connect failure may prevent the request from reaching origin.
- A redirect may send it to a different origin.
- Gateway WAF/auth may block it and synthesize a status.

If origin has no log of the request, check the **frontend edge/gateway** and see what HTTP status, if any, was actually emitted.

### 30.3. Useful Metrics

| Group | What to measure |
| --- | --- |
| HTTP version | Inbound/outbound per hop, negotiated ALPN |
| Protocol errors | H2 malformed fields, RST_STREAM, GOAWAY; H3 stream/connection errors |
| Header sanitation | Stripped field count, Connection-nominated token counts, rejections |
| Security | Host/:authority mismatches, CL/TE ambiguities, invalid field names |
| Framing | Expected/received body bytes, truncated transfers, trailer counts |
| Performance | Header parsing, HPACK/QPACK overhead, flow stalls, p95/p99 |
| Cache/redirect | HIT/MISS, ETag/304, Location chains |
| Reliability | Gateway 400/421/502/504, retries, idempotency-key outcomes |
| Capacity | Active connections/streams, stream credits, queue wait |
| Privacy | Redaction of Authorization/Cookie/query/tracing |

**Never log raw Authorization/cookies or PII-bearing request bodies** just to debug a routine protocol error.

## 31. Common Mistakes When Learning or Writing Gateways

- **"HTTP/2 has no connections."** False. It uses TCP/TLS connections, just without the H1 `Connection` field.
- **"HTTP/3 is connectionless because it runs over UDP."** False. QUIC is a connection-oriented transport over UDP.
- **"HTTP/1.1 needs `Connection: keep-alive` for reuse."** False; H1.1 is persistent by default when appropriate.
- **"In H2 you just lowercase `Connection` to `connection`."** False; the field is forbidden.
- **"Just delete `Connection` and keep every other field."** False; **nominated fields** and other connection-specific fields must also be removed.
- **"`Connection: X-Hop` is unrelated to the `X-Hop` field."** False; it designates `X-Hop` as hop-only.
- **"H1 field names are case-sensitive."** False; field names are case-insensitive.
- **"H2/H3 permit uppercase header field names like H1."** False.
- **"Authorization/ETag values should be lowercased along with field names."** False.
- **"`Keep-Alive: timeout=30` forces H3 QUIC to hold the connection for 30 seconds."** False.
- **"`Proxy-Connection` is the standard replacement for `Connection` in H2."** False.
- **"H2 has `Transfer-Encoding: chunked` because it also sends DATA."** False.
- **"Chunk boundaries equal JSON records."** False.
- **"`Content-Encoding: gzip` is banned just like `Transfer-Encoding`."** False.
- **"`Content-Length` is always banned in H2/H3."** False.
- **"A `Content-Length` vs. DATA byte mismatch doesn't matter once the stream ends."** False; the message can be malformed.
- **"An H2 stream ends when the TCP connection closes."** False; `END_STREAM` signals stream completion.
- **"An H3 request ends with an H1 `0` chunk."** False; QUIC stream FIN ends it.
- **"H2/H3 ban trailers because they ban chunked."** False; trailing HEADERS still exist.
- **"`TE: gzip` is valid in H2 because HTTP/1.1 allows TE."** False.
- **"The `te: trailers` exception allows all `TE` values."** False.
- **"`te: trailers` automatically sends trailing headers."** False; it only signals support.
- **"`Trailer`, `TE`, and `Transfer-Encoding` are the same field."** False.
- **"HTTP/2 sends the raw GET line/Host and just adds pseudo-headers."** False.
- **"If Host and :authority differ, the proxy can pick either arbitrarily."** False; strict consistency is required.
- **"`:status=200` is an H1 response status line."** False.
- **"`Upgrade: h2c` inside H2 HEADERS enables h2."** False.
- **"Sending `Upgrade: websocket` verbatim is WebSocket over H3."** False.
- **"Simply changing GET→CONNECT suffices for extended CONNECT."** False.
- **"H2/H3 use TCP keepalive headers."** False; HTTP/3 has no TCP, and H2 manages connections separately.
- **"`GOAWAY` is HTTP `503`."** False; it is a protocol control signal.
- **"HPACK and QPACK compress JSON response bodies."** False; they compress header fields.
- **"Raw HPACK bytes can be copied straight into QPACK."** False; different codecs and state.
- **"Alt-Svc is a Connection header."** False; it advertises an alternative service.
- **"`Cache-Control: max-age` is a keepalive timeout."** False.
- **"`304` has a body requiring chunked framing."** False; 304 has no response content.
- **"Malformed H2 always returns HTTP 400."** Not mandatory; it can be a stream/connection error.
- **"A compliant proxy just replaces header strings."** False; it must parse/frame/validate/encode.
- **"Origin having no request log proves a controller bug."** False; the request could be blocked before reaching origin.
- **"Having HTTP 200 headers means the body is complete."** False.
- **"After an H2→H1 translation error, retrying POST is safe."** False; side effects may already have committed.

## 32. 15-Step Diagnostic Playbook

1. **Identify the actual protocol** of the failing hop: H1, H2, or H3; never rely only on an `https` URL.
2. **Draw the topology**: browser→CDN→gateway→origin, L4 pass-through vs. L7 termination.
3. **Collect request/response status** and verify whether a real HTTP response exists.
4. **Inspect inbound H1 raw/framing (if authorized)**: `Connection`, nominated names, `Keep-Alive`, `Transfer-Encoding`, `TE`, `Upgrade`.
5. **Confirm outbound H2/H3 field set** from decoder/traces: no forbidden fields, lowercase names, valid pseudo-headers.
6. **Check the exception**: if `te` appears, its value must be strictly `trailers` and on a valid request.
7. **Check body framing**: CL, chunked decoding, DATA frames, END_STREAM/FIN.
8. **Check trailers**: trailing HEADERS, pseudo-header prohibition, end-of-message.
9. **Check authority**: consistency across Host/:authority/target URL; no routing ambiguity.
10. **Check header normalization**: duplicate fields, Cookie/Set-Cookie rules, and case-sensitive values.
11. **Check CONNECT/Upgrade**: is an actually supported protocol transition/tunnel being used?
12. **Check cache/redirect/content negotiation**: are ETag/304/Vary/Location/Accept preserved properly?
13. **Distinguish protocol errors from HTTP errors**: RST_STREAM/QUIC close vs. `400`/`502`.
14. **Verify whether the request reached the origin**, especially before retrying POST/PUT/PATCH.
15. **Retest in a controlled lab**, measuring status, body integrity, per-hop protocols, and rejected malformed cases; never fix issues by forwarding extra Connection headers.

### 32.1. Decision Tree

```mermaid
flowchart TD
    A["H1↔H2/H3 request fails or header lost"] --> B{"L7 protocol translation present?"}
    B -->|"No, L4 pass-through"| L["Inspect endpoints' TLS/ALPN and HTTP parsers directly"]
    B -->|"Yes"| C{"Outbound H2/H3 contains connection-specific fields?"}
    C -->|"Yes"| D["Malformed field: fix stripping/normalization"]
    C -->|"No"| E{"Pseudo-headers, authority, and casing valid?"}
    E -->|"No"| F["Fix target/field mapping"]
    E -->|"Yes"| G{"Body framing, length, trailers match?"}
    G -->|"No"| H["Fix H1 chunked/CL↔DATA/END_STREAM/FIN"]
    G -->|"Yes"| I["Investigate stream resets, TLS/QUIC, cache/redirect, auth, origin"]
    D --> J["Retest with per-hop logging"]
    F --> J
    H --> J
    I --> J
```

## 33. Self-Check Exercises

**Scenario A.** An HTTP/1.1 client does not send `Connection: keep-alive`, yet the response body is properly framed. Can the connection be reused?

**Scenario B.** A proxy receives `Connection: keep-alive, X-Hop` and `X-Hop: test`. When forwarding over H2, which fields must be dropped?

**Scenario C.** A proxy deletes `Connection` but keeps `X-Hop`, which the client nominated. Where is the bug?

**Scenario D.** An HTTP/1.1 request carries `Connection: close`. Must the H2→origin gateway close the upstream H2 connection?

**Scenario E.** A gateway puts `connection: close` (lowercase) into H2 HEADERS. Is that valid?

**Scenario F.** An H2 request contains `Keep-Alive: timeout=20`. Is simply lowercasing it to `keep-alive` sufficient?

**Scenario G.** An H2 request contains `proxy-connection: keep-alive`. How should it be handled?

**Scenario H.** An HTTP/1.1 response uses `Transfer-Encoding: chunked`. What must an H1→H2 proxy do with the body and chunk delimiters?

**Scenario I.** A proxy forwards `transfer-encoding: chunked` into an H3 response. Why is that invalid?

**Scenario J.** An H1 response uses both `Content-Encoding: gzip` and `Transfer-Encoding: chunked`. When translating to H2 without transforming the representation, which field is kept?

**Scenario K.** An H2 response has `content-length: 9` and DATA body `{"id":42}`. Can this be valid?

**Scenario L.** An H2 response declares `content-length: 9` but actually sends 7 bytes. Can that be treated as okay since END_STREAM closed?

**Scenario M.** An H2 response sends the final DATA with END_STREAM. Must the TCP connection close to end the HTTP response?

**Scenario N.** An H3 response sends DATA followed by QUIC stream FIN. Must an H1 terminating `0` chunk be sent?

**Scenario O.** Can an H2 request with `te: trailers` be valid? What about `te: gzip`?

**Scenario P.** An H2 response contains the regular field `te: trailers`. Does the request-side exception apply to responses too?

**Scenario Q.** Does `TE: trailers` guarantee the server will send trailing headers?

**Scenario R.** An H1 response has trailer `X-Checksum`; how should an H2 response represent that trailing field?

**Scenario S.** HTTP/1.1 `GET /p HTTP/1.1` + Host is translated to H2. Which pseudo-header fields are needed for a typical HTTPS GET request?

**Scenario T.** H2 HEADERS contain capitalized field name `Content-Type`. Is this protocol-compliant?

**Scenario U.** When lowercasing field names, should we also lowercase the value of `ETag: "AbC"`?

**Scenario V.** Edge H2 routes using `:authority=api.example.test`, yet upstream H1 receives a different `Host`. What is the risk?

**Scenario W.** An H2 response carries `:status 304`. Is there an HTTP/1.1 reason phrase and a response body?

**Scenario X.** An H1 server returns `Connection: close` after `200`. When a proxy translates the response to downstream H2, should it emit `connection: close`?

**Scenario Y.** An H1 `Upgrade: h2c` request is forwarded verbatim by a proxy into an H2 request. Is that correct?

**Scenario Z.** Classic H1 WebSocket sends `Upgrade: websocket`. Can HTTP/2/3 use that exact same request?

**Scenario AA.** Java 17 HttpClient is configured with `Version.HTTP_2`; `response.version()` is `HTTP_1_1`. What was the actual version?

**Scenario AB.** A Java client library refuses to let code set the `Connection` field manually. Is that necessarily a bug?

**Scenario AC.** A malformed H2 request gets `RST_STREAM` before any status arrives. Is HTTP status `400` mandatory?

**Scenario AD.** A suspicious H1 request has both `Transfer-Encoding` and `Content-Length`. What handling approach must a proxy avoid?

**Scenario AE.** `Connection: Authorization` arrives from an untrusted client. Why is strict policy needed instead of careless copying or stripping?

**Scenario AF.** Can a `Proxy-Authorization` field from client to proxy be forwarded verbatim to origin?

**Scenario AG.** Can an HTTP/2 HPACK field block be copied raw onto an HTTP/3 QPACK stream?

**Scenario AH.** What data does `Content-Encoding: br` compress? Is it prohibited alongside `Transfer-Encoding`?

**Scenario AI.** A CDN cache HIT serves an H3 response. Does the H1 origin receive a request on that turn?

**Scenario AJ.** An HTTP conditional GET has `If-None-Match` and gets `304`. When proxying H1→H2, should ETag/Vary be dropped as "H1 headers"?

**Scenario AK.** Is an HTTP `308 Location` redirect a way to keep an HTTP/2 connection alive?

**Scenario AL.** Does `Alt-Svc: h3=":443"` mean the current request already used H3?

**Scenario AM.** Browser reports H3, gateway H2, Java origin H1. Can all three be simultaneously true?

**Scenario AN.** A proxy receives HTTP `200` headers, yet upstream resets mid-body. Should the response be marked complete?

**Scenario AO.** An order-creating POST reached origin and committed, yet the response was lost due to a protocol error. Should we retry immediately without idempotency?

**Scenario AP.** An HTTP/1.1 proxy receives `Connection: X-Trace-Hop`. Can outbound H2 retain `x-trace-hop` if the field looks harmless?

### Suggested Answers

1. **A:** Potentially yes. H1.1 is persistent by default when framing/policy permit.
2. **B:** Drop `Connection`, `Keep-Alive` if present, and the nominated `X-Hop`; never emit them in H2.
3. **C:** Failing to strip the named hop-by-hop field can leak metadata and violates H1 intermediary semantics.
4. **D:** No. `close` only controls the inbound H1 hop; the upstream H2 lifecycle is independent.
5. **E:** No. Lowercasing does not make the `Connection` field valid in H2.
6. **F:** No. Connection-specific `Keep-Alive` is banned in H2.
7. **G:** Must not be forwarded; `Proxy-Connection` is non-standard/connection-specific.
8. **H:** Parse chunked framing, send content bytes inside H2 DATA, and terminate the stream cleanly.
9. **I:** H3 does not use H1 chunking; messages use DATA + QUIC stream FIN.
10. **J:** `content-encoding: gzip` can be preserved if the compressed body is unchanged; drop `transfer-encoding: chunked`.
11. **K:** Yes. The body `{"id":42}` is 9 bytes in ASCII and matches the length.
12. **L:** No. A Content-Length mismatch renders the message malformed / a transfer failure.
13. **M:** No. END_STREAM finishes the stream while the connection can keep multiplexing other streams.
14. **N:** No. QUIC stream FIN replaces H1's chunked termination mechanism in H3.
15. **O:** `te: trailers` can be valid **in requests**; `te: gzip` is invalid.
16. **P:** No; do not apply the request exception to responses.
17. **Q:** No. It expresses willingness to accept trailers, without forcing the peer to send them.
18. **R:** Use a trailing HEADERS frame carrying `x-checksum` before END_STREAM.
19. **S:** Valid `:method GET`, `:scheme https`, `:authority`, and `:path`.
20. **T:** No. H2/H3 require lowercase regular field names.
21. **U:** No. Values have their own semantics/casing rules; preserve ETag intact.
22. **V:** Host/:authority routing mismatch, cache poisoning, or auth/virtual-host issues.
23. **W:** H2 uses `:status 304`, has no H1 reason phrase, and 304 has no response content.
24. **X:** No. Drop that field; the downstream H2 connection is independent.
25. **Y:** No. H1 h2c Upgrade is a different mechanism and is never forwarded into an H2 field section.
26. **Z:** No. H2/H3 require extended CONNECT/capability mapping where supported.
27. **AA:** Actually HTTP/1.1 on the Java client transfer.
28. **AB:** No. The HTTP stack protects protocol correctness using restricted headers.
29. **AC:** Not mandatory. It can be a protocol-level reset with no HTTP response status.
30. **AD:** Do not forward CL/TE ambiguity or rely on naive string splitting; parse/reject per standard.
31. **AE:** It can create inconsistent auth contexts across hops; validate/reject per security policy.
32. **AF:** Never auto-forward to origin; it belongs to proxy authentication scope.
33. **AG:** No. HPACK and QPACK use distinct codecs/compression states and must be decoded/re-encoded.
34. **AH:** Representation/body coding; it is not banned just because H2/H3 ban Transfer-Encoding.
35. **AI:** Not necessarily. A cache HIT can avoid an upstream origin request.
36. **AJ:** No. ETag/Vary/If-None-Match are valid HTTP caching semantics.
37. **AK:** No. 308 is an HTTP redirect with Location, not connection control.
38. **AL:** No. Alt-Svc only advertises an alternative; the actual protocol must be measured.
39. **AM:** Yes. Protocol is a per-hop property across L7 proxies.
40. **AN:** No. The body is incomplete; check stream termination/integrity.
41. **AO:** No. POST may not be idempotent; an idempotency key/reconciliation is required.
42. **AP:** No. A nominated field must be stripped even if its name looks harmless.

## 34. Normative Standards for Reference

| Standard | Relevant scope |
| --- | --- |
| [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110) | HTTP fields, connection options, methods/statuses, content, target URI, and intermediaries |
| [RFC 9112 — HTTP/1.1](https://www.rfc-editor.org/rfc/rfc9112) | H1 message framing, chunked, persistent connections, `Connection` |
| [RFC 9113 — HTTP/2](https://www.rfc-editor.org/rfc/rfc9113) | Prohibition of connection-specific fields, pseudo-headers, framing, `TE: trailers`, HPACK |
| [RFC 9114 — HTTP/3](https://www.rfc-editor.org/rfc/rfc9114) | Request streams, header field restrictions, QPACK/QUIC framing, trailers |
| [RFC 7838 — Alt-Svc](https://www.rfc-editor.org/rfc/rfc7838) | Alternative services discovery, not a Connection option |
| [RFC 9000 — QUIC Transport](https://www.rfc-editor.org/rfc/rfc9000) | QUIC streams, FIN, idle timeout, transport control |
| [RFC 8441 — WebSocket over HTTP/2](https://www.rfc-editor.org/rfc/rfc8441) | Extended CONNECT replacing WebSocket H1 Upgrade when supported |
| [RFC 9220 — WebSocket over HTTP/3](https://www.rfc-editor.org/rfc/rfc9220) | Extended CONNECT WebSocket in H3 when supported |

These URLs are standard references; specific proxy, client, and server configurations as well as HTTP/2/3 support must be verified against the exact **deployed version**. A list of "header fields to strip" in vendor docs does not replace standards-compliant HTTP semantic parsing and validation.

---

**Remember:** **HTTP/1.1 uses `Connection` and related fields to control the current hop**, whereas HTTP/2 and HTTP/3 manage connections/streams via **their own framing and control protocols**. Therefore, **never transfer verbatim** `Connection`, `Keep-Alive`, `Proxy-Connection`, `Transfer-Encoding`, `Upgrade`, or **any field nominated by inbound `Connection`** into H2/H3. The key exception to know is **request-side `te: trailers` with the exact value `trailers`**; real trailers are sent via trailing HEADERS, never via chunked `0`. Protocol translation requires **parse/validate/framing transformation**: request line/Host → pseudo-headers, lowercase field names, H1 chunked bodies → H2/H3 DATA and END_STREAM/QUIC FIN; preserving the proper semantics of `Accept`, `Content-Encoding`, `Content-Type`, `ETag`, `Cache-Control`, `Vary`, and `Location` alongside authority/authentication. Distinguish **HTTP statuses from protocol-level errors**, log the actual HTTP version **per hop**, reject CL/TE ambiguity, and never blindly retry `POST` when the body/response may already have been partially processed.
