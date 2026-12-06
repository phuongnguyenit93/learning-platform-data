# System Limits on URL Length, Field Count, and Content Size

“How many characters can a URL have?”, “How many headers can one HTTP request send?”, and “How big can a JSON body be?” are very practical questions when integrating clients and servers. The most important answer is: **HTTP does not specify a single numeric limit for all URLs, all HTTP fields, or all request bodies**. Actual limits are determined by browsers/client libraries, gateways, CDNs, reverse proxies, web servers, frameworks, data parsers, and application policies.

A request can be completely valid in HTTP syntax yet still be rejected for exceeding a configured limit or capability at **any hop**. Failures are commonly expressed as **`414 URI Too Long`** (target URI too long), **`431 Request Header Fields Too Large`** (request header fields too large), or **`413 Content Too Large`** (request content larger than the server is willing or able to process). However, some components may return different errors, close the connection, or reset the stream before the application receives the request.

This lesson belongs to the **HTTP Requests** chapter of the `INTEGRATION_HTTP_REQUEST_RESPONSE_FUNDAMENTALS` module. The module aims to explain the complete HTTP request–response journey—across URLs, methods, status codes, headers, bodies, protocol versions, and connections—while practicing analysis of caching, redirects, content negotiation, and transport errors. This lesson dives into **capacity and count limits** to design APIs that behave reliably across multiple system layers.

After this lesson, you will be able to:

- Distinguish limits on **request-target/URI**, **HTTP field count**, **individual field / total field-section size**, and **request content/body**.
- Explain why there is no universal protocol rule like “max URL 2,048 characters” or “max HTTP body 10 MB.”
- Properly analyze `413`, `414`, `431`, framing failures, and cases where **no HTTP response is received**.
- Design limits around **bytes**, element counts, data depth, time, and memory rather than character count alone.
- Configure, observe, and test limits across clients, CDNs/proxies, Spring Boot, and backends.

## 1. Model: multiple limit types on a single request

Consider a document upload request:

```http
POST /v1/documents?folder=reports HTTP/1.1
Host: api.example.test
Authorization: Bearer TOKEN_REDACTED
Content-Type: application/pdf
Content-Length: 1048576

[1 MiB of PDF data, illustrative]
```

The snippet illustrates intent and the header section; the bracketed placeholder **is not an actual 1 MiB of bytes**. When sent validly on the wire, `Content-Length: 1048576` must match the exact content bytes, and HTTP/1.1 uses CRLF between lines.

There are at least five distinct limit categories:

| Limit category | Part of request | Example scenario | Possible response |
|---|---|---|---|
| Target URI / request-target length | Path + query and related URI components | Search filters stuffed into a huge query | `414 URI Too Long` |
| HTTP field count | Number of fields in the header section | Hundreds of custom fields or cookies split/merged across layers | `431`, `400`, or implementation-specific rejection |
| HTTP field size | Length of one field or the entire header section | Huge Bearer token, overly long `Cookie` | `431 Request Header Fields Too Large` |
| Request content size | Received/transmitted body bytes | Large JSON, image, or video upload exceeding quota | `413 Content Too Large` |
| Content-processing limits | Decompressed size, multipart part count, JSON depth, processing time | “Zip bomb,” deeply nested JSON, thousands of file parts | `413`, `400`, `422`, or policy error |

**Request size** is vague unless you clarify **which part** is measured, in **which unit**, **at which layer**, and **before or after which transformation**. A proxy may cap encoded request-target bytes, while an application caps element count after JSON parsing.

```mermaid
flowchart LR
    C[Client / Browser] --> E[CDN / WAF]
    E --> P[Reverse proxy / Ingress]
    P --> S[Web server / Servlet container]
    S --> A[API / Parser / Business logic]
    C -. URL and library limits .-> C
    E -. URI, fields, body, rate .-> E
    P -. Request line, headers, body .-> P
    S -. Headers, framing, upload .-> S
    A -. JSON depth, schema, quota .-> A
```

If a request exceeds a limit at the **CDN** hop, it can be rejected **before** the reverse proxy, servlet container, or Java controller ever sees it. Thus, increasing settings only in the application does not guarantee fixing the failure.

## 2. URL and request-target length limits

### 2.1. Do not confuse the full URL with the request-target on the wire

Example URL:

```text
https://api.example.test/v1/products?category=books&page=2#details
└─ scheme/authority ──┘└─ path ────┘└─ query ─────────┘└ fragment
```

For an HTTP/1.1 request sent directly to an origin, the common form is **origin-form**:

```http
GET /v1/products?category=books&page=2 HTTP/1.1
Host: api.example.test

```

In this example:

- The request-line carries **`/v1/products?category=books&page=2`**, without repeating the URL's scheme and authority.
- `Host` supplies the authority in HTTP/1.1.
- `#details` is a client-side fragment and **is not included in the request-target**.
- When going through a traditional **forward proxy**, an HTTP/1.1 client may send **absolute-form** like `GET http://api.example.test/v1/products?... HTTP/1.1`; the request-target is longer in that case.

Limits enforced by servers/proxies are sometimes loosely called “maximum URL length,” yet technically they may be **maximum request-line**, **maximum request-target**, **maximum path**, **maximum query**, or an internal buffer limit. These **are not equivalent**. If someone says “max 8 KB,” ask which part of the request it measures.

### 2.2. There is no universal 2,048- or 8,192-character maximum

Numbers like “max URL 2,048 characters” come from historical limits of **a specific product or environment**, not a shared limit of HTTP/1.1, HTTP/2, or HTTP/3. HTTP expects implementations to handle URIs within reasonable bounds, without prescribing one mandatory hard cap for every system.

Effective URL length is constrained by:

1. Browsers and URL-constructing tools.
2. SDKs or HTTP libraries validating input strings.
3. CDNs, WAFs, load balancers, ingresses, and reverse proxies.
4. HTTP servers, routers, and frameworks.
5. Application rules on path-segment length, query parameters, or parameter count.

**The smallest effective limit along the path** is usually the first one to reject a request. Yet the exact failure still depends on where and how it is checked: one hop returns `414`, while another returns `400` or closes the connection when the request-line cannot be parsed.

### 2.3. Measure encoded bytes, not just characters

The URL visible in a UI can differ significantly from the **actual bytes** in the request-target. For instance, a space percent-encodes to `%20`, which is **3 ASCII bytes** in the encoded request-target. A Unicode character can encode into multiple UTF-8 bytes, each then percent-encoded as `%HH`.

```text
Search value:          java http
Encoded query:         q=java%20http

Search value:          C++ & Java
Encoded query:         q=C%2B%2B%20%26%20Java
```

The second example requires escaping several characters, increasing request-target length. When testing length thresholds, measure **the URI representation the client actually sends**, not just the Unicode character count in a search box.

In particular, `+` in `application/x-www-form-urlencoded` is commonly decoded as a space, yet not every URI component interprets `+` that way. Always use a URI/HTTP library instead of manually concatenating and escaping strings.

### 2.4. Long queries cause issues beyond `414`

A search endpoint like:

```text
GET /v1/orders?customerId=c-1&customerId=c-2&customerId=c-3&...
```

can hit additional problems:

- Proxies may cap **request-target** or request-line size.
- Frameworks may cap **the number of parsed parameters**, even when total URL bytes remain under threshold.
- Access logs and tracing expand, raising storage costs or truncating trailing URI parts.
- URLs get bookmarked/shared or recorded in history, unsuitable for secrets.
- Caches or proxies may normalize queries differently from clients, altering cache keys or URL signatures.

For concise filters, `GET /orders?status=paid&page=2` is natural and cache-friendly. For overly large condition sets, consider **`POST /orders/search` with a JSON body** or creating a **query resource with its own URI**. Do not default to putting JSON in a **GET request body**, since HTTP defines no shared semantics for GET content and clients/caches/proxies handle it inconsistently.

## 3. HTTP field count and header size limits

HTTP fields (commonly called headers) carry metadata such as `Host`, `Authorization`, `Accept`, `Content-Type`, `Cookie`, and HTTP conditions. A request can be blocked because **a single field is too large** or **the total header section is too large**, even when the body is only a few bytes.

```http
GET /v1/me HTTP/1.1
Host: api.example.test
Authorization: Bearer TOKEN_REDACTED
Accept: application/json
Cookie: session=SESSION_REDACTED

```

### 3.1. Counting fields differs from measuring field bytes

| Limit type | Definition | Common example |
|---|---|---|
| **Field count** | Number of field lines/entries permitted by receiver | API gateway allows at most a fixed number of headers |
| **Single field length** | Name + value (or value) of one field | `Authorization` carrying an unusually large token |
| **Total header section size** | Sum of fields plus implementation-defined overhead | Many `Cookie` fields, tracing headers, metadata |
| **Cookie count/length** | Browser or application limits on `Cookie` | Application storing too much data in cookies |
| **Total parsed parameters** | Not necessarily headers; may cover query/form fields | A request carrying thousands of tiny parameters |

**Do not infer byte limits from field count limits.** Ten 10 KB fields consume far more than hundreds of short fields, and a single oversized field can be blocked even when total field count is tiny.

HTTP does not mandate that every server support the same **maximum header count**, **field value limit**, or **total header bytes**. Every product has its own defaults, overrides, and measurement rules that can change across versions; always check configurations across **the entire deployment chain**.

### 3.2. Why do cookies and tokens easily bloat headers?

`Cookie` is a **request field** assembled by browsers from cookies matching domain, path, and cookie policies. As apps pack more session state into cookies or share many cookies across services, request headers grow rapidly.

`Authorization: Bearer ...` can also grow large when tokens carry extensive claims, metadata, or unnecessary payloads. Do not use `Cookie` or `Authorization` as a store for large JSON blobs; trim payloads, store state server-side where appropriate, and keep real tokens out of logs.

A header-size error is not always caused by the calling app alone: browsers attach cookies automatically, and proxies append `Forwarded`, `Via`, or tracing headers, pushing the total header section over threshold on a downstream hop.

### 3.3. `431 Request Header Fields Too Large`

Illustrative response:

```http
HTTP/1.1 431 Request Header Fields Too Large
Content-Type: text/plain; charset=utf-8
Content-Length: 26

Request headers too large.
```

Here, the ASCII text `Request headers too large.` is **26 bytes**. `431` tells the client the server refuses to process the request because its header fields are too large; the culprit may be **one field** or **the entire field section**. A server may indicate which field caused the error, without leaking sensitive token or cookie contents.

Not every server is required to return `431` in all cases. A request can be rejected lower down for invalid syntax, have its connection closed, or receive a gateway-specific error message. A duplicate `Host` header in HTTP/1.1 is a **syntax and routing** error requiring `400`, not `431` by default.

### 3.4. Repeated headers, folded/combined headers, and field-count policies

HTTP defines value-combining semantics **per individual field**; never arbitrarily join same-named headers with commas. Fields like `Host` have strict single-occurrence rules, whereas some fields have list semantics.

In HTTP/2 and HTTP/3, field representation differs from HTTP/1.1 text lines. When converting, gateways must preserve semantics, handle field counts and duplicate names consistently, and avoid creating ambiguous requests. **Compressed block size does not equal decompressed field-section size.**

## 4. Request body size limits: which numbers are counted?

A body can be JSON, form data, PDF, images, compressed files, or multipart. Answering “what is the maximum body size?” involves at least **four size layers**:

| Measurement | Example | Risk if ignored |
|---|---|---|
| **Actual received content bytes** | Byte count of payload per HTTP framing | Client sends a body larger than the app wants to handle |
| **Size after decoding content coding** | Small gzip decompressing into huge data | Decompression bomb exhausting RAM/CPU |
| **Parsed representation size** | JSON objects/lists, multipart parts | In-memory object count and structure cost far more than raw bytes |
| **Execution and storage cost** | Writing files, generating thumbnails, virus scanning, data imports | CPU, disk, timeouts, quotas, and downstream overload |

### 4.1. `Content-Length` is byte count, not character count

```http
POST /v1/events HTTP/1.1
Host: api.example.test
Content-Type: application/json
Content-Length: 13

{"event":"A"}
```

The ASCII body `{"event":"A"}` is **13 bytes**. With UTF-8 content containing Vietnamese characters, you cannot compute `Content-Length` from displayed character count. When `Content-Encoding: gzip` is used, `Content-Length` (if sent) reflects **the transmitted encoded/compressed content bytes**, not the uncompressed text size.

Let HTTP libraries set `Content-Length` or appropriate framing. An invalid `Content-Length` or one conflicting with other framing causes protocol errors and request smuggling risks. Nor is this header **trustworthy proof** for skipping actual received-byte checks.

### 4.2. What if `Content-Length` is unknown upfront?

HTTP/1.1 allows `Transfer-Encoding: chunked` to frame request content in applicable scenarios. The client sends content in chunks, and the server only knows total size after reading/counting the chunks. `Content-Length` must not appear alongside `Transfer-Encoding` in the same HTTP/1.1 request.

In **HTTP/2 and HTTP/3**, content is sent via **DATA frames** and stream end; HTTP/1.1's `Transfer-Encoding: chunked` is not used. `Content-Length` can still appear per HTTP semantics if appropriate, and must match actual content bytes.

**Therefore, checking `Content-Length` before reading the body is insufficient.** A server enforcing an N-byte cap must count bytes while streaming, abort processing when exceeding the limit, clean up temporary resources, and terminate the connection/stream per protocol rules.

### 4.3. `413 Content Too Large`

When request content exceeds what the server is willing or able to process, a possible response is:

```http
HTTP/1.1 413 Content Too Large
Content-Length: 0

```

The server may reject **early** if `Content-Length` already exceeds the limit, or reject mid-stream during an upload if actual received bytes cross the threshold. Depending on the situation, the server may close the connection to stop the client from continuing to send data. If the limit is temporary, a `413` response may include **`Retry-After`** telling the client when to try again.

Do not confuse `413` with a “JSON schema error”: a request can have valid media type and syntax yet be **too large to process**. Conversely, a small JSON payload expanding into millions of repeated elements after decompression/expansion can breach parser or application limits.

### 4.4. Does `Expect: 100-continue` help large uploads?

In HTTP/1.1, a client can send:

```http
POST /v1/documents HTTP/1.1
Host: api.example.test
Content-Type: application/pdf
Content-Length: 10485760
Expect: 100-continue

```

The idea: the client announces headers upfront and waits briefly. The server can return **`100 Continue`** signaling to proceed with sending the body, or return a **final response** like `413` if rejecting based on headers. This can reduce wasted transmission, though it **does not guarantee** every client/proxy will wait or every server will pre-check; clients may start sending content after a timeout, and intermediaries have their own behaviors.

**`100 Continue` is an interim response, not final success.** Even after receiving the body, the server can still return `400`, `413`, `415`, or a business error.

## 5. Parser and post-decompression payload limits

A small HTTP body does not guarantee cheap processing. Consider compressed payloads or high-complexity formats.

### 5.1. Content coding and “decompression bombs”

```text
Received HTTP content:          300 KiB gzip
Content after decompression:    80 MiB JSON
Internal objects after parse:   may occupy even more RAM
```

These numbers only **illustrate a hypothetical scenario**, not default compression ratios. A `Content-Length <= 1 MiB` check can pass for compressed content, leaving the application to process huge byte volumes after decompression.

Design defense across multiple thresholds:

1. Limit **raw content bytes** accepted by the HTTP server.
2. Limit **post-decompression bytes** before parsing.
3. Limit **expansion ratio** if needed, alongside CPU/time budgets.
4. Limit **JSON depth**, **array element count**, **field count**, **string length**, and expensive structures.
5. Avoid deserializing the entire payload into memory when a **streaming parser** with element limits can be used.

If a client declares `Content-Encoding: gzip` yet sends malformed gzip data, that is a content-decoding error, not an “insufficient stock” error. Specific responses depend on software and contract: `400` or suitable handling; `415 Unsupported Media Type` fits when the server **does not support the declared content coding or media type**.

### 5.2. Multipart: total request limit vs. per-file limit

A `multipart/form-data` request can contain:

```text
multipart/form-data
  ├── part "file1": 4 MiB image
  ├── part "file2": 4 MiB image
  └── part "description": text
     + per-part headers / boundaries / overhead
```

If an app limits **5 MiB per file** yet **6 MiB total request**, two 4 MiB images pass the per-file threshold individually while **the total request exceeds the limit**. Beyond sizes, enforce limits on **part count**, **filename length**, **content types**, storage paths, and user quotas.

Do not mistake `multipart/form-data` for “an unlimited stream” or “permission to upload any file type.” Multipart has strict `boundary` formatting and per-part metadata; the server must still parse syntax safely and handle files securely.

### 5.3. Form fields and JSON collections

A form with 50,000 fields of only a few bytes each can still incur heavy parsing and object-allocation costs. Similarly:

```json
{
  "ids": ["p-1", "p-2", "p-3"]
}
```

APIs need to specify not only **max body bytes** but also **max `ids.length`**, **field count limits**, **nesting depth**, **individual string lengths**, and **operation count**. When exceeding defined business validation limits, `400` or `422 Unprocessable Content` fits per contract; when raw content exceeds processing capacity, `413` is more natural. There is no single status code for every form of “too many elements.”

## 6. Limits and framing in HTTP/1.1, HTTP/2, and HTTP/3

HTTP versions differ in byte representation, **not in the need for resource controls**.

| Aspect | HTTP/1.1 | HTTP/2 | HTTP/3 |
|---|---|---|---|
| Method/target | Request-line and `Host` | `:method`, `:scheme`, `:authority`, `:path` | Pseudo-headers similar to HTTP/2 |
| Headers | Text lines with CRLF | HPACK-encoded header block | QPACK-encoded header block |
| Content | `Content-Length` or appropriate transfer coding | DATA frames on stream | DATA frames on QUIC request stream |
| Field limits | Servers/proxies typically cap request-line and header section | Has mechanism advertising field-list size peer is willing to accept, plus internal limits | Has setting capping field-section size, plus internal limits |
| When limits exceeded | May return status or close TCP connection | May return status or reset stream per policy/protocol | May return status or reset stream on QUIC |

### 6.1. Do not confuse decompressed field section with compressed wire bytes

HTTP/2 uses **HPACK** and HTTP/3 uses **QPACK** to encode field sections. Repeated headers can occupy very few bytes on the wire when compressed, yet **decoded field sizes** and required memory remain large.

In HTTP/2, **`SETTINGS_MAX_HEADER_LIST_SIZE`** advertises the header list size a peer is prepared to accept; in HTTP/3, **`SETTINGS_MAX_FIELD_SECTION_SIZE`** serves that role. These settings/mechanisms do not create a single Internet-wide limit. Beyond advertised thresholds, implementations can enforce internal safety caps; different software and versions react differently to oversized field sections.

**A single HTTP/2/3 frame size limit does not equal a body size limit**. One body can span many DATA frames; limiting request content requires tracking **total content bytes on the stream**.

### 6.2. Protocol-translating gateways

Consider a CDN accepting HTTP/3, an internal proxy speaking HTTP/2, and an app server receiving HTTP/1.1:

```mermaid
sequenceDiagram
    participant C as Browser (HTTP/3)
    participant D as CDN
    participant G as Gateway (HTTP/2)
    participant A as App server (HTTP/1.1)
    C->>D: Request with :path, fields, and content
    Note over D: Check URI and field section
    D->>G: Forward checked request
    Note over G: Enforce limits on forwarded request
    G->>A: Valid request-line, Host, headers, body
    Note over A: Check parser, multipart, and business quota
    A-->>G: HTTP response
    G-->>D: HTTP response
    D-->>C: HTTP response
```

Gateways must preserve **target URI**, field semantics, and consistent content length/framing. Conversion bugs like duplicating `Content-Length`, conflicting `Host`/`:authority`, or applying limits with mismatched parsers can cause request rejections or request smuggling vulnerabilities.

When debugging, record the **HTTP version at each hop**; do not assume that because the client speaks HTTP/3, the backend also receives HTTP/3.

## 7. Setting system thresholds: examine the entire chain, not just Spring Boot

Suppose a system flow is:

```text
Mobile client
  → CDN/WAF
  → Ingress / reverse proxy
  → Spring Boot / embedded web server
  → JSON parser or multipart resolver
  → business service and database/object storage
```

Example **hypothetical API policy**, illustrating how to design limits—**not defaults of any specific vendor**:

| Part | Hypothetical threshold | Meaning |
|---|---|---|
| Request-target | Max 4 KiB encoded bytes | Avoid overly long queries; return `414` when appropriate. |
| Entire request field section | Max 16 KiB per gateway accounting | Cap oversized tokens/cookies and metadata. |
| Single HTTP field | Max 8 KiB | Reduce risk of one field consuming almost the whole quota. |
| HTTP field count | Max 80 | Bound parser cost; counted per gateway rules. |
| Raw JSON content | Max 1 MiB | Block large request bodies. |
| Decompressed JSON | Max 4 MiB | Bound actual data processed by parser. |
| Multipart file | Max 5 MiB/file | Bound each individual file. |
| Total multipart | Max 6 MiB/request | Bound combined files and overhead. |
| `items` array | Max 500 elements | Cap business cost even for small bodies. |

If the CDN allows only a **2 MiB body** while the application advertises 6 MiB multipart uploads, requests over 2 MiB **never reach the application**. Align **the published policy and every layer's configuration**, rather than tweaking one property in the backend.

### 7.1. Do not blindly set every threshold to the exact same number

An effective operational approach:

1. **Define contracts from business needs:** which endpoints take small JSON, which take uploads, and what limits clients should expect.
2. **Identify measurement points:** encoded request-target, decoded header section, raw body bytes, decompressed bytes, part count, element count, and duration.
3. **Map all hops:** client SDK, CDN/WAF, load balancer, ingress, web server, framework, parser, and downstream storage.
4. **Configure intentionally:** ensure hop limits do not accidentally break the contract; if stricter protective limits exist, reflect them in docs/UX.
5. **Test at boundaries:** just below threshold, at threshold, one unit above, and requests without a known `Content-Length`.
6. **Observe errors per hop:** log request ID, status, and triggered limit name where the response actually originates.

Effective limits are usually measured in **bytes** and **resource budgets**, not “Java String characters.” Depending on configuration, storage bytes, wire bytes, and heap object sizes can differ substantially.

## 8. Choosing status codes and identifying rejection points

| Symptom | Usually appropriate HTTP status | Notes |
|---|---|---|
| Target URI or request-target too long | **`414 URI Too Long`** | Can stem from path/query, redirect chains inflating URI, or proxy limits. |
| Request header fields too large | **`431 Request Header Fields Too Large`** | Single large field or total field section; some servers reject differently. |
| Request content too large | **`413 Content Too Large`** | Detectable upfront or while reading/decompressing content. |
| Missing framing required by server | **`411 Length Required`** | Only when server rejects because explicit length is required; not every streaming upload is invalid. |
| Invalid request syntax/framing | **`400 Bad Request`** or protocol error | E.g., wrong `Content-Length`, invalid Host; connection may be closed. |
| Unsupported media type or content coding | **`415 Unsupported Media Type`** | Distinct from body too large. |
| Parseable JSON exceeding business data limits | **`400`** or **`422 Unprocessable Content`** | API must document element/schema limits; no single universal mapping. |
| Too many requests by quota/rate | **`429 Too Many Requests`** | Rate limit governs **frequency**, not merely body size. |
| Server temporarily unable to serve | **`503 Service Unavailable`** | Can stem from infrastructure overload, not necessarily payload size. |

**`413`, `414`, and `431` are three distinct categories.** Clients should not lump all of them into “payload too large,” because remediation differs:

- `414`: shorten path/query, or redesign query mechanics if needed.
- `431`: reduce header count/size; inspect cookies, tokens, and tracing headers.
- `413`: shrink body, compress/change upload strategy if supported, split work per contract, or request higher quota.

### 8.1. Sometimes there is no HTTP response

If a proxy closes the connection before the request-line finishes, TLS handshake fails, an HTTP/2 stream resets, an upload drops mid-way, or the client times out, the client may **receive no status code**. Never guess `413` or `414` for a network failure without evidence. Read logs both near the client and near the application.

### 8.2. Error bodies and machine codes

When an HTTP response is returned, the server can return RFC 9457 Problem Details:

```http
HTTP/1.1 413 Content Too Large
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type": "https://api.example.test/problems/request-too-large",
  "title": "Request content exceeds the upload limit",
  "status": 413,
  "detail": "The maximum accepted upload for this endpoint is 5 MiB.",
  "code": "UPLOAD_LIMIT_EXCEEDED"
}
```

This is a **logical response illustration**; real HTTP/1.1 transmission requires proper framing. `code` is an **API-defined extension member**, not a mandatory RFC 9457 field. Never echo tokens, cookies, internal paths, or the entire offending body in responses. Include a request/correlation ID to aid tracing.

## 9. Consequences for caching, redirects, authentication, and content negotiation

### 9.1. Caching and parameterized URIs

```http
GET /v1/products?page=1 HTTP/1.1
Host: api.example.test

```

```http
GET /v1/products?page=2 HTTP/1.1
Host: api.example.test

```

The two requests have **different target URIs**, so a compliant HTTP cache considers each URI when selecting responses. Packing many criteria into a long query increases URL size and cache-key/log overhead; however, **having a query does not automatically make a response uncacheable**.

When selecting variants by `Accept-Language` or `Accept-Encoding`, responses can use `Vary` appropriately. **Do not move large filters into a GET body just to shorten the URL**: GET bodies have no generally defined HTTP semantics, and caches do not include bodies in cache keys by default.

### 9.2. Redirects can inadvertently inflate URIs

A `Location` header in a redirect response can send a client to a new URI. If an app repeatedly appends query parameters across multiple redirects, later requests can exceed URI limits and hit `414`. Always inspect the redirect chain and final actual URI, not only the initial URL typed by the user.

For requests with bodies, `307`/`308` redirects require preserving the method semantically; clients must be able to replay the body and consider upload cost. Do not automatically retry a large POST upload across unexpected redirects or unverified destinations, and do not forward credentials across origins carelessly.

### 9.3. Tokens/cookies and header size

`Authorization` carries credentials, while `Cookie` can hold session state. Inflating token size or storing full user profiles inside cookies can push requests over **header** limits, not body limits. If `Content-Length: 0` still triggers `431`, inspect the header section.

Conversely, **do not shrink headers by moving tokens into the query**: URLs leak into logs, browser history, and shared links. Trim token/cookie payloads under security policy rather than misusing data locations.

### 9.4. Content negotiation adds headers, not body size

`Accept`, `Accept-Language`, and `Accept-Encoding` are normally small; if a client sends huge lists, they still count toward **header** limits. `Content-Type` describes the **request body's** media type, not its size. `Accept` describes the desired response and does not change `Content-Length`.

## 10. Spring Boot: configuring and handling upload limits

In Java/Spring Boot, applications can configure some thresholds at the web server and multipart parser levels. Example **illustrative policy** in `application.yml` for a Spring Boot 3 application:

```yaml
server:
  max-http-request-header-size: 16KB

spring:
  servlet:
    multipart:
      max-file-size: 5MB
      max-request-size: 6MB
```

**Important note:** these properties depend on **the exact Spring Boot version and embedded server** in use. `server.max-http-request-header-size` limits request headers in web servers supporting that setting; `spring.servlet.multipart.max-file-size` and `max-request-size` apply only to **multipart** handling. They **do not automatically cap all JSON bodies**, do not adjust CDNs/reverse proxies, and do not cap element counts after JSON parsing. Byte/kilobyte/megabyte units follow Spring's `DataSize` syntax; verify actual behavior with boundary tests.

### 10.1. Handling oversized multipart uploads

Example mapping an upload exception to HTTP `413` in Spring MVC:

```java
import java.net.URI;
import org.springframework.http.HttpStatus;
import org.springframework.http.ProblemDetail;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.ExceptionHandler;
import org.springframework.web.bind.annotation.RestControllerAdvice;
import org.springframework.web.multipart.MaxUploadSizeExceededException;

@RestControllerAdvice
class UploadErrorHandler {
    @ExceptionHandler(MaxUploadSizeExceededException.class)
    ResponseEntity<ProblemDetail> uploadTooLarge(
            MaxUploadSizeExceededException ex) {
        ProblemDetail detail =
                ProblemDetail.forStatus(HttpStatus.PAYLOAD_TOO_LARGE);
        detail.setType(URI.create(
                "https://api.example.test/problems/upload-too-large"));
        detail.setTitle("Upload limit exceeded");
        detail.setDetail("Choose a smaller file.");
        detail.setProperty("code", "UPLOAD_LIMIT_EXCEEDED");
        return ResponseEntity
                .status(HttpStatus.PAYLOAD_TOO_LARGE)
                .body(detail);
    }
}
```

The enum name `PAYLOAD_TOO_LARGE` in the Java API reflects the historical name of status 413; under RFC 9110, the current standard name is **Content Too Large**. `MaxUploadSizeExceededException` is only **one failure path** when Spring's multipart parser detects an overflow; requests can also be blocked at the connector, reverse proxy, or CDN before ever reaching this advice.

### 10.2. JSON APIs need dedicated limits

Do not rely on multipart settings to block oversized JSON POSTs. A JSON API should:

- Enforce request content limits at **the gateway/web server**, even without `Content-Length`.
- Enforce byte limits while **streaming/reading request content**, before allocating huge objects on the heap.
- Enforce parser limits (depth, string length, element count) and schema limits (e.g., max 500 `items`).
- Handle threshold breaches cleanly without buffering the whole body in RAM just to build an error message.
- Test behavior when proxies reject requests before the controller runs.

A streaming byte-guard pattern in Java (illustrated with a validly obtained `InputStream`):

```java
long maxBytes = 1024L * 1024L; // 1 MiB, illustrative only
long total = 0;
byte[] buffer = new byte[8192];
int n;

while ((n = inputStream.read(buffer)) != -1) {
    if (n > maxBytes - total) {
        throw new RequestContentTooLargeException();
    }
    total += n;
    // Write each chunk to bounded storage or a streaming parser.
    // Avoid accumulating huge content in an unbounded ByteArrayOutputStream.
}
```

`inputStream` and `RequestContentTooLargeException` are hypothetical application-provided elements; this **is not a complete controller**. Properly release resources, delete temporary files on error, and handle stream closure. If data is decompressed **before** reaching this loop, enforce limits on both compressed content and the decompressed stream at appropriate layers.

### 10.3. Verifying effective configuration across layers

If Spring Boot allows 6 MB multipart uploads while ingress allows only 2 MB, the controller will never see a 4 MB upload. Document API limits **from the client's perspective**, then synchronize CDN/WAF, ingress, web server, and application configurations so the contract holds everywhere.

For header counts, request-targets, and JSON bodies, property names depend on **the HTTP server, container, Spring version, and intermediaries**; never copy an untested property name assuming it applies to every deployment.

## 11. Practice and observation with `curl`

The commands below apply strictly to a test API you control at `http://localhost:8080`. Do not send huge traffic to production environments; load and limit tests must run in authorized test environments with clear quotas.

### 11.1. Observing encoded URIs and queries

```bash
curl --http1.1 -i -v --get \
  --data-urlencode 'q=C++ & Java' \
  --data-urlencode 'page=2' \
  'http://localhost:8080/v1/search'
```

`--get` combined with `--data-urlencode` puts data into the query instead of creating a JSON body. Read the request-line in the verbose trace and inspect the encoded URI. Grow query length modestly on a test server to locate where `414` triggers; you do not need to send megabytes of strings.

### 11.2. Observing JSON bodies and framing

```bash
curl --http1.1 -i -v \
  -H 'Content-Type: application/json' \
  --data-binary '{"event":"A"}' \
  'http://localhost:8080/v1/events'
```

`curl` typically picks `POST` with `--data-binary` and adds appropriate framing. For this ASCII body, the payload is 13 bytes. If the test server has a smaller limit, the response may be `413`; if the parser or route differs, another status may appear.

### 11.3. Multipart uploads

```bash
curl --http1.1 -i -v \
  -F 'description=Monthly report' \
  -F 'file=@./report.pdf;type=application/pdf' \
  'http://localhost:8080/v1/documents'
```

`./report.pdf` is a **hypothetical** local test file. `curl -F` generates `multipart/form-data` with boundaries; total request size **exceeds file size** because of per-part metadata and boundaries. Observe the difference between **per-file** and **total-request** limits.

### 11.4. Testing `Expect: 100-continue` on a test server

```bash
curl --http1.1 -i -v \
  -H 'Expect: 100-continue' \
  -H 'Content-Type: application/octet-stream' \
  --data-binary @./payload.bin \
  'http://localhost:8080/v1/documents/raw'
```

`./payload.bin` is a hypothetical file prepared by the practitioner. You may observe `100 Continue` or a final response such as `413` if the server rejects early. Remember that clients, proxies, and servers behave differently; never extrapolate a single local run into a universal guarantee for all of HTTP.

### 11.5. `431` errors and cookies

You do not need to send a massive token to test header inspection. In a test environment, use a small dummy `Cookie` to observe outgoing headers:

```bash
curl --http1.1 -i -v \
  -H 'Cookie: demo=abc123' \
  'http://localhost:8080/v1/me'
```

Compare total request fields on the client against gateway logs, then test configured thresholds using synthetic data and dedicated limit-testing tools. **Never put real tokens or cookies in shared traces.**

## 12. Multi-hop debugging scenario

Suppose a client gets **`413 Content Too Large`** for a 4 MiB file, even though API docs state 5 MiB per file.

An orderly investigation:

1. **Confirm request shape:** `multipart/form-data` part count, file size, extra metadata, and boundaries.
2. **Read response and origin source:** whether status/headers/body came from CDN, ingress, servlet container, or application; check request/correlation IDs if available.
3. **Compare thresholds:** per-file limit, total multipart limit, raw body limit, and user quota.
4. **Check upload trace:** did the application receive the request? If not, inspect proxy/gateway logs first.
5. **Check compression/framing layer:** whether `Content-Encoding` was present, `Content-Length` vs. streaming, and timeouts.
6. **Fix at the right layer:** if ingress allows 2 MiB while the API allows 5 MiB, align configuration/policy; if total multipart exceeds threshold, shrink files or adjust upload design.

| Symptom | First clues to inspect | Do not jump to conclusions |
|---|---|---|
| Long GET query returns `414` | Encoded request-target, redirect chain, CDN/ingress limits | “HTTP only allows 2,048-character URLs.” |
| Bodyless request still returns `431` | Cookies, bearer token, tracing headers, total field section | “The JSON body is too big.” |
| 4 MiB upload returns `413` despite 5 MiB file limit | Total multipart, proxy body limit, decoded size | “Increasing Spring's max-file-size is enough.” |
| Tiny JSON causes app OOM | Nesting depth/object count, decompression, parser settings | “Checking Content-Length is all we need.” |
| Client times out mid-upload | Bandwidth, timeouts, streaming upload, and upstream | “The server must have returned 413.” |
| Works in browser but fails in one SDK | URL encoding, SDK limits, different proxies | “The server treats every client identically.” |
| HTTP/2 stream resets with no status | HTTP/2/H3 limits, decoded fields, stream/connection errors | “The application returned 500.” |
| Body within size limit still gets `415` | `Content-Type`/`Content-Encoding`, supported parsers | “413 and 415 are the same issue.” |

### 12.1. Logging enough to see which limit was exceeded

Example **application-defined structured log**:

```text
requestId=req-812
method=POST
target=/v1/documents
responseStatus=413
rejectionLayer=ingress
limitName=request_body_max_bytes
observedBytes=4194304
configuredLimitBytes=2097152
```

These fields are not standard HTTP fields. Log only **necessary metadata** and measured counts; avoid logging full URLs containing secrets, tokens, cookies, file content, or personal data. If a gateway rejects the request before the application creates a request ID, use the gateway-issued ID and match it against client-supplied info.

## 13. Scenario exercises and answers

### Exercise 1 — Is there a universal HTTP max URL?

A colleague claims: “HTTP/2 allows URLs up to 8,192 characters; every server must accept that exact threshold.” Is this claim accurate?

**Answer:** No. HTTP does not define a universal hard numeric cap for URLs. Limits depend on clients, intermediaries, servers, and how lengths are measured; HTTP/2 uses `:path`/pseudo-headers rather than an HTTP/1.1 text request-line, yet remains subject to implementation limits.

### Exercise 2 — Choosing among `413`, `414`, and `431`

Three cases: A has a huge query; B has a massive bearer token; C has an oversized PDF body. Which status codes typically fit?

**Answer:** A: **`414 URI Too Long`**; B: **`431 Request Header Fields Too Large`**; C: **`413 Content Too Large`**. These are typical statuses, without guaranteeing every layer responds identically.

### Exercise 3 — Field count vs. byte count

A server permits at most 80 fields and a 16 KiB header section. A request has 10 fields totaling 20 KiB. Does it exceed a limit?

**Answer:** It can exceed **the total header size limit**, even with only 10 fields. The two limits are independent. If rejected for oversized headers, `431` typically applies.

### Exercise 4 — File size vs. multipart size

A server allows up to 5 MiB per file, yet 6 MiB for the entire multipart request. A client sends two 4 MiB files. Will it be accepted?

**Answer:** No, because total file size is already 8 MiB plus multipart overhead, exceeding the 6 MiB total request cap. Each individual file being under 5 MiB is not enough.

### Exercise 5 — Is checking `Content-Length` alone sufficient?

An API reads `Content-Length` and checks `<= 1 MiB`. A streaming client omits this header. Can it exceed the quota?

**Answer:** Yes. The server must **count actual received bytes** while streaming and abort at the threshold; omitting `Content-Length` does not make content small or safe. A server may enforce a separate policy requiring explicit length and returning `411`, yet that is not a general substitute for content-size enforcement.

### Exercise 6 — Compressed bodies

A client sends 300 KiB of gzip that decompresses to 80 MiB. Does a 1 MiB raw body limit prevent the parser from consuming 80 MiB?

**Answer:** No. Small compressed payloads can expand hugely; you must also cap **decompressed bytes**, element counts, nesting depth, and CPU/memory costs.

### Exercise 7 — Does HTTP/2 eliminate header limits?

A client uses HTTP/2 where the HPACK-compressed header block is only a few hundred bytes, yet decodes into a 50 KiB field section. Can it be rejected?

**Answer:** Yes. Limits apply to **the field list/section as measured by the receiver**, not only compressed wire bytes. HTTP/2 provides a mechanism to advertise field-list limits, yet does not eliminate internal caps.

### Exercise 8 — Upload blocked before the controller

Spring Boot allows up to 6 MB multipart, while ingress allows only a 2 MB body. A client uploads 4 MB and no controller logs appear. What should you do?

**Answer:** Investigate the **ingress/proxy** first, since it can return `413` without forwarding the request to Spring. Then align thresholds with the API contract; changing the controller will not affect requests that never reach it.

### Exercise 9 — Too many search parameters

A client sends 50,000 product IDs in the query to filter orders, hitting `414`. Should all IDs be placed in a GET body to shorten the URI?

**Answer:** No. GET request content has no generally defined HTTP semantics and risks incompatibility with caches and proxies. Consider **`POST /search`** accepting JSON, or creating a dedicated query resource; also cap the number of IDs, since moving data to the body does not eliminate processing cost.

### Exercise 10 — `Expect: 100-continue`

A client sends `Expect: 100-continue` and receives `100 Continue`. Does that mean the upload is guaranteed to succeed?

**Answer:** No. `100 Continue` is only an **interim response** to proceed with transmitting request content; the final response can still be `413`, `415`, `422`, or another error. Clients and proxies may also have different wait/send policies.

### Exercise 11 — Unicode and byte counts

A client puts a string with Vietnamese diacritics in a query and counts characters before encoding. Why cannot that count directly predict request-target limits?

**Answer:** URIs can use **UTF-8 percent-encoding**, where each byte becomes three ASCII characters `%HH`. Thus the encoded request-target byte count can be much larger than the input Unicode character count. Always measure the actual transmitted request-target.

### Exercise 12 — Diagnosing when there is no status

A client sends a large upload and gets a connection reset with no HTTP response. Can we be sure the server returned `413`?

**Answer:** No. It could be a proxy closing the connection, a timeout, a framing error, a stream error, or a resource limit. Inspect multi-hop logs and connection errors to find where rejection occurred; **never invent a status code** when the client received none.

## 14. Pre-deployment API checklist

| Question | Desired outcome |
|---|---|
| Is where request-target limits are measured clear? | URI portion, byte units, encoding, and enforcing hop are documented. |
| Are header count, single-field size, and total field section distinguished? | Yes; cookies/tokens/tracing and HTTP-version rules are controlled. |
| Do JSON and multipart have dedicated policies? | Raw byte caps, total multipart, per-file, part count, schema/array depth are set. |
| Are post-decompression sizes verified? | Yes; never rely solely on `Content-Length` or gzip size. |
| Is streaming handled safely? | Bytes counted, aborted on quota breach, temp resources cleaned, timeouts controlled. |
| Are settings aligned across client–CDN–ingress–app? | Published contract is accepted by every hop involved. |
| Are HTTP/1.1 and HTTP/2/3 handled accurately? | Frame/header compression not confused with content size; framing consistent through gateways. |
| Do error statuses reflect the breached limit? | `414`/`431`/`413` or other error matching the true cause. |
| Can clients recover without infinite retries? | Stable error codes, published limits, guidance for proper upload/query patterns. |
| Are boundaries tested and rejection sources observable? | Below/at/above threshold tests, real measurements, correlation IDs across hops. |
| Is sensitive data protected during debugging? | Tokens/cookies/bodies redacted; logs access-controlled with proper retention. |

## Key Takeaways

**There is no single universal limit for URL length, HTTP header count, or HTTP request body size.** Effective limits are set by clients, intermediaries, HTTP servers, frameworks, parsers, and business policies. When diagnosing errors, pinpoint **which part exceeded a limit**, **how it is measured**, **which hop rejected it**, and **which HTTP version/framing** was used.

**`414 URI Too Long`** concerns the target URI, **`431 Request Header Fields Too Large`** concerns header fields, and **`413 Content Too Large`** concerns request content. Beyond raw bytes, always account for **decompressed size, element count, nesting depth, multipart overhead, CPU, RAM, timeouts, and quotas**. A reliable API requires an explicit capacity contract, synchronized limits across hops, and verification with realistic requests.

**Authoritative references:** RFC 9110 (*HTTP Semantics*: statuses 413, 414, 431; request content and fields); RFC 9112 (*HTTP/1.1*: message syntax, framing, request-target); RFC 9113 (*HTTP/2*: field sections, framing, settings); RFC 9114 (*HTTP/3*: field sections, QUIC streams); RFC 9111 (*HTTP Caching*); RFC 3986 (*URI Generic Syntax*); RFC 9457 (*Problem Details for HTTP APIs*); and RFC 7578 (*multipart/form-data*). For specific settings, always consult documentation for **the exact versions** of Spring Boot, servlet containers, CDNs, and reverse proxies in your deployment.
