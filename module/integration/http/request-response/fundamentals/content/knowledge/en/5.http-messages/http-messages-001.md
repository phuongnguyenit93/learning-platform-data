# Conceptual Structure of HTTP Messages: Control Data, HTTP Fields, and Content

When a browser calls an API, the client sends an **HTTP request** and the server returns an **HTTP response**. Each message carries several kinds of information, but not everything is a "header" or a "body." To read logs, inspect API errors, or understand caching, redirects, or content negotiation, you first need to cleanly separate three main groups: **control data**, **HTTP fields**, and **content**. A message can also contain **trailer fields**.

This conceptual model spans HTTP/1.1, HTTP/2, and HTTP/3. How a message is encoded into bytes, text lines, or frames on the wire differs by protocol version.

## 1. The Big Picture: What Does an HTTP Message Contain?

| Component | Question It Answers | Examples |
| --- | --- | --- |
| **Control data** | What is this request, which resource is it sent to, or what is the result of the response? | Method `POST`, request target `/orders`, status `201` |
| **Header fields** | What else do the parties need to know to understand or process the message? | `Host`, `Accept`, `Content-Type`, `Cache-Control` |
| **Content** | What is the actual data being sent along, if any? | JSON, HTML, images, file bytes |
| **Trailer fields** *(optional)* | Are there any additional fields sent after the content? | An integrity-check field sent after transferring the content |

```mermaid
flowchart TD
    M["HTTP message (conceptual model)"] --> C["Control data"]
    M --> H["Header fields"]
    M --> B["Content: may be absent"]
    M --> T["Trailer fields: optional"]
    C --> Q["Request: method + target"]
    C --> R["Response: status"]
```

Both message types share these same groups, but their **control data differs**:

- **Request:** which method the client wants to perform on which target resource (request target).
- **Response:** the server reports the processing outcome using a status code.

In HTTP/1.1, these groups are directly visible in text form:

```http
POST /v1/orders HTTP/1.1
Host: api.example.test
Accept: application/json
Content-Type: application/json
Content-Length: 18

{"sku":"A1","q":1}
```

In this example:

1. `POST /v1/orders HTTP/1.1` is the **request line**, representing control data in HTTP/1.1.
2. The four lines from `Host` through `Content-Length` are **header fields**.
3. The empty line terminates the header section; the bytes `{"sku":"A1","q":1}` are the **content**. The sample JSON string is exactly **18 ASCII bytes**, so `Content-Length: 18` matches.
4. There are no trailer fields in this message.

On an actual HTTP/1.1 connection, lines are terminated by `CRLF` (`\r\n`); the empty line between the header and body is `\r\n\r\n`. The code block uses line breaks for readability.

> **Important distinction:** "Control data / header fields / content" is the **semantic** way of understanding a message. "Start-line / header section / message body" are the components commonly encountered when describing **HTTP/1.1 serialization**. Do not conflate these two levels.

## 2. Control Data

Control data determines the fundamental handling direction before the application parses the content. It is **not** an ordinary header field.

### 2.1. For Requests: Method and Request Target

```http
GET /products?category=book&page=2 HTTP/1.1
Host: shop.example.test
Accept: application/json
```

In the first line of HTTP/1.1:

- `GET` is the **method**: the client requests a representation of the target resource.
- `/products?category=book&page=2` is the **request target** in *origin-form*: the path and query identifying the target of the request.
- `HTTP/1.1` is the **protocol version** written in the HTTP/1.1 request line.

The complete address the client is targeting also depends on the **scheme** (`http` or `https`) and **authority** (host, optionally with port). In HTTP/1.1, the `Host` field helps determine the authority; you must not assume that `/products?...` alone is the entire URL.

Methods carry their own semantics:

| Method | Common Intent | Notes |
| --- | --- | --- |
| `GET` | Retrieve a representation of a resource | Content in a GET request has no generally defined semantics; avoid sending a body without explicit agreement |
| `HEAD` | Retrieve metadata like GET, without requesting response content | The response carries no content even though it may include fields describing a representation |
| `POST` | Submit data for the target resource to process | The meaning of the content is defined by the resource/API |
| `PUT` | Create or replace the state of the target resource with the submitted representation | Idempotent by method semantics |
| `DELETE` | Request removal of the current association/functionality of the target resource | Not required to return content |

**A method is not a header.** Adding a custom field like `Method: POST` to the headers cannot turn a `GET` into a `POST`.

### 2.2. For Responses: Status Code

```http
HTTP/1.1 201 Created
Location: /v1/orders/42
Content-Type: application/json
Content-Length: 19

{"id":42,"ok":true}
```

In HTTP/1.1, `HTTP/1.1 201 Created` is the **status line**. `201` belongs to **control data**; `Created` is a textual reason phrase meant for human readability and does not determine the semantics of the status code. `Location` and `Content-Type` are header fields. The sample JSON body is exactly **19 ASCII bytes**.

Status code classes provide initial orientation:

| Code Class | General Meaning | Examples |
| --- | --- | --- |
| `1xx` | Informational / interim | `100 Continue` |
| `2xx` | Request succeeded | `200 OK`, `201 Created`, `204 No Content` |
| `3xx` | Redirection or reuse of stored state | `301 Moved Permanently`, `304 Not Modified` |
| `4xx` | Client needs to modify the request or is not permitted to perform it | `400 Bad Request`, `404 Not Found`, `415 Unsupported Media Type` |
| `5xx` | Server or a server-side component failed to fulfill the request | `500 Internal Server Error`, `502 Bad Gateway` |

A status code **does not by itself describe the body format**. A `200` response may carry JSON, HTML, an image, or no meaningful payload; you must also inspect the method/status rules and the fields describing the content.

### 2.3. Control Data Changes Representation Across Protocol Versions

HTTP/1.1 has a request line and status line. HTTP/2 and HTTP/3 **do not send those start-lines as text**: they encode messages in frames and use dedicated *pseudo-header fields* for control data, for example:

```text
HTTP/2 request (conceptual representation, not a wire byte capture)
:method: GET
:scheme: https
:authority: api.example.test
:path: /v1/orders/42
accept: application/json

HTTP/2 response (conceptual representation)
:status: 200
content-type: application/json
```

Names starting with a colon like `:method`, `:path`, and `:status` are HTTP/2/3 **pseudo-headers**, not custom headers that you can arbitrarily add to HTTP/1.1. Semantically, method/target/status remain control data. HTTP/2/3 require field names to be lowercase in their wire encoding.

## 3. HTTP Fields: Metadata and Instructions Accompanying the Message

An HTTP field has a **name** and a **value**. In HTTP/1.1 representation, we usually see `Field-Name: field value`:

```http
Accept: application/json
Content-Type: application/json; charset=utf-8
Cache-Control: max-age=60
If-None-Match: "v3"
```

Field names are **case-insensitive** (`Content-Type` and `content-type` refer to the same name under HTTP semantics). However, values must be interpreted according to **each field's own rules**; you must not arbitrarily change casing in values, merge multiple lines, or split values on commas without knowing that field's syntax. In particular, `Set-Cookie` has special rules and must not be blindly merged across multiple lines.

### 3.1. Grouping Fields by the Job They Serve

| Role | Example Fields | How to Read Them |
| --- | --- | --- |
| Target/connection identification | `Host` | Authority required in an HTTP/1.1 request; not resource data |
| Representation negotiation | `Accept`, `Accept-Language`, `Accept-Encoding` | Client states acceptable media types/languages/content codings |
| Describing attached data | `Content-Type`, `Content-Encoding`, `Content-Language` | Indicates how to interpret representation data when corresponding content is present |
| Conditions and caching | `Cache-Control`, `ETag`, `If-None-Match`, `Vary` | Supports caching, representation revalidation, and selecting the appropriate variant |
| Navigation | `Location` | Can indicate a newly created resource or a redirect target URL, depending on status |
| Authentication | `Authorization`, `WWW-Authenticate` | Carries credentials/challenges according to the respective scheme |
| Data range | `Range`, `Content-Range` | Supports requesting and describing a partial range of data |
| Message delimitation in HTTP/1.1 | `Content-Length`, `Transfer-Encoding` | Indicates how to determine message body boundaries in HTTP/1.1 per framing rules |

Three fields most commonly confused:

- `Accept: application/json` is the **client's preference** for the media type the response can return; it does not say the current request body is JSON.
- `Content-Type: application/json` describes the **media type of the representation data** associated with the current message; it does not force the server to accept that data.
- `Content-Encoding: gzip` indicates that the representation data has had the `gzip` content coding applied and must be decoded before processing the media type; it differs from `Transfer-Encoding: chunked` used in HTTP/1.1 framing.

For example, if a client sends JSON and wants to receive JSON, it usually needs **both**:

```http
POST /v1/orders HTTP/1.1
Host: api.example.test
Accept: application/json
Content-Type: application/json
Content-Length: 18

{"sku":"A1","q":1}
```

**Headers do not replace content.** Having `Content-Type: application/json` does not prove that a body exists, that the JSON is valid, or that it matches the schema expected by the application. Conversely, having data present without `Content-Type` may leave the recipient unable to interpret it and force reliance on out-of-band agreement or return an error.

### 3.2. Header Fields and Trailer Fields

The **header section** precedes the content, which is useful for early decisions such as authentication, representation selection, caching, or length handling. The **trailer section** (if present) follows the content, which is useful when a value can only be computed while sending the data. Trailers are not a "second body" and must not be used arbitrarily to defer information needed before processing the message.

In HTTP/1.1, trailers can appear when sending a message body with the `chunked` transfer coding; in HTTP/2/3, they are carried in a header section at the end of the stream. Not all clients, proxies, or frameworks expose or preserve trailers, so API designs generally use normal headers for critical metadata needed upfront.

## 4. Content: The Actual Data Being Transferred

**Content** is the byte stream carrying application data (when present). It can be JSON, text, HTML, an image representation, a binary file, or data of another media type. **Body** is the familiar term in programming, though the two terms do not overlap completely at every layer:

- **Content (HTTP semantics):** the data intended to be transferred as part of a message.
- **Representation:** data reflecting the state/information of a resource, together with metadata describing how to interpret that data. Not all request content is a representation meant to be stored verbatim; a `POST` body may be control data for an operation.
- **Message body in HTTP/1.1:** the bytes transmitted after the header section, including framing/transfer coding if any. Only after handling framing does the recipient obtain the content data stream needed for interpretation at the HTTP/application layer.

Example:

```http
HTTP/1.1 200 OK
Content-Type: text/plain; charset=utf-8
Content-Length: 5

Hello
```

`Hello` is **5 ASCII bytes**, not a field. `Content-Type` is metadata that helps interpret those bytes as text. If you replaced it with `Content-Type: application/json` while keeping `Hello`, the metadata would claim JSON while the data is **not valid JSON**.

### 4.1. Having No Content Differs from Having Zero-Length Content

You must distinguish *not allowed / intentionally having no content* from *having 0-byte representation data*:

| Case | Rule to Remember |
| --- | --- |
| Response to a `HEAD` request | Contains no content; some metadata may describe the corresponding `GET` response |
| `1xx`, `204`, `304` responses | Contain no content, regardless of whether certain fields still appear per that status's rules |
| Successful `2xx` response to `CONNECT` | After the headers, the connection becomes a tunnel; subsequent bytes are not normal HTTP response content |
| `200 OK` response with `Content-Length: 0` | Can indicate a response with **0-byte** content; not semantically equivalent to `204 No Content` |
| `POST` or `PUT` | Often carries content, though the application and protocol must specify whether it is allowed or required |

Do not infer that "every response has a body" or "every `GET` request definitely has no body." For `GET`, the HTTP standard **defines no general semantics** for request content; if a client sends one, servers or intermediaries may handle it differently. For `HEAD`, the rule that **the response has no content** is strictly defined.

### 4.2. Length and Framing Are Not the Data Format

`Content-Length` measures the **bytes** of the corresponding content/message body when the field serves to delimit length; it is not the number of Unicode characters, JSON elements, or decompressed size. If content uses `Content-Encoding: gzip`, `Content-Length` (when used for delimitation) reflects the number of encoded bytes transmitted, not the decompressed text size.

HTTP/1.1 supports sending data in chunks; the example below illustrates the **wire format of a chunked message body**:

```http
HTTP/1.1 200 OK
Content-Type: text/plain
Transfer-Encoding: chunked

4
Wiki
5
pedia
0

```

Each number (`4`, `5`) is the **chunk size in hexadecimal**, followed by the chunk's bytes, then `CRLF`; `0` marks the end and may be followed by a trailer section. After stripping the chunk framing layer, the actual content is `Wikipedia` (9 ASCII bytes), containing none of the chunk size numbers. The example uses line breaks in place of the `CRLF` byte pairs required on the wire.

**Do not send both `Transfer-Encoding: chunked` and `Content-Length` to try to describe the same HTTP/1.1 message.** Inconsistent framing interpretations between proxies and servers can lead to serious bugs, including request smuggling. Recipients must strictly apply protocol rules and reject or safely handle invalid messages; do not guess boundaries by reading until a blank line inside JSON.

HTTP/2 and HTTP/3 use their own framing (DATA frames/streams); they do not use HTTP/1.1's `Transfer-Encoding: chunked`. The content can be identical even though the bytes serialized at the transport layer are completely different.

## 5. Reading a Request–Response Round Trip from Start to Finish

Suppose a client creates an order:

```http
POST /v1/orders HTTP/1.1
Host: api.example.test
Accept: application/json
Content-Type: application/json
Content-Length: 18

{"sku":"A1","q":1}
```

The server might respond:

```http
HTTP/1.1 201 Created
Location: /v1/orders/42
Content-Type: application/json
Content-Length: 19

{"id":42,"ok":true}
```

Reading in decision order:

1. **Request control data:** `POST` indicates the intent to submit data to `/v1/orders`; `Host` helps identify the target on a server hosting multiple virtual hosts.
2. **Request fields:** `Content-Type` states the outgoing body is JSON; `Accept` tells the server the client accepts a JSON response; `Content-Length` determines the body boundary in HTTP/1.1.
3. **Request content:** parse `{"sku":"A1","q":1}` after reading the exact number of bytes; the application then validates the schema, permissions, inventory, etc. Those checks happen at the business logic layer, not automatically by HTTP.
4. **Response control data:** `201` reports that a resource was created according to status semantics.
5. **Response fields:** `Location` points to the new resource; `Content-Type` describes the returned JSON.
6. **Response content:** `{"id":42,"ok":true}` carries the result data; success is indicated by the status code, independent of an application-defined `ok` key.

For a redirect, the structure is the same, but the meaning differs:

```http
HTTP/1.1 302 Found
Location: /login
Content-Length: 0

```

`302` is **control data**; `Location` is a **header field** providing a possible redirect destination. There is no meaningful content in this example. The client decides what to do next based on redirect policy and status/method semantics; `Location` alone does not turn every response into a redirect.

For conditional caching:

```http
GET /catalog HTTP/1.1
Host: api.example.test
If-None-Match: "catalog-v7"

HTTP/1.1 304 Not Modified
ETag: "catalog-v7"

```

The two blocks above are **two separate messages** (request, then response). `If-None-Match` and `ETag` are fields; `304` is a status allowing the cache to reuse a matching stored representation per caching rules; a `304` response **has no content**. You cannot make sense of `304` by trying to parse a JSON body.

## 6. Same Semantics, Three Transports

| Aspect | HTTP/1.1 | HTTP/2 | HTTP/3 |
| --- | --- | --- | --- |
| Control data | Textual request/status line | Pseudo-header fields in HEADERS | Pseudo-header fields in HEADERS |
| Regular fields | `Name: value` lines | HPACK-compressed header block | QPACK-compressed header block |
| Carrying content | Message body; boundaries depend on framing like `Content-Length` or chunked | DATA frames on a stream | DATA frames on a QUIC stream |
| Underlying connection | Usually TCP (with TLS for HTTPS) | Usually TCP + TLS | QUIC (built-in TLS 1.3 security) |
| HTTP semantics | Method/status/fields/content | **Preserves the same semantics** | **Preserves the same semantics** |

The key takeaway: when switching from HTTP/1.1 to HTTP/2 or HTTP/3, applications still handle `GET`, `POST`, status codes, `Content-Type`, caching, and redirects according to **HTTP semantics**. Do not look for literal `HTTP/1.1 200 OK` or `CRLF`-delimited header lines inside HTTP/2/3 frame data; they do not exist in that form.

## 7. Diagnosing Errors Using the Right Information Layer

| Symptom | Check First | Why |
| --- | --- | --- |
| Called wrong endpoint or operation | Method, scheme, authority, path, query | Wrong **control data / request target** |
| Received `404`, `405`, `415` | Status code and relevant headers (`Allow`, `Accept`/`Content-Type` as appropriate) | Status reports the outcome category; fields add handling conditions |
| API returned HTML when code expected JSON | `Accept`, `Content-Type`, then actual content | Client preference and actual format are two distinct pieces of information |
| Truncated JSON body, hanging request, or corrupted response | Framing, byte length, `Content-Length`/`Transfer-Encoding` for HTTP/1.1 | Wrong byte boundary causes under-reading or over-reading |
| Client followed wrong URL after redirect | `3xx` status, `Location`, method used in next request | `Location` only provides the target; redirect policy also depends on status |
| Cache fails to fetch fresh data | `Cache-Control`, `ETag`, `If-None-Match`, `Vary`, status `304` | Caching uses fields and status; `304` does not carry the full representation |

When inspecting raw HTTP or logs, use this checklist:

1. **Identify the version:** Is this HTTP/1.1 text or a rendered representation of HTTP/2/3 frames?
2. **Separate control data:** method and target in the request; status in the response.
3. **Read fields by role:** routing, negotiation, representation metadata, caching, conditionals, framing.
4. **Determine whether content can validly exist:** watch for `HEAD`, `1xx`, `204`, `304`, `CONNECT`, and transport boundaries.
5. **Unwrap transport/encoding layers before application parsing:** strip chunk framing if present; decode `Content-Encoding` if present; then parse according to `Content-Type` and schema.
6. **Check consistency:** byte length, actual format, conflicting fields, missing data, or a prematurely closed connection.

## 8. Self-Check Questions

**Question 1.** In an `HTTP/1.1 404 Not Found` message with `Content-Type: application/json`, which part determines that the requested resource was not found?

**Answer:** `404` in **control data**; `Content-Type` only describes the content format if the response has content.

**Question 2.** A request has `Accept: application/json` but sends an XML body. Is that a contradiction?

**Answer:** Not necessarily. `Accept` states the **expected response**; the outgoing body must be described separately, for example with `Content-Type: application/xml`. The server may still reject it if the API does not support XML.

**Question 3.** Can you conclude that a `HEAD` response contains 10 KB of content if you see `Content-Length: 10240`?

**Answer:** No. A response to `HEAD` contains no content; when valid, `Content-Length` may describe the content size that the corresponding `GET` response would send.

**Question 4.** HTTP/1.1 chunked encoding sends two chunks, `Wiki` and `pedia`. What string should the client pass to the `text/plain` handler?

**Answer:** `Wikipedia`. The chunk length lines and delimiters are **framing**, not part of the application content.

**Question 5.** In HTTP/2, where does the `GET` method live if there is no request line?

**Answer:** It is represented by the `:method` pseudo-header in the HTTP/2 header block; semantically it is still **control data**.

## Key Takeaways

An HTTP message has **control data** indicating the request/outcome, **header fields** providing metadata and processing instructions, **content** carrying data if allowed/present, and optionally **trailer fields**. Reading these layers properly helps separate routing/method errors, status errors, format negotiation errors, caching bugs, and transport errors. HTTP/1.1, HTTP/2, and HTTP/3 differ in how they transport messages, yet share this semantic model.

### Further Reading in the Standards

- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110): messages, control data, fields, content, status codes, and method semantics.
- [RFC 9112 — HTTP/1.1](https://www.rfc-editor.org/rfc/rfc9112): line syntax, message framing, transfer encoding, and chunked encoding.
- [RFC 9113 — HTTP/2](https://www.rfc-editor.org/rfc/rfc9113): streams, frames, pseudo-headers, and carrying HTTP messages.
- [RFC 9114 — HTTP/3](https://www.rfc-editor.org/rfc/rfc9114): HTTP semantics over QUIC.
