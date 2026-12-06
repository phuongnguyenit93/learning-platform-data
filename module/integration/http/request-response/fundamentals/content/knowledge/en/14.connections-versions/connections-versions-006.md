# Pseudo-Headers and Request Representation in HTTP/2

When migrating an application from HTTP/1.1 to HTTP/2, endpoints like `GET /v1/products/42` or `POST /v1/orders` **do not change business meaning**. However, if you inspect a packet capture or frame analyzer, you will not see literal text lines like `GET /v1/products/42 HTTP/1.1` or `HTTP/1.1 200 OK` as in HTTP/1.1. HTTP/2 uses **binary frames** and **pseudo-header fields** to represent the information previously carried in the request line and status line.

A typical HTTP/2 request contains fields such as `:method`, `:scheme`, `:authority`, and `:path`; an HTTP/2 response contains `:status`. The leading colon is **not decorative**: it marks a field type reserved by the HTTP/2 protocol, subject to stricter placement and usage rules than regular fields like `accept` or `content-type`.

This lesson belongs to the **Connections and Versions** chapter of the **HTTP request–response fundamentals** module. We will cover URL, method, status, headers, body, building HTTP/2 messages, proxy request parsing, HTTP caching, redirects, content negotiation, framing/transport errors, and hands-on Java/`curl` examples. The focus is **reading the target and semantics of a request accurately, even though its wire representation has changed**.

## 1. Learning Objectives

After this lesson, you can:

1. Explain why HTTP/2 **does not use HTTP/1.1 request/status lines** and which parts of them pseudo-headers replace.
2. Read `:method`, `:scheme`, `:authority`, `:path`, `:status`, and the special `:protocol` field in applicable extensions correctly.
3. Decompose a **full URI** into scheme, authority, path, and query to construct a valid HTTP/2 request.
4. Distinguish `:authority` from `Host`, DNS hostnames, TLS SNI hostnames, and IP/socket addresses.
5. Recognize rules for ordering, lowercase naming, mandatory presence, duplicates, request/response/trailer contexts, and invalid fields.
6. Understand how **ordinary CONNECT** differs from **extended CONNECT**, without applying GET rules to every request.
7. Explain that pseudo-headers live in **HEADERS/CONTINUATION frames**, are encoded with **HPACK**, and are not JSON bodies.
8. Use Java `HttpClient`, `curl`, and logs/tracing to inspect requests **without manually setting pseudo-headers as custom headers**.
9. Distinguish HTTP statuses `400`/`421`/`404` from **HTTP/2 stream/connection errors** and transport failures lacking a response.
10. Analyze caching, redirects, content negotiation, proxy mapping, and trust boundaries accurately.

## 2. Two Layers to Separate: Semantics and Representation

HTTP/2 still uses HTTP semantics for **resources, methods, status codes, header fields, and representation bodies**. The major shift is how messages are formed on the wire.

| Aspect | HTTP/1.1 | HTTP/2 |
| --- | --- | --- |
| Request target and method | Line `GET /path?x=1 HTTP/1.1`, `Host` | `:method`, `:scheme`, `:authority`, `:path` |
| Response status | Line `HTTP/1.1 200 OK` | `:status = 200` |
| Regular headers | Line `Accept: application/json` | Field `accept = application/json` in header block |
| How headers are carried | Text with CRLF | HPACK header block in HEADERS/CONTINUATION frames |
| Body | Bytes per `Content-Length`, chunked, or other framing | Bytes in DATA frames, terminated per stream framing |
| Connection | TCP, optionally persistent; pipelining still enforces response order | Multiple streams over one TCP connection; frames can interleave |
| Field names on the wire | Case-insensitive per semantics | Field names **must be lowercase** |
| `Connection`/`Transfer-Encoding: chunked` headers | Have specific meaning in HTTP/1.1 | Must not be carried verbatim as HTTP/2 request/response fields |

Example of the same retrieval operation:

```mermaid
flowchart TB
    U["URI + HTTP semantics\nGET https://api.example.test/v1/products/42?lang=vi"] --> V{"Representation on which hop?"}
    V --> H1["HTTP/1.1\nGET /v1/products/42?lang=vi HTTP/1.1\nHost: api.example.test"]
    V --> H2["HTTP/2\n:method = GET\n:scheme = https\n:authority = api.example.test\n:path = /v1/products/42?lang=vi"]
    H1 --> M["Server processes same resource/API semantics"]
    H2 --> M
```

The diagram shows **one HTTP meaning having multiple transport forms**. It does not assert that HTTP/1.1 and HTTP/2 share a TCP connection, or that proxies never rewrite URLs.

## 3. Looking at a Complete HTTP/1.1 Request Before Conversion

Suppose a client wants to read a product in a store application:

```text
Full URL:
https://api.example.test:8443/v1/products/42?locale=vi&include=stock

Scheme:    https
Authority: api.example.test:8443
Path:      /v1/products/42
Query:     locale=vi&include=stock
Fragment:  (none)
```

In common HTTP/1.1 **origin-form**:

```http
GET /v1/products/42?locale=vi&include=stock HTTP/1.1
Host: api.example.test:8443
Accept: application/json
Accept-Language: vi
User-Agent: LearningHttpClient/1.0

```

A server returns:

```http
HTTP/1.1 200 OK
Content-Type: application/json; charset=utf-8
Cache-Control: public, max-age=60
ETag: "product42-v3"
Vary: Accept-Language

{"id":42,"name":"Bình giữ nhiệt"}
```

**Structure to observe:**

- **Method `GET`:** the client wants to fetch a representation; `GET` is safe and idempotent per HTTP semantics.
- **Request target `/v1/products/42?...`:** path and query identify the requested resource/variant.
- **`Host`:** HTTP/1.1 authority for virtual hosting and routing.
- **`Accept`/`Accept-Language`:** regular header fields for response negotiation.
- **Response status `200`:** the message succeeded in HTTP semantics.
- **`Content-Type`, `ETag`, `Vary`:** representation metadata.
- **JSON body:** still the resource representation; not a request line or frame.

When moving to HTTP/2, these meaningful elements must still be represented consistently, yet **you cannot copy the literal textual start line into a HEADERS frame**.

## 4. What Is an HTTP/2 Pseudo-Header?

A **pseudo-header field** is a field whose name begins with `:` and is defined by HTTP/2 to carry **HTTP message control info** that HTTP/1.x conveys via the request line or status line, along with certain special mechanisms.

### 4.1. Table of Core Pseudo-Headers

| Field Name | Appears In | Example Value | Role |
| --- | --- | --- | --- |
| `:method` | Request | `GET`, `POST`, `HEAD`, `CONNECT` | HTTP method |
| `:scheme` | Ordinary request | `https` | Target URI scheme |
| `:authority` | Ordinary request; especially key for CONNECT | `api.example.test:8443` | Target URI authority |
| `:path` | Ordinary request | `/v1/products/42?locale=vi` | Target URI path and query |
| `:status` | Response | `200`, `404`, `304` | HTTP status code |
| `:protocol` | **Extended CONNECT** when supported/permitted | `websocket` | Specifies protocol for extended tunnel |

Never invent `:userId`, `:token`, `:version`, or `:content-type` as API pseudo-headers. **The `:` prefix is a protocol-reserved namespace**, not a naming style for custom metadata.

### 4.2. Example HTTP/2 Request Header Block

```text
Request on stream 1 (logical representation, not wire bytes):

:method         GET
:scheme         https
:authority      api.example.test:8443
:path           /v1/products/42?locale=vi&include=stock
accept          application/json
accept-language vi
user-agent      LearningHttpClient/1.0
```

And the response:

```text
Response on the same stream 1:

:status        200
content-type   application/json; charset=utf-8
cache-control  public, max-age=60
etag           "product42-v3"
vary           accept-language

DATA body:
{"id":42,"name":"Bình giữ nhiệt"}
```

This layout is a **decoded readable form**, not text lines sent verbatim over a socket in HTTP/2. In reality, the field section is **HPACK**-compressed and placed inside HEADERS/CONTINUATION frames; the JSON body travels in DATA frames.

### 4.3. An HTTP/2 Request Still Has Regular Headers

Fields such as `accept`, `content-type`, `authorization`, `cookie`, `if-none-match`, `cache-control`, and `origin` still exist. They are **not** pseudo-headers.

The difference:

- `:method` is reserved by HTTP/2 to represent the method.
- `accept` expresses the response types the client accepts per HTTP semantics.
- `authorization` carries authentication credentials per API mechanism, yet **does not let libraries skip authorization checks**.
- `cookie` can support sessions; sessions are not identical to TCP connections or HTTP/2 streams.
- `content-type` describes the body's media type.
- `content-length` can appear when valid, but **does not replace** `END_STREAM` in HTTP/2 framing.

## 5. The Four Ordinary Request Pseudo-Headers: :method, :scheme, :authority, :path

### 5.1. :method — HTTP Operation Name

`:method` carries a method like `GET`, `POST`, `PUT`, `DELETE`, `HEAD`, `OPTIONS`, or `CONNECT`.

```text
:method = GET
:path   = /v1/products/42
```

Same semantics apply:

- `GET` requests a representation; safe and idempotent per specification.
- `HEAD` is like GET except the response **has no body**.
- `POST` typically creates or processes data; **not idempotent by default**.
- `PUT` and `DELETE` are idempotent in intended effect, though implementations must still be sound.
- `OPTIONS` can query capabilities; browser CORS preflight is one use case.

**Do not use `:method=GET` to carry arbitrary data like "user = GET".** A gateway can route by method, while method meaning remains governed by HTTP semantics.

### 5.2. :scheme — Scheme of the Target URI

`:scheme` is typically `https` or `http`:

```text
:scheme = https
```

It reflects the **target URI scheme**, not the protocol name `h2`, TCP port, or HTTP version. Values:

- `https`: target URI uses HTTPS.
- `http`: target URI uses HTTP.

**Important:** `:scheme=https` does not by itself prove **every hop** to the origin is encrypted. A client can use HTTPS/H2 to a reverse proxy, and the proxy can call the origin over HTTP/1.1 on an internal hop. Proxies must interpret and forward scheme/forwarded metadata according to trust boundaries.

`:scheme` also does not replace `Content-Encoding`, TLS certificate validation, or authorization.

### 5.3. :authority — Host and Port per URI Authority

Examples:

```text
:authority = api.example.test
:authority = api.example.test:8443
:authority = [2001:db8::1]:8443
```

A URI's **authority** may contain host and port depending on URL structure. IPv6 literals use square brackets. If a URL contains userinfo, HTTP/2 `:authority` **must not contain userinfo**. Never put `username:password@` into `:authority`.

Concepts to separate:

| Concept | Example | Purpose |
| --- | --- | --- |
| URI authority | `api.example.test:8443` | Identifies the target resource's authority |
| `:authority` | `api.example.test:8443` | Carries URI authority in HTTP/2 requests |
| HTTP/1.1 `Host` | `Host: api.example.test:8443` | Authority field in HTTP/1.1 |
| DNS hostname | `api.example.test` | Resolves network address; excludes path |
| TLS SNI hostname | Usually `api.example.test` | Selects virtual host/certificate during TLS handshake |
| TCP peer address | E.g. an actual IP and port | Connection endpoint on the **current hop** |
| `X-Forwarded-Host` header | Proxy-dependent | Metadata set/normalized by trusted proxies if used by the system |

**Do not blindly equate** all rows. DNS can point clients to a CDN; TLS SNI selects a certificate on one hop; `:authority` helps the HTTP server/gateway identify the request's target authority.

### 5.4. :path — Path and Query, Excluding Fragment

`:path` in ordinary requests contains **path** and **query if present**:

```text
URL:
https://api.example.test/v1/products/42?locale=vi&include=stock#section

:scheme    = https
:authority = api.example.test
:path      = /v1/products/42?locale=vi&include=stock
```

The **fragment** `#section` is client-side positioning and **is not sent in the HTTP request target**. Never include `#section` in `:path` as part of the transmitted request.

Practical rules:

- For a URI with an empty path, an ordinary request must use an appropriate path, typically **`/`**.
- Query is the component of the request target after `?`, e.g., `/search?q=http2`.
- `:path` **is not a full URL**; do not prepend `https://api.example.test` to it in ordinary requests.
- Path and query are **encoding-sensitive**; `%2F` and `/` may be interpreted differently by applications/routers per policy.
- Do not arbitrarily decode/normalize/re-encode when proxies forward requests, as this can change the resource or create mismatches between security filters and routers.
- `:path` must follow valid syntax; otherwise servers/gateways must handle malformed requests per protocol.

### 5.5. The OPTIONS * Case

For an `OPTIONS` request targeting the whole server, HTTP/1.1 can use the `*` request target:

```http
OPTIONS * HTTP/1.1
Host: api.example.test

```

In HTTP/2, that case uses:

```text
:method    = OPTIONS
:scheme    = https
:authority = api.example.test
:path      = *
```

This is a **defined exception**, not an invitation to use `:path=*` for general URLs. Do not confuse `OPTIONS *` with ordinary browser CORS preflights targeting a specific endpoint.

## 6. Reconstructing the Target URI from Pseudo-Headers

An ordinary HTTP/2 client might start from a URL:

```text
https://api.example.test:8443/v1/orders/123?include=items
```

Split into:

```text
:scheme    https
:authority api.example.test:8443
:path      /v1/orders/123?include=items
:method    GET
```

When interpreting the target URI, the server/gateway relies on pseudo-headers and protocol rules rather than guessing method or resource from the TCP port.

### 6.1. Reading a URI Logically

```mermaid
flowchart TD
    A["URL: https://api.example.test:8443/v1/orders/123?include=items"] --> S[":scheme = https"]
    A --> U[":authority = api.example.test:8443"]
    A --> P[":path = /v1/orders/123?include=items"]
    M[":method = GET"] --> H["HTTP/2 HEADERS field section"]
    S --> H
    U --> H
    P --> H
    H --> R["Gateway/Origin route + HTTP semantics"]
```

`:method` **is not a component of the URI**, yet is one of the required fields to construct a semantically valid request.

### 6.2. URIs with Default Port, Nondefault Port, and IPv6

| Original URL | `:scheme` | `:authority` | `:path` |
| --- | --- | --- | --- |
| `https://api.example.test/` | `https` | `api.example.test` | `/` |
| `https://api.example.test:443/v1/p` | `https` | `api.example.test:443` when URL explicitly expresses port | `/v1/p` |
| `https://api.example.test:8443/v1/p?q=1` | `https` | `api.example.test:8443` | `/v1/p?q=1` |
| `http://api.example.test/search?q=h2` | `http` | `api.example.test` | `/search?q=h2` |
| `https://[2001:db8::1]:8443/health` | `https` | `[2001:db8::1]:8443` | `/health` |

Regarding URI equivalence, a stack may normalize/handle default ports per rules, yet **you should not assume every proxy preserves the exact authority spelling sent by the client**. When debugging, separate **logical** authority, **per-hop** authority, and **actual connection** address.

### 6.3. What About Empty Queries or `#`?

Example:

```text
Client URL: https://api.example.test/search?q=a%2Fb#top

HTTP/2 request fields:
:method    = GET
:scheme    = https
:authority = api.example.test
:path      = /search?q=a%2Fb

Fragment #top is not sent.
Do not automatically turn a%2Fb into a/b if the API/router treats them differently.
```

Proper URL encoding is a shared responsibility between the application and URI/HTTP libraries. When inserting user input into queries, use proper parameter-encoding APIs; **never concatenate strings arbitrarily** where `&`, `?`, or `#` could alter structure.

## 7. :status in HTTP/2 Responses

HTTP/1.1 response status line:

```http
HTTP/1.1 201 Created
Location: /v1/orders/123
Content-Type: application/json

{"id":123}
```

Equivalent HTTP/2 description:

```text
Response HEADERS on the same request stream:
  :status        = 201
  location       = /v1/orders/123
  content-type   = application/json

Response DATA:
  {"id":123}

End of response: END_STREAM per framing.
```

**`:status` holds the three-digit HTTP status code**, such as `200`, `201`, `304`, `401`, `404`, `429`, `502`, or `504`. There is no textual reason phrase like `OK`/`Created`/`Not Found` on the wire as in HTTP/1.1 status lines.

**Never use pseudo-header `:status` in requests**, and **never use `:method` in responses**. An HTTP/2 message uses pseudo-headers matching the **type of message** it carries.

### 7.1. 1xx Responses and Final Response

A request can receive informational responses such as `100 Continue` or `103 Early Hints` before the final response.

```mermaid
sequenceDiagram
    participant C as HTTP/2 Client
    participant S as HTTP/2 Server

    C->>S: Stream 1 HEADERS: POST /upload, Expect: 100-continue
    S-->>C: Stream 1 HEADERS: :status=100
    C->>S: Stream 1 DATA: request body + END_STREAM
    S-->>C: Stream 1 HEADERS: :status=201
    S-->>C: Stream 1 DATA: JSON + END_STREAM
```

This sequence illustrates a case where the server accepts the body. `100` is an **informational response**, not the final response; `201` is the final outcome for that request.

HTTP/2 **does not use `101 Switching Protocols`** in the manner of HTTP/1.1 connection upgrades. If a special tunnel mechanism is needed, use CONNECT/extended CONNECT per applicable rules rather than simulating it by inserting status `101`.

### 7.2. Responses Without a Body and HEAD

- Responses to `HEAD` requests carry no response body, even though metadata may describe the corresponding GET representation.
- `204 No Content` and `304 Not Modified` carry no response body.
- `1xx` statuses are informational, not final responses carrying a JSON body.
- For bodyless responses, HTTP/2 still terminates the stream per framing; do not send empty JSON as a mandatory placeholder.

**`:status=304` does not make a cache magically have a new body.** The cache needs a valid stored representation to reuse after revalidation.

## 8. Ordering and Validity of Pseudo-Header Fields

Pseudo-headers are not merely "headers starting with a colon". They obey strict rules so messages remain unambiguous.

### 8.1. Pseudo-Headers Must Appear Before Regular Fields

Conceptually correct:

```text
:method    GET
:scheme    https
:authority api.example.test
:path      /v1/products/42
accept     application/json
user-agent ExampleClient
```

Incorrect:

```text
accept     application/json
:method    GET
:scheme    https
:authority api.example.test
:path      /v1/products/42
```

HTTP/2 requires **pseudo-header fields to precede regular header fields** within the same field section. A message with a pseudo-header after a regular field is considered **malformed** per protocol.

Relative order among permitted pseudo-headers can vary depending on how the encoder constructs the field section, provided rules and mandatory fields are satisfied; application logic should never assume one fixed order like `:method` always being first byte.

### 8.2. Correct Field Set Required for Each Message Type

| Message Type | Expected Pseudo-Headers | Invalid If |
| --- | --- | --- |
| Ordinary GET/POST/PUT/DELETE | `:method`, `:scheme`, `:path`, and appropriate authority | Missing required field, duplicated field, or `:status` present |
| Ordinary response | `:status` | Contains `:method`/`:path` or missing `:status` |
| Header trailers | **No pseudo-headers** | Trailer contains `:status`, `:path`... |
| Ordinary CONNECT | `:method = CONNECT` and `:authority` as host:port | Adding `:scheme`/`:path` like GET |
| Valid extended CONNECT | `:method=CONNECT`, `:protocol`, and required pseudo-headers | Support not negotiated, missing fields, or wrong context |

**"Required in ordinary requests"** has defined exceptions (CONNECT is the classic case). Never apply the GET checklist blindly to every request. `:authority` in ordinary requests should represent the target authority when present, while exact validity rules depend on target URI form; a request missing necessary authority info should not be treated as valid merely because some arbitrary named header is present.

### 8.3. Do Not Duplicate the Same Pseudo-Header

Invalid example:

```text
:method    GET
:method    POST
:scheme    https
:authority api.example.test
:path      /v1/orders
```

Two `:method` values create ambiguity over the HTTP method. This is not "two requests on one stream"; it is **a malformed header block**.

### 8.4. Field Names Must Be Lowercase

HTTP/2 requires field names in lowercase, including regular fields. Example:

```text
Valid naming:
  content-type
  accept-language
  :method
  :authority

Invalid on HTTP/2 wire:
  Content-Type
  ACCEPT-LANGUAGE
  :Method
```

In Java source code, you can write `.header("Accept", "application/json")`; the HTTP library encodes it appropriately for the version. That does not mean uppercase field names go on the HTTP/2 wire.

Header **values** are not uniformly forced to lowercase: the `GET` method token preserves its casing, and values of `authorization`, ETags, or media parameters must be interpreted according to their own semantics.

### 8.5. A Misplaced Pseudo-Header Does Not Automatically Produce an HTTP Status

A malformed header block can trigger an **HTTP/2 stream error** per rules, rather than the server necessarily returning a `400 Bad Request` response with a JSON body. The distinction between **application rejection** and **protocol error** is critical and is analyzed in diagnostics below.

## 9. Header Field Section, HEADERS Frame, HPACK, and Stream

Pseudo-header fields **do not exist as free-form text lines** over TCP. They are encoded alongside regular header fields into a **header block** using HPACK and transmitted in HTTP/2 frames.

### 9.1. A Bodyless GET Request

```mermaid
sequenceDiagram
    participant C as HTTP/2 Client
    participant S as HTTP/2 Server

    Note over C,S: One TCP/TLS connection, stream 1
    C->>S: HEADERS stream 1: pseudo-headers + accept
    Note over C,S: END_HEADERS, END_STREAM for bodyless GET request
    S-->>C: HEADERS stream 1: :status=200 + content-type
    S-->>C: DATA stream 1: JSON body + END_STREAM
```

A single HEADERS frame can carry `END_HEADERS` (header block complete) and `END_STREAM` (request direction finished) simultaneously.

### 9.2. A POST Request with JSON Body

```mermaid
sequenceDiagram
    participant C as HTTP/2 Client
    participant S as HTTP/2 Server

    C->>S: HEADERS stream 3: :method=POST, :path=/v1/orders
    Note over C,S: END_HEADERS, not yet END_STREAM
    C->>S: DATA stream 3: JSON body
    C->>S: DATA stream 3: END_STREAM
    S-->>C: HEADERS stream 3: :status=201, location=...
    S-->>C: DATA stream 3: JSON + END_STREAM
```

DATA steps can be combined into one final frame; the diagram separates them to illustrate meaning. **`END_HEADERS` only marks header block completion; `END_STREAM` marks the end of that stream direction.**

### 9.3. CONTINUATION and Large Header Blocks

If a header block does not fit in a single HEADERS frame, it can be continued with **CONTINUATION frames**:

```text
Stream 1:
  HEADERS      (header block fragment, not yet END_HEADERS)
  CONTINUATION (next fragment)
  CONTINUATION (final fragment, END_HEADERS)

Only then may other appropriate frames follow.
```

You must not arbitrarily interleave DATA of another stream **in the middle of an incomplete HEADERS/CONTINUATION sequence** per framing rules. HTTP/2 allows streams to interleave, yet **header block contiguity** remains a constraint that must be respected.

### 9.4. HPACK Compresses Metadata, Not JSON

**HPACK** is HTTP/2's header field encoding/compression mechanism, using static/dynamic tables and string coding. It reduces overhead when requests repeat `:authority`, `accept`, or regular fields.

```text
Application info:
  GET /v1/products/42
  Accept: application/json

HTTP/2 field section:
  :method=GET, :scheme=https, :authority=..., :path=...
  accept=application/json

HPACK:
  Header block encoded/compressed

HTTP/2 framing:
  HEADERS, CONTINUATION (if needed)

Body:
  DATA frames containing JSON/HTML/PDF/... (not auto-gzipped by HPACK)
```

Keep these distinct:

| Mechanism | Applies To | Does Not Replace |
| --- | --- | --- |
| **HPACK** | HTTP/2 header fields | HTTP cache, body content coding |
| **`Content-Encoding: gzip`/`br`** | Representation/body | HPACK, TLS |
| **TLS** | Securing bytes on connection hop | Resource authorization |
| **HTTP cache** | Storing and reusing representations | HPACK dynamic table |
| **Stream ID** | Associating frames of one HTTP/2 request–response | Cross-system request ID, session ID |

**Do not log raw bearer tokens/cookies just to inspect HPACK.** Compressing headers containing secrets requires security-aware encoding policies; HPACK does not make secrets safe if written to logs.

### 9.5. Multiplexing Does Not Eliminate Pseudo-Headers

```mermaid
sequenceDiagram
    participant C as HTTP/2 Client
    participant S as HTTP/2 Server

    Note over C,S: One TCP/TLS connection
    C->>S: Stream 1 HEADERS: :method=GET, :path=/slow
    C->>S: Stream 3 HEADERS: :method=GET, :path=/fast
    S-->>C: Stream 3 HEADERS: :status=200
    S-->>C: Stream 3 DATA: body + END_STREAM
    S-->>C: Stream 1 HEADERS: :status=200
    S-->>C: Stream 1 DATA: body + END_STREAM
```

Each stream has **its own request/response header field sections**. There is no shared `:method` or `:authority` applying to the whole TCP connection, even though the HPACK dynamic table may be reused in the connection context.

## 10. Ordinary CONNECT: Different Pseudo-Header Set from GET

`CONNECT` is an important special case because it uses HTTP to request establishing a **tunnel** to a destination authority.

### 10.1. HTTP/1.1 CONNECT Uses Authority-Form Target

Example:

```http
CONNECT db.example.test:443 HTTP/1.1
Host: db.example.test:443

```

`CONNECT` asks a proxy to establish a connection to the target; after a successful response, bytes exchanged through the tunnel follow tunnel usage, no longer ordinary inner HTTP/1.1 request–responses if the proxy does not decrypt.

### 10.2. Ordinary HTTP/2 CONNECT

A standard CONNECT request in HTTP/2 uses:

```text
:method    = CONNECT
:authority = db.example.test:443

Do not send:
  :scheme
  :path
```

This differs sharply from ordinary GET/POST: **CONNECT does not include `:scheme` and `:path` like a regular HTTP URI request**.

The server/proxy may respond:

```text
:status = 200

Once tunnel is established:
  DATA frames on the CONNECT stream carry tunnel bytes
  Stream/flow-control rules continue to apply
```

**An HTTP/2 CONNECT tunnel lives on one stream**, rather than turning the whole HTTP/2 connection into a single tunnel. Other HTTP/2 streams can keep operating per rules and policy.

### 10.3. CONNECT Does Not Automatically Grant Access to Every Host/Port

A forward proxy must enforce policies allowing destinations, ports, identities, quotas, and protecting against unauthorized internal network access. `:authority` in CONNECT is not a "shortcut" to bypass access control.

```mermaid
sequenceDiagram
    participant C as HTTP/2 Client
    participant P as Forward Proxy
    participant T as Tunnel target

    C->>P: Stream 1 HEADERS: :method=CONNECT, :authority=target:443
    Note over P: Auth/permission, check destination policy
    P->>T: Establish connection if permitted
    T-->>P: Connection established
    P-->>C: Stream 1 HEADERS: :status=200
    C->>P: Stream 1 DATA: tunnel bytes
    P->>T: Forward tunnel bytes
    T-->>P: Response tunnel bytes
    P-->>C: Stream 1 DATA: tunnel bytes
```

This diagram illustrates **a case where a proxy is allowed to open a tunnel**; it does not claim every HTTP/2 server supports CONNECT.

## 11. Extended CONNECT and :protocol

HTTP/2 also defines **extended CONNECT** for cases requiring specification of the tunneled protocol, such as WebSocket over HTTP/2.

### 11.1. Model Example: WebSocket over HTTP/2

```text
:method    = CONNECT
:protocol  = websocket
:scheme    = https
:authority = chat.example.test
:path      = /chat
sec-websocket-protocol = chat.v1
```

In this case, unlike ordinary CONNECT, extended CONNECT **additionally uses `:protocol` alongside the corresponding pseudo-headers**. These are valid only when negotiation/support conditions for the extension mechanism are met.

### 11.2. SETTINGS_ENABLE_CONNECT_PROTOCOL

Extended CONNECT is not something a client can send arbitrarily to any HTTP/2 server. This mechanism relies on advertising support via **`SETTINGS_ENABLE_CONNECT_PROTOCOL`** per rules. Clients may only use extended CONNECT's `:protocol` after the peer has signaled appropriate support.

If the server does not support it or the request is malformed, the client must follow protocol/error contracts, not "try pretending to be GET" or stuff HTTP/1.1's `Upgrade: websocket` into an HTTP/2 message.

### 11.3. Ordinary CONNECT vs Extended CONNECT

| Feature | Ordinary CONNECT | Extended CONNECT |
| --- | --- | --- |
| `:method` | `CONNECT` | `CONNECT` |
| `:authority` | Target host:port | Target URI authority |
| `:scheme` | **Absent** | **Present** per extension rules |
| `:path` | **Absent** | **Present** per extension rules |
| `:protocol` | **Absent** | **Present**, e.g., `websocket` |
| Special condition | CONNECT tunnel per policy | Server advertised support via SETTINGS |
| Data after acceptance | Tunnel DATA bytes | DATA bytes of the extended protocol |

**Never mechanically apply the four-field `:method`/`:scheme`/`:authority`/`:path` set to ordinary CONNECT.** This is one of the most frequent pseudo-header reading mistakes.

## 12. :authority and Host: Similar Meaning, Yet Boundaries Must Be Handled Carefully

HTTP/1.1 uses `Host` in requests. HTTP/2 uses `:authority` to express the target URI's authority, yet the **regular `host` field can still appear** in applicable scenarios; one should not claim `host` is completely banned in HTTP/2.

### 12.1. Mapping in Normal Requests

```http
GET /v1/products/42 HTTP/1.1
Host: api.example.test
Accept: application/json

```

In HTTP/2:

```text
:method    GET
:scheme    https
:authority api.example.test
:path      /v1/products/42
accept     application/json
```

Here the HTTP/2 request's authority is conveyed by `:authority`; proxies/HTTP stacks must translate consistently to `Host` when sending over an HTTP/1.1 hop.

### 12.2. When Both :authority and host Appear

Suppose a header block reads:

```text
:method    GET
:scheme    https
:authority api.example.test
:path      /v1/orders/123
host       other.example.test
```

This is a **conflicting** situation that can cause routing mismatches and security risks if the gateway checks `:authority` while the origin checks `host`.

Proper handling:

1. **Do not arbitrarily pick different values at different layers.**
2. On HTTP/2 requests, the receiver must follow rules deriving target URI from pseudo-headers; do not blindly use regular `host` to override `:authority`.
3. When translating to HTTP/1.1, a proxy must **produce a `Host` matching the target authority it intends to forward**, validating/handling mismatches per policy and standards.
4. Treat unusual mismatches as signals to validate/reject or apply explicit policy, never forwarding an ambiguous request through multiple parsers.
5. In reverse proxies with virtual hosts/multi-tenancy, verify that this authority is allowed to be served on the current endpoint.

**Do not assume HTTP/1.1 `Host` and HTTP/2 `:authority` are byte-for-byte identical or freely interchangeable across hops**; they serve matching target info yet obey their own framing/validation rules.

### 12.3. TLS SNI Can Differ from HTTP Authority

TLS SNI is sent when establishing TLS on the security hop, whereas `:authority` sits inside the HTTP request. With HTTP/2 **connection coalescing**, when a client is allowed to reuse an established connection for multiple origins meeting security/certificate and policy conditions, requests on the same connection can carry different `:authority` values.

Illustrative example:

```text
TCP/TLS connection to edge X
  Stream 1: :authority = images.example.test
  Stream 3: :authority = api.example.test

Valid only when client/server/connection satisfy coalescing
conditions and the endpoint is authoritative for both origins.
```

**Never assume** any connection can carry requests for two different hostnames. If a server receives a request for an origin it is unready/not authoritative to serve on that connection, `421 Misdirected Request` may be an appropriate HTTP response.

### 12.4. Do Not Use IP/Socket for Business Authorization

- The TCP peer IP may be a CDN/gateway, not the real user's IP.
- `:authority` identifies the HTTP target authority, not user identity.
- An HTTP/2 connection can carry **multiple HTTP requests**, and proxy connection pools can forward requests for many tenants.
- Access to `/v1/orders/123` must rely on **credentials/identity and resource permissions**, never solely on `:authority` or TCP connection ID.

## 13. How Do Proxies Convert HTTP/1.1 ↔ HTTP/2?

An HTTP proxy or API gateway may receive a request over HTTP/2 and forward it over HTTP/1.1. It must **translate protocol structure**, not merely copy bytes.

### 13.1. A Multi-Version Journey

```mermaid
sequenceDiagram
    participant C as Browser
    participant E as CDN edge
    participant G as API Gateway
    participant O as Origin Java API

    Note over C,E: HTTP/2 (TLS/TCP)
    C->>E: Stream 1 HEADERS: :method=GET, :authority=api.example.test, :path=/v1/products/42
    Note over E,G: HTTP/2 or HTTP/1.1 per configuration
    E->>G: Forward equivalent request
    Note over G,O: HTTP/1.1 (TCP or TLS/TCP)
    G->>O: GET /v1/products/42 HTTP/1.1 + Host
    O-->>G: HTTP/1.1 200 OK + JSON
    G-->>E: Corresponding HTTP response
    E-->>C: Stream 1 HEADERS :status=200 + DATA JSON
```

On the client side, the request is on an HTTP/2 stream. At the origin, it may arrive as HTTP/1.1. **One logical request has multiple representations across hops.**

### 13.2. Conversion Table

| Information | HTTP/2 → HTTP/1.1 | HTTP/1.1 → HTTP/2 |
| --- | --- | --- |
| Method | `:method` → method in request line | Request method → `:method` |
| Path/query | `:path` → appropriate request target | Request target + URI context → `:path` |
| Scheme | `:scheme`, proxy context → target URI context | Target scheme → `:scheme` |
| Authority | `:authority` → appropriate `Host` | Target authority/Host → `:authority` |
| Response status | `:status` → HTTP/1.1 status line | Status code → `:status` |
| Regular fields | Translate per HTTP field semantics | Convert to lowercase names and HPACK fields |
| Body | DATA frames → valid Content-Length/chunked/close-delimited framing | HTTP/1.x body → DATA frames + END_STREAM |
| Connection-specific fields | **Do not generate bogus HTTP/2 fields** | **Strip/normalize hop-by-hop** before sending h2 |
| Stream/connection error | Proxy decides handling per hop/contract | No 1:1 mapping for all errors |

**Never send `Connection: keep-alive` or `Transfer-Encoding: chunked` as regular HTTP/2 fields.** They are HTTP/1.x hop/framing mechanisms, not end-to-end metadata.

### 13.3. Internal Rewrite Differs from HTTP Redirect

A gateway can **rewrite**:

```text
Client request:
  :authority = api.example.test
  :path      = /public/products/42

Gateway forwards to origin:
  GET /internal/catalog/42 HTTP/1.1
  Host: catalog.internal.example.test
```

This is **internal forwarding/rewrite**; the client may receive only one final response.

Conversely, if the gateway returns a redirect:

```text
HTTP/2 response:
  :status  = 308
  location = https://api.example.test/v2/products/42
```

then **the client decides to follow `Location` and makes a new HTTP request**, potentially on a new stream. Do not confuse the two models.

### 13.4. Trusted Forwarded Metadata

In multi-proxy systems, the origin may need the original scheme/host to generate absolute URLs or redirects. Fields like `Forwarded`, `X-Forwarded-Proto`, and `X-Forwarded-Host` are used per configuration, yet **internet clients can spoof fields with the same names**.

Therefore:

- Trust only proxies within a **trusted network/chain** that normalize/overwrite forwarded metadata.
- Never rely directly on unverified forwarded hosts to construct redirects, email links, or access checks.
- Distinguish **public authority** from **upstream Host** set by the gateway.
- Log sufficient request ID, route, and target origin info, while **never logging raw secrets/credentials**.

## 14. Header Fields in HTTP/2: Differences from HTTP/1.1

Besides pseudo-headers, HTTP/2 enforces rules on regular fields.

### 14.1. Lowercase Field Names

```text
Commonly seen in API docs:
  Content-Type: application/json
  Accept: application/json
  Authorization: Bearer <redacted>

HTTP/2 field names on the wire:
  content-type
  accept
  authorization
```

Lowercase field names on the wire **do not mean** values must be lowercase too. HTTP libraries encode/convert; application developers should simply use standard library header APIs.

### 14.2. Do Not Use Connection, Keep-Alive, Upgrade Like HTTP/1.1

```text
Do not put HTTP/1.x connection-specific fields into h2:
  connection
  keep-alive
  proxy-connection
  transfer-encoding
  upgrade

Note narrow exception:
  te: trailers
```

`TE: trailers` has specific allowance rules; it **does not permit chunked transfer coding** in HTTP/2.

### 14.3. Cookie Has Dedicated Representation Rules

HTTP/2 can **split a Cookie header into multiple cookie fields** when encoding to improve header compression; before passing to an HTTP/1.1 environment or application, corresponding `Cookie` semantics must be reconstructed per rules.

Illustrative example:

```text
HTTP/2 fields may include:
  cookie = theme=dark
  cookie = locale=vi

Conceptually equivalent HTTP/1.1 Cookie value:
  Cookie: theme=dark; locale=vi
```

**Never blindly join all header fields with commas**: `Cookie` has special rules, as do certain other fields. Use a proper HTTP stack to avoid altering semantics.

### 14.4. Trailer Fields Must Not Contain Pseudo-Headers

Streaming applications may use trailers in some cases. HTTP/2 represents them via a HEADERS frame at the end of a stream per rules, yet **the trailer section must not contain pseudo-headers** like `:status` or `:path`.

```text
Initial response:
  HEADERS: :status=200, content-type=application/octet-stream
  DATA: chunks...

Trailers (if used by protocol/application):
  HEADERS: checksum=... [END_STREAM]
  No :status in trailers.
```

An HTTP/2 trailer does not create a "second response". It is an addition to the completing message.

## 15. Cache, ETag, Vary, and Conditional Requests Still Use Existing Semantics

A product API may return:

```http
HTTP/1.1 200 OK
Cache-Control: public, max-age=60
Content-Type: application/json
ETag: "product42-v5"
Vary: Accept-Language

{"id":42}
```

Even though client ↔ CDN uses HTTP/2, caches still enforce **HTTP caching semantics**. The HTTP/2 response carries `:status=200` and corresponding regular fields `cache-control`, `etag`, and `vary`.

### 15.1. Revalidation with If-None-Match

```text
HTTP/2 request from cache:
  :method       GET
  :scheme       https
  :authority    api.example.test
  :path         /v1/products/42
  if-none-match "product42-v5"

Response if representation unchanged:
  :status       304
  etag          "product42-v5"
  (no response body)
```

A CDN with a valid stored copy can receive `304` from the origin and return `200` with its stored body to a client that did not send a conditional request. The status on the CDN → origin hop can differ from the status the browser sees.

```mermaid
sequenceDiagram
    participant C as Browser HTTP/2
    participant E as CDN cache
    participant O as Origin

    C->>E: Stream 1 GET /v1/products/42
    Note over E: Has stale stored entry + ETag
    E->>O: GET + If-None-Match
    O-->>E: 304 Not Modified (no body)
    E-->>C: Stream 1 :status=200 + DATA from stored copy
```

Do not mistake the HPACK dynamic table for an HTTP cache. **HPACK compresses metadata**, while CDN caches store representations according to `Cache-Control`/validators.

### 15.2. Vary and Language-Specific Representations

If client A sends `accept-language=vi` and B sends `en` on two streams of the same TCP connection, the server can select **two different representations**. HTTP caches must distinguish request fields affecting variants, such as `Vary: Accept-Language`.

Pseudo-header `:authority` identifies the origin/resource at the URI level, while `accept-language` is a regular field serving **content negotiation**. A connection does not have one default language for all streams.

### 15.3. Caching and Private Data

Personal order data, `/v1/me`, and session-specific responses should not be replayed by a shared cache to other users. Appropriate `private`/`no-store`/authorization policies are required. **HTTP/2 multiplexing does not automatically tell caches which data is sensitive.**

## 16. Redirects, Content Negotiation, and Status Codes

### 16.1. Redirects Use :status, Not a Separate Frame Type

Example response:

```text
Stream 1:
  HEADERS:
    :status  = 308
    location = /v2/products/42
  END_STREAM
```

The client may proceed with:

```text
Stream 3 (new HTTP request):
  :method    = GET
  :scheme    = https
  :authority = api.example.test
  :path      = /v2/products/42
```

A redirect **does not turn stream 1 into stream 3**; it is a new request after a `3xx` response. Depending on target and policy, the new request can use the same HTTP/2 connection or another connection.

Recap of rules:

- `307`/`308`: clients auto-following must preserve method/body.
- `303`: usually transitions to GET except HEAD.
- `301`/`302`: historical POST compatibility behavior in some clients.
- Redirecting to a new hostname: verify **authorization/cookie scope**, TLS, and risk of leaking secrets to untrusted targets.

### 16.2. Content Negotiation

A request:

```text
:method         GET
:scheme         https
:authority      api.example.test
:path           /v1/reports/7
accept          application/pdf
accept-language vi
accept-encoding gzip, br
```

The response may choose the Vietnamese PDF:

```text
:status          200
content-type     application/pdf
content-language vi
vary             accept, accept-language
```

Here:

- `:method`, `:scheme`, `:authority`, `:path` identify the **request target and operation**.
- `accept`, `accept-language` select the **desired representation**.
- `content-type`, `content-language` describe the **actual representation**.
- `accept-encoding`/`content-encoding` concern content coding, **unrelated to HPACK**.
- If the client only accepts media types the server cannot provide, `406 Not Acceptable` may apply.
- If the client sends a request body with an unsupported media type, `415 Unsupported Media Type` may apply.

**Never invent `:accept` or `:content-type`.** They are regular fields.

### 16.3. Statuses Keep Their Meanings

| Status | Example Situation | Related Pseudo-Header |
| --- | --- | --- |
| `200 OK` | GET succeeded | Response `:status=200` |
| `201 Created` | Order created, with `Location` | Response `:status=201` |
| `204 No Content` | Success, no body | `:status=204` and stream ends properly |
| `304 Not Modified` | Conditional GET validates cache | `:status=304`, no body |
| `400 Bad Request` | Bad request in HTTP logic eligible for 400 | `:status=400` if server actually sends response |
| `401 Unauthorized` | Missing valid credentials | `:status=401` and matching challenge |
| `403 Forbidden` | Insufficient permissions | `:status=403` |
| `404 Not Found` | No route/resource | `:status=404` |
| `405 Method Not Allowed` | Method unsupported on resource | `:status=405`, `allow` field per rules |
| `421 Misdirected Request` | Endpoint not configured to serve this request's authority/scheme | `:status=421` |
| `429 Too Many Requests` | Quota/rate limit exceeded | `:status=429` |
| `502 Bad Gateway` | Gateway received invalid upstream response | `:status=502` when HTTP response exists |
| `504 Gateway Timeout` | Gateway timed out waiting for upstream | `:status=504` when HTTP response exists |

**The `:status` pseudo-header carries the status code; it does not determine whether the gateway or origin produced it.** Per-hop traces/logs are needed.

## 17. Malformed Requests, Protocol Errors, and Response Errors: Distinguish Clearly

Not every erroneous HTTP/2 request reaches a controller and receives a JSON `400`.

### 17.1. Examples of Invalid Requests at the HTTP/2 Layer

Invalid examples:

```text
(1) Missing required pseudo-header for GET:
  :method=GET, :authority=api.example.test, :path=/x
  (missing :scheme)

(2) Pseudo-header placed after regular field:
  accept=application/json
  :method=GET
  :scheme=https
  :authority=api.example.test
  :path=/x

(3) Duplicate pseudo-header:
  :method=GET
  :method=POST
  :scheme=https
  :authority=api.example.test
  :path=/x

(4) Request contains response pseudo-header:
  :method=GET
  :status=200
  ...

(5) Uppercase field name:
  Accept=application/json

(6) Ordinary CONNECT includes :scheme and :path like GET:
  :method=CONNECT
  :authority=target.example.test:443
  :scheme=https
  :path=/
```

These structures can be treated as **malformed** under HTTP/2. Systems must validate syntax and field constraints at the HTTP runtime/proxy layer.

### 17.2. An HTTP/2 Stream Error Is Not :status=400

If a request violates framing/message rules, the peer may detect a **stream error** and send `RST_STREAM` with an appropriate error code (e.g., `PROTOCOL_ERROR`), rather than returning a final HTTP response. Severe errors can even cause a **connection error**.

```mermaid
sequenceDiagram
    participant C as HTTP/2 Client
    participant G as HTTP/2 Gateway

    C->>G: Stream 1 HEADERS malformed (e.g. misplaced pseudo-header)
    G-->>C: Stream 1 RST_STREAM(PROTOCOL_ERROR) per rules
    Note over C: May have no :status and no JSON body
```

**Do not claim every malformed request always receives `400`.** Specific behavior depends on the error and protocol rules; protocol errors and HTTP response statuses are two different signaling channels.

### 17.3. A Real HTTP Response Can Still Be 400

If message framing is **valid** yet the JSON body has syntax errors, the controller/framework can return:

```text
Response on stream 3:
  :status      400
  content-type application/problem+json
  DATA         {"title":"Invalid JSON"}
  END_STREAM
```

This is an **HTTP response**. Conversely, an `RST_STREAM` due to malformed pseudo-headers **does not carry `:status=400`**.

### 17.4. Connection Errors Occur at an Even Lower Layer

DNS failures, TCP connection refused, TLS certificate errors, or TCP resets before an HTTP response reaches the client can result in **no HTTP status**. Do not use "HTTP status 0" as a standard code for transport errors; `0` in an SDK is normally an internal convention.

### 17.5. 421 Misdirected Request

HTTP/2 allows **connection coalescing** in certain cases. If a client sends a request for `:authority=api.example.test` over a connection where the server cannot actually serve that authority (even though the TLS connection was established for another hostname), `421 Misdirected Request` informs the client it must route to the right endpoint.

Do not use `421` as an excuse to skip authority validation. It is **an HTTP response status**, and whether the client retries on another connection must obey appropriate policies to avoid duplicating requests with side effects.

## 18. Security: Authority, Path, and Trust Boundaries

Pseudo-headers are vital for routing, virtual hosting, and security policies. If two layers interpret them differently, vulnerabilities can arise.

### 18.1. Authority/Host Mismatch

For instance, a gateway receives `:authority=public.example.test` while the backend origin sees `Host: internal-admin.example.test`. If the gateway checks permissions against the public authority while the origin routes by the internal Host, a request may execute where unintended.

Mitigations:

- Policy of **one consistent target authority** per hop.
- Validate/normalize Host, pseudo-headers, and route before forwarding.
- Reject ambiguous or malformed requests; never "guess which field is right".
- Never let clients pick arbitrary upstream hosts/ports from requests.
- Configure virtual hosts, mTLS/TLS, and internal access controls properly.

### 18.2. Path Normalization and URL Encoding

`:path=/files/a%2Fb` differs from `:path=/files/a/b` in APIs whose routing/authorization depends on separators. Proxy, WAF, and routing framework layers must share consistent rules for percent-encoding, duplicate slashes, dot segments, and Unicode normalization.

Never alter paths via unchecked string concatenation or double decoding. When building URLs in Java, use proper URI builders/encoders; during security reviews, verify the **request target value at both gateway and origin**.

### 18.3. Never Put Secrets in Pseudo-Headers or URLs

- Never put bearer tokens, passwords, or session IDs in `:path` query strings or `:authority`.
- Never add custom pseudo-headers like `:jwt`.
- Use `authorization`/cookies per API contract and transport over proper TLS.
- Never log raw tokens, cookies, or payment data in HTTP/2 frame dumps.
- In distributed tracing, request/trace IDs are correlation data, **not credentials**.

### 18.4. Header Compression Does Not Replace Input Validation

HPACK can compress field sections, yet **decoded fields still require validation**. Bounding header sizes, field counts, and memory is also essential to prevent requests with excessive metadata from exhausting resources.

Do not equate "HPACK decoder accepted the bytes" with "request target is valid and user is authorized".

## 19. Java 17 Practice: Letting HttpClient Generate Pseudo-Headers

JDK 17's `java.net.http.HttpClient` supports HTTP/1.1 and HTTP/2 depending on config/capabilities. In application code, you construct the **URI**, pick the **method**, and set regular headers; the library manages **HTTP/2 pseudo-headers**, HPACK, stream IDs, and frames.

### 19.1. GET with HttpClient HTTP_2

```java
import java.io.IOException;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;
import java.util.Locale;

public final class Http2PseudoHeaderDemo {
    public static void main(String[] args)
            throws IOException, InterruptedException {

        HttpClient client = HttpClient.newBuilder()
            .version(HttpClient.Version.HTTP_2)
            .connectTimeout(Duration.ofSeconds(3))
            .followRedirects(HttpClient.Redirect.NEVER)
            .build();

        URI uri = URI.create(
            "https://api.example.test:8443/v1/products/42?locale=vi");

        HttpRequest request = HttpRequest.newBuilder(uri)
            .timeout(Duration.ofSeconds(5))
            .header("Accept", "application/json")
            .header("Accept-Language", "vi")
            .GET()
            .build();

        HttpResponse<String> response = client.send(
            request,
            HttpResponse.BodyHandlers.ofString());

        System.out.println("Target URI: " + request.uri());
        System.out.println("Method: " + request.method());
        System.out.println("Negotiated version: " + response.version());
        System.out.println("Status code: " + response.statusCode());

        String type = response.headers()
            .firstValue("Content-Type")
            .orElse("")
            .toLowerCase(Locale.ROOT);

        if (response.statusCode() == 200 &&
                type.startsWith("application/json")) {
            // Demo reads string; production needs JSON parser/validation.
            System.out.println(response.body());
        }
    }
}
```

**Explanation:**

1. `URI` provides scheme, authority, path, and query; the library uses them to build the proper request target.
2. `.GET()` selects the method; over HTTP/2 it is represented as `:method=GET`.
3. `.header("Accept", ...)` is a regular header; the library emits a lowercase field name on h2.
4. `Version.HTTP_2` expresses the desired/preferred version per JDK; **the server may use HTTP/1.1 if protocol negotiation/config does not support h2**.
5. `response.version()` shows the version observed by the Java client; it **does not prove** proxy → origin is also HTTP/2.
6. `response.statusCode()` remains HTTP status semantics; no manual extraction of `:status` from raw bytes is needed.
7. Host `api.example.test` is an illustrative address, **not guaranteed to resolve to a live server**; replace with an authorized endpoint.
8. JDK does not auto-parse JSON schemas into domain objects in `BodyHandlers.ofString()`.

### 19.2. Why Not Manually Call .header(":method", "POST")?

This is **not** a valid way to choose an HTTP method:

```java
// Conceptually wrong: pseudo-headers are protocol details.
// Do not try setting them as ordinary custom headers.
HttpRequest.newBuilder()
    .uri(URI.create("https://api.example.test/v1/orders"))
    .header(":method", "POST");
```

Use the standard API:

```java
String json = "{\"productId\":42,\"quantity\":1}";

HttpRequest request = HttpRequest.newBuilder()
    .uri(URI.create("https://api.example.test/v1/orders"))
    .header("Content-Type", "application/json")
    .POST(HttpRequest.BodyPublishers.ofString(json))
    .build();
```

The HTTP library builds pseudo-headers from `.POST(...)`, the URI, and regular fields. Never use custom `:status` or `:authority` to bypass the HTTP stack's API.

### 19.3. Inspecting URI Parts Before Sending

In study exercises, inspect URL components in Java:

```java
import java.net.URI;

public class UriPartsDemo {
    public static void main(String[] args) {
        URI uri = URI.create(
            "https://api.example.test:8443/search?q=a%2Fb#top");

        System.out.println("scheme = " + uri.getScheme());
        System.out.println("rawAuthority = " + uri.getRawAuthority());
        System.out.println("rawPath = " + uri.getRawPath());
        System.out.println("rawQuery = " + uri.getRawQuery());
        System.out.println("rawFragment = " + uri.getRawFragment());

        // rawFragment belongs only to the client-side URI, not part of
        // the request target sent over HTTP/2.
    }
}
```

Distinguish `getRawPath()` from `getPath()`: decoded vs escaped values can differ. When verifying how `:path` is constructed, preserve percent-encoding semantics and **never mutate strings after encoding**.

### 19.4. Spring MVC Servers Do Not Manually Handle Pseudo-Headers

In Spring Boot 3, Java 17, Spring Web, a controller is still normally mapped by method/path:

```java
import java.util.Map;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RestController;

@RestController
class ProductController {

    @GetMapping("/v1/products/{id}")
    Map<String, Object> getProduct(@PathVariable long id) {
        return Map.of(
            "id", id,
            "name", "Product " + id
        );
    }
}
```

The **HTTP runtime** handles HEADERS frames, HPACK, pseudo-header validation, and streams; **Spring MVC** maps target/method to the controller; the **application service** validates business logic/permissions and produces the representation. There is no `@PseudoHeader` annotation in the example; controllers do not manually parse `:method` from sockets.

Enabling HTTP/2 at a server/gateway is a matter of runtime/TLS/ALPN/infrastructure configuration; **it does not turn on automatically just because a controller exists**.

## 20. Practice with curl and Observation Tools

### 20.1. Verify Your curl Build Supports HTTP/2

```bash
curl --version
```

Check the Features list for `HTTP2` and TLS backend details. If the binary lacks support, `--http2` may raise a tool error; **do not conclude the server lacks h2 support**.

### 20.2. Comparing HTTP/1.1 and HTTP/2 on the Same URL

```bash
# Example host: replace with a real HTTPS endpoint you are authorized to test.
curl --verbose --http1.1 \
  'https://api.example.test/v1/products/42?locale=vi'

curl --verbose --http2 \
  'https://api.example.test/v1/products/42?locale=vi'

# Print result observed on the client hop, if curl supports the format variable.
curl --silent --show-error --output /dev/null \
  --write-out 'status=%{http_code} version=%{http_version}\n' \
  --http2 'https://api.example.test/v1/products/42?locale=vi'
```

Over HTTPS, `--http2` typically makes curl try negotiating `h2` via TLS ALPN, yet the actual version may still be HTTP/1.1 depending on peer, proxy, or config. Use `%{http_version}` or verbose output to **verify the actual negotiated version**.

### 20.3. Observing Pseudo-Headers in Tools

Some versions of `curl --verbose --http2` or dedicated HTTP/2 tools can display decoded pseudo-headers:

```text
:method: GET
:scheme: https
:authority: api.example.test
:path: /v1/products/42?locale=vi
accept: application/json
```

This is a **human-readable log format**, not text lines sent verbatim over TCP. Not all curl builds print pseudo-headers the same way; traces/HTTP2 debug logging in authorized environments may be needed.

**Never use `-H ':method: GET'` to arbitrarily "force a pseudo-header".** `curl` and HTTP libraries have their own proper APIs for building valid requests.

### 20.4. Cleartext HTTP/2 in Labs

HTTP/2 supports cleartext `h2c` in applicable environments. Curl offers options like `--http2-prior-knowledge` depending on build. Use it only when a lab endpoint is configured to support it; **never force cleartext h2c against arbitrary HTTP/1.1 origins** and mistake protocol errors for server bugs.

### 20.5. Browser DevTools and Multiple Proxy Hops

In the Network tab, the Protocol column may show `h2`. This typically reflects the **browser ↔ CDN/edge** hop, and does not prove **CDN ↔ gateway ↔ origin** all use HTTP/2.

If the browser cache or a Service Worker fulfills a request, do not assume the origin just received a stream. To inspect upstream, check **gateway/origin logs or tracing**.

### 20.6. Keep Data Safe While Debugging

`curl --verbose`/traces can expose Authorization, cookies, tokens, or PII if real requests carry them. Do not share raw logs containing secrets; mask sensitive headers/bodies, use normalized request/trace IDs, and log only what is needed for diagnostics.

## 21. Production Pseudo-Header Analysis Checklist

| Question | Where to Check? | Notes |
| --- | --- | --- |
| Did the request actually use h2? | Client negotiated version/ALPN, edge logs | Do not assume from `HTTP_2` config |
| What is the method? | Decoded `:method` / app method | Do not confuse with custom headers |
| What are target scheme/authority/path? | `:scheme`, `:authority`, `:path` | Check port, query, percent-encoding |
| Is there a Host/authority mismatch? | Gateway/parser logs, proxy config | Never pick one field arbitrarily |
| Are any pseudo-headers misplaced or duplicated? | HTTP/2 decoder/runtime | May cause stream error instead of 400 |
| Are ordinary/extended CONNECT used properly? | `:method`/`:protocol`, SETTINGS | Never apply GET rules to CONNECT |
| Are regular fields properly lowercase? | Frame decode | Avoid malformed messages |
| Were `Connection`/`Transfer-Encoding` copied wrongly? | Version translation at proxy | Hop-by-hop fields must be handled |
| Does the response have a real `:status`? | Stream response HEADERS | Do not guess from RST_STREAM |
| Did the request end properly? | END_STREAM, DATA/trailers | END_HEADERS does not equal END_STREAM |
| Did proxy rewrite or redirect? | Gateway route rules and Location | Redirects create new requests |
| Was there a cache HIT? | CDN cache log, Age, policy | Origin may not have received the request |
| Was content negotiation used? | Accept/Content-Type/Vary | Regular fields, not pseudo-headers |
| Was there a transport/TLS error? | TCP/TLS/HTTP2 logs | May lack any HTTP status |
| Did POST commit already? | Business logs, idempotency store | Do not retry unconditionally |
| Are credentials leaked in logs? | Observability policy | Mask sensitive fields |

### 21.1. A Combined Debugging Scenario

Client calls:

```text
:method       GET
:scheme       https
:authority    api.example.test
:path         /v1/orders/123
authorization Bearer <redacted>
accept        application/json
```

Gateway forwards upstream over HTTP/1.1:

```http
GET /v1/orders/123 HTTP/1.1
Host: orders.internal.example.test
Accept: application/json
Authorization: Bearer <redacted>

```

Seeing `Host` differ from `:authority`, **do not jump to calling it a bug**: the gateway may have a valid rewrite/route from the public host to an internal service. Know the **mapping rules and trust boundaries**. However, if the mismatch comes from client spoofing, proxy misrouting, or parser disagreement, it is a real risk to address.

To determine status origin:

- If the gateway returns `401` immediately, the origin may **never receive** the request.
- If the origin returns `404`, the gateway can forward `404` back to the client on the matching stream.
- If the gateway waits past its deadline for the origin, it may generate `504` on the HTTP/2 hop even though the origin never emitted `504`.
- If the stream is reset due to malformed headers, the client may **receive no `:status` at all**.

**Do not blame every `4xx`/`5xx` on pseudo-headers.** They can originate from the application, gateway, cache, or dependencies.

## 22. Common Misconceptions

- **"HTTP/2 sends `GET /path HTTP/2.0` verbatim over TCP."** No. HTTP/2 uses pseudo-headers and frames.
- **"Pseudo-headers are regular headers with a decorative colon."** No. They obey strict protocol rules.
- **"`:method` can be set by apps via `.header(":method", ...)`."** No. Use the HTTP client API to select the method.
- **"`:scheme=https` proves all upstreams are HTTPS."** No. Proxies can terminate TLS and use another hop protocol.
- **"`:authority` is the connected IP address."** No. It is the target URI's authority.
- **"`:authority` is always identical to TLS SNI."** Not strictly; coalescing/proxies and target origins can differ under certain conditions.
- **"`:path` must be a full URL `https://...`."** No. Ordinary requests use path+query.
- **"`:path` includes fragment `#section`."** No. Fragments are never sent in HTTP request targets.
- **"HTTP/2 forbids all regular `host` fields in every situation."** No. It may appear, yet must be handled consistently with target authority.
- **"Pseudo-headers can appear anywhere in a header section."** No. They must precede regular fields.
- **"You can send two `:method` fields to create two requests."** No. That is a malformed message.
- **"Trailers can send a new `:status` to revise the status."** No. Pseudo-headers are forbidden in trailers.
- **"Standard CONNECT needs `:scheme` and `:path` like GET."** No. Ordinary CONNECT has its own pseudo-header set.
- **"Extended CONNECT with `:protocol` works on every HTTP/2 server."** No. Peer support advertised via SETTINGS and proper semantics are required.
- **"`:protocol=websocket` is the same as HTTP/1.1 `Upgrade: websocket`."** You cannot copy the HTTP/1.1 Upgrade/Connection flow directly into HTTP/2.
- **"`END_HEADERS` means no body follows."** No. `END_STREAM` controls stream direction completion.
- **"HPACK compresses JSON."** No. HPACK compresses header field sections; `Content-Encoding` is separate.
- **"HTTP/2 has multiplexing so all streams are independent at transport."** No. TCP packet loss can still cause transport HOL.
- **"`RST_STREAM` means the server returned HTTP 500."** No. It is a stream error/abort signal and may carry no HTTP response.
- **"`:status=200` proves the entire body arrived."** No. The stream can reset mid-DATA.
- **"`421` always means DNS is wrong."** No. It can indicate a misdirected request / authority not served on that connection.
- **"CORS replaces API authorization."** No. Browser CORS policy does not replace resource authorization.
- **"Caches know the right user merely because `:authority` differs."** No. Private data requires proper caching policies and permissions.
- **"Simply switching HTTP/1.1 to h2 makes POST retries safe."** No. Idempotency depends on API contracts.
- **"Client DevTools seeing h2 means the origin also sees h2."** No. Versions are selected per hop.

## 23. Self-Check Scenarios

**Scenario A.** A client calls `https://api.example.test:8443/v1/products/42?locale=vi#top` via GET over HTTP/2. List `:method`, `:scheme`, `:authority`, and `:path`. Is the fragment sent?

**Scenario B.** An HTTP/2 field section lists `accept=application/json` before `:method=GET`. What is wrong?

**Scenario C.** A request contains `:method=GET` and `:method=POST` in the same header block. Is the client sending two requests on one stream?

**Scenario D.** A response has `:status=201` and `location=/v1/orders/123`. What parts of HTTP/1.1 do these correspond to?

**Scenario E.** Why should a Java application call `.POST(BodyPublishers.ofString(...))` instead of `.header(":method", "POST")`?

**Scenario F.** An HTTP/2 GET has HEADERS with `END_HEADERS` but without `END_STREAM`. Can we conclude the request finished sending its body / ended its request direction?

**Scenario G.** An `OPTIONS *` request is sent over HTTP/2. What value can `:path` take, and why is it not an ordinary GET path?

**Scenario H.** A client creates an ordinary CONNECT tunnel to `target.example.test:443`. Which pseudo-headers are needed, and should `:scheme`/`:path` be added?

**Scenario I.** A client wants to open a WebSocket via extended CONNECT. What might `:protocol` be? What protocol condition is required before using it?

**Scenario J.** A gateway receives `:authority=api.example.test` alongside regular `host=admin.internal.example.test`. Why is this dangerous if two layers route on different values?

**Scenario K.** A browser uses h2 to a CDN, and the CDN uses HTTP/1.1 to the origin. Into what equivalent details will `:authority` and `:path` translate on the upstream request?

**Scenario L.** An HTTP/2 request has an uppercase `Content-Type` field in a decoded field list. Under HTTP/2 wire rules, what should be checked?

**Scenario M.** An origin returns `304 Not Modified`. In HTTP/2, how is the status represented, and is there a JSON body?

**Scenario N.** A gateway returns `421 Misdirected Request` on a stream even though the TLS handshake succeeded. Why does a successful TLS handshake not guarantee the HTTP authority is served?

**Scenario O.** A client request contains pseudo-header `:status=200`. Is that HTTP 200 or an invalid structure?

**Scenario P.** A stream receives `RST_STREAM(PROTOCOL_ERROR)` due to misordered pseudo-headers. Will the client necessarily receive `:status=400`?

**Scenario Q.** A client receives `:status=200` and partial DATA before a reset prior to `END_STREAM`. Can the response be treated as complete?

**Scenario R.** A proxy copies `Connection: keep-alive` and `Transfer-Encoding: chunked` from an HTTP/1.1 upstream into HTTP/2 HEADERS. Why is that wrong?

**Scenario S.** Two GETs with `accept-language=vi` and `en` travel on two streams of the same HTTP/2 connection. Can the server return two different languages? What field does a shared cache need?

**Scenario T.** An HTTP/2 server wants to send a checksum in a trailer at the end of a response. May the trailer contain a new `:status`?

**Scenario U.** Java's `response.version()` returns `HTTP_2`. Can we conclude the Java origin behind the gateway also runs HTTP/2?

**Scenario V.** An order-creation POST API succeeds at the origin, but the HTTP/2 stream resets before the response reaches the client. May POST be retried without checking anything?

### Suggested Answers

1. **A:** `:method=GET`, `:scheme=https`, `:authority=api.example.test:8443`, `:path=/v1/products/42?locale=vi`. Fragment `#top` is not sent.
2. **B:** Pseudo-headers must precede regular header fields in the same field section; the message is malformed.
3. **C:** No. Duplicating a pseudo-header in one header block is malformed, not a way to send two requests.
4. **D:** Equivalent to status line `HTTP/1.1 201 Created` and regular header `Location: /v1/orders/123`.
5. **E:** The HTTP stack must construct valid pseudo-headers/framing; apps use the API to choose method/URI/body rather than injecting custom pseudo-headers.
6. **F:** No. `END_HEADERS` only ends the header block; `END_STREAM` ends the stream direction per framing.
7. **G:** `:path=*` in the server-wide `OPTIONS` case; this is a defined exception.
8. **H:** Ordinary CONNECT uses `:method=CONNECT` and `:authority=target.example.test:443`; do not send `:scheme`/`:path` like GET.
9. **I:** Possibly `:protocol=websocket`, provided peer support for extended CONNECT was advertised via `SETTINGS_ENABLE_CONNECT_PROTOCOL` and rules are followed.
10. **J:** Gateway and origin may interpret different targets, causing misrouting or policy bypass. Authority must be validated/mapped consistently.
11. **K:** `:method` becomes request method, `:path` becomes request target/path-query, and `:authority` becomes the appropriate upstream Host per route/policy.
12. **L:** HTTP/2 wire field names must be lowercase; logging tools may display pretty-cased names, while decoders/parsers must enforce real field validity.
13. **M:** Response HEADERS carry `:status=304`; `304` has no body, and caches can reuse stored representations.
14. **N:** TLS authenticates the security-hop endpoint; the server might not be configured to serve that HTTP target authority/scheme on that connection.
15. **O:** Invalid request structure. `:status` belongs to responses, not client requests.
16. **P:** No. The peer can signal a stream error/RST_STREAM without sending any HTTP response status.
17. **Q:** No. Having a status does not guarantee a complete body/stream; resets/truncated transfers must be handled.
18. **R:** These are HTTP/1.x connection-specific/transfer-framing headers, invalid to carry verbatim into HTTP/2.
19. **S:** Yes. Each stream has its own header fields; shared caches need `Vary: Accept-Language` when language affects the representation.
20. **T:** No. Pseudo-headers are forbidden in trailer sections.
21. **U:** No. The version reflects only the hop observed by the Java client; proxies may switch to HTTP/1.1.
22. **V:** No. POST is not idempotent by default; check idempotency keys, transactions, or reconciliation per API contract.

---

**Remember:** **HTTP/2 pseudo-header fields** carry information formerly found in the **HTTP/1.1 request line/status line**: `:method` specifies the operation, `:scheme`/`:authority`/`:path` specify the target URI of ordinary requests, and `:status` carries the response status. They are **HPACK-encoded inside HEADERS/CONTINUATION frames** and must obey placement, lowercase naming, validity, and context rules; they are **not custom headers**. Ordinary `CONNECT` has a special pseudo-header set, while **extended CONNECT** adds `:protocol` when peer-supported. Across proxies, map authority/path/method/status properly and handle hop-by-hop fields; when diagnosing errors, distinguish **HTTP status, HTTP/2 protocol/stream errors, transport errors, and business outcomes**. HTTP/2 changes the **transport mechanism**, not URL semantics, caching, redirects, content negotiation, or API idempotency requirements.
