# Shared HTTP Semantics vs. Different Representations Across Versions

When inspecting the same API over HTTP/1.1, HTTP/2, and HTTP/3, you see three very different transport shapes: **text lines** in HTTP/1.1, **frames and streams** in HTTP/2, or **streams over QUIC** in HTTP/3. Even so, the client still sends a **request** with a method and target resource; the server still returns a **response** with a status code, HTTP fields, and optional content. That is the **shared HTTP semantics**.

For example, `GET /catalog` means requesting a representation of a resource; `404 Not Found` reports that no current representation was found or the server refuses to disclose it; `ETag` assists cache validation. Those meanings do not change merely because a message uses HTTP/1.1 instead of HTTP/3. What changes is **how components are encoded, delimited, transported, and paired** on the wire.

> **Core principle:** *HTTP semantics* define what the components **mean**; *HTTP wire format / framing* defines how they are **put on the wire**. Never infer from seeing or not seeing an HTTP/1.1 text line that an HTTP feature disappeared in another version.

## 1. What Falls Under Shared Semantics?

Under the HTTP model described in RFC 9110, a transaction can be viewed through its logical components:

| Semantic Component | In Requests | In Responses | Does Meaning Change Across Versions? |
| --- | --- | --- | --- |
| **Method** | `GET`, `POST`, `PUT`, `DELETE`, `HEAD`... | Not response control data | **No**: method defines intended operation |
| **Target URI** | Scheme, authority, path, and query identifying target | Response is bound to the sent request | **No**: still must identify the target resource |
| **Status code** | Not request control data | `200`, `201`, `301`, `304`, `404`, `500`... | **No**: identical status interpretation |
| **HTTP fields** | `Accept`, `Authorization`, `If-None-Match`... | `Content-Type`, `ETag`, `Location`... | **No**, except fields meaningful only to a specific connection/framing hop |
| **Content** | Input payload, if any | Result/representation/error, if any | **No**: meaning depends on method/status/media type |
| **Trailer fields** | Trailing fields if supported | Trailing fields if supported | **No** conceptually, **yes** in wire representation |

HTTP does not require every request or response to carry content. For example, responses to `HEAD`, statuses `1xx`, `204`, and `304` carry no response content; those rules do not change across protocol versions. A `200` response with 0-byte content is semantically distinct.

### Mental Journey: One Request, Three Ways to Carry It

```mermaid
flowchart TD
    A["Intent: GET /catalog?lang=vi"] --> B["Semantics: target URI, method, fields"]
    B --> C{"Which HTTP version is used?"}
    C --> D["HTTP/1.1: request line + header lines + body bytes"]
    C --> E["HTTP/2: pseudo-headers + HEADERS/DATA on stream"]
    C --> F["HTTP/3: pseudo-headers + HEADERS/DATA on QUIC stream"]
    D --> G["Server understands the same logical request"]
    E --> G
    F --> G
    G --> H["Response: status + fields + content if any"]
```

**Separate three layers when reading logs:** (1) request–response semantics; (2) HTTP message representation; (3) transport/connection. Mixing these layers often leads to misattributing API bugs, header parsing bugs, and network failures.

## 2. HTTP/1.1: Messages Serialized as Text Lines

HTTP/1.1 (RFC 9112) uses a **start-line**, **field lines**, an empty line ending the header section, and an optional message body. Example request:

```http
GET /catalog?lang=vi HTTP/1.1
Host: api.example.test
Accept: application/json
Accept-Language: vi
If-None-Match: "catalog-vi-v1"

```

Example response when the server has a newer representation:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Content-Language: vi
Cache-Control: public, max-age=60
Vary: Accept, Accept-Language
ETag: "catalog-vi-v2"
Content-Length: 22

{"id":7,"name":"Book"}
```

In these two blocks:

- **Request line** `GET /catalog?lang=vi HTTP/1.1` contains method, request target, and version.
- `Host` is an **HTTP/1.1 request field** contributing the authority of the target URI; the scheme also depends on connection context and target URI construction rules.
- **Status line** `HTTP/1.1 200 OK` contains version, status code, and reason phrase. The client relies on the **code `200`**, not the word `OK`, for semantics.
- `Content-Type`, `Content-Language`, `Cache-Control`, `Vary`, and `ETag` are **response fields** whose meanings are independent of HTTP/1.1.
- JSON `{"id":7,"name":"Book"}` is **22 ASCII bytes**; `Content-Length: 22` in this response delimits the exact 22-byte body.

### 2.1. Line Boundaries and Message Boundaries Differ

At the byte level, every start-line and field line in HTTP/1.1 ends with `CRLF` (two bytes `0D 0A`). An empty `CRLF` line ends the header section:

```text
GET /catalog?lang=vi HTTP/1.1\r\n
Host: api.example.test\r\n
Accept: application/json\r\n
\r\n
```

`\r\n` notation helps readers visualize the real bytes, not four literal backslash/r/backslash/n characters sent over the wire. **An empty line does not necessarily end the entire HTTP message**: afterward, the receiver must apply framing rules to know how many body bytes exist.

| HTTP/1.1 Case | How Body Portion Is Delimited |
| --- | --- |
| Response to `HEAD`, status `1xx`/`204`/`304` | No response body, even though metadata may be sent |
| Successful `2xx` response to `CONNECT` | Switches to tunnel after headers, not read as ordinary HTTP body |
| Valid, permitted `Content-Length: N` not overridden by higher-precedence rules | Read **N bytes** exactly |
| Appropriate `Transfer-Encoding: chunked` | Read chunks, last-chunk, trailers if any, then finish |
| Request missing both `Content-Length` and `Transfer-Encoding` | Body length is 0 bytes |
| Response permitted a body without length/chunked delimitation | May end when **connection closes** |

HTTP/1.1 also uses persistent connections and hop-by-hop connection management. Therefore, parsers must never treat each TCP read as one message or scan for a blank line inside a body to locate the next message.

## 3. HTTP/2: Same Semantics, Represented via Frames and Streams

HTTP/2 (RFC 9113) **does not transmit textual HTTP/1.1 request lines or status lines**. It expresses control data via **pseudo-header fields** inside header blocks, and sends headers/content via **HEADERS/DATA frames** on streams.

### 3.1. An Equivalent Logical Request

```text
HTTP/2 request (human-readable representation; NOT wire bytes)
:method: GET
:scheme: https
:authority: api.example.test
:path: /catalog?lang=vi
accept: application/json
accept-language: vi
if-none-match: "catalog-vi-v1"
```

```text
HTTP/2 response (human-readable representation)
:status: 200
content-type: application/json
content-language: vi
cache-control: public, max-age=60
vary: Accept, Accept-Language
etag: "catalog-vi-v2"
content-length: 22
DATA: {"id":7,"name":"Book"}
END_STREAM
```

In a typical request:

- `:method` carries the method, corresponding to part of HTTP/1.1's **request line**.
- `:scheme` carries the URI scheme, e.g., `https`.
- `:authority` states the authority, corresponding to the target URI's host/port.
- `:path` states path and query; specific exceptions apply for request forms like `CONNECT`.
- `:status` in a response carries the **status code**, with no textual reason phrase.

This is a **logical learning view**, not literal strings sent over TCP. In HTTP/2, header blocks are binary-encoded and compressed with **HPACK**; frames have their own frame headers. Regular field names must be encoded in **lowercase**; `Content-Type` and `content-type` remain the exact same **field name semantically**.

### 3.2. HEADERS and DATA Do Not Replace HTTP Semantics for Status/Method

An HTTP/2 response might consist of:

```text
HEADERS (:status=200, content-type=application/json, ...)
DATA (first portion of content bytes)
DATA (remaining content bytes, END_STREAM)
```

Or, when there is no content:

```text
HEADERS (:status=204, END_STREAM)
```

A `204` response still means **no content**. The `END_STREAM` flag marks transport-level stream completion; it is **not** a new status code. Similarly, a `200` response with 0-byte content can close the stream right after HEADERS, so you cannot infer `204` merely from "seeing no DATA."

**Streams** pair responses with requests: each transaction typically uses one HTTP/2 stream. Many streams can be active concurrently on one TCP connection, with frames from different streams interleaved. Thus, guessing "first request → first response by byte order" fails in HTTP/2.

### 3.3. Why Doesn't HTTP/2 Use `Transfer-Encoding: chunked`?

HTTP/2 already has **frames and stream termination** to delimit content, so it needs neither HTTP/1.1 chunk-size lines nor the last-chunk. It can still carry `Content-Length` if valid, and using that field must match the number of content bytes transferred under HTTP/2 rules; yet **never send `Transfer-Encoding: chunked`** as an HTTP/1.1 field.

In particular, HTTP/2 forbids connection-management fields specific to HTTP/1.1 such as `Connection`, `Keep-Alive`, `Proxy-Connection`, `Transfer-Encoding`, and `Upgrade`. `TE` has a narrow exception for the value `trailers`. Version-translating proxies must strip or translate connection-specific fields properly.

## 4. HTTP/3: Same Semantics Over QUIC

HTTP/3 (RFC 9114) still has requests with method/target/fields/content and responses with status/fields/content. It also uses **HEADERS** and **DATA** frames, except they live inside **QUIC streams** rather than HTTP/2 frames multiplexed over a single TCP stream. Header fields are compressed using **QPACK**.

### Logical HTTP/3 Example

```text
QUIC bidirectional request stream
  HEADERS:
    :method: GET
    :scheme: https
    :authority: api.example.test
    :path: /catalog?lang=vi
    accept: application/json
    accept-language: vi
    if-none-match: "catalog-vi-v1"

  HEADERS (response):
    :status: 200
    content-type: application/json
    etag: "catalog-vi-v2"
    content-length: 22
  DATA:
    {"id":7,"name":"Book"}
  QUIC FIN (ends response direction)
```

This block depicts **logical objects and per-direction stream ordering**; it is not an actual byte dump. Each HTTP/3 request travels on a **bidirectional QUIC stream**, with separate request and response directions on that same stream. Ending the response direction is signaled at the QUIC layer (FIN), not by `CRLF` or a `0` chunk-size line.

| Component | HTTP/2 | HTTP/3 |
| --- | --- | --- |
| Underlying transport | **TCP** | **QUIC** (typically over UDP) |
| HTTP framing | HTTP/2 frames | HTTP/3 frames |
| Header compression | **HPACK** | **QPACK** |
| Request–response pairing | Same HTTP/2 stream | Same bidirectional QUIC request stream |
| End of message | Stream termination, typically `END_STREAM` | Termination of corresponding QUIC stream direction (FIN) |
| HTTP/1.1 text start-line? | No | No |
| Method/status/caching/redirects | Shared HTTP semantics | Shared HTTP semantics |

QUIC uses encryption based on TLS 1.3. Because QUIC streams recover from packet loss independently, they avoid HTTP/2's **TCP-induced cross-stream head-of-line blocking**; that **does not** mean application work stops waiting or that the network cannot add latency. Nor is HTTP/3 automatically "faster" in every environment: performance depends on RTT, packet loss, servers, proxies, and deployments.

## 5. Side-by-Side Comparison of the Three Versions on One Transaction

| Question When Reading Request–Response | HTTP/1.1 | HTTP/2 | HTTP/3 |
| --- | --- | --- | --- |
| **Where is the method?** | Request line: `GET /x HTTP/1.1` | Pseudo-header `:method` | Pseudo-header `:method` |
| **Where are scheme/authority/path?** | Request target + `Host` + connection context | `:scheme`, `:authority`, `:path` (with exceptions for special methods) | Same as HTTP/2 |
| **Where is the status?** | Status line: `HTTP/1.1 200 OK` | `:status: 200` | `:status: 200` |
| **Reason phrase `OK`?** | May appear in status line, does not govern semantics | No HTTP/1.1-style reason phrase | None |
| **Field names?** | `Name: value` lines, names case-insensitive | Field block; names encoded lowercase | Field block; names encoded lowercase |
| **How are headers compressed?** | No HTTP/2/3 header compression mechanism | HPACK | QPACK |
| **Where is content?** | Message body after empty line | DATA frame(s) | DATA frame(s) |
| **Where are trailers?** | Trailer section after last-chunk if chunked | Trailing HEADERS at stream end | Trailing HEADERS at stream end |
| **How is termination delimited?** | Depends on status/method, Content-Length, chunked, or close | Frame/stream termination and semantics | QUIC stream termination and semantics |
| **Multiple concurrent requests?** | Persistent connections; pipelining has ordering rules and limits | Multiplex multiple streams on one connection | Multiplex multiple QUIC streams |
| **Typical transport?** | TCP, optionally over TLS (HTTPS) | TCP, typically over TLS with ALPN `h2` | QUIC with TLS 1.3 and ALPN `h3` |

In HTTP/1.1, the request line also has other request-target forms when going through a proxy or using `CONNECT`; in HTTP/2/3, the required pseudo-header set also has an exception for `CONNECT`. This table describes **ordinary HTTP requests**, not a promise that every message carries the identical set of fields.

## 6. Methods and Statuses Retain the Exact Same Meanings

A central reason HTTP works across versions is that **operations and outcomes live at the semantic layer**, rather than being tied to TCP, QUIC, or HEADERS blocks.

### 6.1. Common Methods

| Method | Core Meaning | Characteristics to Remember Across Versions |
| --- | --- | --- |
| `GET` | Retrieve current representation of target resource | Has **safe** and **idempotent** semantics; request content has no standardized general meaning |
| `HEAD` | Retrieve metadata matching `GET`, returning no response content | Response still **has no content** across all versions |
| `POST` | Ask target resource to process submitted data per its semantics | Not idempotent by default; retries require care |
| `PUT` | Create or replace target resource state with client-sent representation | Idempotent by semantics, though identical responses are not guaranteed |
| `PATCH` | Apply change set described by patch document format | Not idempotent by default; must inspect media type and API |
| `DELETE` | Request removal of association/functionality of target resource per DELETE semantics | Idempotent in intended effect, does not mean every response shares the same status |

**Example:** A client performs `PUT /books/7` with JSON over HTTP/1.1, then the system switches to HTTP/2. Given equivalent URI, method, fields, and content, the intent of **replacing resource state** does not silently turn into `POST` or `PATCH`.

### 6.2. Status Groups Also Remain Identical

| Status | Semantics | Invariant Across Versions |
| --- | --- | --- |
| `200 OK` | Request succeeded per method semantics | Does not imply JSON by default |
| `201 Created` | Request succeeded and led to creating a resource | `Location` may specify the new resource's URI |
| `204 No Content` | Success, no response content | No body sent in HTTP/1.1, HTTP/2, or HTTP/3 |
| `301/302` | Redirects with historical user-agent rules | Client checks `Location` and redirect policy |
| `303 See Other` | Directs client to fetch another representation, typically via `GET` | Independent of HTTP/1.1 having a reason phrase |
| `307/308` | Redirects requiring method preservation when auto-following | Never turns `POST` into `GET` just because HTTP/3 is used |
| `304 Not Modified` | Conditional response for cache revalidation | No response content, still carries metadata |
| `404 Not Found` | Current representation not found or server refuses to disclose it | Error body, if any, is not necessarily the target resource |
| `500` | Server encountered an unexpected condition preventing fulfillment | Remains a server-error class |

**A response status is not an HTTP frame:** `404` can be expressed via a status line in HTTP/1.1 or `:status` in HTTP/2/3. Different encodings never change the meaning "not found."

## 7. Important HTTP Fields Still Carry the Same Semantics

### 7.1. Content Negotiation

A client can send:

```http
GET /manual HTTP/1.1
Host: docs.example.test
Accept: application/json
Accept-Language: vi
Accept-Encoding: gzip

```

The server may choose a representation with `Content-Type: application/json`, `Content-Language: vi`, and `Content-Encoding: gzip`. Over HTTP/2/3, the exact same fields `accept`, `accept-language`, and `accept-encoding` carry **the exact same client preferences and capabilities**, differing only in header-block encoding.

**Distinction:** `Accept` describes the response format the client wants; `Content-Type` describes the representation data type of the message carrying that field. `Content-Encoding: gzip` is a **content coding**, not HPACK/QPACK HEADERS compression and not HTTP/1.1's `chunked` transfer coding.

### 7.2. Caching and Conditional Requests

Client sends a condition:

```http
GET /catalog HTTP/1.1
Host: api.example.test
If-None-Match: "catalog-vi-v2"

```

Server may reply:

```http
HTTP/1.1 304 Not Modified
ETag: "catalog-vi-v2"
Cache-Control: max-age=120
Vary: Accept-Language

```

In HTTP/2/3, the equivalent response uses `:status: 304` and fields `etag`, `cache-control`, `vary` inside the header block. **`304` still carries no response content.** A cache can reuse a matching stored entry after updating metadata per RFC 9111 rules.

A compliant cache does not look solely at the URL. It also evaluates method, reuse conditions, freshness, validators, and the selecting request fields named by `Vary`. Upgrading HTTP/1.1 to HTTP/3 **never alters caching semantics by itself**, even though a gateway might change serialization or framing.

### 7.3. Redirects

```http
HTTP/1.1 307 Temporary Redirect
Location: /new-location
Content-Length: 0

```

HTTP/2/3 expresses this logically as `:status: 307` and `location: /new-location`, potentially closing the stream without sending DATA. The client must still respect that **`307` preserves the method** when automatically following redirects. `Location` remains an **HTTP field** carrying a URI reference, not a new control pseudo-header.

Do not confuse `Location` with `Content-Location`: the former participates in status semantics like redirects or creation; the latter relates to the **sent representation**. The two fields remain distinct across all versions.

## 8. Which HTTP Fields Are Not Kept Verbatim When Changing Versions?

**Same semantics** does not mean every header byte can be copied verbatim between protocols. Several fields belong to the **current connection or HTTP/1.1 framing**, not end-to-end resource semantics.

| Field / Construct | HTTP/1.1 | HTTP/2 and HTTP/3 |
| --- | --- | --- |
| `Host` | Mandatory request field in HTTP/1.1 | Typically uses `:authority` for authority; must satisfy consistency rules if `host` is also present |
| `Connection` | Marks fields/options specific to a single hop | **Forbidden** in HTTP/2/3 |
| `Keep-Alive`, `Proxy-Connection` | Tied to legacy/per-hop connection management | **Must not be forwarded verbatim** in HTTP/2/3 |
| `Transfer-Encoding: chunked` | Transfer coding delimiting body and trailers | **Forbidden**; frames/streams define boundaries |
| `Upgrade` | HTTP/1.1 conditional protocol switching mechanism | **Not used in HTTP/1.1 fashion** in HTTP/2/3 |
| `TE` | Can signal transfer-coding/trailer capabilities and is hop-by-hop | Narrow exception: only the value `trailers` is permitted |
| `Content-Length` | Can delimit message bodies when valid | May be present subject to content-length validation rules; **does not replace** stream framing |
| Regular field names | Case-insensitive | Same semantics, yet must be encoded **lowercase** |

When a proxy or gateway translates HTTP/1.1 ↔ HTTP/2 ↔ HTTP/3, it must **re-serialize the message**, map control data accurately, preserve field semantics, and strip or translate single-hop fields. Copying `Connection: keep-alive` or `Transfer-Encoding: chunked` verbatim into HTTP/2 is not merely "different style": it is a protocol violation.

### 8.1. Trailer Fields Also Change Position

In HTTP/1.1, a trailer section (if present) sits after the last-chunk of a chunked message body:

```text
4\r\n
Wiki\r\n
0\r\n
Server-Timing: db;dur=12.5\r\n
\r\n
```

In HTTP/2/3, trailers move into **trailing HEADERS** at the end of the stream. Both deliver fields **after content**, yet HTTP/2/3 has no chunk-size lines. Trailers cannot be used to supply late data that the recipient needed upfront, such as framing, routing, or authentication.

## 9. Connections, Multiplexing, and Multi-Hop Paths

### 9.1. HTTP/1.1: TCP Byte Stream and Persistent Connections

HTTP/1.1 typically reuses one TCP connection across sequential transactions. If **pipelining** is used, multiple requests can be sent before receiving earlier responses, yet final responses must arrive in the **order of the corresponding requests**. Because TCP exposes only a byte stream, message boundaries must come from HTTP framing, never from individual `send` or `recv` calls.

### 9.2. HTTP/2: Multiple Streams Over One TCP Connection

Multiple HTTP/2 streams interleave frames over the same connection. One stream stalling at the application layer does not necessarily block all other streams the way HTTP/1.1 head-of-line ordering does. However, **TCP packet loss** can stall bytes across other streams while TCP recovers an ordered byte stream: that is *transport-level head-of-line blocking*.

### 9.3. HTTP/3: QUIC Streams

QUIC provides multiple reliable streams within a single connection without forcing bytes across all streams to wait behind a single global TCP sequence. When one stream experiences packet loss, data on other streams can still be delivered to the application. That is a transport benefit—it **does not alter** the meaning of `GET`, `404`, `ETag`, or `Location`.

### 9.4. Version Is Negotiated *Per Hop*, Not Necessarily End-to-End

Example:

```mermaid
flowchart LR
    C["Client"] -->|"HTTP/3 over QUIC"| E["CDN / Edge proxy"]
    E -->|"HTTP/2 over TCP"| G["API Gateway"]
    G -->|"HTTP/1.1 over TCP"| O["Origin server"]
```

A client may observe HTTP/3 in DevTools even though the origin only speaks HTTP/1.1. The CDN and gateway terminate each connection, **re-encode** requests and responses, and forward them onward. Consequently:

- The version shown at the client describes the **client–edge hop**, and does not prove downstream hops use that same version.
- `Connection`, `Transfer-Encoding`, frame IDs, and field encoding belong to each hop; never treat them as end-to-end resource metadata.
- Status, method, and target URI are forwarded/interpreted per HTTP semantics, unless a proxy actively performs configured actions like caching, redirecting, authenticating, or rewriting requests.
- When errors occur, distinguish **protocol/framing errors on a single hop** from **application errors** generated by the origin.

## 10. Hands-On Comparison of the Same API Across Versions

### 10.1. Observing with `curl`

In an environment where `curl` is compiled with support for those versions, you can test:

```bash
# Request HTTP/1.1
curl --http1.1 -v -i https://example.org/

# Request HTTP/2 over HTTPS if client and server support it
curl --http2 -v -i https://example.org/

# Request HTTP/3 when curl build and server support it
curl --http3-only -v -i https://example.org/
```

**Note:** Some `curl` builds lack HTTP/2 or HTTP/3 support; servers may not support the requested version, or connections may be blocked. `--http3-only` enforces HTTP/3 without falling back to HTTP/2 or HTTP/1.1. With `--http2`, inspect the **actual negotiated version** in the output before drawing conclusions. Never attribute differing server responses caused by caching, timing, cookies, or routing to "HTTP semantics changing."

In `curl -v` output, headers are printed as readable text. If the connection used HTTP/2 or HTTP/3, those lines **are not** literal HTTP/1.1 start-lines and field lines on the wire. HTTPS and QUIC also encrypt traffic in transit, so raw headers cannot be read from packet captures without decryption.

### 10.2. Checklist for Comparing Traces

When comparing two traces of the same endpoint across different versions, compare in order:

1. **Target:** compare scheme, authority, path, and query; note `Host` (HTTP/1.1) vs. `:authority` (HTTP/2/3).
2. **Intent:** is the method the same (`GET`/`POST`/`PUT`)? Did a redirect change it?
3. **Outcome:** compare status codes, not reason phrases. `HTTP/1.1 200 OK` and `:status: 200` are equivalent at the status layer.
4. **Request fields:** are `Accept`, `Accept-Language`, `If-None-Match`, and `Authorization` consistent? Redact tokens in logs.
5. **Response fields:** do `Content-Type`, `Content-Encoding`, `Vary`, `ETag`, `Location`, and cache directives carry the same meaning?
6. **Content and framing:** are application data bytes identical after stripping chunk framing and decoding content coding? Is it a bodyless `HEAD`/`204`/`304` response?
7. **Pairing:** HTTP/1.1 uses connection order; HTTP/2/3 use streams. Never pair frames from a different request's stream.
8. **Connection conditions:** note actual h1/h2/h3 per hop; separate TLS/TCP/QUIC errors from application error statuses.

| Difference Observed | Correct Explanation | Wrong Conclusion |
| --- | --- | --- |
| HTTP/2 lacks `GET /x HTTP/1.1` line | Method/target live in pseudo-headers | "HTTP/2 no longer has methods or URLs" |
| HTTP/3 lacks `Transfer-Encoding: chunked` | HTTP/3 framing does not use chunked | "HTTP/3 cannot stream content" |
| HTTP/2 returns `:status: 304` | Still cache validation `304` | "304 is an HTTP/2-specific status" |
| HTTP/1.1 uses `Host`, HTTP/3 uses `:authority` | Same URI component encoded differently | "Server received two different resources" when actual authority matches |
| HTTP/2 shows interleaved streams | Requests/responses pair by stream | "Responses arrived out of order" merely due to interleaved frames |
| Client shows HTTP/3, origin logs HTTP/1.1 | Proxy translated versions per hop | "One of the two logs must be wrong" |
| Response JSON truncates on one version | Check content-length, stream resets, connection, and transport | "JSON semantics changed in HTTP/3" |

## 11. Knowledge Self-Check

**Question 1.** Do `GET` in HTTP/1.1 and `:method: GET` in HTTP/2 have the same meaning?

**Answer:** Yes. Both request a representation of the target resource under HTTP semantics; only the control-data encoding differs.

**Question 2.** In HTTP/2, where do you look for `HTTP/2 201 Created` to find response status `201`?

**Answer:** There is no HTTP/1.1-style textual status line. Responses use the **`:status: 201` pseudo-header** inside the header block.

**Question 3.** HTTP/3 lacks `Transfer-Encoding: chunked`. Does that prevent streaming content incrementally?

**Answer:** No. HTTP/3 uses **DATA frames** on a QUIC request stream; it does not need HTTP/1.1 chunk-size lines to stream.

**Question 4.** Why can't a proxy copy `Connection: keep-alive` verbatim from HTTP/1.1 to HTTP/2?

**Answer:** It is a **connection-specific HTTP/1.1 field** and is forbidden in HTTP/2. The proxy must process and re-serialize messages per the new hop's protocol.

**Question 5.** HTTP/1.1 returns `304 Not Modified`, while HTTP/3 returns `:status: 304`. Does one have a body while the other does not?

**Answer:** **Neither has response content** under `304` semantics. Only how the status and message end are encoded differs.

**Question 6.** Is `Content-Encoding: gzip` the same as HPACK or QPACK?

**Answer:** No. Gzip is a **content coding of representation data**; HPACK and QPACK compress **HTTP field/header blocks** in HTTP/2 and HTTP/3.

**Question 7.** If an HTTP/2 connection has DATA frames interleaved across two streams, does overall frame arrival order determine which response belongs to which request?

**Answer:** You cannot pair simply by global frame order. **Stream ID** identifies which transaction each frame belongs to; content and order inside each stream follow framing rules.

**Question 8.** A client uses HTTP/3 via a CDN, while the origin receives HTTP/1.1. Is that a protocol violation?

**Answer:** No. Protocol versions can **differ across connection hops**, because proxies re-serialize HTTP messages while preserving semantics per their role.

**Question 9.** Does switching from HTTP/1.1 to HTTP/2 automatically make `POST` idempotent?

**Answer:** No. **Idempotency is a semantic property of a method**, not a property of HTTP framing or TCP/QUIC.

**Question 10.** A client requests `Accept-Language: vi` yet receives an English response after switching to HTTP/2. Does that prove HTTP/2 altered semantics?

**Answer:** No. Check server representation selection, `Vary`, caches, proxies, actual sent headers, and application policy. The HTTP version **never alters** the meaning of `Accept-Language`.

## Key Takeaways

- **RFC 9110 defines shared HTTP semantics:** methods, target URIs, status codes, HTTP fields, content, conditional requests, caching, and redirects.
- **HTTP/1.1 (RFC 9112)** sends textual request/status lines, CRLF-delimited field lines, and framed bodies per HTTP/1.1 rules.
- **HTTP/2 (RFC 9113)** changes serialization to pseudo-headers, HEADERS/DATA frames, HPACK, and multiplexed streams over TCP.
- **HTTP/3 (RFC 9114)** continues using pseudo-headers and HEADERS/DATA, running over QUIC streams with QPACK field compression.
- **Connection-specific fields** and HTTP/1.1's `Transfer-Encoding: chunked` must not be copied verbatim into HTTP/2/3. `Content-Encoding: gzip` is unrelated to HPACK/QPACK.
- **Changing versions does not change the business semantics of methods or statuses**, though it changes how errors are observed, content is delimited, requests and responses are paired, streams multiplex, and connections are managed.

### Standards References

- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110): HTTP protocol semantics—methods, targets, statuses, fields, and content.
- [RFC 9111 — HTTP Caching](https://www.rfc-editor.org/rfc/rfc9111): cache selection, freshness, `Vary`, and conditional validation.
- [RFC 9112 — HTTP/1.1](https://www.rfc-editor.org/rfc/rfc9112): start-lines, field lines, CRLF, and message framing.
- [RFC 9113 — HTTP/2](https://www.rfc-editor.org/rfc/rfc9113): HEADERS/DATA frames, streams, pseudo-headers, and HPACK.
- [RFC 9114 — HTTP/3](https://www.rfc-editor.org/rfc/rfc9114): HTTP messages over QUIC streams, framing, and QPACK.
