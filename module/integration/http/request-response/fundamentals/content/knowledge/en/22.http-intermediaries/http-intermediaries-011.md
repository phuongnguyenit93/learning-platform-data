# HTTP version conversion across hops

A browser calls `https://api.example/v1/orders/42` over **HTTP/3**, the CDN contacts the API gateway over **HTTP/2**, and the gateway connects to the backend over **HTTP/1.1**. The response returns in reverse: backend emits an H1 response, gateway packs it into an H2 response, and CDN sends H3 to the browser. To the application, method `GET`, status `200`, and JSON keep their exact meaning, yet **wire byte format, message boundaries, header rules, stream lifecycles, and transports differ completely**.

HTTP version conversion at an intermediary (often called *protocol translation*, *downgrade*, or *upgrade* depending on direction) is not replacing the string `HTTP/1.1` with `HTTP/2`. It requires **parsing the inbound message with the proper parser**, normalizing content to HTTP semantics, stripping metadata valid only on a single connection, and **constructing an outbound message obeying the target version's rules**. One wrong step turns into `400`, `421`, `502`, request smuggling, corrupted response bodies, cross-tenant cache hits, or clumped streaming.

This lesson belongs to the **HTTP Intermediaries** chapter of the **INTEGRATION_HTTP_REQUEST_RESPONSE_FUNDAMENTALS** module. The module teaches the full request–response journey across URL, method, status, headers, body, protocol version, and connection, practicing message reading, caching, redirects, content negotiation, and transport errors for semantically sound client–server communication. Here, the focus is **translating across hops without breaking the end-to-end HTTP contract**.

After this lesson, you will be able to:

1. Draw H1↔H2↔H3 journeys and distinguish each intermediary's **inbound and outbound versions**.
2. Translate H1 **request-target / Host** to H2/H3 `:method`, `:scheme`, `:authority`, `:path` and back while validating authority.
3. Explain why H1 `Transfer-Encoding: chunked` **must not be copied** to H2/H3, whereas `Content-Encoding` means something else.
4. Handle `Content-Length`, trailers, end-of-message, HEAD/204/304, 1xx interim responses, and `CONNECT` semantically accurately.
5. Distinguish HTTP/1.1 persistent connections from H2/H3 multiplexing, flow control, stream resets, deadlines, and backpressure.
6. Explain TLS/ALPN, H3/QUIC discovery, `Alt-Svc`, `Via`, and `Forwarded` without over-inferring beyond the data.
7. Identify security issues like CL/TE ambiguity, header injection, `Host`/`:authority` mismatch, hop-by-hop metadata, and trust boundaries.
8. Diagnose 421/502/503/504/stream resets across hops, including caching, redirects, SSE, gRPC, and WebSockets.
9. Practice simulating translation in Java 11 at the **data-model level**, without networking or pretending to build a real H2/H3 parser.

## 1. HTTP version is a per-hop property, not a whole-journey property

~~~mermaid
flowchart LR
    C["Browser"] -->|"H3 / QUIC + TLS"| E["CDN edge"]
    E -->|"H2 / TLS"| G["API gateway"]
    G -->|"H1 / TCP + TLS"| O["Origin"]
    O --> G
    G --> E
    E --> C
~~~

This setup is an **illustrative architecture**. Each connection negotiates protocol and TLS independently:

| Hop | Sender | Receiver | Protocol **on that connection** |
|---|---|---|---|
| Browser→CDN | Browser | CDN | HTTP/3 |
| CDN→gateway | CDN | Gateway | HTTP/2 |
| Gateway→origin | Gateway | Origin | HTTP/1.1 |
| Origin→gateway | Origin | Gateway | HTTP/1.1 |
| Gateway→CDN | Gateway | CDN | HTTP/2 |
| CDN→browser | CDN | Browser | HTTP/3 |

The gateway is a **server** for requests received from the CDN and a **client** for requests issued to the origin. On the return path, direction reverses while each existing connection keeps its negotiated protocol.

### 1.1. "HTTPS" does not imply "HTTP/2"

URL:

~~~text
https://api.example/v1/orders/42
~~~

specifies scheme HTTPS, **not** whether the browser must speak H1, H2, or H3. HTTP/1.1 and HTTP/2 can run over TLS/TCP; HTTP/3 runs over QUIC with integrated TLS. Endpoints choose or negotiate per capabilities and configuration.

### 1.2. "Upgrade" has at least two easily confused meanings

- **Cross-hop translation:** CDN receives H3 and speaks H2 upstream; this is *protocol translation*, not the browser "downgrading" its own connection.
- **HTTP/1.1 Upgrade mechanism:** an H1 connection uses `Connection: Upgrade` and `Upgrade: ...` to switch protocols on the existing connection (e.g., H1 WebSocket). It **does not** mean every H1→H2 gateway uses H1 `Upgrade`.

H2 is normally selected via TLS ALPN in HTTPS deployments, while H3 uses separate discovery mechanisms; avoid using the word "upgrade" interchangeably for all three.

### 1.3. Successful translation means preserving **semantics**

~~~text
Request:
  method = GET
  public target = https://api.example/v1/orders/42
  Accept = application/json

Response:
  status = 200
  content type = application/json
  body = {"id":42}
~~~

This data model is serialized differently across H1/H2/H3. **Preserving semantics** does not mean keeping every wire byte identical:

- H1 start-lines map to H2/H3 pseudo-headers.
- H1 chunk framing is removed when producing DATA.
- Hop-by-hop H1 fields are stripped.
- Content bytes can stream across different frame boundaries.
- Reverse proxies can rewrite internal targets per routing contract.
- Metadata such as `Content-Length`, validators, or compression must update **if the body actually transforms**.

Do not confuse "do not copy raw bytes verbatim" with "permission to arbitrarily change method, cache semantics, or user authentication."

## 2. Three wire families: H1 text, H2 binary frames, H3 QUIC streams

### 2.1. HTTP/1.1: start-line, field lines, and body framing

H1 request:

~~~http
GET /v1/orders/42 HTTP/1.1
Host: api.example
Accept: application/json

~~~

H1 response:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Content-Length: 9

{"id":42}
~~~

This response has **9 ASCII bytes** for content `{"id":42}`. Markdown renders clean line breaks; on the H1 wire, strict CRLFs and message framing rules apply. The header/body boundary is an empty line per H1 format.

### 2.2. HTTP/2: pseudo-headers, HEADERS/DATA, streams

The equivalent message at the **decoded field-block level** looks like:

~~~text
Request (logical; NOT H2 wire bytes):
  :method: GET
  :scheme: https
  :authority: api.example
  :path: /v1/orders/42
  accept: application/json

Response (logical; NOT H2 wire bytes):
  :status: 200
  content-type: application/json
  content-length: 9
  DATA: {"id":42}
  END_STREAM
~~~

H2 never puts `GET /... HTTP/2` as a text request-line on the wire. H2 uses **binary frames, HTTP field blocks** compressed with HPACK, and streams multiplexed over one connection.

### 2.3. HTTP/3: similar field semantics, different transport

~~~text
Request (logical; NOT H3 wire bytes):
  :method: GET
  :scheme: https
  :authority: api.example
  :path: /v1/orders/42
  accept: application/json

Response (logical; NOT H3 wire bytes):
  :status: 200
  content-type: application/json
  content-length: 9
  DATA: {"id":42}
  stream ends per H3/QUIC rules
~~~

H3 places HTTP framing over **QUIC streams**, compressing field sections with QPACK, without TCP/H2 frame formats. H2 and H3 share HTTP semantics and pseudo-header conventions, yet **you cannot copy raw H2 frames directly into QUIC streams**.

### 2.4. Visual comparison

| Aspect | HTTP/1.1 | HTTP/2 | HTTP/3 |
|---|---|---|---|
| Common transport | TCP, optionally TLS | TCP, normally TLS | QUIC with integrated TLS |
| Message start | Text start-line | Pseudo-headers + binary frames | Pseudo-headers + H3 frames over QUIC |
| Header compression | No H1 equivalent to HPACK | HPACK | QPACK |
| Content framing | `Content-Length`, chunked, special rules | DATA frames/END_STREAM | DATA frames and QUIC stream end |
| H1 `Transfer-Encoding: chunked` | Valid per H1 rules | Not used, forbidden | Not used, forbidden |
| Multiplexing | Not like H2/H3 | Multiple streams | Multiple streams |
| Flow control | TCP and application layer | TCP + HTTP/2 DATA flow control | QUIC stream/connection flow control |
| Aborting one stream | No independent H2 stream reset | `RST_STREAM` | QUIC/H3 stream error/reset |
| Connection-level close | TCP close | GOAWAY/TCP close | H3 GOAWAY/QUIC connection close |

**Read the table by protocol version, not URL scheme.** The same `https://...` URL can travel over all three versions depending on the hop.

## 3. Path of the request target: H1 Host and H2/H3 pseudo-headers

This step is one of the most frequent sources of routing and security bugs during translation.

### 3.1. H1 origin-form with Host

~~~http
GET /v1/orders/42?include=items HTTP/1.1
Host: api.example
Accept: application/json

~~~

In **origin-form**, the request-target carries path and query; authority lives in `Host`. If the inbound hop uses TLS, the gateway derives scheme HTTPS from the verified listener/transport, never from a client-declared `X-Forwarded-Proto`.

For a standard H2/H3 request, the gateway builds a logical field block:

~~~text
:method: GET
:scheme: https
:authority: api.example
:path: /v1/orders/42?include=items
accept: application/json
~~~

Pseudo-headers carry method, scheme, authority, and path semantics. **Never emit `GET /... HTTP/2` on the wire.**

### 3.2. H1 absolute-form when a client calls a forward proxy

~~~http
GET http://catalog.example:8080/items?q=java HTTP/1.1
Host: catalog.example:8080
Accept: application/json

~~~

An H1 forward proxy can receive an **absolute-form** target. When translating to H2/H3, the proxy must extract the target URI from the request-target per rules, not blindly copy raw `Host` while ignoring the absolute URI's authority. Conversely, when emitting H1 toward an origin, proxies typically emit origin-form and matching `Host`:

~~~http
GET /items?q=java HTTP/1.1
Host: catalog.example:8080
Accept: application/json

~~~

### 3.3. H1 authority-form with CONNECT

~~~http
CONNECT api.example:443 HTTP/1.1
Host: api.example:443

~~~

`CONNECT` requires special handling: the request target is **authority-form**, and once the tunnel succeeds, bytes inside the tunnel **do not become a normal HTTP response body** for adding headers. In H2/H3, `CONNECT` has special pseudo-header rules covered in section 9.

### 3.4. H1 asterisk-form for server-wide OPTIONS

~~~http
OPTIONS * HTTP/1.1
Host: api.example

~~~

Where appropriate, the H2/H3 representation uses `:method: OPTIONS` and `:path: *`. Never convert `*` into `/`, as request-target semantics differ.

### 3.5. Rule against arbitrarily mixing authorities

An invalid/conflicting request:

~~~text
H1 absolute URI authority: billing.example
H1 Host: admin.example
Client-provided X-Forwarded-Host: internal.example
~~~

Never pick "last header," "first header," or "the internal-looking value" arbitrarily as target. H1 absolute-form, `Host`, and H2/H3 `:authority` have validation/consistency rules; proxies must also enforce trusted forwarding boundaries. Choosing differently between CDN and backend risks **host confusion, cache poisoning, tenant crossover, or SSRF**.

### 3.6. Route rewrites must be deliberate

~~~text
Public request:
  https://api.example/v1/orders/42

Gateway upstream target:
  https://orders.internal:8443/orders/42
~~~

A gateway may alter outbound authority/path per configured route mapping. This **differs** from arbitrarily rewriting public request semantics or trusting spoofed `X-Forwarded-Host`. If the backend needs public host/scheme for redirects/cookies, pass them via an **authenticated proxy contract** rather than letting upstream `Host: orders.internal` imply users visited an internal hostname.

## 4. Response status and message semantics do not change by version

H1:

~~~http
HTTP/1.1 201 Created
Location: /v1/orders/42
Content-Type: application/json
Content-Length: 9

{"id":42}
~~~

Logical H2/H3:

~~~text
:status: 201
location: /v1/orders/42
content-type: application/json
content-length: 9
DATA: {"id":42}
end of message
~~~

Status and representation remain `201 Created` with relative `Location`. H1's reason phrase `Created` has no mandatory counterpart in H2/H3. **Never confuse losing the reason phrase with losing status semantics.**

### 4.1. Do not alter status simply when translating H1→H2

| Inbound | Outbound when valid and no rewrite policy applies | Notes |
|---|---|---|
| H1 `200 OK` | H2/H3 `:status: 200` | Body need not all arrive immediately |
| H1 `201 Created` | H2/H3 `:status: 201` | Preserve valid `Location` |
| H1 `301/307/308` | Matching H2/H3 status | Redirect triggers a **new request** if client follows |
| H1 `304 Not Modified` | H2/H3 `:status: 304` | Carries no ordinary response content |
| H1 `401 Unauthorized` | H2/H3 `:status: 401` | Preserve valid `WWW-Authenticate` |
| H1 `429 Too Many Requests` | H2/H3 `:status: 429` | `Retry-After` does not automatically permit replay |
| H1 `502/503/504` | Matching H2/H3 status when forwarded | Does not alone prove who generated the error |

An intermediary **may** produce a new status when encountering its own error, WAF block, or valid cache hit, yet that is a **request-handling decision** — never something required merely because the protocol version changed.

### 4.2. HEAD, 204, 304, and bodyless cases

- `HEAD` shares GET metadata semantics, yet **sends no response content**.
- Statuses `204 No Content` and `304 Not Modified` **carry no response content** like a normal 200.
- 1xx interim responses, including `100 Continue`, also **carry no final response content**.

A gateway must not read a HEAD's `Content-Length` metadata and wait for that many body bytes, nor inject fake DATA into 204/304 to "match length." H1 framing and H2/H3 end-of-stream must reflect **method/status semantics**.

### 4.3. Content negotiation and representations

~~~http
Accept: application/json
Accept-Encoding: gzip
Accept-Language: vi
~~~

These fields retain their meaning across H1→H2/H3. If the upstream picks a gzip/vi representation:

~~~http
Content-Type: application/json
Content-Encoding: gzip
Content-Language: vi
Vary: Accept-Encoding, Accept-Language
~~~

the gateway must never drop `Content-Encoding` or `Vary` just because it saw H1 chunked. Only update corresponding metadata if the gateway actually transforms the representation.

## 5. H1 hop-by-hop fields: never copy into H2/H3

An H1 request may contain:

~~~http
GET /items HTTP/1.1
Host: api.example
Connection: keep-alive, X-Hop-Debug
Keep-Alive: timeout=5
X-Hop-Debug: internal-test
TE: trailers
Accept: application/json
Via: 1.1 edge-a

~~~

Fields listed in `Connection` apply **only to the current connection**. When forwarding, intermediaries must handle and remove `Connection` and connection-specific fields that must not cross hops. HTTP/2 and HTTP/3 **forbid** H1-style connection-specific fields such as `Connection`, `Keep-Alive`, `Proxy-Connection`, `Upgrade`, and `Transfer-Encoding`.

### 5.1. Processing tokens in Connection

In the example:

~~~http
Connection: keep-alive, X-Hop-Debug
~~~

`X-Hop-Debug` is a field **explicitly nominated not to cross onto another connection**, even though its name is not on a well-known list. An H1 intermediary must parse option tokens case-insensitively, drop nominated fields, and drop `Connection` itself before building the outbound message.

Do not hardcode removing only `Keep-Alive` while leaving `X-Hop-Debug`. Conversely, never let a client-supplied `Connection: Authorization` trick a trust boundary into stripping end-to-end authentication; ingress validation should reject/sanitize suspicious inputs and protect auth semantics.

### 5.2. `TE: trailers` is not `Transfer-Encoding: chunked`

HTTP/2 permits `TE` in **requests** with the restricted value `trailers` per protocol rules; H3 has matching TE/trailers rules. This **does not mean** H2/H3 allows:

~~~http
Transfer-Encoding: chunked
~~~

H1 chunked is decoded at the H1 leg and turned into DATA/end-of-stream in H2/H3. Simplifying proxies not forwarding TE signaling may omit `TE` per policy/contract; never preserve other hop-by-hop values.

### 5.3. `Content-Encoding` is not a connection-specific field

~~~http
Content-Encoding: gzip
~~~

`gzip` describes representation encoding, not H1 message framing. A proxy translating H1→H2 can keep `Content-Encoding: gzip` and the gzip body **byte-for-byte intact** while stripping `Transfer-Encoding: chunked` because chunked belongs to the H1 hop. If the proxy actually decompresses/changes the representation, it must update `Content-Encoding`, `Content-Length`, and validators/cache metadata where relevant.

### 5.4. `Via` and `Forwarded` differ from Connection

`Via` records forwarding intermediaries/received protocols, while `Forwarded` reports prior-hop info like `for`/`proto`/`host`. Both carry multi-hop semantics per rules and policies, **not stripped automatically like `Connection`** on version changes. Yet client-sent values inside requests can still be **spoofed**; they never authenticate client or proxy identity by themselves.

### 5.5. Lowercase requirement in H2/H3

H1 names are case-insensitive:

~~~http
Content-Type: application/json
X-Request-ID: req-42
~~~

Outbound H2/H3 field names must be lowercase:

~~~text
content-type: application/json
x-request-id: req-42
~~~

Lowercasing field names **does not mean altering value semantics**. Never lowercase case-sensitive tokens in credentials or content metadata; Bearer tokens, for instance, are sensitive values whose exact casing must be preserved and verified.

## 6. H1 framing: Content-Length, chunked, and connection close

An intermediary must separate **actual content bytes** from **bytes used purely to frame a message on one hop** before translating to H2/H3.

### 6.1. H1 with Content-Length

~~~http
HTTP/1.1 200 OK
Content-Type: text/plain
Content-Length: 5

hello
~~~

`Content-Length: 5` states valid content length in this example. The gateway can read content across multiple socket reads; **knowing total length ahead of time does not force buffering all 5 bytes before forwarding**. Outbound on H2/H3, it may keep `content-length: 5` if actual DATA content bytes equal 5 and semantic rules hold.

### 6.2. H1 with Transfer-Encoding: chunked

~~~http
HTTP/1.1 200 OK
Content-Type: text/plain
Transfer-Encoding: chunked

2
he
3
llo
0

~~~

This transcript uses Markdown line breaks for readability; **real H1 wire syntax requires proper CRLFs**. Chunk sizes `2`, `3`, and `0` are **transfer coding/framing**, not content. After dechunking, the actual body content is 5 bytes:

~~~text
hello
~~~

### 6.3. Translating H1 chunked to H2

~~~mermaid
flowchart LR
    H1["H1 inbound: 2 CRLF he; 3 CRLF llo; 0"] --> D["Dechunk + validate"]
    D --> C["Content bytes: hello"]
    C --> H2["H2 outbound: HEADERS + DATA hello + END_STREAM"]
~~~

Logical H2 outbound representation:

~~~text
:status: 200
content-type: text/plain

DATA frame(s): hello
END_STREAM
~~~

**Never place bytes `2\r\n`, `3\r\n`, or `0\r\n` inside H2 DATA.** If a gateway puts raw H1 chunk text into H2 content, the client receives corrupted data. Equally, the gateway need not mirror H1 chunk boundaries when emitting DATA frames.

### 6.4. Translating H2/H3 back to H1: construct new framing

Suppose a gateway receives an H2 response across multiple DATA frames **with no prior known Content-Length**. When sending an H1 response on a kept-alive HTTP/1.1 connection, the gateway can use valid chunked framing when allowed:

~~~http
HTTP/1.1 200 OK
Content-Type: text/plain
Transfer-Encoding: chunked

5
hello
0

~~~

If total length is known and valid, `Content-Length` can be used. Under suitable conditions, H1 allows **connection-close delimitation** for responses, yet avoid using it casually when persistent connections or special status/method rules apply. H2/H3 stream end **does not automatically become** `Connection: close` on H1.

### 6.5. Content-Length with H2/H3 DATA

H2/H3 can still carry `content-length`. When present, it must match transmitted content bytes per protocol rules. Recipients verify length upon message completion; too few or too many bytes constitutes a malformed request/response error.

**DATA frame count ≠ Content-Length.** A 1 MiB content payload can span many frames. DATA frames also carry framing overhead outside content length.

### 6.6. Rule against CL/TE desynchronization

~~~http
POST /import HTTP/1.1
Host: api.example
Content-Length: 100
Transfer-Encoding: chunked

~~~

An H1 sender must not emit a request declaring both `Content-Length` and `Transfer-Encoding`. If the CDN obeys Content-Length while the gateway obeys chunked, they disagree on where the request ends, opening the door to **HTTP request smuggling**.

Intermediaries must use **HTTP-compliant parsers**, handle ambiguous messages per RFC rules and security policies, and never build an H2 request interpreted differently from the H1 request the client actually sent. Simply stripping one field and forwarding **unvalidated bytes** is never enough.

### 6.7. Content-Encoding and Content-Length during transforms

If a proxy merely **dechunks**, `Content-Encoding: gzip` and the compressed content bytes stay intact. If it **decompresses gzip**, content bytes change, so `Content-Encoding`, length (if any), validators, byte ranges, and cache metadata must be updated where applicable. **Transfer decoding differs from representation decoding.**

## 7. Trailers and message completion across H1/H2/H3

**Trailers** are HTTP fields appearing **after content** where protocols permit. They are not ordinary request headers preceding the body.

### 7.1. Trailers in H1 chunked

~~~http
HTTP/1.1 200 OK
Content-Type: text/plain
Transfer-Encoding: chunked
Trailer: Digest

5
hello
0
Digest: sha-256=EXAMPLE_VALUE

~~~

This is a syntax illustration; `EXAMPLE_VALUE` **is not a real computed checksum for hello**. Field name `Digest` illustrates message-supporting metadata; modern deployments must follow active integrity field specs rather than treating example strings as verification proof.

With H1 chunked, the final zero-size chunk can carry a trailer section. The `Trailer` header pre-announces permitted field names, yet whether valid trailers are processed depends on protocol/client implementation and application contracts.

### 7.2. H2/H3 trailing field sections

In H2/H3, trailers travel as a **trailing field block/section** per protocol framing after content, not H1 `0\r\n...` bytes. Logically:

~~~text
H2 response:
  :status: 200
  content-type: text/plain
  DATA: hello
  trailing field block:
    digest: sha-256=EXAMPLE_VALUE
  END_STREAM
~~~

Gateways must preserve **needed trailer semantics** or define clear unsupported policies/contracts, because applications may rely on trailing status or integrity markers after streaming content.

### 7.3. gRPC requires proper trailers

gRPC over H2 relies on trailing metadata such as `grpc-status`:

~~~text
H2 response (logical):
  :status: 200
  content-type: application/grpc
  DATA: framed gRPC message
  trailing fields:
    grpc-status: 0
~~~

A gateway converting H2 gRPC to H1 **cannot simply drop trailers and consider the protocol translated**. If the product lacks a compatible gRPC-over-H1 mode, configure routing/transport to keep H2 or use an application-level transcoding gateway. Never treat HTTP `200` as RPC success when `grpc-status` is lost.

### 7.4. Never put pseudo-headers in trailing fields

Pseudo-headers such as `:status`, `:method`, and `:authority` belong in initial headers; they must never appear in trailing fields. An H1→H2 gateway must distinguish the **initial field section** from the **trailing section** rather than dumping everything into one dictionary to emit anytime.

### 7.5. Trailer size limits

Trailers consume bytes, parser state, and may be dropped by some intermediaries/clients. Never use trailers to dodge header limits or sneak unvalidated credentials past checks. Designs must cap max field section sizes and handle integrity when tails are lost.

### 7.6. End-of-stream is not connection close

~~~text
H2 stream 1: HEADERS → DATA → END_STREAM
H2 stream 3: HEADERS → DATA → still active
H2 connection: stays open
~~~

Ending one H2/H3 stream **does not require closing the connection**, nor does it force a downstream H1 socket to close. Conversely, an H1 connection close can delimit one specific response. A gateway must track **which entity ended: message, stream, or transport connection**.

## 8. Interim 1xx responses: 100 Continue, 103 Early Hints, and 101

### 8.1. An exchange can have interim responses before the final response

H1 upload example:

~~~http
POST /uploads HTTP/1.1
Host: api.example
Content-Length: 52428800
Expect: 100-continue

~~~

An appropriate server or intermediary may reply:

~~~http
HTTP/1.1 100 Continue

~~~

Later, after reading/processing the body, a **final response** arrives:

~~~http
HTTP/1.1 201 Created
Location: /uploads/file-42
Content-Length: 0

~~~

`100 Continue` **does not mean** "upload succeeded"; it is interim HTTP information. Gateways must not mistake it for final `201` or turn the upload body into a response body.

### 8.2. H2/H3 also represent 1xx

Interim statuses (where permitted) are transmitted as field sections bearing the matching `:status`, not wire text `HTTP/2 100 Continue`. During translation, keep **initial interim headers**, final headers, content, and trailers in accurate semantic order.

### 8.3. 103 Early Hints does not replace the final response

An origin can send `103 Early Hints` with `Link` to help clients start preloads before final status arrives:

~~~http
HTTP/1.1 103 Early Hints
Link: </styles/app.css>; rel=preload; as=style

~~~

A final response still follows. If an intermediary does not support forwarding 103, handle per implementation rules/capabilities; never turn 103 into 200 or assume the response completed.

### 8.4. 101 Switching Protocols is an H1-specific mechanism

~~~http
HTTP/1.1 101 Switching Protocols
Connection: Upgrade
Upgrade: websocket

~~~

`101` concerns **switching protocols on an H1 connection** per Upgrade rules. H2/H3 forbid `Connection: Upgrade` and do not simply emit `:status: 101` to mimic H1 WebSocket handshakes. Bridging H1 WebSockets to H2/H3 uses **extended CONNECT** when supported (see section 9).

### 8.5. 1xx does not solve body policy

Proxies may buffer requests or inspect full bodies before forwarding. `Expect: 100-continue` can reduce wasted sends in some cases, yet clients can still begin sending bodies after a wait depending on implementation. Gateways still need body caps, timeouts, parser validation, and backpressure; never treat 100 as a security guarantee.

## 9. CONNECT, tunnels, WebSockets, and things you cannot "dechunk and translate"

### 9.1. H1 CONNECT establishes a tunnel

~~~http
CONNECT api.example:443 HTTP/1.1
Host: api.example:443

~~~

A forward proxy can permit the tunnel, return a successful CONNECT response per protocol, and relay tunnel bytes. TLS/HTTP messages inside the tunnel **are not treated by the proxy as HTTP messages to add Via or translate H1→H2/H3** unless it lawfully decrypts/terminates the inner layer.

A `200` signaling CONNECT success **is not** the `200 OK` of a subsequent `GET /orders`.

### 9.2. CONNECT in H2/H3

H2/H3 use CONNECT semantics with special pseudo-header rules:

~~~text
Standard CONNECT request (logical, H2/H3):
  :method: CONNECT
  :authority: api.example:443
~~~

For standard CONNECT, `:scheme` and `:path` **must not be added as on a normal GET**. Once the tunnel is established, tunnel bytes flow inside the stream. A gateway must manage **stream/tunnel lifecycles** instead of trying to parse tunnel bytes as fresh current-hop HTTP requests.

### 9.3. WebSocket H1 Upgrade

~~~http
GET /chat HTTP/1.1
Host: chat.example
Upgrade: websocket
Connection: Upgrade
Sec-WebSocket-Key: dGhlIHNhbXBsZSBub25jZQ==
Sec-WebSocket-Version: 13

~~~

When accepted, the H1 response can be:

~~~http
HTTP/1.1 101 Switching Protocols
Upgrade: websocket
Connection: Upgrade
Sec-WebSocket-Accept: s3pPLMBiTxaQ9kYGzzhZRbK+xOo=

~~~

After `101`, WebSocket messages/frames speak a distinct protocol, not an ordinary H1 body using Content-Length or chunked.

### 9.4. WebSocket over H2/H3 uses extended CONNECT when supported

HTTP/2 per RFC 8441 and HTTP/3 per RFC 9220 define extended CONNECT with pseudo-header `:protocol: websocket` under their respective rules. Conceptually a request looks like:

~~~text
:method: CONNECT
:protocol: websocket
:scheme: https
:authority: chat.example
:path: /chat
~~~

Availability depends on **feature negotiation/settings and implementation**. Never copy H1 `Connection: Upgrade` or H1 `101 Switching Protocols` straight into H2/H3 as if lowercasing field names were enough.

### 9.5. Successful WebSocket responses in extended CONNECT

H2/H3 extended CONNECT WebSocket establishes a tunnel/stream using the **mechanism's matching success response**, not H1 `101` as a final status as above. An H1↔H2/H3 gateway must perform **protocol-aware mapping** between the H1 upgrade handshake and extended CONNECT behavior, covering auth, path, subprotocol negotiation, stream errors, and connection teardown.

### 9.6. TLS passthrough is not HTTP translation

~~~text
Browser == TLS-encrypted HTTP ==> L4 load balancer ==> TLS endpoint
~~~

An L4 passthrough appliance cannot read HTTP fields inside TLS, so it cannot translate H3/H2/H1 message formats. Translation requires an HTTP-aware intermediary able to **terminate/read the inbound protocol** and initiate outbound connections per policy, rather than blindly shuffling encrypted bytes.

## 10. Multiplexing, flow control, backpressure, and buffers per version

### 10.1. HTTP/1.1 lacks H2-style multiplexing

An H1 persistent connection can be reused across sequential requests/responses. H1 has **pipelining** requiring ordered replies, yet lacks independent multiplexed bidirectional streams like H2/H3; pipelining is rarely the default concurrency model in modern HTTP clients.

### 10.2. H2 carries many streams over one TCP connection

~~~text
H2 connection gateway → origin
    ├─ stream 1: GET /orders
    ├─ stream 3: POST /items
    ├─ stream 5: GET /events (SSE, still open)
    └─ stream 7: gRPC unary
~~~

One connection can carry multiple streams, yet:

- `SETTINGS_MAX_CONCURRENT_STREAMS` and HTTP/2 flow-control windows apply.
- Applications still maintain their own concurrency/worker/DB pool caps.
- A single stream reset need not close the entire connection.
- A single TCP connection failure impacts multiple H2 streams simultaneously.

### 10.3. H3 uses QUIC streams

H3 uses QUIC streams and flow control. Compared with HTTP/2 over TCP, QUIC gives streams independent transport loss recovery, avoiding certain forms of **cross-stream TCP head-of-line blocking**. This **does not promise zero latency**, eliminate queuing/congestion, or turn an application-buffered stream into realtime delivery.

### 10.4. H2→H1 gateways must pace concurrency

Suppose a gateway accepts **100 concurrent H2 streams** over **10 H1 upstream connections** using the standard one-in-flight-request-per-connection model:

~~~text
Inbound: 100 H2 streams
           ↓
Gateway: bounded queue + scheduler
           ↓
Outbound: 10 H1 connections
           ↓
Origin: limited workers
~~~

You cannot "shove 100 streams" down one H1 connection as if it were H2. The gateway can open more H1 connections, queue with backpressure, or reject per policy. Unbounded queues drive up memory usage and deadline failures.

### 10.5. H1→H2 gateways must pace outbound stream slots

A gateway may have hundreds of H1 client connections feeding only a few H2 upstream connections. Account for max concurrent streams, connection pools, stream admission, resets, GOAWAY, and queue wait. **Connection count ≠ stream count ≠ requests/sec.**

### 10.6. Streaming still uses buffers

~~~mermaid
sequenceDiagram
    participant O as Origin H1
    participant G as Gateway H2
    participant E as Edge H3
    participant C as Client
    O-->>G: Body chunk A
    G-->>E: DATA A
    E-->>C: DATA A
    O-->>G: Body chunk B
    G-->>E: DATA B
    E-->>C: DATA B
~~~

This depicts **end-to-end streaming** conceptually. In practice, every hop holds small buffers to pace rates. If the gateway reads faster than edge/client reads, it must apply **backpressure** rather than accumulating unbounded RAM/disk. If the gateway buffers the full response before emitting H2, clients get clumped events even though inbound H1 used chunked properly.

### 10.7. SSE, gRPC, and differing timeouts

- SSE `text/event-stream` needs events/heartbeats flushed across hops without whole-body buffering.
- gRPC streaming needs H2 framing, DATA, and trailing metadata `grpc-status`; not every H1 reverse proxy supports compatible gRPC translation.
- WebSocket needs tunnel/upgrade semantics as in section 9.
- Idle timeouts can be reset by heartbeats if heartbeats **genuinely reach that hop per policy**; absolute deadlines still expire even on active streams.

### 10.8. Message boundaries are not frame boundaries

An HTTP message body can span H1 chunks, H2 DATA frames, or H3 DATA frames of varying sizes. **Never count chunks/frames to count business messages.** Application protocols like SSE/gRPC maintain their own message framing inside the content stream.

## 11. TLS, ALPN, HTTP/3 discovery, and connection coalescing

### 11.1. TLS/ALPN for H1 and H2

An HTTPS server on TCP/TLS can advertise ALPN identifiers such as `http/1.1` and `h2`. Client and server negotiate **on that specific connection** when using TLS/ALPN. Example:

~~~text
Client → CDN (TLS over TCP)
  Client ALPN offers: h2, http/1.1
  CDN ALPN selects: h2

CDN → Gateway (TLS over TCP)
  CDN ALPN offers: h2, http/1.1
  Gateway ALPN selects: http/1.1
~~~

These are two independent connections; negotiation on the first hop **does not force** the next hop to pick the same version. HTTP/2 also specifies `h2c` for cleartext in suitable contexts, yet never assume services permit unencrypted H2 by default.

### 11.2. HTTP/3 uses QUIC

HTTP/3 is not H2 sent on a different TCP port. It runs over QUIC with integrated TLS and dedicated HTTP/3 framing/field encoding. Clients learn an origin supports H3 through discovery mechanisms such as:

- `Alt-Svc` emitted by servers advertising alternative services.
- DNS HTTPS/SVCB records when supported by client and infrastructure.
- Prior connection/discovery knowledge per policy.

Example:

~~~http
HTTP/1.1 200 OK
Alt-Svc: h3=":443"; ma=86400
Content-Length: 5

hello
~~~

`Alt-Svc` **does not convert the current H1 response into H3**; it advertises an alternative service for suitable subsequent requests/connections, subject to client support and endpoint verification. `ma` here is the advertised max age for using the alternative service per mechanism rules, not an HTTP request idle timeout.

### 11.3. Downgrade/fallback does not mean dropping security

A client unable to establish H3 can fall back to H2/H1 over HTTPS per policy. Yet "fallback" is never a reason to disable TLS certificate validation or silently switch `https` to `http` without an explicit contract. For internal backends, running gateway H1 over TLS versus cleartext is an **architecture and security policy decision** — never assume safety merely because the client-facing hop uses HTTPS.

### 11.4. SNI, Host, and :authority

One HTTP connection can serve multiple origins when protocol, certificate, and server-authority conditions hold. Distinguish:

| Data | What does it describe? |
|---|---|
| TLS SNI | Server name the client places in the TLS handshake when SNI is used |
| Certificate SAN | Names/identities covered by the certificate, requiring validation |
| H1 `Host` | Target authority stated in an HTTP request on an H1 hop |
| H2/H3 `:authority` | Target authority in a request on an H2/H3 hop |
| `Forwarded: host=...` | Prior/public host declared by an intermediary, requiring a trust boundary |
| `Alt-Svc` | Alternative service capability advertised under its own rules |

Values may relate yet **are not equivalent**. Host mismatches can yield `400`/`421`/routing errors depending on context, not simply "incompatible HTTP version."

### 11.5. Connection coalescing and 421

HTTP/2 connection coalescing can allow sharing one connection across multiple origins **when conditions hold**, yet servers can still reject requests for origins they cannot serve on that connection—e.g., via `421 Misdirected Request`. A gateway forwarding wrong `:authority` or picking the wrong SNI/connection pool can trigger failures on specific hosts only.

### 11.6. 0-RTT and side effects are not solved by "just switching to H3"

QUIC/TLS can support early data (0-RTT) under certain conditions. Early data carries its own replay risks; never blindly execute side-effectful POSTs just because H3 is faster. HTTP provides `425 Too Early` for rejecting early data where applicable. Gateways must align handshake/early-data policy, idempotency, and authentication per hop.

## 12. Via, Forwarded, and version forwarding traces

### 12.1. Via states **received protocol**, not outbound protocol

~~~text
Client --H3--> Edge --H2--> Gateway --H1--> Origin
~~~

The request at the origin may carry:

~~~http
GET /v1/orders/42 HTTP/1.1
Host: api.example
Via: 3 edge-a, 2 gateway-b

~~~

In this model:

- `3 edge-a`: edge declares **it received HTTP/3**.
- `2 gateway-b`: gateway declares **it received HTTP/2**.
- Origin received the request over H1, known from the **gateway→origin connection** — not from `2 gateway-b`.

**Never read the final Via entry as the gateway's outbound protocol.** On the return path, each intermediary appends its inbound response protocol, so response `Via` can differ in order and values from request Via.

### 12.2. Received-by and pseudonyms

~~~http
Via: 3 cdn-edge, 2 api-gw
~~~

`cdn-edge` and `api-gw` can be pseudonyms hiding internal topology. **Pseudonyms are not authenticated peer identities**: clients can also self-send `Via`. To verify per-hop versions accurately, cross-check ALPN/QUIC/connection logs from authenticated proxies.

### 12.3. Forwarded proto differs from HTTP version

~~~http
Forwarded: for=198.51.100.77;proto=https;host=api.example
~~~

`proto=https` describes a proxy-claimed scheme, **not HTTP/2 or HTTP/3**. HTTPS runs alongside H1, H2, and H3. Nor does `Forwarded` authenticate client IPs unless ingress strips/normalizes untrusted client input.

### 12.4. Trace context differs from Via

~~~http
traceparent: 00-4bf92f3577b34da6a3ce929d0e0e4736-00f067aa0ba902b7-01
X-Request-ID: req-demo-42
~~~

`traceparent` links distributed trace spans; `X-Request-ID` correlates per system convention. Neither states received HTTP version like Via, nor acts as credentials. When debugging translation, log:

~~~text
hop=api-gateway
inbound_http_version=2
outbound_http_version=1.1
inbound_authority=api.example
upstream_authority=orders.internal:8443
route=orders-v1
request_id=req-demo-42
~~~

These log fields **are illustrative**, not a mandatory proxy format. Never log tokens or PII just to trace conversions.

### 12.5. Do not equate Via entry count with connection count

An L4 passthrough/tunnel relays bytes without reading inner HTTP to append Via. An intermediary may open or retry multiple upstream connections while adding one forwarding-application Via entry. **Missing Via does not prove no proxy exists**; present Via does not prove every hop is trustworthy.

## 13. Caching, redirects, authentication, and representations across version changes

### 13.1. Cache semantics do not depend on H1/H2/H3

~~~http
GET /docs HTTP/1.1
Host: docs.example
Accept-Language: vi
Accept-Encoding: gzip

~~~

Response:

~~~http
HTTP/1.1 200 OK
Cache-Control: public, max-age=120
Vary: Accept-Language, Accept-Encoding
Content-Type: text/html; charset=utf-8
Content-Encoding: gzip

~~~

When a CDN receives/serves requests/responses across different versions, HTTP caching rules still govern **cache key, target URI, method, freshness, Vary, validators, authorization, and sharing rules**. Never treat "H2 responses" and "H3 responses" as separate cache buckets regardless of semantics unless a system has a valid policy reason.

### 13.2. Cache hits bypass downstream hops

~~~text
Client --H3--> CDN: fresh cache hit → Client receives 200

Client --H3--> CDN: cache miss
     CDN --H2--> Gateway --H1--> Origin
~~~

On a cache hit, gateway and origin **never receive the request**. Thus a client getting 200 does not prove H3→H2→H1 translation ran on that call. When testing translation, separate cache hits from misses or use test conditions exercising the upstream path without breaking HTTP caching or privacy rules. Cache bypasses require product/auth awareness rather than randomizing headers and polluting cache keys.

### 13.3. 304 and ETag during validation

~~~http
GET /docs HTTP/1.1
Host: docs.example
If-None-Match: "v42"

~~~

~~~http
HTTP/1.1 304 Not Modified
ETag: "v42"

~~~

`304` carries no response content like 200. Intermediaries use `304` metadata to refresh cached entries per rules; never turn `304` into an H2/H3 DATA body saying "Not Modified" and break semantics. Preserve validators/ETags, or update them if the real representation changed.

### 13.4. Redirects create new requests

~~~http
HTTP/1.1 308 Permanent Redirect
Location: https://api.example/v2/orders/42
Content-Length: 0

~~~

When a client follows `Location`, it builds a **new request** whose URL, DNS, TLS, ALPN, protocol version, and route can all differ from the prior one. For `307`/`308`, clients preserve the method when following; upload bodies must be replayable per policy, and credentials must not leak cross-origin without security checks.

### 13.5. Authorization must not vanish during hop-by-hop cleanup

~~~http
GET /account HTTP/1.1
Host: api.example
Authorization: Bearer REDACTED_TOKEN
Cookie: sid=REDACTED

~~~

`Authorization` and `Cookie` do not become connection-specific merely because outbound H2 lowercases field names. Yet **which credentials reach which origins** still depends on architecture, auth models, and trust boundaries; gateways may terminate auth and pass a **protected** principal assertion per contract rather than copying raw bearer tokens everywhere.

### 13.6. Proxy-Authorization differs from Authorization

`Proxy-Authorization` holds credentials authenticating to a designated proxy per HTTP semantics; never blindly forward it across hops to origins as resource-server credentials. Proxies handling `CONNECT`/forward proxying apply `407 Proxy Authentication Required` and `Proxy-Authenticate`, distinct from origin `401`/`WWW-Authenticate`.

### 13.7. Cookies and public HTTPS

A backend talking cleartext H1 on a private network does not mean the browser called `http://...`. If gateways/backends generate redirects or cookies using the **public scheme**, they must obtain public context from a trusted ingress contract. A client-sent `Forwarded: proto=https` is not TLS proof; emitting `Secure` cookies and absolute `Location` requires accurate public origin knowledge, not looking solely at the final connection's scheme.

### 13.8. Content transforms must update matching metadata

A proxy may decompress, recompress, rewrite HTML/JSON, or transcode charsets per policy. If representation bytes change:

- `Content-Length` must be recalculated or omitted if unknown ahead of time (per protocol/framing).
- `Content-Encoding` and `Content-Type` must reflect the new content.
- Strong ETags/digests and byte-range semantics may become invalid.
- `Vary` and cache freshness/revalidation must stay accurate.
- Avoid leaking personalized responses via shared caches.

If merely translating H1 chunked→H2 DATA **leaves content untouched**, do not strip ETags/`Vary` or recompute gzip representations just because framing changed.

## 14. Security: translation bugs that become vulnerabilities

### 14.1. Request smuggling from conflicting message boundaries

Two parsers interpreting H1 `Content-Length` and `Transfer-Encoding` differently can let one byte stream look like **one request at the proxy yet multiple requests at the backend**. Translating H1→H2 or H2→H1 does not automatically erase the risk:

~~~text
Attacker → Edge H1 parser → Gateway H2 mapper → Origin H1 parser
                |                 |                 |
         boundary A          content DATA       boundary B?
~~~

Defense requires **RFC-compliant parsing/validation, rejecting ambiguous messages, consistent length determination, and never splicing raw bytes across protocols**. Adding `Content-Length`, raising header limits, or enabling buffering are not universal fixes.

### 14.2. H2/H3 pseudo-header injection and Host confusion

An H2/H3 request uses `:authority` for target. If a gateway translates to H1 by **also copying a conflicting Host field**, the backend may pick a different target:

~~~text
H2 :authority = api.example
Regular host  = admin.internal
H1 generated Host = ?
~~~

Validate duplicate/conflicting authorities per protocol and policy, pick the verified target, and emit **one valid HTTP/1.1 Host**, never accepting arbitrary first/last fields to bypass tenant routing.

### 14.3. Never copy H1 connection options

~~~http
Connection: keep-alive, X-Internal-Auth
X-Internal-Auth: trusted
~~~

`Connection` nominates hop-local fields; copying `X-Internal-Auth` into H2 or another origin as a credential breaks security boundaries. Conversely, attackers might try `Connection: Authorization` to trick a proxy into stripping auth ahead of a checkpoint; ingress requires strict validation and explicit auth-propagation contracts.

### 14.4. Trailer confusion and header injection

A system might validate auth on initial headers while skipping trailers, or vice versa. Never let attackers tuck invalid `Authorization`/routing fields into trailers hoping the backend honors them. All trailer names/values must satisfy valid scopes/semantics, with parser size caps.

### 14.5. HTTP header compression resource attacks

HPACK/QPACK shrink wire bytes yet can expand into huge decoded field sections. Receivers need decoded max header-list/field-section caps, field count/size limits, and bounded memory. **Header compression differs from gzip `Content-Encoding`**; both require dedicated parsing/decoding caps.

### 14.6. Representation decompression bombs

A 4 KiB encoded body can expand into vast content when decompressed. Gateways must enforce **encoded byte limits, decoded byte limits, expansion ratios, parser depth, CPU, and memory budgets**. H1↔H2 framing conversion does not mitigate this by itself.

### 14.7. Never trust "protocol version" headers

Clients can send:

~~~http
X-Forwarded-Proto: https
X-Http-Version: 3
Via: 3 trusted-cdn
~~~

Never treat these as proof the request arrived via H3/QUIC, TLS, or CDN. Received HTTP versions must come from the **HTTP parser and connection metadata** of the real hop; trusted proxy assertions require peer authentication and strip/normalize policies.

### 14.8. HTTP errors and information disclosure

On translation failure, gateways can emit `400`/`421`/`502`/`503`/`504` depending on failure and policy. Public error responses should use a stable schema and safe correlation ID, **never leaking internal hostnames/ports, mTLS secrets, stack traces, or tokens**. Returning 5xx is never a reason to drop cache/auth semantics or mask errors as `200 OK`.

## 15. Diagnosing translation: observe both sides of a gateway

### 15.1. Four questions before editing configuration

1. **What is the real inbound protocol?** H1/H2/H3 from parser and connection metadata, plus TLS/ALPN if present.
2. **What is the real outbound protocol?** Never guess from inbound or the last `Via` entry.
3. **Did translation alter target, content framing, or metadata?** Inspect method, authority, path, `Host`/pseudo-headers, content bytes, and trailers.
4. **In which phase did it fail?** Inbound parser, route selection, upstream connect/TLS, stream admission, sending request, receiving response headers/body, reset/timeout, or emitting downstream?

A `502` alone does not tell you whether it was an H2 protocol error or an upstream TLS certificate mismatch; `421` can stem from authority/coalescing rather than an unready backend.

### 15.2. Hop-tagged logging

~~~text
request_id=req-demo-42
trace_id=4bf92f3577b34da6a3ce929d0e0e4736
hop=api-gateway
inbound_http_version=2
inbound_target_scheme=https
inbound_authority=api.example
inbound_path=/v1/orders/42
outbound_http_version=1.1
outbound_authority=orders.internal:8443
upstream_tls_verified=true
route=orders-v1
request_body_bytes_received=0
request_body_bytes_sent=0
upstream_status=200
downstream_status=200
response_source=origin
translation_error=none
~~~

All values are **illustrative**. Field names represent no specific proxy. In production, never populate `upstream_tls_verified=true` from a client header; it must come from verified connection TLS telemetry on that hop.

### 15.3. Error identification matrix

| Symptom | Where to check | Do not jump to fixing |
|---|---|---|
| H1 request rejected before gateway | H1 parser, request-target, Host, CL/TE | H2 max streams |
| H2 field name contains uppercase | Gateway H2 inbound validation | Body timeout |
| H2 `Connection: keep-alive` | Hop-by-hop cleanup, outbound generator | App JSON parser |
| Wrong H2 `:authority` | Routing, Host conversion, TLS SNI | Raising Content-Length |
| H2 421 | Connection coalescing/authority support | Assuming backend overloaded |
| H1 chunk markers appear in H2 DATA | Dechunk/encoding step | Client charset |
| Body length mismatch | Content-Length, framing, stream end | Simply retrying GET |
| Response 200 then reset | Response streaming, upstream reset | "Changing status to 502" |
| H2 RST_STREAM before response headers | Stream error or gateway-local mapping | Assuming HTTP 502 from origin |
| H3 QUIC close | Transport/connection lifecycle | Assigning HTTP 504 with no status |
| gRPC HTTP 200 yet RPC error | `grpc-status` trailers/stream | Reading HTTP status alone |
| SSE arrives all at once | Per-hop buffering/flushing/compression | `Cache-Control: no-cache` as streaming toggle |
| H3 falls back to H2 | Alt-Svc/QUIC reachability/capability | Disabling TLS verification |
| Upstream TLS mismatch | SNI, certificate SAN/trust, identity | Changing `Forwarded: proto=https` |

### 15.4. Test requests and responses separately

~~~text
Browser H3 → CDN H2 → Gateway H1 → Origin
    request:                         ← verify method/path/body at origin
    response:                        → verify status/headers/body at client
~~~

Passing request translation does not guarantee response translation passes. A gateway can deliver POST cleanly to the origin while misparsing chunked responses, dropping gRPC trailers, or corrupting cache headers returning to H3. Test **both directions**, covering success/error responses and body/no-body cases.

### 15.5. Use curl for observation, not whole-system conclusions

Commands are **reference examples, not executed here**:

~~~bash
# Observe protocol negotiated on client → public endpoint.
curl --http1.1 -v https://api.example/health
curl --http2 -v https://api.example/health

# Only when curl build and infrastructure support H3/QUIC.
curl --http3 -v https://api.example/health

# Inspect TLS/ALPN on a TCP/TLS connection (does not test H3 directly).
openssl s_client -connect api.example:443 \
  -servername api.example -alpn h2,http/1.1

# Test client-side response-stream behavior; -N disables only curl stdout buffering.
curl -N https://api.example/events
~~~

`curl --http2` requests H2 from the client when supported, **without controlling the gateway→origin protocol**. `curl -N` does not stop CDN buffering. `openssl s_client` over TCP/TLS reveals nothing about H3 QUIC. Proving translation requires telemetry from **both connections** at the intermediary.

### 15.6. Error statuses and retry safety

| Signal | Critical question |
|---|---|
| `400 Bad Request` | Were inbound parser/target/field syntax valid? |
| `413 Content Too Large` | Encoded/decoded byte limit at which hop? |
| `421 Misdirected Request` | Do authority and connection coalescing/SNI align? |
| `429 Too Many Requests` | Is the quota/rate-limit key trustworthy? |
| `431 Request Header Fields Too Large` | Where did decoded header list/field section exceed limits? |
| `502 Bad Gateway` | Invalid upstream HTTP response or product-mapped error? |
| `503 Service Unavailable` | No healthy endpoints, overload, or proactive origin 503? |
| `504 Gateway Timeout` | Which gateway waited in which phase, and had the response committed? |
| No HTTP status | Pre-response client/transport failure or stream reset? |

**Never auto-retry POST** when a gateway returns 502/504 due to failed protocol translation; the origin may already have executed the request. Use idempotency contracts/transaction lookups and bounded retry budgets.

## 16. Java 11: simulating normalized H1 request to H2 field block without networking

This example **does not parse raw HTTP/1.1 wire bytes** and **does not generate HTTP/2 frames**. It accepts an H1 request **already parsed by a trusted component** as method, target, scheme, header list, and **dechunked** content bytes, outputting a **logical** list of pseudo-headers and regular fields. This is a model for practicing translation rules, **not a production reverse proxy**.

~~~java
import java.nio.charset.StandardCharsets;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.HashSet;
import java.util.List;
import java.util.Locale;
import java.util.Set;

public final class HttpVersionTranslationDemo {
    static final class Field {
        final String name;
        final String value;

        Field(String name, String value) {
            this.name = name;
            this.value = value;
        }

        @Override
        public String toString() {
            return name + ": " + value;
        }
    }

    static final class ParsedH1Request {
        final String method;
        final String pathAndQuery;
        final String trustedInboundScheme;
        final List<Field> fields;
        final byte[] decodedContent;

        ParsedH1Request(String method, String pathAndQuery,
                        String trustedInboundScheme,
                        List<Field> fields, byte[] decodedContent) {
            this.method = method;
            this.pathAndQuery = pathAndQuery;
            this.trustedInboundScheme = trustedInboundScheme;
            this.fields = fields;
            this.decodedContent = decodedContent;
        }
    }

    static final class LogicalH2Request {
        final List<Field> fieldBlock;
        final byte[] content;

        LogicalH2Request(List<Field> fieldBlock, byte[] content) {
            this.fieldBlock = fieldBlock;
            this.content = content;
        }
    }

    static LogicalH2Request translateParsedH1ToH2(ParsedH1Request r) {
        // Demo supports only origin-form GET/POST, not CONNECT/OPTIONS *.
        if (!r.method.equals("GET") && !r.method.equals("POST")) {
            throw new IllegalArgumentException("Demo method unsupported");
        }
        if (!r.pathAndQuery.startsWith("/")) {
            throw new IllegalArgumentException("Not origin-form path");
        }
        if (!r.trustedInboundScheme.equals("https")
            && !r.trustedInboundScheme.equals("http")) {
            throw new IllegalArgumentException("Unknown inbound scheme");
        }

        String host = null;
        String transferCoding = null;
        String contentLength = null;
        Set<String> connectionOptions = new HashSet<>();

        for (Field f : r.fields) {
            String name = f.name.toLowerCase(Locale.ROOT);
            if (name.equals("host")) {
                if (host != null) {
                    throw new IllegalArgumentException("Duplicate Host");
                }
                host = f.value;
            } else if (name.equals("connection")) {
                for (String item : f.value.split(",")) {
                    connectionOptions.add(
                        item.trim().toLowerCase(Locale.ROOT));
                }
            } else if (name.equals("transfer-encoding")) {
                if (transferCoding != null) {
                    throw new IllegalArgumentException(
                        "Duplicate Transfer-Encoding (demo)");
                }
                transferCoding = f.value.trim();
            } else if (name.equals("content-length")) {
                if (contentLength != null) {
                    throw new IllegalArgumentException(
                        "Duplicate Content-Length (demo)");
                }
                contentLength = f.value.trim();
            }
        }

        if (host == null || !host.matches("[A-Za-z0-9.-]+(:[0-9]+)?")) {
            throw new IllegalArgumentException("Invalid demo Host");
        }
        if (transferCoding != null && contentLength != null) {
            throw new IllegalArgumentException("Ambiguous CL/TE framing");
        }
        if (transferCoding != null
            && !transferCoding.equalsIgnoreCase("chunked")) {
            throw new IllegalArgumentException(
                "Unsupported demo transfer coding");
        }
        if (contentLength != null) {
            long declared;
            try {
                declared = Long.parseLong(contentLength);
            } catch (NumberFormatException e) {
                throw new IllegalArgumentException(
                    "Invalid demo Content-Length", e);
            }
            if (declared != r.decodedContent.length) {
                throw new IllegalArgumentException(
                    "Content-Length does not match content");
            }
        }

        // Demo rejects Connection options targeting key semantic fields.
        if (connectionOptions.contains("host")
            || connectionOptions.contains("authorization")
            || connectionOptions.contains("content-length")) {
            throw new IllegalArgumentException(
                "Unsafe Connection-nominated field (demo)");
        }

        List<Field> out = new ArrayList<>();
        out.add(new Field(":method", r.method));
        out.add(new Field(":scheme", r.trustedInboundScheme));
        out.add(new Field(":authority", host));
        out.add(new Field(":path", r.pathAndQuery));

        Set<String> forbiddenOnH2 = new HashSet<>(Arrays.asList(
            "host", "connection", "keep-alive", "proxy-connection",
            "upgrade", "transfer-encoding", "te", "trailer"
        ));

        for (Field f : r.fields) {
            String lower = f.name.toLowerCase(Locale.ROOT);
            if (forbiddenOnH2.contains(lower)
                || connectionOptions.contains(lower)) {
                continue;
            }
            // Content-Length is kept only if validated above.
            out.add(new Field(lower, f.value));
        }

        // Raw H1 chunk markers do NOT belong in decodedContent!
        return new LogicalH2Request(
            out, Arrays.copyOf(r.decodedContent, r.decodedContent.length));
    }

    public static void main(String[] args) {
        byte[] content = "hello".getBytes(StandardCharsets.US_ASCII);

        List<Field> inboundFields = Arrays.asList(
            new Field("Host", "api.example"),
            new Field("Connection", "keep-alive, X-Hop-Debug"),
            new Field("Keep-Alive", "timeout=5"),
            new Field("X-Hop-Debug", "must-not-forward"),
            new Field("Transfer-Encoding", "chunked"),
            new Field("Content-Type", "text/plain"),
            new Field("Accept", "text/plain"),
            new Field("Via", "1.1 edge-a")
        );

        ParsedH1Request inbound = new ParsedH1Request(
            "POST", "/echo", "https", inboundFields, content);

        LogicalH2Request h2 = translateParsedH1ToH2(inbound);
        for (Field f : h2.fieldBlock) {
            System.out.println(f);
        }
        System.out.println("DATA bytes=" + h2.content.length);
        System.out.println(
            new String(h2.content, StandardCharsets.US_ASCII));

        // Expected:
        // :method: POST
        // :scheme: https
        // :authority: api.example
        // :path: /echo
        // content-type: text/plain
        // accept: text/plain
        // via: 1.1 edge-a
        // DATA bytes=5
        // hello
    }
}
~~~

### 16.1. What the code illustrates

- **`:scheme` comes from the trusted connection context**, never an arbitrary `X-Forwarded-Proto`.
- **`:authority` comes from the validated `Host`** in the demo's H1 origin-form subset.
- `Connection` and the nominated `X-Hop-Debug` along with `Keep-Alive`/`Transfer-Encoding` never appear in the H2 field block.
- H2 regular field names are lowercased, while `text/plain` and `Via` values remain unaltered.
- Real content is `hello` (5 bytes). H1 chunk sizes/CRLFs were removed beforehand per the **input assumption**.
- If a request contains both CL and TE, the code **rejects** instead of guessing framing.

### 16.2. Why is this not an HTTP/2 implementation?

The program does not support:

1. Parsing raw H1 bytes, request-line grammar, invalid folded lines, duplicate-field nuances, transfer coding chains, or real chunk decoding.
2. Absolute-form/authority-form/asterisk-form, CONNECT, extended CONNECT, WebSockets, 1xx, trailers, or response translation.
3. HPACK/QPACK, H2/H3 binary frames, full pseudo-header validation, flow control, cancellation, or GOAWAY/QUIC.
4. HTTP client/networking, TLS/ALPN, peer identity, routing, caches, retries, or load balancing.
5. Full RFC-compliant hostname/IPv6 authority parsing; the `Host` regex is strictly a **demo subset**.
6. Production handling of arbitrary `Connection` options or full HTTP security semantics; sensitive names are rejected solely to illustrate policy.
7. Body streaming: `byte[]` is preloaded; production requires bounded buffers and backpressure.

Never put this code on public ingress in place of a mature HTTP library/proxy. **The learning point** is separating *inbound parser*, *semantic representation*, and *outbound serializer*.

### 16.3. What more do H2→H1 and H3→H2 need?

H2→H1 must **generate the H1 start-line and Host**, choose valid H1 framing (Content-Length, chunked, or proper delimitation), and manage connection reuse and trailers. H3→H2 must convert between **H3/QUIC stream framing + QPACK** and **H2/TCP frames + HPACK**, preserving pseudo-header semantics and message content. Both must handle H2/H3 stream resets, resource limits, and errors—not just a field map.

### 16.4. Verifying invariants of the program

| Changed input | Expected result |
|---|---|
| Valid H1 `Host: api.example` | H2 `:authority: api.example` |
| `Connection: X-Hop-Debug` | `x-hop-debug` stripped |
| `Transfer-Encoding: chunked` | No `transfer-encoding` in H2 block |
| `decodedContent = hello` | DATA content 5 bytes `hello` |
| CL alongside TE | Rejected before translation |
| CL mismatches byte length | Rejected |
| Duplicate Host | Rejected |
| Connection nominates `Authorization` | Rejected per demo policy |
| Inbound `Via` | May remain regular field `via`, not self-authenticating |

The aim is **checking invariants**, not asking learners to write an HTTP proxy from scratch.

## 17. Four end-to-end scenarios across H1/H2/H3

### 17.1. Scenario A: H3 browser → H2 gateway → H1 backend

~~~text
Browser:
  GET https://api.example/v1/orders/42
  negotiated H3 with CDN

CDN:
  received H3
  outbound to gateway: H2
  :method GET
  :scheme https
  :authority api.example
  :path /v1/orders/42

Gateway:
  received H2
  route to orders.internal:8443
  outbound to origin: H1 over TLS
  GET /orders/42 HTTP/1.1
  Host: orders.internal:8443

Origin:
  received H1
  returns 200 JSON

Gateway:
  emits H2 :status 200 + DATA

CDN:
  emits H3 :status 200 + DATA
~~~

Here:

- Public target and internal route differ deliberately.
- H3 on the client does not force the backend to speak QUIC.
- Inbound H2 `:authority: api.example` does not force outbound H1 `Host` to remain `api.example`; the gateway rewrote the upstream target per route.
- The response preserves status/content semantics despite different H1 start-lines and H2/H3 framing.

### 17.2. Scenario B: H1 chunked upload → H2 upstream

~~~http
POST /echo HTTP/1.1
Host: api.example
Content-Type: text/plain
Transfer-Encoding: chunked

2
he
3
llo
0

~~~

The gateway reads and dechunks the content into 5 ASCII bytes `hello`. On outbound H2 (logically):

~~~text
:method: POST
:scheme: https
:authority: api.example
:path: /echo
content-type: text/plain

DATA: hello
END_STREAM
~~~

If the origin sees literal `2\r\nhe\r\n3\r\nllo...` as content, translation is broken. Conversely, if the gateway receives a malformed raw H1 stream, it must never "just emit H2 DATA for bytes read so far" and let the origin interpret a different message boundary.

### 17.3. Scenario C: H2 gRPC stream through an H1-only upstream gateway

A client sends a gRPC server-streaming call over H2 expecting multiple gRPC messages and trailing `grpc-status`. The gateway is configured for H1 upstream **without a gRPC-compatible translation mechanism**.

**The root mistake** is choosing a protocol/path incompatible with the gRPC contract, not merely missing `Content-Length`. Valid fixes include:

1. Keep H2 across every hop required by gRPC.
2. Use a gRPC-aware gateway designed to bridge to another application-level API (such as gRPC-JSON transcoding with explicit schemas and semantics).
3. If using another streaming protocol, define explicit message framing/trailers/status mappings rather than stuffing raw H2 gRPC bytes into H1 JSON.

A gateway 5xx or client RPC error is the **symptom**; fix protocol support along the entire path.

### 17.4. Scenario D: H3 edge serves a cache hit

Client sends:

~~~text
GET https://docs.example/guide
HTTP/3 to CDN
~~~

The CDN holds a fresh cacheable representation and responds immediately over H3 **without opening an H2 connection to the gateway**. Testing "does the backend support H2/H1?" with a cache hit proves nothing about translation.

Real translation tests must use a route/condition exercising the upstream path per policy while respecting HTTP caching semantics and privacy. Cache bypassing requires understanding the product and auth rather than scattering random headers that corrupt cache keys.

### 17.5. Scenario E: Downstream H2 committed 200, then H1 origin closes early

H1 origin returns:

~~~http
HTTP/1.1 200 OK
Content-Length: 100

hello
~~~

Suppose the origin closes the connection after 5 bytes. If the gateway **has not sent response headers downstream yet**, it can emit a local error (often `502`). Once the gateway has sent H2 `:status: 200` and a DATA frame to the client, **it must not send a new final `:status: 502` on that same stream to "change" status**. It must signal incomplete/reset per H2/implementation, and the client must detect the incomplete body.

### 17.6. Scenario F: Gateway receives H1 request with spoofed public URL

Client sends:

~~~http
GET /admin HTTP/1.1
Host: api.example
X-Forwarded-Host: admin.internal
X-Forwarded-Proto: https
Via: 3 trusted-edge

~~~

If a gateway builds H2 `:authority: admin.internal` from **client-supplied `X-Forwarded-Host`**, it routes wrongly. Authority must come from parsed target/Host and trusted route context; use forwarded metadata only when the **proxy peer is authenticated** and boundary policy permits. Spoofed `Via` likewise never proves edge traversal.

## 18. Version conversion testing and debugging matrix

### 18.1. Test matrix

| Case | What to preserve | Bug to catch |
|---|---|---|
| H1 GET origin-form → H2 | Method, path/query, authority | Lost query or wrong Host |
| H1 absolute-form → H2 | URI scheme/authority from absolute target per rules | Trusting conflicting Host |
| H1 OPTIONS * → H2 | `:path: *` | Turning `*` into `/` |
| H1 CONNECT → H2 | Special CONNECT pseudo-headers, tunnel lifecycle | Adding GET-style `:scheme`/`:path` |
| H1 WebSocket 101 → H2 | Extended CONNECT when supported | Copying H1 `101`/`Connection: Upgrade` |
| H1 chunked → H2 DATA | Intact content bytes | Chunk-size markers mixed into content |
| H2 DATA → H1 chunked | Construct valid H1 framing | Copying H2 frames as raw H1 bytes |
| H1 CL 5 / body `hello` → H2 | Consistent content length | Changing to 4 or 6 bytes |
| H1 CL/TE conflict | Reject/normalize per HTTP security rules | Request smuggling |
| H1 `Connection: X-Hop` | Drop nominated field and Connection | Leaking hop-local field into H2 |
| H1 `Content-Encoding: gzip` | Representation coding/bytes when untransformed | Dropping gzip thinking it was chunked |
| H1 mixed-case headers → H2 | Lowercase names, preserve values | Lowercasing bearer tokens |
| H1 chunked trailers → H2 | Trailing fields/semantics when supported | Merging trailers into body |
| H2 gRPC → H1 | RPC/streaming/trailers contract if transcoding designed | Losing `grpc-status` |
| H1 100 Continue → H2 | Interim vs final response semantics | Treating 100 as final success |
| H1 103 Early Hints → H2 | Interim metadata per support policy | Turning 103 into 200 |
| H1 HEAD/204/304 → H2 | No response body | Emitting fake DATA to "match length" |
| H2 :authority differs from regular Host | Validate authority/route | Tenant confusion |
| Oversized H2/H3 field block | Header list/field section limits | Checking only compressed bytes |
| H2 RST_STREAM | Stream error vs HTTP status | Labeling RST_STREAM as 502 |
| H3 QUIC connection close | Transport vs HTTP error | Assigning 504 with no status |
| H3 client → H2 CDN upstream | Independent per-hop versions | Assuming origin received H3 |
| H2 upstream connection full | Bounded queues, stream concurrency | Unbounded queues |
| SSE H1 → H2/H3 | Incremental events, stream completion | Full response buffering |
| CDN cache hit | Proper HTTP caching | Using cache hits to prove upstream translation |
| Forwarded origin 503 | Origin is response producer | Blaming CDN |
| Retrying timed-out POST | Idempotency/business outcome | Uncontrolled payment replay |
| `Via: 3 edge, 2 gw` | Received version semantics | Reading `2 gw` as outbound H2 |

### 18.2. Never skip verifying both directions

**Request path:** from client method/target/headers/body to actual origin request.

**Response path:** from origin status/interim headers/body/trailers to final client response, including stream resets or caches. A clean H1→H2 request can still produce a broken H2 response if the H1 origin sends malformed chunked bodies.

### 18.3. When a field is missing at the backend

Ask:

- Was it a valid stripped H1 hop-by-hop field?
- Was it a pseudo-header translated into H1 start-line/`Host`?
- Was it an unsupported trailer dropped per policy?
- Was it an authorization field consumed by the gateway per contract?
- Was it altered by a transform, content negotiation, or cache policy?

**Never assume "missing header = bug"** when a field belonged to a single hop; equally, never assume "missing Authorization = normal because of H2" if the backend relies on it for authentication.

### 18.4. When 502/504 appears only on H2 or H3

Investigate in order:

1. Was an actual HTTP status received, or a TLS/QUIC/stream reset?
2. Did the client-facing ALPN/QUIC connection actually use the expected version?
3. Did CDN/gateway inbound parsing handle fields/pseudo-headers properly?
4. Do outbound protocol/route, SNI, and peer certificates align?
5. Were content framing and trailers converted accurately?
6. Were connection pools, max streams, GOAWAY/cancellations, or response-header/body timeouts hit?
7. Did the origin actually receive the request and emit a valid response?
8. Did a cache hit or redirect send the request along another path?

Replace every guess with **hop/phase evidence** instead of cranking up all timeouts or disabling TLS validation.

### 18.5. Minimum verification workflow with proper tools

In authorized test environments:

- **Client:** record negotiated protocol, HTTP status (if any), response headers, time-to-first-body, and stream errors.
- **Edge:** record received/outbound versions, cache hit, route, upstream attempts, and error phase.
- **Gateway:** record field conversion outcome, validated authority, request/response byte counts, trailers, ALPN/SNI, and response source.
- **Origin:** record inbound HTTP version, target, method, request received, bytes, response status, trailers, and commit state.
- **Application:** verify business invariants—idempotency, authentication, cache isolation, and streaming latency.

Use sanitized IDs in metrics; never log raw bearer tokens, passwords, cookies, or personal payloads.

## 19. Worked scenario exercises

### Exercise A — Which hop owns the HTTP version?

~~~text
Browser --H3--> CDN --H2--> Gateway --H1--> Origin
~~~

**Question:** Does the browser using H3 force the origin to support QUIC/H3?

**Solution:** No. CDN and gateway terminate each hop and issue outbound requests over different versions. Browser–CDN uses H3; CDN–gateway uses H2; gateway–origin uses H1. The origin only needs to speak HTTP/1.1 properly on its actual connection.

### Exercise B — Is HTTPS always H2?

Client calls `https://api.example/orders`.

**Question:** Solely from the URL, can you conclude the public connection uses H2?

**Solution:** No. `https` states the HTTPS scheme. H1/H2 run over TLS/TCP; H3 runs over QUIC/TLS. Check ALPN/QUIC observations or client telemetry for the version.

### Exercise C — H1 origin-form to H2

~~~http
GET /orders/42?include=items HTTP/1.1
Host: api.example
Accept: application/json

~~~

**Question:** Write the H2 request at the level of field semantics.

**Solution:** Assuming the verified inbound scheme is `https`, the logical field block is:

~~~text
:method: GET
:scheme: https
:authority: api.example
:path: /orders/42?include=items
accept: application/json
~~~

This is the decoded field representation, **not H2 wire text**. Path must keep the query; host must never come from a spoofable custom header.

### Exercise D — H1 absolute-form to a forward proxy

~~~http
GET http://catalog.example:8080/items?q=java HTTP/1.1
Host: catalog.example:8080

~~~

**Question:** When the proxy forwards H1 to the origin, what is the usual request-target?

**Solution:** Origin-form `/items?q=java` with matching `Host: catalog.example:8080`, absent route rewrites. The proxy must resolve authority from the **absolute URI** per rules rather than trusting a conflicting Host.

### Exercise E — OPTIONS asterisk-form

~~~http
OPTIONS * HTTP/1.1
Host: api.example

~~~

**Question:** May H2 `:path` be turned into `/`?

**Solution:** No. Under server-wide OPTIONS semantics, `:path: *` is the accurate representation where applicable. `*` differs from `/`.

### Exercise F — H1 chunked to H2 DATA

H1 origin sends:

~~~http
HTTP/1.1 200 OK
Transfer-Encoding: chunked

2
he
3
llo
0

~~~

**Question:** What is the real body content when the gateway emits H2?

**Solution:** Only the 5 bytes `hello`. Chunk-size lines `2`, `3`, `0` and CRLFs belong to H1 transfer framing and must never enter H2 DATA content. The gateway can pack `hello` into one or multiple DATA frames.

### Exercise G — Content-Length does not mean full buffering

An H1 response has `Content-Length: 1000000`.

**Question:** Must the gateway wait for all one million bytes before forwarding any DATA over H2?

**Solution:** No. If implementation/policy allows, it can stream content incrementally as long as the final byte total matches the length. `Content-Length` describes content length, not mandatory full buffering.

### Exercise H — CL/TE conflict

~~~http
POST /upload HTTP/1.1
Host: api.example
Content-Length: 100
Transfer-Encoding: chunked

~~~

**Question:** Should the gateway keep CL=100, drop TE, and forward H2 on a guess?

**Solution:** No. H1 senders must never emit both indicators; gateways must enforce strict HTTP parsing/validation and security policies. Guessing arbitrarily risks frontend/backend disagreement on message boundaries, causing request smuggling.

### Exercise I — Unfamiliar Connection option

~~~http
GET / HTTP/1.1
Host: api.example
Connection: keep-alive, X-Hop-Debug
X-Hop-Debug: only-this-connection
Accept: application/json

~~~

**Question:** Which fields must not be forwarded into the H2 block?

**Solution:** `Connection` and `X-Hop-Debug` because it is nominated in Connection options, along with other hop-by-hop fields like `Keep-Alive` if present. `Accept` retains request semantics and can be kept. Do not strip only a hardcoded list and miss custom nominated options.

### Exercise J — Content-Encoding gzip

H1 response:

~~~http
Content-Encoding: gzip
Transfer-Encoding: chunked
Vary: Accept-Encoding
~~~

**Question:** When dechunking and translating to H2, must gzip be decompressed and `Vary` deleted?

**Solution:** No. `Transfer-Encoding: chunked` is H1 transfer coding; `Content-Encoding: gzip` is representation coding. When merely dechunking, keep the compressed content and `Content-Encoding`/`Vary` intact. Only if actually decompressing/transforming must metadata, validators/ranges, and cache conditions be updated.

### Exercise K — H2 field names and tokens

Inbound H1:

~~~http
Authorization: Bearer AbCdEf123
Content-Type: application/json

~~~

**Question:** Must outbound H2 lowercase the bearer token into `abcdef123` too?

**Solution:** No. Field names are lowercased (`authorization`, `content-type`); **values must retain their exact semantics and bytes**, including credential casing. Lowercasing tokens breaks authentication.

### Exercise L — 201 response to H3

H1 origin returns:

~~~http
HTTP/1.1 201 Created
Location: /orders/42
Content-Length: 0

~~~

**Question:** Does H3 at the CDN need the reason phrase `Created`?

**Solution:** No. H3 uses `:status: 201`. `Location` retains its location semantics and the body stays empty here; H1's reason phrase need not be reproduced in H3.

### Exercise M — HEAD and 304

Origin returns resource metadata for `HEAD`; another request sends `If-None-Match` and receives `304 Not Modified`.

**Question:** May a gateway fabricate response content from `Content-Length` metadata thinking H2 needs a DATA frame?

**Solution:** No. HEAD carries no response content; 304 likewise carries no ordinary body. H2/H3 end the message/stream per protocol without creating fake DATA content.

### Exercise N — Trailers and gRPC

An H2 gRPC response has `:status: 200`, DATA messages, and trailing `grpc-status: 7`.

**Question:** Does a gateway that drops trailers and forwards only HTTP 200 to H1 preserve RPC semantics?

**Solution:** No. HTTP status 200 does not convey gRPC application status; `grpc-status: 7` signals an RPC error. Use gRPC-aware translation or keep a trailer-capable protocol rather than falsely treating the RPC as successful.

### Exercise O — 100 Continue

An H1 client sends `Expect: 100-continue` and receives `100 Continue`.

**Question:** Can the gateway treat `100` as a final 2xx and end the H2 response?

**Solution:** No. `100` is an interim informational response. Request body and a final response like `201` or `413` follow; translation must preserve sequence and semantics.

### Exercise P — H1 WebSocket to H2

Client uses H1 `Upgrade: websocket` and gets `101 Switching Protocols` when accepted.

**Question:** May a proxy copy `Connection: Upgrade` and emit H2 `:status: 101`?

**Solution:** No. H2 forbids H1 connection-specific fields; WebSocket over H2 uses extended CONNECT per RFC 8441 when supported. The gateway must perform protocol-aware mapping covering handshake and stream/tunnel lifecycle.

### Exercise Q — Standard CONNECT and pseudo-headers

An H1 forward proxy receives `CONNECT api.example:443 HTTP/1.1`.

**Question:** Does H2 standard CONNECT add `:path: /` and `:scheme: https` like GET?

**Solution:** No. Standard CONNECT has special pseudo-header rules using `:method: CONNECT` and `:authority: api.example:443`; do not add `:scheme`/`:path` like a regular GET. Once the tunnel succeeds, inner bytes are not HTTP messages for the proxy to translate.

### Exercise R — ALPN and Alt-Svc

H1 response carries:

~~~http
Alt-Svc: h3=":443"; ma=86400
~~~

**Question:** Does the current H1 response immediately turn into HTTP/3?

**Solution:** No. `Alt-Svc` advertises an alternative service for potential future use per capability/policy, without changing the wire format of the response in flight. H3 requires a QUIC connection, not an H1 header named "HTTP3=true."

### Exercise S — Via received H3, gateway sent H1

~~~text
Client --H3--> Edge --H2--> Gateway --H1--> Origin
Via: 3 edge-a, 2 gateway-b
~~~

**Question:** Does `2 gateway-b` prove the gateway sent HTTP/2 to the origin?

**Solution:** No. That `Via` entry describes the gateway's received protocol (H2). Gateway→origin is using H1 per the diagram. Verify with outbound connection telemetry.

### Exercise T — `Forwarded: proto=https`

Backend receives cleartext H1 from the gateway with:

~~~http
Forwarded: for=198.51.100.77;proto=https;host=api.example
~~~

**Question:** Can you conclude from this that the browser used H2?

**Solution:** No. `proto=https` indicates only the proxy-reported public/prior scheme. The browser could use H1, H2, or H3 over HTTPS. The field also needs a trust boundary before guiding redirects or security.

### Exercise U — H2 421 and authority

An H2 request carries `:authority: billing.example`, yet the gateway uses an upstream connection valid only for a different origin.

**Question:** Could `421` occur, and what should be fixed?

**Solution:** `421 Misdirected Request` fits when a server cannot serve the target origin on that connection. Check pool keys, certificate/SNI, coalescing, and `:authority`, rather than raising body timeouts or altering the method.

### Exercise V — H3 response stream reset after 200

Client received H3 final `:status: 200` and partial content; upstream gateway resets.

**Question:** Can the CDN emit a second final `:status: 502` on the same HTTP response to fix the state?

**Solution:** No. The final response already committed. The CDN must handle it via stream/connection error semantics; the client treats the body as incomplete. A new 502 status cannot overwrite a sent status.

### Exercise W — Stream concurrency and 503

Gateway accepts 100 H2 streams yet has only 10 H1 upstream connections and a full queue.

**Question:** Since inbound is H2, can the H1 backend naturally process 100 concurrent requests on one connection?

**Solution:** No. The gateway must multiplex-to-pool pace those H2 streams onto the H1 pool using bounded queues, backpressure, and admission control. Queue/pool saturation can yield local `503` per policy, not meaning H2 binary frames are broken.

### Exercise X — End-to-end synthesis of request, response, cache, and security

Architecture:

~~~text
Browser --H3--> CDN --H2--> Gateway --H1--> Origin
~~~

Client sends:

~~~text
GET https://api.example/orders/42
Accept: application/json
X-Forwarded-Host: admin.internal     (client-supplied)
~~~

H1 origin returns:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: private, no-store
Content-Length: 9

{"id":42}
~~~

**Question:** Describe the invariants and correct intermediary decisions.

**Solution:**

1. CDN receives H3 yet **does not force gateway/origin to speak H3**; it speaks H2 upstream per model.
2. Gateway receives H2 and can emit H1 origin-form with `Host` taken from the **validated target and valid route**, ignoring client-supplied `X-Forwarded-Host: admin.internal`.
3. H1 response body has 9 bytes `{"id":42}`, so translating H1→H2→H3 puts the exact content bytes into DATA/stream end without copying H1 start-line or framing.
4. Status `200` and `Content-Type: application/json` keep their semantics; `Content-Length: 9` may be preserved if outbound bytes remain 9.
5. `Cache-Control: private, no-store` must be respected per HTTP caching, never turned into a public cache entry just because the CDN speaks H3.
6. If gateway or CDN transforms the representation, update lengths, validators, encoding, and cache metadata accordingly.
7. If the response stream cuts off after `200` committed, the client sees incomplete/stream reset rather than "swapping status to 502" on the same response.

**General lesson:** Changing HTTP versions changes **how messages are serialized and paced on each hop**, without granting permission to bypass target authority, security boundaries, representation integrity, or cache semantics.

## 20. Implementation checklists, mental model, and normative sources

### 20.1. Checklist for clients

1. Record **URL scheme**, protocol negotiated on **client→edge**, and actual HTTP status or stream error received.
2. Never assume the origin speaks H3 just because the client speaks H3 to the CDN.
3. Handle `Alt-Svc`/H3 fallback per capabilities and security policy without skipping TLS verification.
4. For uploads, know whether request bodies are replayable; handle `100 Continue` without mistaking it for final success.
5. For responses, read bodies until valid completion; verify lengths, trailers, and stream resets where protocol/app require.
6. For SSE, use a streaming reader rather than waiting for full response body; measure time-to-first-event and intervals.
7. For gRPC, inspect gRPC status/trailers and deadlines/cancellation, not HTTP `:status: 200` alone.
8. Retry strictly by method/idempotency and remaining deadline; `502`/`504` after POST can mean an unknown outcome.

### 20.2. Checklist for CDN and public edge

1. Log **received HTTP version** and **outbound upstream HTTP version** separately.
2. Validate public target authority, TLS/ALPN/QUIC/`Alt-Svc` discovery, and connection routing.
3. Implement H1/H2/H3 parsing and body framing using **compliant protocol libraries**, never assembling raw frames manually.
4. Strip connection-specific fields when translating H1 to H2/H3; process `Connection` options properly.
5. Bound request-targets and header fields (after HPACK/QPACK decoding), body bytes, and decoded payloads.
6. Configure response buffering suitably for SSE/gRPC/WebSocket; enforce backpressure/flow control without unbounded queues.
7. Distinguish cache hits from forwarded upstream requests; obey `Cache-Control`, `Vary`, `Authorization`, and private isolation.
8. Standardize timeouts, retries, error mappings, correlation IDs, and logs of response producer/translation phase.
9. Lock down `Forwarded`/`X-Forwarded-*`; ignore self-declared inputs trying to bypass routes/auth/WAF.

### 20.3. Checklist for API gateway and service mesh

1. Handle inbound H1 origin/absolute/authority/asterisk request-targets per method and proxy role.
2. Emit H2/H3 `:method`/`:scheme`/`:authority`/`:path` accurately; when emitting H1, construct matching request-line and `Host`.
3. Revalidate authority/Host/SNI, routing policy, and connection coalescing to prevent `421`, host confusion, and cross-tenant access.
4. Separate H1 chunk framing from content; when emitting H1, build fresh framing rather than copying H2/H3 DATA framing bytes.
5. Reject conflicting `Content-Length`/`Transfer-Encoding` and enforce consistent body lengths to prevent request smuggling.
6. Handle interim 1xx, no-body statuses/HEAD, trailers, end-of-stream, and response commit state properly.
7. Separate standard CONNECT, H1 WebSocket Upgrade, and H2/H3 extended CONNECT; enable only what implementations support.
8. For gRPC, enforce H2 contracts, framing, trailers, and `grpc-status`; never blindly downgrade to H1.
9. Separate connection pools from stream limits, active requests, bounded queues, deadlines, and backpressure.
10. Log **upstream protocol**, **downstream protocol**, route, attempts, response source, and error phase without logging secrets.
11. Never auto-retry side-effectful POSTs once upstream received the request; use idempotency contracts.
12. Once a response commits, handle failures via stream reset/close rather than emitting a second final status.

### 20.4. Checklist for origin/backend

1. Know which version **the backend actually receives**, rather than guessing from public URLs or `Via`.
2. For H1, emit valid status-lines, header fields, and `Content-Length`/chunked/body framing.
3. For H2/H3, obey pseudo-header rules, lowercase field names, end-stream/trailers, and never emit H1 hop-by-hop fields.
4. Never trust `Forwarded`/`X-Forwarded-Proto` as TLS/identity proof unless the proxy peer is authenticated.
5. When generating redirects or cookies, use public scheme/host from a trusted ingress contract instead of hardcoding internal authority.
6. Preserve cache metadata/ETags/`Vary` when intermediaries compress or transform representations.
7. Support cancellation, stream deadlines, bounded body handling, and slow-consumer resource controls.
8. Log request received, body bytes, response status, stream completion, and transaction commit separately for gateway error reconciliation.

### 20.5. Typical connection-analysis workflow

~~~mermaid
flowchart TD
    A["Request public URL"] --> B["Identify client-edge protocol H1/H2/H3"]
    B --> C["Edge: parser + authority validation"]
    C --> D["Edge outbound protocol + target route"]
    D --> E["Gateway: inbound semantic message"]
    E --> F["Gateway outbound H1/H2/H3 + peer TLS"]
    F --> G["Origin request: method, Host, body bytes"]
    G --> H["Origin response: status, content, trailers"]
    H --> I["Gateway response translation, errors, buffers"]
    I --> J["Edge cache/policy + H3/H2/H1 response"]
    J --> K["Client status, body completion, stream errors"]
~~~

At every box, ask **"was the message parsed validly?"**, **"what are inbound and outbound versions?"**, **"which target authority was actually used?"**, and **"did content bytes change or only framing?"**. When failures strike, also log **response producer**, **error phase**, **upstream attempts**, and **whether the response already committed**.

### 20.6. Ten key rules to remember

1. **HTTP version belongs to each hop**, not solely to the URL.
2. **H1 start-line + Host** differs from **H2/H3 pseudo-headers**.
3. **H1 chunked framing** never belongs inside H2/H3 DATA content.
4. **Content-Encoding** is representation coding, not H1 `Transfer-Encoding`.
5. H1 **`Connection`/`Keep-Alive`/`Upgrade`** must never be copied as regular H2/H3 fields.
6. **Trailers/1xx/HEAD/204/304/CONNECT** have special semantics requiring accurate translation.
7. **H2/H3 multiplexing** differs from H1 persistent connections; gateways need flow control/backpressure and bounded queues.
8. **ALPN/Alt-Svc/Via/Forwarded** answer different questions and never replace connection telemetry.
9. **Protocol translation never permits bypassing auth/cache/redirect/target rules**, nor makes request smuggling vanish.
10. **Diagnose bidirectionally, per hop, and per phase** without assuming from a final status that the origin received, processed, or returned the error.

**Conclusion:** Translating HTTP/1.1, HTTP/2, and HTTP/3 across intermediaries means **interpreting the inbound message accurately and re-encoding the outbound message accurately**, preserving HTTP semantics while adapting framing, pseudo-headers, connection state, and stream lifecycles to the target protocol. Keeping systems secure and debuggable requires separating **public request target, trusted connection context, intermediary route, representation bytes, cache/auth policies, and response completion**. A sound gateway does not merely "speak H1/H2/H3"—it can prove **which message reached which hop, under which authority, and in which phase it succeeded or failed**.

### 20.7. Normative sources and further reading

- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110.html): request methods, target URIs, intermediaries, HTTP fields, `Via`, status semantics, `CONNECT`, content negotiation, and caching-related fields.
- [RFC 9112 — HTTP/1.1](https://www.rfc-editor.org/rfc/rfc9112.html): start-lines, request-target forms, `Host`, message body length, `Transfer-Encoding: chunked`, connection management, and request smuggling concerns.
- [RFC 9113 — HTTP/2](https://www.rfc-editor.org/rfc/rfc9113.html): pseudo-headers, HPACK, streams/DATA, flow control, connection-specific field restrictions, trailers, and resets/GOAWAY.
- [RFC 9114 — HTTP/3](https://www.rfc-editor.org/rfc/rfc9114.html): HTTP fields/frames over QUIC, request/response streams, H3 connection management, and protocol requirements.
- [RFC 9000 — QUIC Transport](https://www.rfc-editor.org/rfc/rfc9000.html): QUIC connection/stream flow control, resets, and transport errors.
- [RFC 9204 — QPACK: Field Compression for HTTP/3](https://www.rfc-editor.org/rfc/rfc9204.html): field section compression for H3.
- [RFC 7541 — HPACK: Header Compression for HTTP/2](https://www.rfc-editor.org/rfc/rfc7541.html): field block compression for H2.
- [RFC 9111 — HTTP Caching](https://www.rfc-editor.org/rfc/rfc9111.html): cache correctness, `Vary`, validators, freshness, and shared/private responses.
- [RFC 7838 — HTTP Alternative Services](https://www.rfc-editor.org/rfc/rfc7838.html): `Alt-Svc` and advertising alternative services.
- [RFC 8441 — Bootstrapping WebSockets with HTTP/2](https://www.rfc-editor.org/rfc/rfc8441.html): extended CONNECT for WebSockets in H2 when supported.
- [RFC 9220 — Bootstrapping WebSockets with HTTP/3](https://www.rfc-editor.org/rfc/rfc9220.html): WebSockets over H3 with extended CONNECT.
- [RFC 6455 — The WebSocket Protocol](https://www.rfc-editor.org/rfc/rfc6455.html): WebSocket H1 handshakes, `101`, and frames.
- [RFC 8297 — An HTTP Status Code for Indicating Hints](https://www.rfc-editor.org/rfc/rfc8297.html): `103 Early Hints`.
- [RFC 8470 — Using Early Data in HTTP](https://www.rfc-editor.org/rfc/rfc8470.html): `425 Too Early` and controlling early-data/replay risk.
- [RFC 7239 — Forwarded HTTP Extension](https://www.rfc-editor.org/rfc/rfc7239.html): `Forwarded`, prior scheme/host/node across proxies, and trust implications.
- [RFC 8446 — TLS 1.3](https://www.rfc-editor.org/rfc/rfc8446.html): TLS handshakes, peer identity, and per-hop security.
- [W3C Trace Context](https://www.w3.org/TR/trace-context/): `traceparent`/`tracestate` for correlation, not authentication.
- [gRPC over HTTP/2 Protocol](https://github.com/grpc/grpc/blob/master/doc/PROTOCOL-HTTP2.md): message framing, trailers/`grpc-status`, and gRPC semantics.
- [Java 11 `java.net.http.HttpClient` API](https://docs.oracle.com/en/java/javase/11/docs/api/java.net.http/java/net/http/HttpClient.html): HTTP client/version selection example; the Java simulation above **makes no network calls** and does not replace a real HTTP parser.
