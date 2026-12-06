# HTTP Fields (Header Fields): Names, Values, and Scope of Use

In an HTTP exchange, the URL identifies the resource, the method indicates the action the client wants to perform, and the status code indicates the processing result. **HTTP header fields** carry additional information so both sides understand and process the message with the right semantics: which formats the client accepts, what type of content is being sent, whether the result can be stored in a cache, how authentication is needed, or what address the response points to.

This lesson belongs to the **HTTP Headers** chapter of the **INTEGRATION_HTTP_REQUEST_RESPONSE_FUNDAMENTALS** module. The goal is to read and write **field names, field values, and field scopes** accurately across the entire request–response journey. After this lesson, you will be able to:

- Distinguish the message start-line, header section, body/content, and trailers.
- Read the syntax of a field; understand naming rules, whitespace, and the difference between names and values.
- Distinguish fields used in requests, responses, fields describing resource representations, and fields that only take effect on a single intermediary connection.
- Explain common fields used in content negotiation, caching, redirection, authentication, and transport.
- Recognize common mistakes that cause incorrect behavior or security risks when handling headers.

## 1. Where Are Headers Located in an HTTP Message?

The following **HTTP/1.1** exchange example uses ASCII content to make size checks easy:

~~~http
GET /health HTTP/1.1
Host: api.example
Accept: application/json
Accept-Language: vi

HTTP/1.1 200 OK
Content-Type: application/json
Content-Length: 11
Cache-Control: no-store

{"ok":true}
~~~

Here there are **two separate messages**, not one continuous message: the top part is the request sent by the client, and the bottom part is the response returned by the server. In each HTTP/1.1 message:

1. **Start-line**: request line (`GET /health HTTP/1.1`) or status line (`HTTP/1.1 200 OK`).
2. **Field section (header section)**: lines of `Field-Name: field-value`, for example `Accept: application/json`.
3. **Blank line**: marks the end of the header section. On the HTTP/1.1 wire, lines are delimited by CRLF (`\r\n`), so the boundary is often represented as `\r\n\r\n`.
4. **Content/body**, if the message has content. For the response above, `{"ok":true}` is 11 ASCII bytes long, matching `Content-Length: 11`.

Common terms are *HTTP header* or *header field*. Strictly speaking, a **header** is a section of the message, while a **field** is a name–value item inside that section. In programming, the term “header” is often used interchangeably with “header field”.

> **Scope of the example:** HTTP/2 and HTTP/3 still have *HTTP fields* semantically, but they are transmitted inside frames and compressed using each protocol version's own mechanism. Do not look for CRLF line-delimiter sequences identical to the HTTP/1.1 example inside HTTP/2 or HTTP/3 packets.

## 2. Structure of a Field: Name and Value

A field in HTTP/1.1 representation typically has the form:

~~~text
field-name ":" OWS field-value OWS
~~~

Where `OWS` is *optional whitespace* (SP or HTAB). For example:

~~~http
Content-Type: application/json; charset=utf-8
Cache-Control: private, max-age=120
ETag: "product-42-v7"
~~~

| Component | Role | Example |
|---|---|---|
| **Field name** | Identifies the field and determines how the value is interpreted | `Content-Type`, `ETag` |
| **Delimiter** | A single colon `:` after the name | `Content-Type:` |
| **Field value** | Data of the field following the syntax defined by **that specific field** | `application/json; charset=utf-8` |
| **Optional whitespace** | May appear after `:`; when parsing, OWS at both ends of the value is usually stripped | `Host: api.example` |

### 2.1. Rules for Field Names

- A field name contains no spaces or colons and must satisfy the HTTP **token** syntax. Names use ASCII characters allowed in tokens; letters, digits, and hyphens are the most common characters.
- **Names are case-insensitive**: `content-type`, `Content-Type`, and `CONTENT-TYPE` are the same field name. You should keep a consistent casing when displaying them in documentation or logs.
- Do not put whitespace before the colon: `Host : api.example` is invalid HTTP/1.1 syntax.
- In **HTTP/2 and HTTP/3**, field names are transmitted in **lowercase**. Uppercase names in the field block of these two protocols constitute a protocol error.
- Application-defined extension names may exist, but they only have meaning if the parties agree on their semantics. Giving a name a “standard-looking” form does not automatically make that field a standard field.

For example, `Content-Type` and `content-type` are the same field name; `Content-Type` and `Content-Encoding` are two different field names because they convey different information.

### 2.2. Rules for Field Values

**There is no single value syntax shared by all fields.** Each field is defined individually. Therefore, reading a value must start from the *field name*:

| Field | Example Value | Correct Interpretation |
|---|---|---|
| `Content-Type` | `application/json; charset=utf-8` | Media type and parameters describing the representation |
| `Accept` | `application/json, text/plain;q=0.5` | Media types the client accepts; `q` expresses preference level |
| `Cache-Control` | `private, max-age=120` | Set of cache directives, which may have parameters |
| `ETag` | `"product-v7"` | Entity tag used as a validator, not an HTTP version number |
| `Authorization` | `Bearer REDACTED_TOKEN` | Authentication scheme and credentials; secret values must be protected |
| `Date` | `Sun, 29 Nov 2026 09:00:00 GMT` | Timestamp in HTTP-date format |

Some values are comma-separated lists, some are structured strings, some have their own syntax, and some fields allow empty values. **Do not assume** that values follow the same case-sensitivity rule: for example, the media type in `Content-Type` is compared case-insensitively, whereas the secret token string in `Authorization` must be preserved exactly.

Do not insert line breaks into header values. The legacy line-folding approach (*obs-fold*) is obsolete; for new messages, fields must be sent on a single logical line, and user-supplied values must be sanitized to prevent injecting CR/LF characters into headers.

### 2.3. The Same Field Name Appearing Multiple Times

A header section may contain multiple lines with the same name, but **how they are combined or interpreted depends on each field's definition**:

~~~http
Accept: application/json
Accept: text/plain
~~~

For a field with list syntax like `Accept`, the recipient can process this as equivalent to the list `application/json, text/plain` when combining follows the field's rules. Value order sometimes carries meaning and must not be reordered arbitrarily.

By contrast, **`Set-Cookie` is an important exception**: each line sets one cookie, and `Set-Cookie` lines must not be folded with commas like a normal list:

~~~http
Set-Cookie: session=abc; Secure; HttpOnly; Path=/
Set-Cookie: theme=dark; Path=/
~~~

Another example requiring strict validation is `Content-Length`. Multiple conflicting length values can cause parties to interpret message boundaries differently; do not “pick an arbitrary value”. Libraries/servers must apply proper syntax validation and message framing rules.

## 3. Scope of Use: What Does a Field Apply To?

“Scope” should be understood through **three independent questions**:

1. Does the field appear in a **request**, a **response**, or can it be in both?
2. Does the field describe the **message**, a **representation of the resource**, or processing rules such as caching/authentication?
3. Is the field intended for the **final destination** or does it only take effect on a **single connection hop**?

You cannot deduce all three answers from the field name alone.

### 3.1. Request, Response, and Both

| Group | Common Fields | Typical Meaning |
|---|---|---|
| **Request** | `Host` (HTTP/1.1), `Accept`, `Accept-Language`, `Authorization`, `If-None-Match`, `User-Agent` | Identifies target, client capabilities, authentication credentials, request conditions |
| **Response** | `Location`, `Server`, `ETag`, `WWW-Authenticate`, `Vary`, `Set-Cookie` | Location, response metadata, validator, authentication challenge, variant selection conditions, cookie |
| **Can appear in both** | `Content-Type`, `Content-Encoding`, `Content-Length`, `Cache-Control`, `Date` (context-dependent) | Describes content or rules applied to the corresponding message |

“Common” does not mean all fields are mandatory. For instance, `User-Agent` is optional; `Host` is a required field in a valid HTTP/1.1 request. Some fields only have meaning with the appropriate status, method, or situation: `Location` typically appears with redirects or `201 Created`; `WWW-Authenticate` is especially important in `401 Unauthorized`.

**Request headers and response headers are not two separate syntax sets.** The same `Content-Type` name describes the content *the client is sending* when in a request, and the content *the server is returning* when in a response.

~~~http
POST /users HTTP/1.1
Host: api.example
Content-Type: application/json
Content-Length: 13

{"name":"An"}
~~~

In this request, `Content-Type` describes the JSON of the request body; `Content-Length: 13` matches the 13 ASCII bytes in `{"name":"An"}`. If the server returns HTML, the **response** `Content-Type` can be `text/html` — it describes a different message.

### 3.2. Representation Metadata Differs from Actual Content Present in the Body

Fields such as `Content-Type`, `Content-Language`, and `Content-Encoding` indicate characteristics of the selected **representation**. You should not infer that seeing these fields guarantees the response has a body.

For example, a response to a `HEAD` request may contain metadata similar to the corresponding `GET` response, but **sends no response body**. A `304 Not Modified` response also contains no message content, even though it may carry `ETag`, `Cache-Control`, and other metadata useful for caching.

`Content-Length` usually indicates the length of content transmitted in the message (measured in bytes) when content is present, yet there are special rules for `HEAD`, `304`, and certain response types. Do not use `Content-Length` alone to conclude that a body must exist.

### 3.3. End-to-End and Hop-by-Hop

Along the path `client → proxy/gateway → server`, not every field is meant to travel all the way through.

**End-to-end fields** carry semantics that the destination or appropriate processing components need to see, such as `Accept`, `Authorization`, `Content-Type`, and `Cache-Control`. Intermediaries may process or transform them as permitted, but must not assume those fields apply only to the nearest connection.

**Hop-by-hop fields** control the current connection. In HTTP/1.1, `Connection` announces field names dedicated to this connection; an intermediary must remove `Connection` and the fields it lists before forwarding:

~~~http
GET /items HTTP/1.1
Host: shop.example
Connection: keep-alive, X-Hop-Debug
X-Hop-Debug: proxy-local-only
Accept: application/json
~~~

The proxy must not forward `Connection` or `X-Hop-Debug` to the next hop as if they were end-to-end. `Accept` still carries the client's content negotiation preference. HTTP/1.1 connection/forwarding fields such as `Connection`, `Keep-Alive`, `Transfer-Encoding`, `TE`, or `Upgrade` must be handled according to protocol and intermediary rules.

In **HTTP/2 and HTTP/3**, HTTP/1.1 connection-specific fields like `Connection` and `Transfer-Encoding` are forbidden in field blocks. `TE` has a limited exception: it may only appear in an HTTP/2 or HTTP/3 **request** with the value `trailers`; no other `TE` values are allowed. When translating between protocol versions, a gateway must reconstruct framing according to the target version.

## 4. Headers and Trailers: Same Field Format, Different Timing

In addition to header fields at the start of a message, HTTP supports **trailer fields** appearing **after the content** in transport mechanisms that permit them.

~~~text
Start-line
Header fields
<blank line>
Content
Trailer fields (if supported by the transport mechanism)
~~~

In HTTP/1.1, trailers typically accompany `Transfer-Encoding: chunked` framing; in HTTP/2 they can appear in a trailing HEADERS frame. The `Trailer` field may declare in advance certain fields expected at the end of the message in appropriate situations.

Trailers are useful for data that can only be computed after sending the content, such as an integrity check value. However, **not every field belongs in a trailer**: fields needed immediately for routing, determining content boundaries, authentication, request control, or deciding how to process the message cannot arbitrarily be moved to the end. Nor is the recipient required to use trailers if the application or intermediary does not support them.

## 5. Key Field Groups Along the Client–Server Journey

### 5.1. Request Target and Desired Client Formats

~~~http
GET /articles/7 HTTP/1.1
Host: content.example
Accept: application/json
Accept-Language: vi, en;q=0.7
Accept-Encoding: gzip, br
~~~

- `Host` identifies the target authority of the HTTP/1.1 request; especially necessary when a server hosts multiple domains.
- `Accept` describes the media types the client prefers to receive. It does **not** declare the format of the request body.
- `Accept-Language` expresses language preferences; `q=0.7` is a preference weight in the range from 0 to 1.
- `Accept-Encoding` lists content codings such as `gzip` or `br` that the client accepts for the response.

The server might return:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json; charset=utf-8
Content-Language: vi
Content-Encoding: gzip
Vary: Accept-Language, Accept-Encoding
~~~

Here `Content-Type` states the **selected** media type, `Content-Language` is the language of the representation, and `Content-Encoding: gzip` indicates the content is encoded with gzip. This is an **example of the response header section**, not yet a complete HTTP/1.1 message: to actually transmit content, the server must also frame it properly and send the compressed bytes.

`Vary` tells caches that the values of the listed request fields affected the selection of the representation. If `Vary: Accept-Language` is omitted, a cache might return the Vietnamese version to a client that requested a different language version.

**Distinction to remember:** `Accept` is the recipient's request/preference; `Content-Type` is the representation type the sender is providing. `Accept-Encoding` states the codings the client accepts; `Content-Encoding` describes how the content is encoded. A response that does not match all `Accept` values may result in `406 Not Acceptable`, depending on how the server handles content negotiation.

### 5.2. Authentication and Sessions

~~~http
GET /profile HTTP/1.1
Host: api.example
Authorization: Bearer REDACTED_TOKEN
Cookie: session=REDACTED
~~~

`Authorization` carries credentials to authenticate the request with the target server. `Cookie` carries matching cookies sent by the client; `Set-Cookie` is a response field used to instruct the client to store/update a cookie according to cookie policy and scope.

If the server requires authentication credentials, the response may be:

~~~http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="profile"
Content-Length: 0
~~~

`WWW-Authenticate` indicates the authentication challenge/mechanism the client can use. `401` differs from `403 Forbidden`: a request that already has credentials can still be denied access, and the server does not necessarily use `401` if the issue is authorization permissions.

The values of `Authorization`, `Cookie`, and `Set-Cookie` may contain secrets or session data. When inspecting traffic/logs, sensitive values must be redacted; do not include them in public examples.

### 5.3. Caching and Conditional Requests

The first time the client fetches the resource:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: public, max-age=120
ETag: "article-7-v3"
Vary: Accept-Language
~~~

- `Cache-Control` directs how caches are allowed to store and reuse the response. `max-age=120` indicates a maximum freshness lifetime of 120 seconds under the cache age model, not a command to “keep TCP open for 120 seconds”.
- `public` indicates that the response may be stored in a shared cache when other conditions are met.
- `ETag` is the validator of the representation, useful for confirming whether a stored copy is still valid.
- `Vary` requires caches to consider the corresponding request fields when selecting a stored response.

Later, the client or cache can revalidate:

~~~http
GET /articles/7 HTTP/1.1
Host: content.example
Accept-Language: vi
If-None-Match: "article-7-v3"

HTTP/1.1 304 Not Modified
ETag: "article-7-v3"
Cache-Control: public, max-age=120
Vary: Accept-Language
~~~

If the `If-None-Match` condition evaluates as matching according to the method's semantics, the server may return `304 Not Modified`; this response **contains no body**. The cache updates valid metadata on the stored entry and can then reuse the stored content. The example pairs two messages for illustration; they are transmitted in opposite directions.

Do not confuse two directives:

- `Cache-Control: no-cache` **does not mean storing is forbidden**. A cache may store it, but must revalidate successfully with the origin according to applicable rules before reusing it.
- `Cache-Control: no-store` instructs caches not to store the message according to the semantics of this directive.

### 5.4. Redirects, Resource Creation, and Retries

~~~http
HTTP/1.1 302 Found
Location: /new-path
Content-Length: 0
~~~

With a redirect response, `Location` provides the target for the client to consider accessing next. The value can be a relative or absolute URI reference according to response semantics. `Location` can also appear in `201 Created` to point to the newly created resource; therefore **you cannot conclude that seeing `Location` always means a redirect** without reading the status.

`Retry-After` may accompany situations such as `503 Service Unavailable` or `429 Too Many Requests` to suggest when to send the request again; its value can be a number of delay seconds or an HTTP-date. The client must still consider retry limits, operation idempotency, and application policy.

### 5.5. Content Framing Differs from Content Coding

In HTTP/1.1, message boundaries can be determined by `Content-Length` or `Transfer-Encoding: chunked`, depending on the case. This is a matter of **message framing/transport**.

By contrast, `Content-Encoding: gzip` describes the encoding applied to the **content representation**. Compressed content can still be framed using `Content-Length` measured in encoded bytes. Do not equate `Transfer-Encoding` with `Content-Encoding`, and do not send `Transfer-Encoding: chunked` in HTTP/2 or HTTP/3.

## 6. What Changes in HTTP/2 and HTTP/3?

| Aspect | HTTP/1.1 | HTTP/2 and HTTP/3 |
|---|---|---|
| Wire representation | Text lines for start-line/header; separated by CRLF | Field block inside frames, using the version's header compression mechanism |
| Field names | Compared case-insensitively; often displayed as `Content-Type` | Transmitted in lowercase, e.g. `content-type` |
| Target/method/status | Request line and status line | Uses **pseudo-headers** such as `:method`, `:scheme`, `:authority`, `:path`, and `:status` depending on direction |
| Connection-specific fields | Has `Connection` and related HTTP/1.1 rules | Forbids `Connection` and HTTP/1.1 connection-only fields |
| Content delimitation | Content length, chunked, or other framing rules | Frames and stream state; does not use chunked transfer coding |

Names starting with a colon such as `:method` and `:status` are HTTP/2/HTTP/3 **pseudo-headers**, not ordinary HTTP field names that you can invent freely. They appear at the position and in the order specified by the protocol, before regular fields. In HTTP/1.1, do not add a `:status: 200` line to headers.

Example of a *logical field block illustration* for an HTTP/2 request; these are **not raw packet bytes**:

~~~text
:method: GET
:scheme: https
:authority: api.example
:path: /health
accept: application/json
~~~

HTTP fields retain their general meaning across versions (for example, `accept` still concerns content negotiation), but **framing rules and connection-specific fields differ**. When debugging HTTP/2/HTTP/3 via developer tools or libraries, read them at the logical field level rather than guessing from HTTP/1.1 line formatting.

## 7. Practical Workflow for Reading Headers When Debugging

Suppose an API returns the wrong language, redirects unexpectedly, or is cached incorrectly. You can follow these steps:

1. **Identify direction and context**: is this a request or a response? What are the method, target URI, and status code?
2. **Identify boundaries**: where is the start-line or pseudo-headers, where are header fields, where is content, and are there trailers?
3. **Read each field by its own definition**: names are case-insensitive, but values must be interpreted per field. Do not treat every comma as the same kind of list.
4. **Distinguish “desired” from “actual”**: `Accept`, `Accept-Language`, and `Accept-Encoding` express client preferences; `Content-Type`, `Content-Language`, and `Content-Encoding` describe the representation selected/sent.
5. **Check scope**: is the field relevant to this request/response? Was it stripped by a proxy because it is hop-by-hop? Must a cache evaluate `Vary` and cache directives?
6. **Cross-check with the body and client behavior**: do content length/coding match; does a redirect have `Location`; is `304` properly treated as “empty body”; are credentials redacted from logs?

Quick analysis example:

~~~http
GET /guide HTTP/1.1
Host: docs.example
Accept: application/json
Accept-Language: vi

HTTP/1.1 200 OK
Content-Type: text/html; charset=utf-8
Vary: Accept-Language
~~~

**Observation:** the request expresses a preference for JSON, while the response declares HTML. This is a sign to check the server's representation selection logic or actual route. You cannot definitively conclude a protocol violation from these two fields alone because content negotiation handling depends on server logic; to assess whether the response is complete, you also need to inspect actual framing and content.

## 8. Common Mistakes and How to Fix Them

| Mistake | Possible Consequence | Resolution |
|---|---|---|
| Confusing `Accept` with `Content-Type` | Server receives/reads wrong body format or returns unexpected client format | Use `Content-Type` for content being sent; `Accept` for desired response |
| Comparing field names case-sensitively | Missing `content-type` when searching only for `Content-Type` | Normalize names in lookup logic |
| Blindly joining all duplicate headers with commas | Breaks `Set-Cookie` or loses meaningful order | Use a parser following each field's definition |
| Trusting conflicting `Content-Length` or invalid coexistence with `Transfer-Encoding` | Two processing layers may interpret request boundaries differently, causing errors or request smuggling | Use a standards-compliant HTTP parser; reject invalid messages |
| Forwarding `Connection` and the fields it lists | Leaks hop-only information or breaks communication through proxies | Strip/rewrite per proxy rules, especially across version translation |
| Thinking `no-cache` means “cannot be stored” | Bypasses valid cache revalidation mechanism | Distinguish `no-cache` from `no-store` |
| Thinking `Content-Type` guarantees a body is present | Mishandles `HEAD`, `204`, or `304` | Combine method/status semantics with metadata fields |
| Logging raw `Authorization`, `Cookie`, or `Set-Cookie` | Leaks tokens and session data | Redact/mask sensitive data |
| Inserting CR/LF from input into field values | Risk of header injection/response splitting | Never concatenate raw input directly to build headers; use APIs that validate values |
| Assuming every proxy sending `Forwarded` or `X-Forwarded-*` is trustworthy | IP, scheme, or host spoofing when app trusts external requests | Only trust and normalize these fields behind a trusted proxy boundary |

There is **no single header size limit** applied universally across all HTTP servers/gateways. Systems may enforce limits on total size and field count; for oversized request headers, a server may return `431 Request Header Fields Too Large`. When encountering this error, inspect cookies, tokens, and auto-generated fields before merely raising configuration limits.

## 9. Self-Check Exercises

**Scenario A.** The client sends:

~~~http
GET /catalog HTTP/1.1
Host: api.example
Accept: application/json
Content-Type: application/xml
~~~

**Question:** Can we assert that the request sends an XML body and the response will be JSON?

**Explanation:** No. `Accept` states the response type the client prefers, not a requirement forcing the server to return that type. `Content-Type` declares the type of content in the request if present, yet in this snippet there is no evidence a body exists. You must inspect the entire message to know the actual body and response.

**Scenario B.** An HTTP/1.1 proxy receives:

~~~http
Connection: X-Node-Local
X-Node-Local: active
Accept: application/json
~~~

**Question:** Which fields must be removed before forwarding to the next hop?

**Explanation:** `Connection` and `X-Node-Local` listed by it must be removed. `Accept` is content negotiation information intended for the request handler; do not remove it merely because a proxy is present.

**Scenario C.** Response:

~~~http
HTTP/1.1 304 Not Modified
ETag: "v9"
Cache-Control: max-age=60
~~~

**Question:** Should we read a JSON body right after the headers to “update the data”?

**Explanation:** No. `304` has no response body. It provides validation and metadata so the client/cache can handle the stored entry according to HTTP caching rules.

**Scenario D.** Response:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Content-Encoding: gzip
~~~

**Question:** Do `Content-Type` and `Content-Encoding` contradict each other?

**Explanation:** No. `Content-Type` indicates the representation after decoding content coding is JSON; `Content-Encoding` indicates the current content bytes use gzip. Checking message validity also requires framing information and the actual transmitted data.

## 10. Takeaways and Standards References

An HTTP field is **a name–value pair with individually defined semantics**. Names are compared case-insensitively; values must be interpreted according to that field's syntax. Scope of use is not merely “request or response”, but also depends on what kind of information the field describes and whether it applies end-to-end or only on a single connection hop. Therefore, always read headers alongside **method, URL/target, status, body, and HTTP version**.

Normative references for implementation:

- [RFC 9110 — HTTP Semantics, Section 5: Fields](https://www.rfc-editor.org/rfc/rfc9110.html#section-5): definitions of field names, field values, field lines, field sections, and trailer fields.
- [RFC 9112 — HTTP/1.1](https://www.rfc-editor.org/rfc/rfc9112.html): message line representation, content delimitation, and framing rules.
- [RFC 9113 — HTTP/2](https://www.rfc-editor.org/rfc/rfc9113.html): field blocks, pseudo-headers, and restrictions on connection-specific fields.
- [RFC 9114 — HTTP/3](https://www.rfc-editor.org/rfc/rfc9114.html): field representation in HTTP/3.
- [RFC 9111 — HTTP Caching](https://www.rfc-editor.org/rfc/rfc9111.html): cache directives, validators, and response reuse.
- [IANA HTTP Field Name Registry](https://www.iana.org/assignments/http-fields/http-fields.xhtml): look up registered field names and their defining references.
