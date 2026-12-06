# Conflicting Length Information and Message-Parsing Discrepancy Risks

## 1. The core problem: two systems disagree on which byte ends a request

An API rarely receives requests straight from a browser to a Java application. The path may look like **client → CDN → reverse proxy → API gateway → load balancer → origin server**. Every HTTP-processing component must agree on one seemingly tiny detail: **which byte is the last byte of the current message?**

Suppose a client sends an order request to `/v1/orders`. The gateway believes the body has 27 bytes due to a `Content-Length` field, yet an upstream parser applies a different rule upon seeing `Transfer-Encoding`. After each side finishes reading "the request," the remaining byte position on the shared connection can differ.

This is a **message parsing discrepancy** caused by **message-length ambiguity**. The consequence does not stop at broken JSON: if the connection is reused, one tier can treat leftover bytes as the next request while the other tier still treats them as the previous request's body.

> **Core point:** in HTTP/1.1, message framing must be determined according to **protocol semantics**, never by choosing arbitrarily between two conflicting length values or guessing from a JSON closing `}`. A multi-proxy path is only safe when every hop handles accepted messages **consistently**.

This lesson belongs to the **Content Transfer** chapter in the `INTEGRATION_HTTP_REQUEST_RESPONSE_FUNDAMENTALS` module. The module covers the HTTP request–response journey across URLs, methods, statuses, headers, bodies, versions, and connections; analyzing caching, redirects, content negotiation, and transport errors so client–server communication stays semantically sound. This topic is especially vital for integration engineers, Java backend developers, gateway operators, and HTTP trace reviewers.

### Learning objectives

After this lesson, you can:

1. State the differences among **body content length**, **HTTP message framing**, and **post-decompression/post-parse data length**.
2. Correctly read `Content-Length`, `Transfer-Encoding`, and HTTP/1.1 precedence rules.
3. Identify duplicate, invalid, chunked-conflicting, or byte-mismatching `Content-Length` headers.
4. Explain **HTTP request smuggling** and **request/response desynchronization** risks conceptually without crafting exploit payloads.
5. Identify responsibilities of clients, proxies, API gateways, and origins when translating HTTP/1.1 ↔ HTTP/2/3.
6. Distinguish truncated bodies, timeouts, transport errors, and HTTP statuses.
7. Apply defensive practices: **reject ambiguity**, parser consistency, resource limits, safe testing, and log observability.

## 2. Recap of HTTP/1.1 structure: knowing headers ended is still not enough

An HTTP/1.1 request is structured as follows:

```text
request-line CRLF
header-field CRLF
header-field CRLF
...
CRLF
[message body if present]
```

For responses, `request-line` is replaced by `status-line`. The two bytes `CRLF` are `\r\n`; the empty `CRLF` line after the last field ends the **header section**. Yet when the message carries content, the receiver needs to know **how many more bytes to read**.

TCP **does not preserve boundaries** between sender `write()` calls. A request may arrive across multiple TCP segments or `read()` calls; one read may also contain bytes of the next message on a reused connection.

```mermaid
flowchart TD
    C["Client creates HTTP/1.1 request"] --> P["Front proxy: parser and forwarding"]
    P --> O["Origin server: HTTP parser"]
    O --> H["Handler /v1/orders receives content"]
    P -. "If endpoint disagreements occur" .-> X["Request boundaries on connection drift apart"]
    O -. "If endpoint disagreements occur" .-> X
```

**Body boundaries do not come from JSON syntax.** A body can be a JPEG, ZIP file, multipart, JSON Lines, CSV, compressed data, or binary data. Reading up to `}` or a newline is a layer violation unless an **application format** defines record boundaries after HTTP framing completes.

## 3. Three ways body length is determined in HTTP/1.1

| Mechanism | How end is determined | Strengths | Points of caution |
|---|---|---|---|
| `Content-Length: N` | Read exact **N octets** | Exact length known; connection can be reused | Value must be valid and match sent bytes |
| `Transfer-Encoding: chunked` | Read hex chunk-size, chunk-data, last chunk `0`, and trailer end | No need to know total length upfront; streamable | Chunk syntax, last chunk, and TE/CL precedence must be right |
| **Close-delimited response** | Read until connection closes | Can carry unknown-length responses | Hard to tell valid completion from mid-content disconnect |

Valid `Content-Length` example:

```http
POST /v1/orders HTTP/1.1
Host: api.shop.example
Content-Type: application/json
Content-Length: 27

{"sku":"P-42","quantity":2}
```

The body here is exact **27 UTF-8 bytes**, since all characters in the example are ASCII. Once the server determines CL=27 per framing rules, **byte 28 does not belong to this message's body**.

Chunked example when total content is unknown upfront:

```http
HTTP/1.1 200 OK
Content-Type: text/plain
Transfer-Encoding: chunked

5
hello
0

```

Content delivered to the application is `hello`, while the `5`/`0` lines, CRLFs, and trailer are **transfer framing**. In a valid HTTP/1.1 response like this, keeping the connection open after the last chunk **does not extend the body**.

## 4. `Content-Length`: bytes, not characters

`Content-Length` expresses content length in **octets (bytes)**, written as a non-negative decimal number. Computing CL manually with Java's `String.length()` or JavaScript's `string.length` can fail because those APIs count UTF-16 code units, not UTF-8 bytes.

| Exact uncompressed UTF-8 content | UTF-16 code units | Content bytes |
|---|---:|---:|
| `hello` | 5 | 5 |
| `á` | 1 | 2 |
| `😊` | 2 | 4 |
| `Sổ tay A5` | 9 | 11 |
| `{"sku":"P-42","quantity":2}` | 27 | 27 |

**If `Content-Encoding: gzip` is present:** the declared content length must match the **bytes with content coding applied** transmitted by HTTP; not the original JSON size after decompression.

**If multipart is present:** total content bytes also include boundaries, part headers, and internal CRLFs, not just uploaded file bytes.

**If chunked is used in HTTP/1.1:** chunk-size and CRLF are **framing metadata**; you must not sum them into Content-Length and send both fields. Senders must not send `Content-Length` alongside `Transfer-Encoding` in one message.

## 5. Duplicate `Content-Length`: easily confused cases

The HTTP `Content-Length` field is not a list of size candidates for the receiver to "pick the best one." The examples below only illustrate a **field section**, not exploitable requests:

```text
Content-Length: 27
Content-Length: 27
```

```text
Content-Length: 27
Content-Length: 31
```

```text
Content-Length: 27, 27
```

Rules to understand:

1. **Conflicting values**, such as 27 and 31, are invalid length information. Receivers **must not arbitrarily pick** the first or last line.
2. The HTTP/1.1 standard includes a narrow exception: if repeated values are genuinely **the exact same valid decimal value**, a receiver may either reject or normalize them to a single valid value before processing/forwarding.
3. Implementations can enforce a **stricter policy**, rejecting all duplicate CLs to reduce discrepancy risk across hops.
4. Never allow a proxy to see "27" while the origin sees "31" and still forward the same request as if framing were unambiguous.

### Even valid numbers can be misinterpreted by lax parsers

| Field value form | Issue |
|---|---|
| `27` | Valid decimal number when properly placed and unambiguous |
| `00027` | Decimal syntax may be valid; must be handled consistently and bounds-checked |
| `-27` | Not a non-negative decimal integer per CL syntax |
| `+27` | Does not match `1*DIGIT` form of CL |
| `27abc` | Contains non-digit characters |
| `27,31` | Comma-separated list of differing values: invalid |
| Value with thousands of digits | Risk of integer overflow or excessive allocation if parser lacks limits |

**Never let programming-language helpers decide HTTP semantics for you.** For instance, a number parser might accept a plus sign, odd whitespace, or only parse a prefix; an HTTP parser must follow the field grammar and message framing rules.

## 6. `Transfer-Encoding` vs. `Content-Length`: the most critical conflict

A sender-generated HTTP/1.1 message **must not contain both** `Transfer-Encoding` and `Content-Length`. Why?

- `Content-Length` says: **read N content octets** when that mechanism applies.
- `Transfer-Encoding: chunked` says: **read self-declared chunks until the last chunk**.
- If both appear, it signals an **ambiguous and potentially dangerous** message, especially when hops accept or strip fields differently.

Never follow a rule like "if both headers exist, take whichever header appeared last." That is **not** a valid protocol rule.

### Receiving rules per HTTP/1.1

When `Transfer-Encoding` and `Content-Length` coexist in a received message, **`Transfer-Encoding` takes framing precedence** under HTTP/1.1 rules. Even so, this can indicate a deliberately malformed message; the server may reject the request.

If an intermediary still forwards the message, it must **strip the received Content-Length** while producing valid outbound framing for the next hop. Specifically, never let the origin see the old CL after the gateway already processed TE.

### Safe implementation guidance

| Role | Required behavior |
|---|---|
| **Compliant client** | Let the HTTP library pick CL or TE; **never** set both manually |
| **Reverse proxy** | Validate framing at ingress; reject ambiguity per policy; if forwarding, never retain conflicting CL |
| **API gateway** | When dechunking/transforming bodies, rebuild proper framing for upstream rather than copying old length headers |
| **Origin server** | Use a standard parser, detect conflicting TE/CL, and avoid reusing connections with untrusted boundaries |
| **Monitoring** | Log framing error type and detecting hop; avoid logging raw bodies/tokens |

**You do not need to build exploit payloads to learn this problem.** The rules above suffice to deduce why two components reading different lengths render request boundaries untrustworthy.

## 7. Chunked must be parsed by bytes and syntax, not guessed from content

A chunked body has the logical structure:

```text
chunk-size (hexadecimal) CRLF
chunk-data (exact N bytes) CRLF
...
0 CRLF
[trailer fields] CRLF
```

Escaped byte example:

```text
5\r\nhello\r\n0\r\n\r\n
```

That is **15 bytes of transfer-coded body**, yet only **5 bytes of content** `hello`.

The receiver must verify:

1. Chunk-size is valid hexadecimal, convertible into a byte count within bounds.
2. Read **exact N data bytes**, never stopping upon seeing a newline or `}`.
3. Valid CRLF follows chunk-data.
4. Zero-sized **last chunk** is present.
5. Trailer section (if any) terminates validly, and trailer fields violate no rules.

**A chunked message cut off before the last chunk is incomplete**, even if the client already saw `200 OK` and partial content.

### Bugs that create discrepancies between parsers

- One parser accepts malformed chunk-size syntax while another rejects it.
- A proxy removes chunked yet still forwards the old `Transfer-Encoding` header to the origin.
- One hop counts chunk-size in Unicode characters while another counts **bytes**.
- One hop treats a missing last chunk as valid termination via connection close.
- Headers/trailers are normalized inconsistently, changing how body length is selected.

Do not use chunk boundaries as business record boundaries. One chunk may hold multiple NDJSON lines, or one JSON line may span multiple chunks.

## 8. Distinguish transfer coding from content coding to avoid miscalculating length

| Mechanism | Typical header | Purpose |
|---|---|---|
| **HTTP/1.1 transfer coding** | `Transfer-Encoding: chunked` | Delimits message body during transfer |
| **HTTP content coding** | `Content-Encoding: gzip` | Encodes/compresses selected representation |
| **Media type** | `Content-Type: application/json` | Describes content meaning/format |
| **Content length** | `Content-Length: N` | Declares N content octets when field semantics apply |
| **Client capability** | `Accept-Encoding: gzip` | Client states which content codings it can receive |

Suppose the origin builds 500 bytes of JSON, compresses with `gzip` down to 180 bytes, and streams over HTTP/1.1. If it chooses chunked, frames carry chunks containing the **180 gzip bytes**, and the application body after dechunking and decompressing becomes the 500-byte JSON.

**Never set `Content-Length: 500` for a 180-byte gzip body**, or set Content-Length to total chunk-size + CRLFs while keeping TE.

When a gateway changes content coding or serialization, it must inspect and update related metadata (length, content coding, representation validators, and cache semantics as needed) rather than unconditionally copying upstream headers.

## 9. Requests and responses without CL/TE: different rules

A common mistake is applying the response rule **"read until connection closes"** to requests as well.

| HTTP/1.1 message | Neither `Transfer-Encoding` nor `Content-Length`, not an exception | Body length per framing |
|---|---|---|
| **Request** | Yes | **0 bytes** |
| **Ordinary response** | Yes | **Until connection closes** |
| Response to `HEAD` | Exception | **No body** |
| `1xx`, `204`, `304` response | Exception | **No body** |
| Traditional `CONNECT` `2xx` response | Exception | **Tunnel after headers** |

If an origin writes a custom parser and waits for EOF to read the body of a POST request without CL/TE:

- The client may keep the connection open waiting for a response.
- The origin waits for the client to close the connection.
- Both sides deadlock waiting on each other until timeout.
- If a next request arrives on the same connection, the parser may mistakenly read its bytes.

**Right approach:** an HTTP/1.1 request that wants a body needs proper framing. Without TE/CL, body length defaults to 0; the server may return `400 Bad Request` or a business error if the endpoint requires data yet the request provides none.

## 10. No-body responses: exceptions must be handled before length

HTTP/1.1 defines responses that **carry no message body** even when metadata could lead you to think more bytes must be read.

### Response to HEAD

```http
HEAD /v1/products/P-42 HTTP/1.1
Host: api.shop.example

```

```http
HTTP/1.1 200 OK
Content-Type: application/json
Content-Length: 28
ETag: "p42-v8"

```

`Content-Length: 28`, if valid, only describes the length **a corresponding GET would have sent**; there are **no** 28 body bytes after HEAD headers.

### `1xx`/`204`/`304` responses

- `1xx`: provisional informational response, **no body**; a final response may follow.
- `204 No Content`: success, **no response content**; servers must not send Content-Length/Transfer-Encoding.
- `304 Not Modified`: no response content; caches reuse stored representation when valid. CL if present must reflect the corresponding `200 OK` response's content length per rules, **never read as a `304` body**.

### `205` and CONNECT responses

- `205 Reset Content` must not generate content; it must express zero-length body validly, such as `Content-Length: 0`.
- `2xx` for traditional `CONNECT`: after headers comes **tunnel** data, not an HTTP body per CL/TE.

**A parser applying CL before `HEAD`/`304` exceptions can swallow bytes of the next response**, causing response desynchronization and serious application failures.

## 11. HTTP/1.1 framing precedence order: summary

```mermaid
flowchart TD
    A["Request/status line and headers parsed"] --> B{"HEAD/1xx/204/304 response?"}
    B -- "Yes" --> Z["No body; ends at header section"]
    B -- "No" --> C{"2xx response to CONNECT?"}
    C -- "Yes" --> T["Tunnel after headers"]
    C -- "No" --> D{"Transfer-Encoding present?"}
    D -- "Yes" --> E{"TE and CL appear together?"}
    E -- "Yes" --> S["Sender-invalid message: reject or handle per safe precedence"]
    E -- "No" --> F{"Final transfer coding is chunked?"}
    F -- "Yes" --> G["Read last chunk and trailer end"]
    F -- "No: response" --> H["Close-delimited"]
    F -- "No: request" --> X["Invalid request framing"]
    D -- "No" --> I{"Valid Content-Length?"}
    I -- "Yes" --> J["Read exact N bytes"]
    I -- "No CL, is request" --> K["Request body = 0 bytes"]
    I -- "No CL, is response" --> L["Close-delimited response"]
    I -- "Invalid/conflicting CL" --> M["Framing error"]
```

The diagram explains **decision precedence**, not a drop-in parser. A compliant implementation must also handle duplicate fields, field grammar, syntax errors, trailers, HTTP/1.1 connection lifecycle, and special cases. Never "patch" conflicting inputs into a seemingly valid request and continue using the same connection.

### Why isn't `205` grouped into "skip all framing" like `204`?

`205` requires generating no content yet has rules for expressing a **zero-length body**. In HTTP/1.1, a sender can use `Content-Length: 0`, zero-length chunked, or close the connection immediately after headers. Thus you should not collapse all no-content statuses into a single unconditional parser rule.

## 12. Consequences when front proxy and origin determine boundaries differently

Imagine an HTTP/1.1 path with multiple requests sharing a connection:

```mermaid
sequenceDiagram
    participant C as Client
    participant P as Front proxy
    participant O as Origin server
    C->>P: Message with ambiguous framing
    Note over P: Parser P determines boundary at position A
    P->>O: Forwards data/request
    Note over O: Parser O determines boundary at position B
    Note over P,O: A differs from B: sides disagree on which message owns which bytes
    O-->>P: Processing outcome per interpretation B
    Note over P: Request-response mapping may be wrong
```

Consequences **can** include:

1. **Request desynchronization:** origin thinks the next request started while proxy still thinks the prior body is continuing, or vice versa.
2. **Response misassociation:** proxy pairs a response with the wrong request/client.
3. **Cache confusion/poisoning:** an out-of-context response may be stored in cache if other controls also fail.
4. **Routing or authorization mismatch:** components may apply policies to requests different from what the origin actually processes.
5. **Availability impact:** parsers wait endlessly for more bytes, hold connections busy, time out, or drop multiple requests.

This risk class is commonly known as **HTTP request smuggling** when boundary mismatches are exploited. **Merely having duplicate headers does not guarantee a system is exploitable**; actual conditions depend on parser behavior, forwarding, reuse, and intermediary controls. Even so, conflicting message framing **must never be treated as normal**.

## 13. Request smuggling is not synonymous with JSON parse errors

These two error classes can appear together yet belong to different layers:

| Layer | Example issue | Diagnostic tools/methods |
|---|---|---|
| **HTTP framing** | CL mismatch, TE/CL conflict, missing last chunk | HTTP parsers, gateway logs, byte counts, connection state |
| **Content decoding** | Corrupted gzip body, invalid UTF-8 | Content decoders, CRC/codec errors |
| **Media type/schema** | Invalid JSON syntax, unclosed CSV quoted field | JSON/CSV parsers, schema validators |
| **Business logic** | Negative `quantity`, duplicate order, missing permissions | Validation, authorization, idempotency, database logs |

A request with completely valid body framing yet invalid JSON is still just a **content error**; it does not imply the gateway suffers from request smuggling.

Conversely, JSON that "looks like it has matching braces" **cannot rescue invalid framing**: leftover bytes can still be processed by the HTTP parser as another message. Therefore, **valid framing is a prerequisite for interpreting content**, not a substitute for schema checks.

## 14. Connection state makes errors severe

HTTP/1.1 often allows reusing a connection after a complete request–response turn. That saves TCP/TLS setup cost yet makes message boundaries critical.

```text
Reused connection:
  [Request A][Request B][Request C] ...
       ^        ^
  Every parser must agree on start and end positions
```

If a parser shows signs of **boundary drift** yet still returns the connection to the pool for reuse, unprocessed bytes or misordered responses can affect subsequent turns. Safe design requires:

- Rejecting ambiguous framing at the system edge.
- Not forwarding malformed inputs upstream just because one parser "could read it."
- Not reusing connections that experienced parsing errors or unclear message boundaries.
- Ensuring every hop applies the same rules when normalizing/reframing content.
- With connection pooling, returning a connection to the pool only once the HTTP library has safely completed/canceled the body.

**Closing an errored connection** contains propagation of wrong boundaries, **not replacing** fixing the underlying parser or gateway configuration.

## 15. Reverse proxies and API gateways can alter framing

A gateway does not merely "pass bytes through" if it decompresses, buffers, authenticates, translates HTTP versions, or routes requests to origins. It may **construct a new message on the next hop**:

```mermaid
flowchart LR
    C["HTTP/2 client"] --> G["Gateway receives stream"]
    G --> V["Validate headers and length"]
    V --> F["Pick valid framing for HTTP/1.1 upstream"]
    F --> O["HTTP/1.1 origin"]
```

For example, when a gateway receives an HTTP/2 request and translates it to HTTP/1.1:

- HTTP/2 uses **frames and stream boundaries**, not `Transfer-Encoding: chunked`.
- If the gateway buffered all content and knows the exact length, it can use a valid `Content-Length: N` on the H1 hop.
- If the gateway streams without knowing total length upfront, it can pick `Transfer-Encoding: chunked` on the H1 hop.
- It **must not** emit both CL and TE on the generated H1 request.
- If the inbound request has CL mismatching actual content, the gateway must treat the message as **malformed**, not blindly rewrite the value and forward it normally.

### Hop-transition checklist

| Step | Control question |
|---|---|
| **Ingress** | Are inbound framing headers valid for the negotiated version? |
| **Validation** | Have duplicate/conflicting length fields been handled safely? |
| **Body** | Did the gateway receive full content per stream/framing before declaring success? |
| **Transformation** | Did compression/decompression, re-serialization, or media-type change alter bytes? |
| **Egress** | Was **one** valid framing method chosen for the target hop? |
| **Connection** | If an error occurred mid-message, were downstream/upstream connections closed or canceled properly? |
| **Logging** | Are correlation ID and framing error class logged without printing sensitive tokens/bodies? |

## 16. HTTP/2 and HTTP/3: no chunked, yet Content-Length can still appear

Newer HTTP versions do not eliminate risk by "never using lengths" — they use **different framing mechanisms**.

| Question | HTTP/1.1 | HTTP/2 | HTTP/3 |
|---|---|---|---|
| Content/message boundary | CL, TE/chunked, close, and exceptions | HEADERS/DATA frames, `END_STREAM` | HEADERS/DATA frames on QUIC stream, stream end |
| Has `Transfer-Encoding: chunked`? | Yes in valid cases | **No** | **No** |
| Can carry `Content-Length`? | Yes | Yes, must be consistent with content per rules | Yes, must be consistent per rules |
| CL conflicts with actual content? | Framing/length error | Malformed message | Malformed message |
| One connection holds multiple concurrent streams? | No H2/H3-style multiplexing | Yes | Yes |
| Version-translation risk? | H1 parser must read framing accurately | H2 → H1 must reframe | H3 → H1/H2 must reframe |

### `TE` differs from `Transfer-Encoding`

In HTTP/2, messages must not carry `Transfer-Encoding`; the `TE` field has a restricted case allowing the value `trailers`. The two headers are **not the same**:

- `Transfer-Encoding: chunked`: HTTP/1.1 way to frame a message body.
- `TE: trailers`: conveys acceptance of trailer fields per version rules, **not a dechunk directive**.

A frequent gateway bug is **improper HTTP/2/H3 to H1 translation**, such as copying forbidden headers, failing to validate CL, or forwarding content bytes while keeping stale length metadata. Risk then arises at the **version-translation boundary**, not solely at the origin.

## 17. Header validation: do not inspect only Content-Length

HTTP framing can be affected by how parsers split header names/values and start-line syntax.

Discrepancies to avoid:

- Parser A accepts a field name with unusual characters; parser B treats it as a completely different field.
- Parser A trims leading/trailing whitespace on values; parser B accepts invalid syntax as well.
- One hop folds repeated fields with commas; another hop keeps the last line.
- One hop accepts invalid line-ending syntax while another rejects it.
- A proxy strips/modifies hop-by-hop fields improperly and accidentally retains stale length metadata.

**Processing principle:** enforce valid HTTP field grammar at ingress, reject messages whose boundaries cannot be reliably determined, and forward only **one valid representation** of the message. Never build a header splitter based solely on finding `\r\n\r\n` and calling a lenient `parseInt`.

### Avoiding misunderstandings about whitespace

Whitespace at the edges of a field value has specific rules (OWS) in HTTP. That **does not allow** arbitrary whitespace inside the decimal digits of `Content-Length` or trailing non-digit characters after the number. Use a grammar-compliant HTTP stack instead of an ad-hoc "normalizer" that causes hops to interpret values differently.

## 18. Distinguishing truncated messages from ambiguous-boundary messages

Not all length-related errors are alike:

| Symptom | Is HTTP body length known? | What client/server should conclude |
|---|---|---|
| CL = 100, read 70 bytes then EOF | **Yes**, 100 | Body **missing 30 bytes**, incomplete message |
| Chunked received several chunks then disconnect before last chunk | **End marker exists**, not yet seen | Incomplete chunked message |
| Ordinary response without CL/TE ends on connection close | **No expected byte count** | Response may complete per close-delimited framing, yet **hard to tell if business data is missing** |
| Request has two differing CLs | **No single trustworthy value to pick** | Conflicting framing; reject/handle as protocol error |
| Sender emits both TE and CL | H1 precedence exists, yet sender created invalid message | Handle per precedence and safety policy; eliminate ambiguity |
| HTTP/2 stream ends yet CL mismatches content | Length metadata exists to compare | Malformed message per H2 rules |
| HTTP/3 stream resets mid-DATA | Stream ended **abnormally** | Do not treat content as complete |

**Truncation** means a message **lacks bytes under an active framing rule**. **Ambiguity** means framing information **does not admit a single trusted interpretation or creates differences across hops**. Both can co-occur, yet require distinct logging and handling.

### Arriving status does not guarantee a complete body

A client may receive:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Content-Length: 100

[only 70 content bytes, then connection drops]
```

The line in brackets **describes the scenario**, not 70 actual bytes. The client already saw `200 OK`, yet the response body is **incomplete**. Body read/parse errors can surface after the application receives status/headers.

## 19. Timeout is not an HTTP message delimiter

Servers may send slowly, clients may experience backpressure, and proxies may buffer. **Seeing no new bytes for a few seconds** does not mean the message ended.

Separate four stages:

1. **Headers received:** parser knows method/status and framing fields.
2. **Receiving content:** body may arrive across multiple buffers or chunks.
3. **Full message received per framing:** exact CL bytes, last chunk/trailers, or valid stream end.
4. **Business processing complete:** JSON/schema valid and operation committed per contract.

If a timeout happens at step 2, it is a **wait/transport failure**, not a mechanism that adjusts `Content-Length`. For requests with side effects, a timeout also **does not prove** the server has not processed the request.

```mermaid
sequenceDiagram
    participant C as Client
    participant G as Gateway
    participant O as Origin
    C->>G: POST /v1/orders
    G->>O: Forward request
    O-->>G: Origin executes business logic
    Note over C,G: Client times out before receiving complete response
    G-->>C: Connection may no longer exist to return response
    Note over C: Cannot conclude order was not created
```

For request framing errors, the server may return `400 Bad Request` and close the connection per rules. However, if failure occurred before a valid HTTP response, the client may only see an exception. Never map every timeout to status `408` or `504`.

## 20. `Expect: 100-continue` also requires the parser to know boundaries

A standard HTTP/1.1 client may send headers first, wait for `100 Continue`, and only then begin sending request content:

```http
POST /v1/uploads HTTP/1.1
Host: api.shop.example
Content-Length: 1048576
Expect: 100-continue
Content-Type: application/octet-stream

```

The server may return:

```http
HTTP/1.1 100 Continue

```

After this provisional response, the client sends the body per framing rules; finally the server returns the final response.

**Three key points:**

- A `100 Continue` response **has no body** and ends right after headers.
- `Expect` **does not replace** `Content-Length` or `Transfer-Encoding`.
- If request headers already conflict on length, the server should handle them per rules/safety before handing any body to the app, rather than relying on `100 Continue` to "guess" size.

A custom-written parser could mistake bytes after a `100` response as a provisional response body or misidentify when the request body begins. Rely on a semantically complete HTTP stack.

## 21. Caching and redirects can amplify boundary errors

These features do not themselves create conflicting framing, yet when message boundaries are already wrong, they can make impact harder to diagnose.

### Cache

```http
GET /v1/products/P-42 HTTP/1.1
Host: api.shop.example
If-None-Match: "p42-v8"

```

```http
HTTP/1.1 304 Not Modified
ETag: "p42-v8"
Cache-Control: private, max-age=30

```

`304` **has no response body**. If one hop's parser applies CL before status/method exceptions, it may try to read bytes not belonging to the `304` response; the cache could later store wrong data or the handler could fail. A proper cache only updates/evaluates metadata and uses the stored selected representation per caching rules.

### Redirect

```http
HTTP/1.1 307 Temporary Redirect
Location: https://api.shop.example/v2/orders
Content-Length: 0

```

The `307` response in the example has a 0-byte body and **ends explicitly with CL=0**. If the client follows the redirect, it creates a **new request** to the URI in `Location` per `307` semantics. This is not a single message body stretching across two URIs.

### Content negotiation

`Accept`, `Accept-Language`, and `Accept-Encoding` can cause the same URI to be represented by different variants. Gzip JSON and uncompressed JSON **do not necessarily have the same byte length**, and caches must evaluate `Vary` semantically. When a proxy compresses/decompresses, it must keep metadata and byte counts consistent.

**Never use Content-Type or a JSON closing brace as a "fallback mechanism" when framing conflicts:** content negotiation picks the representation, not HTTP message boundaries.

## 22. Java HttpClient: supply bytes, let the library manage framing

Java 11+ includes `java.net.http.HttpClient`. For a JSON request with known bytes:

```java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;
import java.time.Duration;

public class SafeOrderPostExample {
    public static void main(String[] args) throws Exception {
        String json = "{\"sku\":\"P-42\",\"quantity\":2}";
        byte[] content = json.getBytes(StandardCharsets.UTF_8);
        System.out.println("Content bytes: " + content.length); // 27

        HttpClient client = HttpClient.newBuilder()
            .connectTimeout(Duration.ofSeconds(3))
            .build();

        HttpRequest request = HttpRequest.newBuilder()
            .uri(URI.create("https://api.shop.example/v1/orders"))
            .timeout(Duration.ofSeconds(8))
            .header("Content-Type", "application/json")
            .header("Accept", "application/json")
            .POST(HttpRequest.BodyPublishers.ofByteArray(content))
            .build();

        HttpResponse<String> response = client.send(
            request, HttpResponse.BodyHandlers.ofString());

        System.out.println("Version: " + response.version());
        System.out.println("Status: " + response.statusCode());
        System.out.println("Response body: " + response.body());
    }
}
```

**Never manually set `Content-Length` or `Transfer-Encoding`** via `.header(...)` in standard HttpClient. They are restricted/framing fields managed by the HTTP client; attempting to add them can be rejected or introduce inconsistencies.

Right steps:

1. Serialize payload per contract (JSON, multipart, or bytes).
2. Choose consistent charset/content coding.
3. Let BodyPublisher supply the bytes.
4. Let the HTTP stack decide framing per version/stream.
5. Handle `HttpResponse` and transport/incomplete-body errors separately.

The domain `api.shop.example` is a **fictitious documentation domain**, not a live service; the code illustrates how to build requests and is not production-ready.

### Streaming BodyPublisher

`BodyPublishers.ofInputStream(...)` can supply content whose total length is unknown upfront. The HTTP client chooses framing suitable for the version and transport capability, rather than the application sending both CL and TE.

**A BodyPublisher failing mid-way** can still leave the request incomplete even after headers were sent. Handle I/O errors, timeouts, and uncertain business outcomes separately.

## 23. Java: strict validation example for an application-layer length value

The following example is **not an HTTP parser**. It shows a defensive principle when an application needs to validate **a standalone length value already safely extracted by the HTTP framework**, such as in an internal adapter. For real HTTP messages, standard parsers must resolve validation/framing **before** controller code runs.

```java
import java.util.List;
import java.util.OptionalLong;

public class StrictLengthValue {
    private static final long MAX_BYTES = 10L * 1024 * 1024;

    // Intentionally strict policy: reject all duplicate Content-Length values.
    // The H1 spec has a very narrow exception for identical repeated values;
    // do not use this function to replace a gateway/server HTTP parser.
    public static OptionalLong check(List<String> values) {
        if (values == null || values.isEmpty()) {
            return OptionalLong.empty();
        }
        if (values.size() != 1) {
            throw new IllegalArgumentException("Duplicate Content-Length");
        }

        String value = values.get(0).trim(); // Trim boundary OWS only.
        if (!value.matches("[0-9]+")) {
            throw new IllegalArgumentException("Invalid decimal length");
        }

        final long size;
        try {
            size = Long.parseLong(value);
        } catch (NumberFormatException ex) {
            throw new IllegalArgumentException("Length overflow", ex);
        }

        if (size > MAX_BYTES) {
            throw new IllegalArgumentException("Body too large");
        }
        return OptionalLong.of(size);
    }
}
```

**Intentional limitations of the example:**

- The "single field only" policy may be stricter than the standard exception for repeated **identical** CLs. If the framework already combined multiple values into one string, this function cannot see field-section history and **cannot serve as the sole framing control**.
- The function does not consider `Transfer-Encoding`, method/status, HTTP version, stream completeness, chunked, or connection close.
- The 10 MiB limit is an **illustrative value** that must be configured per API and across gateway/server layers.
- A valid length **does not guarantee schema-valid JSON** or that all bytes arrived.
- Never use controller-level validation to "patch up" a request that a front proxy parsed differently from upstream.

In a Java web framework, prefer configuring **max request size** and validation in the HTTP connector, reverse proxy, and application gateway instead of implementing HTTP/1.1 yourself.

## 24. Java test server: observing library-emitted framing

The example runs only on loopback `127.0.0.1:8097` and uses the JDK's HTTP server. Both endpoints return the **same content** yet choose different transmission modes:

```java
import com.sun.net.httpserver.HttpExchange;
import com.sun.net.httpserver.HttpServer;
import java.io.OutputStream;
import java.net.InetSocketAddress;
import java.nio.charset.StandardCharsets;

public class FramingDemoServer {
    public static void main(String[] args) throws Exception {
        HttpServer server = HttpServer.create(
            new InetSocketAddress("127.0.0.1", 8097), 0);

        byte[] payload = "{\"sku\":\"P-42\",\"quantity\":2}"
            .getBytes(StandardCharsets.UTF_8);

        server.createContext("/fixed", exchange -> {
            write(exchange, payload, false);
        });
        server.createContext("/stream", exchange -> {
            write(exchange, payload, true);
        });
        server.start();
        System.out.println("http://127.0.0.1:8097/fixed");
        System.out.println("http://127.0.0.1:8097/stream");
    }

    private static void write(HttpExchange exchange,
                              byte[] payload, boolean stream)
                              throws java.io.IOException {
        try {
            if (!"GET".equals(exchange.getRequestMethod())) {
                exchange.sendResponseHeaders(405, -1);
                return;
            }
            exchange.getResponseHeaders().set(
                "Content-Type", "application/json; charset=utf-8");
            exchange.getResponseHeaders().set(
                "Cache-Control", "no-store");

            // JDK HttpServer API: responseLength=0 -> chunked stream
            // responseLength>0 -> fixed number of response bytes
            exchange.sendResponseHeaders(200, stream ? 0 : payload.length);
            try (OutputStream out = exchange.getResponseBody()) {
                out.write(payload);
            }
        } finally {
            exchange.close();
        }
    }
}
```

**Technical note:** the helper `write(...)` declares `throws java.io.IOException` matching JDK's `HttpHandler.handle`. When practicing on your own, the HTTP library chooses `Content-Length` or chunked based on API parameters; the application does not add both TE and CL. The exercise does not require compiling or running the application while authoring docs.

### Why not use this sample to generate conflicting framing requests?

The goal is to observe **valid framing** emitted by the library, comparing headers and content. Never use custom sockets to send ambiguous messages to production or unauthorized infrastructure; parser robustness testing requires an isolated environment and authorized procedures.

## 25. Observing with `curl` and HTTP clients

After compiling/running the test server (with valid helper signatures), call:

```bash
curl --http1.1 -i http://127.0.0.1:8097/fixed
curl --http1.1 -i http://127.0.0.1:8097/stream
curl --http1.1 --raw -i http://127.0.0.1:8097/stream
curl --http1.1 -v http://127.0.0.1:8097/fixed
```

If using Windows PowerShell 5.1, `curl` may be an alias for `Invoke-WebRequest`. Use `curl.exe` to run the installed curl utility:

```powershell
curl.exe --http1.1 -i http://127.0.0.1:8097/fixed
curl.exe --http1.1 --raw -i http://127.0.0.1:8097/stream
```

| Action | What to observe |
|---|---|
| `GET /fixed` | Response has fixed length; client knows body ends after N bytes |
| `GET /stream` | Response uses HTTP/1.1 chunked framing |
| `curl --raw` | Can see chunk-size/CRLF when chunked is used, instead of dechunked body |
| `curl -v` | Headers, connection info, and status for diagnostics |
| Standard HttpClient/Fetch | Application normally sees **content**, not chunk-size metadata |

**Do not expect each `OutputStream.write()` to emit exact one HTTP chunk.** The library may buffer and choose chunk boundaries; nor are they business record boundaries.

### Note on logs

When inspecting production, never post raw logs containing `Authorization`, `Cookie`, or personal data. HTTP traces in browsers/curl may have been **dechunked/decoded** by the library, so distinguish **wire bytes** from content received by the application.

## 26. Test matrix: verifying the system rejects ambiguous framing

The scenarios below are **requirement-level test cases**, not exploit payloads. They are suitable for writing parser/gateway tests in an **authorized isolated environment**, built on your product's API test harness.

| ID | Test condition | Safe expectation |
|---|---|---|
| T1 | Valid CL request, exact byte body | Processed normally, accurate framing |
| T2 | Valid chunked request, complete last chunk | Properly dechunked then content passed to handler |
| T3 | Duplicate CL with **differing values** | Rejected as malformed or handled under non-forwarding ambiguity policy |
| T4 | Both TE and CL present | Not generated/forwarded with ambiguity; verify across proxy path |
| T5 | CL contains characters outside decimal digits | Reject invalid field value |
| T6 | Extremely large / over-limit CL | Reject early when possible, no integer overflow or unbounded allocation |
| T7 | Body shorter than CL then socket closes | Report incomplete body; do not commit message as complete |
| T8 | Chunked missing last chunk | Report incomplete body |
| T9 | Malformed chunk-size syntax or missing CRLF | Reject malformed message |
| T10 | HTTP/2 CL mismatches valid DATA volume | Detect malformed, do not blindly downgrade |
| T11 | H2/H3 → H1 gateway reframes valid content | Egress has valid H1 framing, no forbidden headers kept |
| T12 | HEAD has CL describing hypothetical GET | Client reads no HEAD body |
| T13 | `304` response has CL describing `200` | Client reads no `304` body |
| T14 | Connection reset/timeout mid-body | Report transport error, do not treat as valid end |
| T15 | Proxy buffers/decompresses content | Egress length matches final content coding |

**Never send malformed requests into live production systems just to observe errors.** Use authorized unit/integration tests, mock HTTP parsers, and isolated test proxies; in production prioritize configuration audits, safe logging, and valid canary tests.

### Things to confirm after testing

- Front proxy and origin **do not interpret one request differently** in malformed cases.
- Errored connections are not returned to the pool to serve subsequent requests.
- Error state is logged **at the detecting hop** with a request/correlation ID.
- No backend handler creates orders or mutates state for messages whose framing was rejected before the handler.
- No response from request A is ever paired with request B.

## 27. Diagnostic workflow when suspecting a length error

```mermaid
flowchart TD
    A["Client reports timeout, body error, or strange response"] --> B["Identify HTTP version and observed hop"]
    B --> C{"Response headers received yet?"}
    C -- "No" --> D["Investigate DNS, TCP, TLS, proxy, timeout before response"]
    C -- "Yes" --> E{"Method/status has no-body exception?"}
    E -- "Yes" --> F["Do not try to read body; verify HEAD/1xx/204/304/CONNECT semantics"]
    E -- "No" --> G["Check TE/CL, duplicate fields, framing validity"]
    G --> H{"Framing valid and complete?"}
    H -- "No" --> I["Classify malformed/truncated/timeout; close or cancel safely"]
    H -- "Yes" --> J["Check Content-Encoding, charset, JSON/schema, and business logic"]
    J --> K["Correlate gateway/upstream logs via correlation ID"]
```

### Step 1 — Identify **hop and protocol version**

The client may speak HTTP/2 to the gateway while the gateway speaks HTTP/1.1 to the Java backend. `Content-Length` or `Transfer-Encoding` seen by the client **is not necessarily the same header seen upstream**. Record the version at each hop and whether buffering/re-encoding occurs.

### Step 2 — Distinguish **request framing** and **response framing**

A `400 Bad Request` could be the gateway rejecting a malformed request, or it could be controller validation. Inspect logs at the hop that produced the response rather than guessing from status alone.

### Step 3 — Verify **length in actual bytes**

If the body is UTF-8 JSON, use serialized byte count, not character count. If gzipped, determine whether you are measuring pre- or post-compression data. If multipart, count the whole body including boundaries.

### Step 4 — Check **EOF, timeouts, and stream end**

Insufficient CL, chunked missing the last chunk, or H2 stream resets can all produce errors after the status has arrived. If the response is close-delimited, EOF does not verify complete business data.

### Step 5 — Check **parser/forwarding policy**

If a gateway receives conflicting headers and still forwards them, verify where normalization happens and where rejection occurs. A solid system handles input consistently without letting requests with untrusted framing reach controllers.

## 28. Retries and idempotency: do not create duplicate orders because of broken response bodies

Suppose a client sends `POST /v1/orders`, the gateway forwards successfully, the origin creates the order, yet the response times out or drops. From the client's view:

- There may be **no HTTP response** to read.
- There may be `201 Created` with a body missing bytes.
- The response may be replaced by a proxy error `502`/`504` depending on the situation.

Never deduce "the server did not create the order" just because **the client did not receive a complete response**.

| Operation type | Handling upon transport failure |
|---|---|
| `GET` product read | Can retry per idempotency and policy, using cache/validators when suitable |
| `HEAD` metadata read | Can retry per policy; do not wait for response body |
| `PUT` full replacement | Idempotent semantically, yet must check preconditions and actual outcome |
| `POST` order creation | Needs **server-supported idempotency key**, status lookup, or verification to prevent duplicates |
| Long upload/stream | Needs resume/offset/checkpoint contract and limits; never resume from arbitrary bytes |

**An idempotency key is only meaningful when the server truly implements that mechanism**: persisting state by key, defining validity scope, and handling duplicate requests. Simply adding a header yourself does not make POST retry-safe.

**Ambiguous request framing** demands even more caution: the handler's outcome might not reflect the byte stream another component thought it sent. Before retrying or reusing a connection, resolve the parsing error.

## 29. Telemetry and logs: observing discrepancies without exposing sensitive content

When suspecting multi-hop message length bugs, capture:

- Consistent **Correlation ID** across gateway and origin; if unavailable, use an internal log ID that reveals no sensitive data.
- **Ingress/egress HTTP version**, protocol negotiation, and version transitions.
- **Chosen framing mode:** CL, chunked, stream framing, or close-delimited.
- **Length check result:** valid, duplicate, mismatch, overflow, incomplete body, invalid trailer.
- **Actual received/forwarded content bytes** with explicit units and measurement layer, never mixing compressed bytes with decoded bytes.
- **Connection state:** normal, orderly close, RST, timeout, or stream reset.
- **Which hop generated the status:** gateway rejection, origin response, client-side transport error.
- **Failure timing:** before forwarding headers, mid-request body, after origin commit, or while sending response back to client.

**Never put raw `Authorization`, cookies, order bodies, or sensitive payloads into logs.** When detailed traces are needed, run them in authorized test environments/sessions with limited retention and access controls.

### Distinguishing three byte counts in dashboards

| Metric | Meaning |
|---|---|
| `ingress_wire_bytes` | May include protocol/transport overhead depending on tool |
| `http_content_bytes` | Content bytes after stripping transfer framing |
| `decoded_payload_bytes` | Data after decompression/content decoding |

These metrics are **not automatically equal**. A "body length mismatch" event is only meaningful if the log states clearly **which layer's lengths are being compared**.

## 30. Common mistakes

| Mistake | Why it is dangerous | Correct understanding |
|---|---|---|
| "If both CL and TE exist, pick the last field." | Different parsers may choose differently | Senders must not generate; receivers enforce precedence and safely reject ambiguity |
| "If there are two Content-Lengths, pick the larger one." | Risks reading past body into the next request | Conflicting CL is malformed |
| "Two equal Content-Lengths must always be accepted." | Conditional normalization policy; may be rejected | Let standard parsers decide; narrow allowance, never arbitrary |
| "CL is the JSON character count." | UTF-8, Unicode, gzip differ in byte length | Count bytes of final content |
| "Reading `}` means the HTTP message is over." | Body can be any media type | Use HTTP framing before parsing JSON |
| "Chunk-size is decimal." | Chunk-size uses hex | `A` = 10 bytes |
| "Chunked ends when socket closes." | Missing last chunk is incomplete | Read valid last chunk and trailer end |
| "Without CL, requests read to EOF." | Request body defaults to 0; risks deadlock/desync | Apply request-specific rule |
| "HEAD with CL requires reading N bytes." | HEAD has no response body | CL may describe corresponding GET |
| "304 with CL contains N JSON bytes." | 304 has no body | Reuse cached representation |
| "HTTP/2 has no length mismatch issues." | H2 can have verified CL and downgrades | Validate before reframing |
| "Proxy decompresses and keeps old CL." | Egress bytes differ from declared bytes | Recompute/reframe validly |
| "Timeout is body end." | Framing incomplete; business logic may have committed | Report error and handle uncertain state |
| "Receiving 200 means full body." | Body read can still fail | Verify stream/completeness |
| "Checking JSON schema alone is safe enough." | Schema parser runs after HTTP framing | HTTP parser must reject malformed upfront |
| "Application can fix length in controller." | Gateway may already have parsed differently | Enforce at ingress and all hops |
| "Closing the connection fixes the root cause." | Only contains fallout | Must fix parser/config/forwarding policy |

## 31. Self-check exercises and suggested answers

### Exercise 1 — Content-Length in UTF-8

The body is `{"sku":"P-42","quantity":2}`, UTF-8, uncompressed with no newline. How many bytes?

**Answer:** **27 bytes**. Because all characters are ASCII, the code-unit count happens to match byte length.

### Exercise 2 — two Content-Lengths

An HTTP/1.1 request has two CL values: 27 and 31. Should 27 be chosen because it appeared first?

**Answer:** No. That is conflicting framing; never choose arbitrarily.

### Exercise 3 — identical values

CL appears twice with value `27`. Must every receiver accept it?

**Answer:** No. The standard permits **rejecting** or normalizing when decimal values are all valid and identical under specified rules; strict implementations may reject.

### Exercise 4 — CL and TE

A client manually constructs a message with both `Content-Length` and `Transfer-Encoding: chunked`. Is it valid under sender requirements?

**Answer:** No. Senders must not send both fields. H1 receivers give precedence to TE, yet should handle ambiguity safely and never forward conflicting CL.

### Exercise 5 — hexadecimal

Chunk-size is `A`. How many chunk-data bytes does the receiver read?

**Answer:** **10 bytes**, not 1 or 16.

### Exercise 6 — interrupted chunked

A chunked response sent content `hello`, yet the socket closes before last chunk 0. Is it complete?

**Answer:** No. Valid chunked termination has not been seen.

### Exercise 7 — close-delimited GET

An ordinary `200 OK` response has no CL/TE; the server sends a few bytes and closes. Does HTTP prove all application records arrived?

**Answer:** No. EOF can finish the response under close-delimited framing, yet does not prove business completeness.

### Exercise 8 — request without length

An HTTP/1.1 request ends headers without CL/TE. Does the body last until EOF?

**Answer:** No. Default request body length is **0 bytes**.

### Exercise 9 — HEAD

A HEAD response has CL=28. Must the client read 28 JSON bytes to finish HEAD?

**Answer:** No. HEAD has no body; CL may describe corresponding GET.

### Exercise 10 — 304

`304 Not Modified` has CL=28 yet sends no JSON. Is it missing 28 bytes?

**Answer:** No. A 304 response carries no content; CL if properly used describes the hypothetical `200`, not a current body.

### Exercise 11 — H2→H1 gateway

A gateway has an HTTP/2 request with 180 bytes of stream data and wants to convert to HTTP/1.1. Can it send both `Content-Length: 180` and `Transfer-Encoding: chunked`?

**Answer:** No. The gateway must select **one valid H1 framing method**, keeping content bytes and metadata consistent.

### Exercise 12 — compression

Original JSON is 500 bytes, gzip is 180 bytes. When the body carries gzip content, what is CL (when applicable)?

**Answer:** **180 bytes**, not 500.

### Exercise 13 — differing parsers

The front proxy thinks a request ends at A, while the origin thinks it ends at B. What errors can result beyond JSON parsing?

**Answer:** Request boundaries misalign, responses can be mispaired, authorization/routing/caching can be affected, and connection reuse becomes unsafe.

### Exercise 14 — status and transport

The client sees `HTTP 200 OK` and then the body is missing bytes per CL. Can it be cached as a complete representation?

**Answer:** No. Status arrives before the body; framing determines the content is incomplete.

### Exercise 15 — POST timeout

A client creates an order with POST and times out before receiving a response. Should it immediately retry with a new idempotency key?

**Answer:** No. The server may already have created the order; query status or use a server-supported idempotency key with the same request scope.

### Exercise 16 — oversized input

CL contains thousands of digits and the parser converts directly into a small integer type. What is the risk?

**Answer:** Overflow, miscalculated length, and unreasonable resource allocation; parse/validate per grammar, bound size, and reject invalid inputs.

### Exercise 17 — TLS reset

A client experiences a connection reset while receiving a body, before seeing the last chunk. Can it treat this as a complete chunked response because the connection is dead?

**Answer:** No. Reset/EOF does not substitute for last chunk; report transmission/framing error.

### Exercise 18 — safe testing

A dev team wants to know whether the proxy handles TE/CL identically to the origin. Should they send malformed requests to production right away?

**Answer:** No. Use an isolated authorized environment, scripted test harness, per-hop logging, and implement remediation/monitoring before broad rollout.

## 32. Development and operations checklist

1. **Ingress framing:** Are you using a standard, updated, HTTP-version-compliant HTTP parser?
2. **TE/CL:** Do senders avoid emitting both; do receivers handle conflicting inputs safely?
3. **Duplicate CL:** Are conflicting duplicates rejected; if identical values are normalized, is it uniform across all hops?
4. **Grammar:** Are decimal digits, integer bounds, and field syntax checked instead of lenient number parsing?
5. **Chunked:** Are hex sizes, exact N bytes, CRLF, last chunk, and valid trailers handled?
6. **No-body exceptions:** Do HEAD, 1xx, 204, 304, and CONNECT 2xx take precedence before CL/TE?
7. **205:** Is zero-length response properly delimited without sending content?
8. **H2/H3:** Is Transfer-Encoding never copied; is Content-Length when present checked for consistency?
9. **Version downgrade:** Does the gateway generate valid framing for the H1 hop without keeping old headers after reframing?
10. **Body transformation:** Are final bytes recomputed accurately after content coding, multipart, and serialization?
11. **Incomplete body:** Are missing CL bytes, missing last chunk, and stream resets reported as errors?
12. **Timeout:** Do you avoid treating timeout as a body boundary and distinguish HTTP statuses from transport errors?
13. **Connection pool:** Are connections with parsing errors excluded from reuse or response mispairing?
14. **Resource limits:** Are body/chunk/trailer/header sizes, rates, and memory bounded at ingress?
15. **Application layer:** Are JSON/schema/authorization evaluated after HTTP framing rather than replacing framing validation?
16. **Cache/redirect:** Does `304` have no body; does each redirect response have its own framing?
17. **Retry:** Are POST/PUT side effects and uncertain commit states handled via an idempotency contract?
18. **Observability:** Are request IDs, version/hop, actual byte counts, error classes, and connection status logged?
19. **Privacy:** Do you avoid logging tokens, cookies, or customer content outside permitted scope?
20. **Test strategy:** Are malformed/framing discrepancy tests confined to isolated environments instead of using production as a lab?

**Key takeaway:** **conflicting length information does not merely break a JSON body**; it can cause proxies and origins to identify **two different request boundaries**, leading to desynchronization and security risks. In HTTP/1.1, `Content-Length` must be a valid byte count, chunked must terminate properly, senders must not send both CL and TE, and exceptions like HEAD/204/304 must be processed before ordinary body-length rules. HTTP/2 and HTTP/3 have their own stream framing, yet **version translation still requires consistency checks**. Use standard HTTP stacks, reject ambiguous inputs, reframe accurately at gateways, handle incomplete bodies safely, and verify business outcomes before retrying.
