# Text Format of HTTP/1.1 Messages

When using a browser, `curl`, or an HTTP client to call an API, you routinely see lines like `GET /users HTTP/1.1`, `Host: api.example.test`, and `HTTP/1.1 200 OK`. That is the **text format of an HTTP/1.1 message**: a serialization of requests and responses into structured lines, followed by optional data. Mastering this exact structure helps you read logs, troubleshoot URL/method/status errors, understand headers/bodies, caching, redirects, content negotiation, and especially avoid misreading **message boundaries**.

> **Lesson goals:** Read and write an HTTP/1.1 message in text form; distinguish the request line, status line, header section, and message body; understand `CRLF` line delimiters, body length determination rules, `Content-Length`, `Transfer-Encoding: chunked`, and cases where there is **no body**.

## 1. What Is the Overall Structure of an HTTP/1.1 Message?

Both message forms follow this layout:

```text
START-LINE\r\n
Header-Name: value\r\n
Another-Header: value\r\n
\r\n
[MESSAGE-BODY IF PRESENT]
```

In this diagram, `\r\n` is **display notation for two bytes**: carriage return (`CR`, value `0x0D`) and line feed (`LF`, value `0x0A`). They are **not** four literal characters sent sequentially as backslash, `r`, backslash, `n`. The `[MESSAGE-BODY IF PRESENT]` part is descriptive notation, **not** literal HTTP syntax.

Overview grammar (abridged from RFC 9112, used to explain structure):

```abnf
HTTP-message = start-line CRLF
               *( field-line CRLF )
               CRLF
               [ message-body ]

start-line   = request-line / status-line
request-line = method SP request-target SP HTTP-version
status-line  = HTTP-version SP status-code SP [ reason-phrase ]
field-line   = field-name ":" OWS field-value OWS
```

Here:

| Component | Meaning | Examples |
| --- | --- | --- |
| **Start-line** | The first line, containing control data | `GET /orders HTTP/1.1` or `HTTP/1.1 201 Created` |
| **Field lines** | Individual HTTP field lines; there may be 0 or more lines | `Content-Type: application/json` |
| **Empty line** | A single `CRLF` after the last field line, terminating the **header section** | In a byte stream, often seen as `\r\n\r\n` after the final field |
| **Message body** | Optional byte sequence after the header section | JSON, HTML, images, files, or other data |
| `SP` | Exactly **one space** per start-line syntax | Byte `0x20` |
| `OWS` | Optional whitespace in syntactically permitted positions | Spaces or horizontal tabs around a field value |

**Important:** Only the **start-line** and **header section** are represented as text lines according to HTTP/1.1 syntax. **The body is a sequence of bytes**: it may be text, compressed data, or binary data; it does not necessarily have lines and is not necessarily human-readable text.

```mermaid
flowchart TD
    A["Start HTTP/1.1 message"] --> B["Read start-line up to CRLF"]
    B --> C["Read each field line up to CRLF"]
    C --> D{"Empty line CRLF encountered?"}
    D -->|No| C
    D -->|Yes| E["Determine if body exists and how it is delimited"]
    E --> F["Read exact bytes/chunks or until connection close"]
    F --> G["Message complete"]
```

## 2. Request Line: The First Line of a Request

An HTTP/1.1 request line has the form:

```text
METHOD SP REQUEST-TARGET SP HTTP-VERSION CRLF
```

Example:

```http
GET /products/7?lang=vi HTTP/1.1
Host: shop.example.test
Accept: application/json

```

Breakdown of `GET /products/7?lang=vi HTTP/1.1`:

1. **`GET` (method)**: requests a representation of the resource. Methods are case-sensitive at the syntax level; use exact standard tokens such as `GET`, `POST`, `HEAD`.
2. **`/products/7?lang=vi` (request target)**: the target resource the request is aimed at. `/products/7` is the path; `lang=vi` after `?` is the query.
3. **`HTTP/1.1` (HTTP version)**: the protocol version explicitly stated in the request line, not a header field.

HTTP/1.1 uses four primary request target forms:

| Form | Request Line Example | When Commonly Used |
| --- | --- | --- |
| **origin-form** | `GET /docs?page=2 HTTP/1.1` | Ordinary requests directly to an origin server |
| **absolute-form** | `GET http://www.example.test/docs HTTP/1.1` | Requests sent through a forward proxy |
| **authority-form** | `CONNECT example.test:443 HTTP/1.1` | Establishing a tunnel with `CONNECT` |
| **asterisk-form** | `OPTIONS * HTTP/1.1` | Querying options applicable to the server as a whole |

The request line does not always contain the **entire URL**. With origin-form, determining the target URI also requires the scheme and authority, typically supplied through connection context and the `Host` field.

### Why Is `Host` So Important?

```http
GET /health HTTP/1.1
Host: api.example.test

```

On a server hosting multiple domains, the same `/health` path can route to different applications depending on the hostname. Under HTTP/1.1, a client **must send the `Host` field in every request**, and it must satisfy syntax and consistency rules. A server must reject HTTP/1.1 requests missing `Host`, containing multiple `Host` fields, or having an invalid `Host` with `400 Bad Request`.

> **Easy to confuse:** `Host` is a header field; `GET` and the request target are **control data** in the request line. Adding a custom `Method: POST` header does not turn a `GET` request into a `POST`.

## 3. Status Line: The First Line of a Response

An HTTP/1.1 response begins with:

```text
HTTP-VERSION SP STATUS-CODE SP [REASON-PHRASE] CRLF
```

Example:

```http
HTTP/1.1 201 Created
Location: /orders/42
Content-Type: application/json
Content-Length: 19

{"id":42,"ok":true}
```

- **`HTTP/1.1`**: protocol version in the status line.
- **`201`**: three-digit status code indicating the processing outcome per standard semantics.
- **`Created`**: reason phrase for human readers; clients must rely on the **status code**, not the reason phrase string, to decide success or failure.
- **`Location`**, `Content-Type`, and `Content-Length` are response fields appearing **after** the status line.
- **`{"id":42,"ok":true}`** is the 19 ASCII bytes of response content in this example.

The status line **does not contain the method or request target** of the preceding request. At the protocol layer, a response is matched to its corresponding request via connection/stream rules; inspection tools may display the request URL alongside it for debugging convenience, but that URL is not part of the status line.

| Status Class | How to Read | Examples |
| --- | --- | --- |
| `1xx` | Interim informational; final response still pending | `100 Continue`, `103 Early Hints` |
| `2xx` | Success | `200 OK`, `201 Created`, `204 No Content` |
| `3xx` | Redirection / cache conditionals | `301 Moved Permanently`, `304 Not Modified` |
| `4xx` | Issue related to client's request | `400 Bad Request`, `404 Not Found` |
| `5xx` | Server or server-side component failed to fulfill the request | `500 Internal Server Error`, `502 Bad Gateway` |

There can be **`1xx` responses before the final response**, so when reading an HTTP/1.1 exchange stream you must distinguish interim responses from the final response.

## 4. Header Section: Each Field as a Text Line

Following the start-line are **0 or more field lines**, each of the form:

```text
Field-Name: field value\r\n
```

Example header section:

```http
Host: api.example.test
Accept: application/json
Accept-Language: vi, en;q=0.8
Content-Type: application/json; charset=utf-8
Cache-Control: no-cache
```

Several key syntax rules:

- The **field name** is a valid token placed **immediately before the colon** `:`; do not insert spaces between the field name and the colon.
- Field names are **case-insensitive** in HTTP semantics: `content-type` and `Content-Type` denote the same field name.
- Field values follow **each field's own rules**. `Accept` can contain a list of media types; `Content-Length` requires a valid length number; `ETag` has its own syntax. Do not assume every comma separates values of the same list type.
- Spaces and tabs around the value follow **OWS** rules. Do not arbitrarily put whitespace inside the field name or before `:`.
- **Do not split a field across lines by indenting the continuation line** (*obs-fold*). This legacy header folding style is obsolete; modern parsers must handle it safely and senders must not generate it.
- Duplicate field names cannot always be naively joined; fields such as `Set-Cookie` are exceptions to combining multiple lines.

### What Do Header Fields Describe?

| Field | Usually in Request/Response | Meaning |
| --- | --- | --- |
| `Host` | Request | Authority targeted by the HTTP/1.1 client |
| `Accept` | Request | Media type the client prefers to receive in the response |
| `Accept-Encoding` | Request | Content codings the client accepts, such as `gzip` |
| `Content-Type` | Both | Media type of the corresponding representation data |
| `Content-Encoding` | Both | Encoding applied to representation data, distinct from chunked framing |
| `Content-Length` | Both, depending on case | Byte length when permitted and applicable under semantics/framing |
| `Transfer-Encoding` | HTTP/1.1, depending on case | Transfer coding used to define representation/framing of the message body |
| `Cache-Control` | Both | Caching directives applied according to each message's semantics |
| `If-None-Match` | Request | ETag-based precondition, commonly used for cache validation |
| `ETag` | Response | Entity tag of the selected representation |
| `Location` | Response | Target URI, e.g., newly created resource or redirect depending on status |
| `Connection` | HTTP/1.1, both | Connection control information for the **current transmission hop** |

**Remember the difference:** `Accept: application/json` expresses a **preference for the response**, whereas `Content-Type: application/json` describes the data type associated with the **current message** (request or response). You cannot infer that a JSON body is syntactically valid from `Content-Type` alone.

## 5. An Empty Line Ends the Header Section, Not Necessarily the Message

This is where custom HTTP parsers most often break:

```text
GET /hello HTTP/1.1\r\n
Host: example.test\r\n
Accept: text/plain\r\n
\r\n
```

In this request:

- Every line ends with `CRLF`.
- After `Accept: text/plain`, one `CRLF` ends the field line, and another `CRLF` forms the **empty line** terminating the header section.
- Since this is an HTTP/1.1 request with no framing fields and no body, the message ends at the empty line.

By contrast:

```text
POST /notes HTTP/1.1\r\n
Host: api.example.test\r\n
Content-Type: text/plain\r\n
Content-Length: 12\r\n
\r\n
hello\r\nworld
```

In the second example, the actual body consists of `hello` (5 ASCII bytes), `\r\n` (2 bytes), and `world` (5 bytes)—a total of **12 bytes**, so `Content-Length: 12` is accurate. This example illustrates the exact rule to verify: **you must count by bytes**, including newline bytes actually inside the body.

> **Delimitation rule:** The first empty line after the start-line/headers only tells you **where the body begins**. You must never look for a second empty line to decide **where the body ends**. A body can contain any bytes whatsoever, including the sequence `\r\n\r\n`.

## 6. Where Does the Message Body End? HTTP/1.1 Framing Rules

You might assume a message simply splits into "header then body," yet HTTP/1.1 also has to determine the **exact byte boundary**. This matters when using persistent connections to transfer multiple requests and responses sequentially.

### 6.1. Order of Determination to Remember

| Case | How to Know Where the Body Ends |
| --- | --- |
| Response to `HEAD`; responses with status `1xx`, `204`, `304` | **No message body**; the message ends at the empty line after the headers |
| Successful `2xx` response to `CONNECT` | After the header section, switches to a **tunnel**; subsequent bytes are no longer an ordinary HTTP response body |
| `Transfer-Encoding` present with final transfer coding `chunked` | Read chunks until the `0`-size chunk, then trailer section and terminating empty line |
| No `Transfer-Encoding`, valid and permitted `Content-Length` present | Read the **exact number of bytes** declared |
| Request with neither `Transfer-Encoding` nor `Content-Length` | **Body length is 0** |
| Response that may carry a body with neither `Transfer-Encoding` nor `Content-Length` | Body **continues until the connection closes**; hard to distinguish normal close from premature truncation |

Beyond this summary table, there are malformed or conflicting cases such as invalid `Content-Length` values or a `Transfer-Encoding` that does not end in `chunked`. RFC 9112 must be applied strictly rather than inventing ad-hoc rules. In particular, requests cannot rely on connection closure to terminate a body the way some responses can.

### 6.2. Body with `Content-Length`

Request:

```http
POST /orders HTTP/1.1
Host: api.example.test
Accept: application/json
Content-Type: application/json
Content-Length: 20

{"sku":"K1","qty":2}
```

Response:

```http
HTTP/1.1 201 Created
Location: /orders/42
Content-Type: application/json
Content-Length: 19

{"id":42,"ok":true}
```

In both examples, the request JSON is **20 ASCII bytes** and the response JSON is **19 ASCII bytes**. Trailing newlines inserted after the JSON by Markdown rendering **are not counted as body data**. If you actually send a newline character in the body, its byte(s) must be counted.

With Unicode text, **byte count can differ from character count**. For example:

```http
HTTP/1.1 200 OK
Content-Type: text/plain; charset=utf-8
Content-Length: 9

Xin chào
```

The string `Xin chào` has **8 visible characters** but **9 UTF-8 bytes** because `à` encodes as two bytes. `Content-Length` is not the number of characters visible on screen.

### 6.3. Body Using `Transfer-Encoding: chunked`

In HTTP/1.1, a server can stream a body in chunks without knowing the total length upfront:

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

The actual chunked structure uses `CRLF` at delimiters:

```text
4\r\n
Wiki\r\n
5\r\n
pedia\r\n
0\r\n
\r\n
```

- `4` and `5` are **chunk sizes in hexadecimal** (which match decimal in this example).
- Each chunk has a size line, followed by that exact number of data bytes, then `CRLF`.
- A chunk of size `0` marks the end of the chunk sequence, optionally followed by a **trailer section**, then a terminating empty line.
- After removing chunk framing, the **application content** is `Wikipedia` (9 ASCII bytes). The chunk size lines **are not part of the content**.

Example with an illustrative trailer field (`X-Checksum` is an example name, **not a standard checksum header**):

```http
HTTP/1.1 200 OK
Content-Type: text/plain
Transfer-Encoding: chunked
Trailer: X-Checksum

4
Wiki
0
X-Checksum: demo

```

Here, `Trailer: X-Checksum` is a **header field announcing an expected trailer**; `X-Checksum: demo` appears **after the 0 chunk**, in the trailer section. Because headers and trailers also have specific restrictions, information needed before receiving the body (such as routing decisions or authentication) should not be placed in trailers.

**Do not send `Content-Length` together with `Transfer-Encoding` in an HTTP/1.1 message.** Intermediaries interpreting message boundaries differently can cause parser bugs and request smuggling. Recipients must strictly follow framing rules and handle conflicting or invalid messages safely.

### 6.4. Connection-Close-Delimited Responses

If a response is allowed to carry a body but has neither `Content-Length` nor `Transfer-Encoding`, closing the connection can mark the end of the body:

```http
HTTP/1.1 200 OK
Connection: close
Content-Type: text/plain

done
```

Here the server sends the bytes of `done` and then **closes the connection**, telling the client the body is finished. This delimitation method is ambiguous when a connection drops due to a network error, because it is hard to tell a complete response from an incomplete one. Therefore, whenever possible, applications prefer explicit framing via `Content-Length` or chunked encoding.

### 6.5. Responses Where You Must Never Read a Body

Example response to `HEAD`:

```http
HTTP/1.1 200 OK
Content-Type: application/pdf
Content-Length: 4096

```

For a `HEAD` request, the response **has no body**. `Content-Length: 4096` can describe the body byte count of the corresponding `GET` response, when known by the server and valid. The client must not try to read the next 4,096 bytes as `HEAD` content.

Example `204`:

```http
HTTP/1.1 204 No Content
Cache-Control: no-store

```

A `204` response **contains no body**; a server must not send `Content-Length` in a `204` response. A `304 Not Modified` response likewise has no body, even though it may carry metadata such as `ETag` and `Cache-Control` for caching.

## 7. Reading an HTTP/1.1 Transaction from Bytes to Meaning

Suppose an application sends a request to register an order. **The following two blocks are two separate messages**, not one request block directly concatenated into a response along the same transmission direction.

**Client → Server:**

```http
POST /orders HTTP/1.1
Host: api.example.test
Accept: application/json
Content-Type: application/json
Content-Length: 20

{"sku":"K1","qty":2}
```

**Server → Client:**

```http
HTTP/1.1 201 Created
Location: /orders/42
Content-Type: application/json
Content-Length: 19

{"id":42,"ok":true}
```

| Reading Stage | Request | Response |
| --- | --- | --- |
| Start-line | `POST` to `/orders`, HTTP/1.1 | `201 Created`: resource created successfully |
| Fields | `Host` identifies authority; `Accept` wants JSON; `Content-Type` describes uploaded JSON | `Location` points to new resource; `Content-Type` describes returned JSON |
| Empty line | Separates headers from `POST` data | Separates headers from result |
| Body | Input JSON for business processing | JSON describing outcome |
| Boundary | Read exact **20 bytes** | Read exact **19 bytes** |

When the server returns `415 Unsupported Media Type`, check the **request's** `Content-Type` and body. When the client reports a JSON parse failure, check the **response's** `Content-Type`, actual bytes, and framing. When the wrong endpoint is invoked, check `POST /orders HTTP/1.1` and `Host` rather than looking solely inside the response body.

### 7.1. Caching: `304` Has No Response Body

Conditional request:

```http
GET /catalog HTTP/1.1
Host: api.example.test
If-None-Match: "catalog-v2"

```

Response:

```http
HTTP/1.1 304 Not Modified
ETag: "catalog-v2"
Cache-Control: max-age=120

```

Status `304` sits in the status line. `ETag` and `Cache-Control` are metadata allowing caches to revalidate the stored entry; the server **transmits no representation body** in this response. An HTTP reader should not wait for JSON after the empty line.

### 7.2. Redirect: Status and `Location` Have Distinct Roles

```http
HTTP/1.1 302 Found
Location: /login
Content-Length: 0

```

`302` is the navigation status; `Location` supplies a target to which the client **may send a new request**. `Location` is not a new request line. In HTTP, statuses `303`, `307`, and `308` have different rules regarding which method to use on the follow-up request; do not apply one method-changing behavior to every redirect type.

### 7.3. Content Negotiation: Request States Preferences, Response States Actual Choice

```http
GET /manual HTTP/1.1
Host: docs.example.test
Accept: application/json
Accept-Language: vi

```

```http
HTTP/1.1 200 OK
Content-Type: application/json
Content-Language: vi
Vary: Accept-Language
Content-Length: 17

{"title":"Guide"}
```

The request's `Accept`/`Accept-Language` state client preferences; the response's `Content-Type`/`Content-Language` state the sent representation, and `Vary` tells caches the variant-selection criteria. JSON `{"title":"Guide"}` is **17 ASCII bytes**. This example shows how fields affect communication semantics while still obeying line structure and framing.

## 8. Connections and Versions: Why Seeing Text Is Not the Whole Story

HTTP/1.1 supports **persistent connections** by default, allowing multiple sequential transactions over one connection unless either side signals or causes connection closure. Consequently, a parser must know precisely where the current message's body ends so it does not swallow bytes belonging to the next message.

- **HTTP/1.1 over TCP:** HTTP/1.1 bytes flow over a TCP stream. TCP does not preserve boundaries per `send` call; one HTTP message can span multiple reads, or one read can contain bytes from multiple messages. **Never** treat every socket read as one HTTP message.
- **HTTPS:** the same HTTP/1.1 syntax can be protected by TLS. Packet captures without appropriate decryption show encrypted TLS records rather than `GET` or `HTTP/1.1 200 OK` lines directly.
- **HTTP/2 and HTTP/3:** preserve method, target, status, header, and content semantics, but **do not send start-lines or field-lines as HTTP/1.1 text**. HTTP/2 uses frames and HPACK; HTTP/3 runs over QUIC, using frames and QPACK. DevTools often reconstruct a readable text view rather than showing raw wire bytes for those versions.
- **Proxies and gateways:** a proxy can receive and forward requests, modify hop-by-hop connection fields, or translate HTTP versions. Logs at two hops can differ in serialization details even when the request has the same intent.

In HTTP/1.1 pipelining (if used), a client may send multiple requests before receiving earlier responses; final responses must be sent in the **order of the corresponding requests**. Thus, misdelimiting a response length causes the client to misalign subsequent responses with the wrong requests.

## 9. Hands-On Observation of HTTP/1.1 Messages

With `curl`, you can request HTTP/1.1 and inspect tool-level request/response lines:

```bash
curl --http1.1 -v -i https://example.org/
```

In PowerShell, use `curl.exe` to avoid confusion with PowerShell's `curl` alias in some versions:

```powershell
curl.exe --http1.1 -v -i https://example.org/
```

- `--http1.1`: requests using HTTP/1.1.
- `-v`: displays request/response exchange and connection info in a readable log format; may mix in TLS/proxy info.
- `-i`: includes response headers in the output.
- For HTTPS, the displayed lines are **what the tool decrypted/interpreted**, not unencrypted HTTP bytes visible to a passive network observer on the wire.

When inspecting raw protocol data, first identify whether you are looking at **actual HTTP/1.1 text** or a presentation rendered by DevTools/a proxy. Never publicly paste logs containing `Authorization`, cookies, or personal data.

### Checklist When Reading an HTTP/1.1 Message Yourself

1. **Locate the start-line:** if it begins with a method and target, it is a request; if it begins with `HTTP/1.1` and a status code, it is a response.
2. **Check delimiters:** each line uses `CRLF`; an empty line ends the header section.
3. **Read the fields:** does the request have a valid `Host`? Which fields describe content, caching, redirects, or framing?
4. **Determine whether a body is permitted:** inspect the request method and response status, especially `HEAD`, `1xx`, `204`, `304`, `CONNECT`.
5. **Determine the exact body boundary:** `Transfer-Encoding`/chunked, `Content-Length`, or close-delimited rules; do not count characters instead of bytes.
6. **Unwrap encoding layers before application parsing:** strip chunk framing, decode `Content-Encoding` if present, then use `Content-Type` to parse JSON/text/files.
7. **Correlate request with response:** method/target from the request, status/metadata from the response; isolate cache, redirect, negotiation, and transport issues at the right layer.

## 10. Knowledge Self-Check

**Question 1.** In the snippet below, what is the start-line, what are the headers, and when does the body begin?

```http
HTTP/1.1 200 OK
Content-Type: text/plain
Content-Length: 2

OK
```

**Answer:** `HTTP/1.1 200 OK` is the **status line**; the two lines `Content-Type` and `Content-Length` are **header fields**; the body begins after the empty line and consists of the exact two bytes `OK`.

**Question 2.** A `POST` request has `Content-Length: 5` but actually sends the bytes `hello` followed by `!`. Does the `!` byte belong to that request's body?

**Answer:** No, per framing `Content-Length: 5` defines only the **5 bytes** `hello` as the body. The extra `!` byte can corrupt parsing of the subsequent stream or cause the message to be rejected. You must not increase the length to match extra bytes received.

**Question 3.** Can you look for a second `\r\n\r\n` to know where a JSON body ends?

**Answer:** No. `\r\n\r\n` marks the end of the **header section**; the body is a byte sequence and can contain that exact delimiter sequence. Body length must be determined using framing rules.

**Question 4.** `HEAD /report HTTP/1.1` receives `HTTP/1.1 200 OK` and `Content-Length: 400`. How many response body bytes must the client read?

**Answer:** **0 bytes** because a response to a `HEAD` request has no body. The length field may describe the content of the corresponding `GET`.

**Question 5.** Why should `Transfer-Encoding: chunked` not be used together with `Content-Length`?

**Answer:** They create two potentially conflicting framing signals. If a proxy and server interpret them differently, they can disagree on the message boundary, leading to severe bugs like request smuggling.

**Question 6.** In HTTP/2, is looking for the text line `GET /products HTTP/1.1` inside frames the right approach?

**Answer:** No. HTTP/2 encodes method and target using pseudo-header fields like `:method` and `:path` inside HEADERS frames; request line text syntax is specific to HTTP/1.1.

## Key Takeaways

**HTTP/1.1 text format = start-line + header lines + empty line + optional message body.** The request line carries method, target, and version; the status line carries version, status code, and reason phrase. `CRLF` is the byte-level line delimiter, whereas body boundaries must rely on HTTP/1.1 framing rules—**never on spotting a blank line or guessing that content looks "finished."** Mastering these rules is foundational for reading requests/responses, caching, redirects, content negotiation, and diagnosing transport errors.

### Standards References for Lookup

- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110): meanings of methods, statuses, fields, and content.
- [RFC 9112 — HTTP/1.1](https://www.rfc-editor.org/rfc/rfc9112): message syntax, request/status lines, CRLF, framing, `Content-Length`, chunked encoding, and trailers.
- [RFC 9113 — HTTP/2](https://www.rfc-editor.org/rfc/rfc9113): representing HTTP messages via frames and pseudo-headers.
- [RFC 9114 — HTTP/3](https://www.rfc-editor.org/rfc/rfc9114): HTTP messages over QUIC.
