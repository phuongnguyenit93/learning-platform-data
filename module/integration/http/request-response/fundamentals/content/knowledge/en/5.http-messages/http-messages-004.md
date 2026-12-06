# Start-Line, Field Lines, and the Empty Line Separating Content in HTTP/1.1

When reading an HTTP/1.1 request or response in text form, three landmarks stand out immediately: the **start-line**, the **field lines**, and the **empty line terminating the header section**. This exact order and its delimiters tell the recipient *what was requested or what happened*, *what metadata accompanies it*, and *where the payload begins*. However, **the empty line only marks where the body starts; it does not tell you where the body ends**.

Across the HTTP request–response lifecycle, understanding these three landmarks is foundational for reading URLs, methods, status codes, headers, and bodies, checking content negotiation, caching, and redirects, and diagnosing transport errors. This lesson focuses on **HTTP/1.1 syntax over a byte stream**; HTTP/2 and HTTP/3 preserve HTTP semantics but do not send text lines in this syntax.

## 1. Structural Diagram: How Is an HTTP/1.1 Message Segmented?

```text
START-LINE<CRLF>
Field-Name: field value<CRLF>
Another-Field: another value<CRLF>
...<CRLF>
<CRLF>
[Message body bytes, if any]
```

In this diagram, `<CRLF>`, `...`, and the bracketed portion **are explanatory notation**, not literal HTTP characters. A message can have many or few field lines; a valid HTTP/1.1 request specifically requires the `Host` field per protocol rules.

| Component | Position | How to Identify | Purpose |
| --- | --- | --- | --- |
| **Start-line** | First line | Terminated by `CRLF` | Encodes control data for the request or response |
| **Field lines** | After the start-line | Each line in `Name: value` form, terminated by `CRLF` | Carries HTTP fields such as `Host`, `Accept`, `Content-Type` |
| **Empty line** | After the last field line | A single `CRLF` with no field name or value | Terminates the header section; marks where the body area begins |
| **Message body** | After the empty line, if present | Sequence of **bytes**, not necessarily text | Carries data or a representation per message semantics |

Abridged grammar (to locate sections; detailed syntax is in RFC 9112):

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

`SP` is the space byte `0x20`; `OWS` is optional whitespace in permitted positions; `CRLF` is the two-byte line terminator. Square brackets in ABNF indicate optional parts and `*` denotes repetition; they are not bytes sent on the network.

```mermaid
flowchart TD
    A["Start HTTP/1.1 message"] --> B["Read start-line up to CRLF"]
    B --> C["Read field line up to CRLF"]
    C --> D{"Next line empty?"}
    D -->|"No"| C
    D -->|"Yes"| E["Consume CRLF terminating header"]
    E --> F["Apply framing rules to learn if body exists and its length"]
    F --> G["Read exact body bytes if present"]
    G --> H["Message complete"]
```

**Core point:** The end of the **header section** and the end of the **entire HTTP message** are two distinct events. They coincide when the message has no body; when a body is present, additional bytes must be read according to framing rules.

## 2. Start-Line: The First Line Has Two Distinct Forms

The start-line is always the first line before the fields, yet a **request line** and a **status line** convey different information.

### 2.1. Request Line: Method, Request Target, and HTTP Version

```http
GET /products/7?lang=vi HTTP/1.1
Host: shop.example.test
Accept: application/json

```

In this example, the start-line is:

```text
GET SP /products/7?lang=vi SP HTTP/1.1 CRLF
```

| Segment | Role | Meaning |
| --- | --- | --- |
| `GET` | **Method** | Requests the server to return a representation of the resource |
| `/products/7?lang=vi` | **Request target** | Target of the request in *origin-form*: path and query |
| `HTTP/1.1` | **Protocol version** | HTTP version declared in the request line |
| Two `SP`s | **Delimiters** | Separate the three components of the request line |
| `CRLF` | **Line terminator** | Marks the end of the request line |

With origin-form, the request line **does not necessarily hold the full URL**: scheme and authority are also determined from connection context and the `Host` field. In proxy / `CONNECT` / `OPTIONS *` scenarios, the request target can be *absolute-form*, *authority-form*, or *asterisk-form*, respectively:

```http
GET http://example.test/docs HTTP/1.1
```

```http
CONNECT example.test:443 HTTP/1.1
```

```http
OPTIONS * HTTP/1.1
```

These lines illustrate only the **request line** of different request types, not complete HTTP/1.1 requests. An actual request also needs an appropriate header section and an empty line ending the headers.

**Do not confuse methods with fields:** `GET` belongs in the request line; adding `Method: POST` in the headers does not change the request's method.

### 2.2. Status Line: Version, Status Code, and Reason Phrase

```http
HTTP/1.1 201 Created
Location: /orders/42
Content-Type: application/json
Content-Length: 19

{"id":42,"ok":true}
```

The first line is:

```text
HTTP/1.1 SP 201 SP Created CRLF
```

- `HTTP/1.1`: protocol version declared in the response.
- `201`: three-digit **status code**, here meaning a resource was created per HTTP semantics.
- `Created`: optional **reason phrase**, helpful for human readers but does not determine status semantics.
- `CRLF`: status line terminator, after which fields like `Location` follow.

A response status line **does not repeat the method or request target**. The client matches the response to its request by exchange context. When an interim `1xx` response occurs, the client can still receive a subsequent final response for the same request.

> The start-line is the **control data** of an HTTP message; `Host`, `Location`, and `Content-Type` are **header fields**. Never use an arbitrary header field in place of a status code or method.

## 3. Field Lines: From the Second Line Up to the Empty Line

Each HTTP field line in HTTP/1.1 has a name, a colon, and a value:

```text
Host: api.example.test<CRLF>
Accept: application/json<CRLF>
Content-Type: application/json; charset=utf-8<CRLF>
```

Rules to remember when reading or constructing messages:

1. **Field name immediately precedes `:`**. `Content-Type: text/plain` is valid syntax; `Content-Type : text/plain` with a space before `:` is invalid and the recipient must reject such a request.
2. **Field names are case-insensitive.** `Content-Type` and `content-type` represent the same name semantically. Conversely, the meaning and processing rules of the **value** are defined per field.
3. **Every field line is terminated by `CRLF`.** The next line begins another field or the empty line ending the headers.
4. **Whitespace around values does not alter structure.** HTTP defines `OWS` (optional whitespace) in permitted positions; that does not allow arbitrary whitespace inside the *field name* or before the colon.
5. **Do not use legacy header line folding (*obs-fold*)** by breaking a line and indenting the next line. This style is obsolete and can cause different network components to parse headers inconsistently.
6. **Do not blindly combine repeated field names.** Combining depends on the specific field's syntax; `Set-Cookie` is an example requiring separate handling.

### 3.1. Example: Reading Fields by Role

```http
POST /orders HTTP/1.1
Host: api.example.test
Accept: application/json
Content-Type: application/json
Content-Length: 20

{"sku":"B7","qty":2}
```

| Line | Which Part? | How to Understand It |
| --- | --- | --- |
| `POST /orders HTTP/1.1` | Start-line | Requests processing data at `/orders` |
| `Host: api.example.test` | Field line | Identifies the host of the HTTP/1.1 request |
| `Accept: application/json` | Field line | Client prefers to receive a JSON response |
| `Content-Type: application/json` | Field line | Media type of the data sent in the request |
| `Content-Length: 20` | Field line | Declared body length is **20 bytes** |
| Empty line after `Content-Length` | Separator | Terminates the header section |
| `{"sku":"B7","qty":2}` | Body | 20 ASCII bytes of request JSON data |

The server may use `Accept` to select the returned representation format (*content negotiation*). For the selected response, `Content-Type` states its actual media type; these two fields play **different roles**, even though both appear as `Name: value`.

### 3.2. Request and Response Fields Are Not Necessarily Symmetrical

| Scenario | Request Field | Response Field / Status |
| --- | --- | --- |
| Conditional caching | `If-None-Match: "v3"` | Possibly `304 Not Modified` with `ETag: "v3"` |
| Redirect | Request target for current destination | `3xx` status and usually `Location` pointing to new target |
| Content negotiation | `Accept`, `Accept-Language` | `Content-Type`, `Content-Language`, possibly `Vary` |
| Authentication | `Authorization` | Possibly `401 Unauthorized` with `WWW-Authenticate` |
| HTTP/1.1 framing | `Content-Length` or appropriate `Transfer-Encoding` | Corresponding framing rules, depending on both method and status |

Field lines only add meaning to a message; they do not turn a message into a request or a response—the message kind is determined by the **start-line and communication direction**.

## 4. CRLF and the Empty Line: Which Exact Bytes Does the Recipient See?

**CRLF** stands for:

- `CR` (*carriage return*) = byte `0x0D`, escape notation `\r`.
- `LF` (*line feed*) = byte `0x0A`, escape notation `\n`.

A standard HTTP/1.1 line ends with **two bytes** `0D 0A` in that exact order. Many editors and Markdown renderers display line breaks identically whether a file uses LF or CRLF; hence **visual inspection of a code block cannot confirm the actual transmitted bytes**. To confirm, you must inspect byte-level data or an appropriate trace.

Example of a bodyless request shown in two equivalent ways:

**Human-readable view:**

```http
GET /status HTTP/1.1
Host: api.example.test
Accept: text/plain

```

**Byte-notation view:**

```text
GET /status HTTP/1.1\r\n
Host: api.example.test\r\n
Accept: text/plain\r\n
\r\n
```

**Note:** In the second example, `\r\n` represents the two line-ending bytes; the backslashes and `r`/`n` letters are only **written notation for human readers**, not a literal four-character string to transmit.

After the last field `Accept: text/plain`, one `CRLF` ends the **field line** and a second `CRLF` creates the **empty line**. Therefore:

```text
...Accept: text/plain\r\n\r\n
```

The sequence `\r\n\r\n` at this boundary is often called the **header terminator**: it closes the header section. However, **immediately after the start-line when there are no fields**, the empty line ending the headers needs only a single `CRLF` following the `CRLF` that ended the start-line. In other words, locating this landmark must rely on **the parser's state (which line it is reading)**, not on scanning for a byte sequence anywhere in the stream.

### 4.1. An Empty Line Differs from a Field with an Empty Value

Compare the two cases:

```text
X-Trace: \r\n
Host: api.example.test\r\n
\r\n
```

Here `X-Trace: ` is a **field line with an empty value**; it still has a field name and a colon. Only the final `\r\n`, preceded by no field name, is the **empty line terminating the header section**. Whether an empty field value is **semantically** valid depends on that field's definition.

### 4.2. What If Incorrect Line Endings Are Received?

A compliant HTTP/1.1 sender must use `CRLF` to terminate lines. Some recipients may accept a bare `LF` under compatibility leeway allowed by RFC 9112; however, that tolerance is **no reason for senders to use LF instead of CRLF**.

If a proxy and backend server handle `CR`, `LF`, whitespace, or folded headers under **different rules**, they can disagree on message boundaries. When building clients, proxies, or gateways, adhere strictly to standard syntax and avoid inventing heuristics to "fix" malformed requests.

## 5. The Empty Line Tells You Where the Body Starts, Not How Long It Is

This is the most common mistake when reading text messages:

```http
POST /notes HTTP/1.1
Host: api.example.test
Content-Type: text/plain
Content-Length: 5

Hello
```

After the empty line, the recipient reads exactly **5 bytes** `Hello` as the message body. If additional bytes follow on the stream, those bytes **do not belong to this body** under `Content-Length: 5`.

For binary data, JSON, or multiline text, the body can contain:

- `CR` and `LF` bytes right inside the payload.
- Empty lines, including the byte sequence `\r\n\r\n`.
- Colons, `{`, `}` characters, or field-like strings such as `Content-Type:`.

None of those bytes turn the body back into headers of the **same message**. Body boundaries must follow **message framing** rules.

### 5.1. Example Where the Body Genuinely Contains an Empty Line

For a body containing `hello`, an empty line, and then `world`, the byte notation of the entire message is:

```text
POST /notes HTTP/1.1\r\n
Host: api.example.test\r\n
Content-Type: text/plain\r\n
Content-Length: 14\r\n
\r\n
hello\r\n
\r\n
world
```

The body begins at `hello` and consists of:

| Byte Segment in Body | Byte Count |
| --- | ---: |
| `hello` | 5 |
| `\r\n` after `hello` | 2 |
| `\r\n` creating the empty line | 2 |
| `world` | 5 |
| **Total** | **14** |

Thus `Content-Length: 14` is correct. A parser looking for "the next empty line to end the body" will under-read and leave `world` misplaced.

### 5.2. Unicode: Count Bytes, Not Characters

```http
HTTP/1.1 200 OK
Content-Type: text/plain; charset=utf-8
Content-Length: 9

Xin chào
```

The string `Xin chào` has 8 visible characters but **9 UTF-8 bytes**: `Xin ch` (6 bytes), `à` (2 bytes), `o` (1 byte). Never take a programming language's character-count string length to populate `Content-Length` unless you know it equals the **encoded byte count**.

In both examples, the code blocks depict only the stated **body bytes**; any trailing newline rendered by Markdown after the final content **is not counted as a body byte**.

## 6. After the Empty Line, Apply Framing: When Does the Message Truly End?

A server may handle multiple sequential requests over the same HTTP/1.1 connection. If it misreads where the first request's body ends, it will misinterpret the starting bytes of the next request. That is both a functional bug and a potential security issue.

Common rules to identify when inspecting headers:

| Condition | What Happens After the Empty Line |
| --- | --- |
| Request with no `Transfer-Encoding` and no `Content-Length` | Request body has a length of **0 bytes** |
| Valid `Content-Length: N` used for framing | Read **N bytes** exactly |
| `Transfer-Encoding` with final coding `chunked` | Read each chunk's size and data, `0` chunk, trailers if any, then finish |
| `1xx`, `204`, `304` response, or response to `HEAD` | **No message body**, even though certain metadata may still be present |
| Successful `2xx` response to `CONNECT` | Switches to tunnel after headers; no longer read as an ordinary HTTP response body |
| Response permitted a body with neither `Content-Length` nor `Transfer-Encoding` | Body is **close-delimited**: ends when connection closes, hard to distinguish from error disconnect |

This table summarizes common cases and does not replace the **precedence order of framing rules** and invalid-message handling in RFC 9112. Specifically:

- **Do not send `Content-Length` together with `Transfer-Encoding` in one HTTP/1.1 message.** Intermediaries handling the two signals differently create inconsistent delimitation risks.
- Do not assume seeing `Content-Length` guarantees the response has a body. For instance, a response to a `HEAD` request **has no body**; the length value, if sent and valid, describes the corresponding `GET` response.
- `204 No Content` and `304 Not Modified` responses **carry no body**. Attempting to read JSON immediately after the empty line is wrong.
- Receiving all body bytes is the HTTP/framing layer's job; only afterward do you decode content per `Content-Encoding` and parse per `Content-Type`.

### 6.1. Chunked: The Empty Line Still Only Separates Headers and Body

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

After the headers, the HTTP/1.1 body bytes are encoded using the `chunked` transfer coding. `4` and `5` are the byte counts of each chunk (in hexadecimal); `0` is the last-chunk, followed optionally by trailers and a final empty line. Once **chunked framing is stripped**, the application receives `Wikipedia` (9 ASCII bytes). The empty line ending the header section **is not enough** to know where a chunked message ends.

### 6.2. Scenario with Two Responses for One Request

A client sending a request with a body and `Expect: 100-continue` may receive an interim response followed by the final response:

```http
HTTP/1.1 100 Continue

```

```http
HTTP/1.1 201 Created
Location: /orders/42
Content-Length: 0

```

These two blocks are **two separate HTTP responses**. For `100 Continue`, the empty line ending the headers also ends the interim response because `1xx` has no body. Afterward, the server can proceed to send the final response. Do not use the count of empty lines to deduce how many transactions succeeded.

## 7. Process for Reading Messages and Isolating Errors

Read in the following **byte order**, without skipping a step:

1. **Confirm the version:** Is the data under inspection truly HTTP/1.1 text or just a DevTools rendering of HTTP/2/3? HTTP/2/3 use frames and pseudo-headers; do not look for `GET ... HTTP/1.1` lines in HTTP/2/3 streams.
2. **Read the start-line:** for requests, extract method, request target, HTTP version; for responses, extract version, status code, and reason phrase if any.
3. **Read the field lines:** line by line until the empty line; check names, `:`, line endings, `Host`, representation metadata, and framing.
4. **Consume the empty line properly:** `CRLF` after the last field, or `CRLF` right after the start-line if there are no fields (for messages where that is valid).
5. **Apply framing:** determine whether a body exists and, if so, how many exact bytes or chunks, taking special methods/statuses into account.
6. **Unwrap the representation layer:** only after framing do you handle `Content-Encoding` and parse JSON, text, or formats described in `Content-Type`.
7. **Match response to request:** inspect status, redirect `Location`, caching `ETag`/`If-None-Match`, and content negotiation fields in the context of the transaction.

| Observed Symptom | Section to Inspect | Typical Bug |
| --- | --- | --- |
| API hits wrong route | Request line, `Host` | Incorrect method, path, query, or authority |
| Server returns `400` before app logic | Start-line, field syntax, and empty line | Malformed field, missing/invalid `Host`, folded header |
| Client assumes there is no body | Header terminator and framing | Confusing empty line with end of entire message |
| Reads part of body then hangs | `Content-Length` or chunked framing | Declared length mismatches actual bytes or missing final chunk |
| Client misreads next message | Byte count and body boundary | Over-reading past `Content-Length`, improper chunked decoding |
| Cache fails to update | `If-None-Match`, `ETag`, `Cache-Control`, status `304` | Confusing metadata with body; `304` inherently has no content |
| Client follows wrong redirect | `3xx` status and `Location` | Treating `Location` as a request line instead of response metadata |
| JSON parsing fails | `Content-Type`, post-framing data | Actual format differs from metadata, missing or truncated body |

### Observing with `curl`

```bash
curl --http1.1 -v -i https://example.org/
```

`--http1.1` requests HTTP/1.1; `-v` displays request/response and connection details; `-i` includes response headers in the output. On some PowerShell setups, use `curl.exe` to invoke the real curl binary. With HTTPS, this text is **information after the tool decrypts TLS**, not HTTP bytes directly visible on an encrypted network wire.

To view a tool-level trace, you can use:

```bash
curl --http1.1 --trace-ascii - https://example.org/
```

Traces may contain cookies, tokens, or private data; share them only after redacting sensitive values. When checking `\r\n` sequences, remember that traces/DevTools often **render** messages; distinguish text presentation from actual wire bytes.

## 8. Self-Check

**Question 1.** In the example below, which line terminates the header section?

```text
GET /a HTTP/1.1\r\n
Host: example.test\r\n
Accept: text/plain\r\n
\r\n
```

**Answer:** The final `\r\n`—that is, the **empty line after the `Accept` field**—terminates the headers. The `CRLF` on preceding lines only terminates each respective line.

**Question 2.** Is `HTTP/1.1 404 Not Found` a field or a start-line?

**Answer:** It is a **status line**, the response form of a start-line. `404` is the status code; the reason phrase `Not Found` is not a field.

**Question 3.** Are `X-Flag: ` and an empty line the same thing?

**Answer:** No. `X-Flag: ` has a field name and `:`, so it is still a field line (with an empty value). An empty line consists solely of `CRLF` and terminates the header section.

**Question 4.** A body contains `\r\n\r\n` in the middle. Can that be treated as the end of the message?

**Answer:** No. Those can simply be **body data bytes**. Framing (byte length, chunked, or applicable rules) must be used to know when the body ends.

**Question 5.** A `POST` declares `Content-Length: 14` with body `hello\r\n\r\nworld` (using CRLF notation). Is the length accurate?

**Answer:** Yes: `hello` (5) + two `CRLF` pairs (4) + `world` (5) = **14 bytes**.

**Question 6.** The response to `HEAD /file` has `Content-Length: 4096`. Should 4,096 bytes of content be read after the empty line?

**Answer:** No. A response to `HEAD` **has no body**, even though a valid `Content-Length` can describe the size of the corresponding `GET` response.

**Question 7.** In HTTP/2, does a request have a `GET /x HTTP/1.1` start-line terminated by `CRLF`?

**Answer:** No. HTTP/2 encodes method and target via pseudo-headers like `:method` and `:path` in a HEADERS frame. The text-line format is HTTP/1.1 syntax.

## Key Takeaways

When reading HTTP/1.1, identify **one start-line**, then **field lines terminated by CRLF**, then **an empty line** terminating the header section. After the empty line, a byte body may follow; whether a body exists and how far to read depends on **framing and method/status semantics**. Confusing the empty line separating headers with the end of the entire message leads to errors when analyzing caching, redirects, content negotiation, or transport failures.

### Standards References

- [RFC 9112 — HTTP/1.1](https://www.rfc-editor.org/rfc/rfc9112): request/status line syntax, field lines, CRLF, message body, and framing.
- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110): methods, statuses, HTTP fields, content, caching, and redirects.
- [RFC 9113 — HTTP/2](https://www.rfc-editor.org/rfc/rfc9113) and [RFC 9114 — HTTP/3](https://www.rfc-editor.org/rfc/rfc9114): how the same HTTP semantics map to frames and streams instead of HTTP/1.1 text lines.
