# CRLF Line Endings and Their Role in HTTP Message Delimitation

When viewing an HTTP/1.1 request, you typically see lines like `GET / HTTP/1.1`, `Host: example.test`, an empty line, and sometimes JSON below. The empty line looks simple, yet the receiver must process it at the **byte** level to separate control data, HTTP fields, and application data. The core symbol is **CRLF**: the byte pair used to terminate syntactic lines in HTTP/1.1.

**CRLF solves line delimitation and terminating the header section; it does not by itself solve delimiting the entire message when the message has a body.** To know where the body ends, clients, servers, and proxies must also rely on the method, status code, and framing rules such as `Content-Length`, `Transfer-Encoding: chunked`, or closing the connection.

Understanding this exact boundary is highly practical when debugging client–server communication: wrong URL/method requests, unexpected status codes, caching/redirects, content negotiation, hanging APIs, or truncated bodies. This lesson focuses on the **HTTP/1.1** message format; HTTP/2 and HTTP/3 use different framing.

## 1. What Is CRLF?

**CRLF = Carriage Return + Line Feed**, consisting of two consecutive bytes:

| Symbol | Full Name | Hexadecimal Value | Decimal Value | Common Escape |
| --- | --- | --- | --- | --- |
| CR | Carriage Return | `0D` | `13` | `\r` |
| LF | Line Feed | `0A` | `10` | `\n` |
| CRLF | CR followed by LF | `0D 0A` | Two bytes | `\r\n` |

When we write `\r\n` in documentation or source code, this is **notation** for two bytes. An HTTP/1.1 stream on the wire carries byte `0x0D` followed by `0x0A`, not four visible characters `\`, `r`, `\`, `n`.

For example, the displayed line:

```http
GET /health HTTP/1.1
```

When terminated properly per HTTP/1.1, the trailing bytes at the end of the line are:

```text
GET /health HTTP/1.1\r\n
                    ^^^^
                    CR LF (0D 0A)
```

Markdown or terminals can render a line break identically for both LF and CRLF, so **visually inspecting text is not enough to confirm actual bytes**. To confirm, inspect the data at the byte level or via an appropriate trace.

## 2. Where Does CRLF Appear in HTTP/1.1 Structure?

An HTTP/1.1 message is serialized in the general form:

```text
START-LINE\r\n
Header-Name: value\r\n
Another-Header: value\r\n
\r\n
[MESSAGE BODY if present]
```

Bracketed parts are annotations only, not protocol content. The components relate as follows:

| Component | Terminating Boundary | Role |
| --- | --- | --- |
| **Start-line** | First `CRLF` after the start-line | States the request's method and target, or the response's status code |
| **Each field line** | `CRLF` terminating the field line | Separates HTTP fields inside the header section |
| **Header section** | **An empty line**, i.e., a `CRLF` after the last field or immediately after the start-line if there are no fields | Signals the parser to switch from header-reading mode to body determination |
| **Message body** | Determined by **message framing** | Holds optional data bytes, which may themselves include `CRLF` |
| **Entire message** | After the last properly delimited body byte, or right at the end of headers when no body exists | Allows the receiver to know when it can begin parsing the next message |

Abridged grammar from the HTTP/1.1 model (referencing RFC 9112):

```abnf
HTTP-message = start-line CRLF
               *( field-line CRLF )
               CRLF
               [ message-body ]

start-line   = request-line / status-line
request-line = method SP request-target SP HTTP-version
status-line  = HTTP-version SP status-code SP [ reason-phrase ]
```

`SP` is a single space (hex byte `20`), and `*` means 0 or more repetitions in ABNF syntax. Do not treat `CRLF` as a field or an "end-of-file" marker; it is a **line delimiter** at protocol-defined positions.

```mermaid
flowchart TD
    A["Receive HTTP/1.1 bytes"] --> B["Read start-line until CRLF"]
    B --> C["Read field line until CRLF"]
    C --> D{"Line just read empty?"}
    D -->|No| C
    D -->|Yes| E["Header section complete"]
    E --> F["Determine body via method, status, framing"]
    F --> G{"Has body?"}
    G -->|No| H["Message complete"]
    G -->|Yes| I["Read exact bytes/chunks or until connection close"]
    I --> H
```

## 3. The Empty Line: End of the Header Section

Suppose a client sends a bodyless `GET` request:

```http
GET /products?category=book HTTP/1.1
Host: shop.example.test
Accept: application/json

```

Here is the byte-level notation for the same content:

```text
GET /products?category=book HTTP/1.1\r\n
Host: shop.example.test\r\n
Accept: application/json\r\n
\r\n
```

Each landmark has its own role:

1. The `CRLF` after `HTTP/1.1` ends the **request line**, not the whole request.
2. The `CRLF` after `Host: ...` ends the first **field line**.
3. The `CRLF` after `Accept: ...` ends the second **field line**.
4. The `CRLF` **standing alone on its own line** signals that **no more field lines remain**. From here, the parser applies body rules.
5. Because this is a request with neither `Transfer-Encoding` nor `Content-Length`, the message body length is determined to be **0 bytes**; the request ends right after the empty line.

After the last field, we commonly see the sequence:

```text
Accept: application/json\r\n\r\n
                        └───┘└───┘
                        end   empty line
                        of    terminating
                        field header
```

In practice, `\r\n\r\n` is called the **header terminator**: one CRLF ends the last field line, and one CRLF forms the empty line. However, do not build a parser simply by searching for this sequence anywhere in the input. The parser must track whether it is reading the **start-line, a field line, or the body**, and enforce limits on received sizes and formats.

### 3.1. An Empty Line Differs from a Field with an Empty Value

Consider two notated lines:

```text
X-Trace: \r\n
\r\n
```

`X-Trace: ` is a **field line** because it has a field name and a colon `:`. Its value can be empty. The `\r\n` on the next line has no field name, so it is the **empty line terminating the header section**. Whether an empty value is **semantically** allowed depends on each field's definition, but **syntactically**, the two lines are completely different.

### 3.2. What If the Header Section Contains No Fields?

An HTTP response can contain only a status line and an empty line:

```text
HTTP/1.1 204 No Content\r\n
\r\n
```

After the status line's `CRLF`, the next `CRLF` directly terminates the header section. A `204` response carries no message body, so the message also ends right there.

An ordinary HTTP/1.1 request **must not omit the `Host` field**: clients must send `Host`, and servers must handle missing, duplicate, or invalid `Host` requests according to protocol rules. Therefore, do not use a fieldless request as an example of a valid HTTP/1.1 request.

## 4. CRLF in Requests and Responses: Similar Form, Different Control Data

CRLF terminates lines in both message types; only the start-line differs in syntax.

**Request:**

```http
POST /v1/orders HTTP/1.1
Host: api.example.test
Accept: application/json
Content-Type: application/json
Content-Length: 18

{"sku":"A1","q":1}
```

**Response:**

```http
HTTP/1.1 201 Created
Location: /v1/orders/42
Content-Type: application/json
Content-Length: 19

{"id":42,"ok":true}
```

| Message Region | Request | Response |
| --- | --- | --- |
| Start-line | `POST /v1/orders HTTP/1.1` — method, target, version | `HTTP/1.1 201 Created` — version, status, reason phrase |
| Field lines | `Host`, `Accept`, `Content-Type`, `Content-Length` | `Location`, `Content-Type`, `Content-Length` |
| Empty line | Separates request fields from request body | Separates response fields from response body |
| Body | Input JSON for the server | Result JSON returned by the server |
| How body end is known | Read **18 bytes** per `Content-Length` | Read **19 bytes** per `Content-Length` |

The request JSON `{"sku":"A1","q":1}` is exact **18 ASCII bytes**; the response JSON `{"id":42,"ok":true}` is **19 ASCII bytes**. Any trailing newline displayed by the code block after the closing brace **is not part of the body** in this example.

**Two delimitation mechanisms appear together:** `CRLF` separates **syntactic lines**; `Content-Length` determines the **number of body bytes**. Both are necessary for an HTTP/1.1 parser to read messages accurately from a byte stream.

## 5. Why Cannot CRLF Be Used to Find the End of the Body?

A body is not necessarily text. It can be JSON, a JPEG image, a PDF file, gzip data, or an arbitrary byte sequence. Even when a body is text, the text itself can contain CRLF and empty lines.

Look at a request whose text body is written in byte notation:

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

The **body** is `hello\r\n\r\nworld`, with length:

| Body Segment | Byte Count |
| --- | ---: |
| `hello` | 5 |
| First `\r\n` | 2 |
| Second `\r\n` | 2 |
| `world` | 5 |
| **Total** | **14** |

If a parser looks for an empty line after the headers and **assumes that marks the end of the body**, it will under-read the payload. If a parser scans for the next `\r\n\r\n` sequence to stop the body, it will likewise terminate prematurely in the middle of the data. Both approaches fail: as soon as the parser enters the body, `CRLF` can simply be **body data**.

### 5.1. Length Must Be Counted in Bytes, Not Characters

```http
HTTP/1.1 200 OK
Content-Type: text/plain; charset=utf-8
Content-Length: 9

Xin chào
```

`Xin chào` has 8 visible characters but is encoded as **9 UTF-8 bytes**: six ASCII characters `Xin ch` (6 bytes), `à` (2 bytes), `o` (1 byte). `Content-Length`, when used as the HTTP/1.1 body length, is measured in bytes of transmitted data, not Unicode character count, lines, JSON items, or characters rendered by a terminal.

When content has `Content-Encoding: gzip`, the transmitted body holds the encoded representation data; its length is measured in **bytes after content coding**, not characters or decompressed size.

## 6. After the Empty Line, How Does HTTP/1.1 Determine the End of a Message?

HTTP/1.1 is a byte-stream protocol capable of transmitting multiple sequential messages over a single connection. Recipients must therefore apply strict **message framing** rules instead of guessing from line breaks.

| Case | How Is the Body After the Empty Line Delimited? |
| --- | --- |
| Response to a `HEAD` request | **No body**, even if a length field describes the corresponding `GET` response |
| `1xx`, `204`, `304` responses | **No body** |
| Successful `2xx` response to `CONNECT` | Switches to a **tunnel** after headers; do not read further as an HTTP response body |
| `Transfer-Encoding` present and final transfer coding is `chunked` | Read each chunk; terminates upon reading last-chunk, trailers, and final empty line |
| Valid, permitted `Content-Length`, not overridden by transfer coding | Read **N bytes exactly** |
| Request with neither `Transfer-Encoding` nor `Content-Length` | Body length is **0 bytes** |
| Response permitted a body with neither length-delimiting field | Read until **connection closes** (*close-delimited*) |

This table is a quick reference for common cases; **precedence order and invalid situations** must be handled fully per RFC 9112. For example, do not assume seeing `Content-Length` guarantees a body exists: responses to `HEAD` or `304` still carry no body.

### 6.1. With `Content-Length`: CRLF Only Marks the Start

Example:

```text
POST /echo HTTP/1.1\r\n
Host: api.example.test\r\n
Content-Type: text/plain\r\n
Content-Length: 5\r\n
\r\n
Hello
```

After consuming the CRLF terminating the header section, the parser knows the next **5 bytes** belong to the body. It reads `Hello` and finishes the message. If the connection stays open and new bytes arrive later, those bytes cannot automatically become a tail appended to this body.

Conversely, if the connection closes after reading only 3 of the 5 bytes, the message is **incomplete**. The recipient must report a transport/incomplete-body error rather than silently truncating `Content-Length` and treating `Hel` as a valid complete body.

### 6.2. With `Transfer-Encoding: chunked`: CRLF Also Participates in Chunk Framing

HTTP/1.1 allows transmitting a message body as chunks; each regular chunk has a **size line**, that exact length of data, and a **CRLF ending the chunk data**. The last-chunk has size `0`; an optional trailer section can follow, ending with an empty line.

Response example (line breaks represent CRLF in the wire format):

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

The chunked-encoded body has these corresponding bytes:

```text
4\r\n
Wiki\r\n
5\r\n
pedia\r\n
0\r\n
\r\n
```

Here:

1. `4` and `5` are each chunk's byte count written **in hexadecimal**.
2. The CRLF after the size number ends the **chunk-size declaration line**, not the message.
3. The CRLF after `Wiki` or `pedia` belongs to the **chunked framing layer**, and does not become characters in the application content.
4. `0\r\n` is the last-chunk; the final `\r\n` terminates the empty trailer section.
5. After stripping chunked framing, the application content is exactly `Wikipedia`, **9 ASCII bytes** long.

If trailer fields exist, they appear **after the last-chunk**:

```text
0\r\n
X-Checksum: demo\r\n
\r\n
```

`X-Checksum` is only an illustrative field name, **not a standard checksum mechanism**. The final empty line terminates the trailer section. Do not place information needed for routing, authentication, or safe handling before receiving the body inside trailers, because it may not be available in time or preserved by intermediaries.

**Syntax warning:** Senders must never generate a single HTTP/1.1 message containing both `Transfer-Encoding` and `Content-Length`. Conflicting signals can cause proxies and origin servers to disagree on boundaries, creating request smuggling risks. Recipients must strictly follow RFC 9112 rules, including error handling and required connection closure conditions.

### 6.3. With Close-Delimited Responses

If a response can carry a body but has neither `Content-Length` nor `Transfer-Encoding`, connection closure can delimit the body:

```http
HTTP/1.1 200 OK
Connection: close
Content-Type: text/plain

done
```

The server transmits the bytes `done` and closes the connection. The CRLF before `done` only marks the end of the headers. **Closing the connection** terminates the body. This method is less reliable than explicit length delimitation because the receiver has trouble distinguishing intentional server closure from a mid-transfer network disconnect.

### 6.4. Bodyless Messages: The Empty Line Is Also the End of the Message

Example:

```http
HTTP/1.1 204 No Content
Cache-Control: no-store

```

With status `204`, the response **has no body**. Another example is `304 Not Modified` in cache validation: the response can carry `ETag`, `Cache-Control`, and relevant metadata yet **carries no representation body**. The empty line terminating the headers also terminates the message in these cases.

Similarly, a response to `HEAD` has no body; if a valid `Content-Length` is present, its value may describe the length of the corresponding `GET` response. Never try to read N more bytes of a `HEAD` response after the empty line.

## 7. CRLF, Persistent Connections, and Concatenating Two Consecutive Messages

HTTP/1.1 connections can usually **persist** after a transaction to carry subsequent requests and responses. TCP is a **byte stream** and does not guarantee that one socket read corresponds to one HTTP line or one complete message. One `recv` might yield half a header line; another might contain the rest of the headers, the entire body, and the initial bytes of the next message.

The example below illustrates two **separate requests** sent sequentially on the same connection, without mixing in response traffic:

```text
POST /echo HTTP/1.1\r\n
Host: api.example.test\r\n
Content-Length: 5\r\n
\r\n
HelloGET /health HTTP/1.1\r\n
Host: api.example.test\r\n
\r\n
```

In the displayed sequence, `Hello` is the **5-byte body** of the first request. Immediately after the byte `o` is the letter `G` starting the second request's request line—**there does not need to be a CRLF inserted between the two messages**. The parser knows where to split because the first request had `Content-Length: 5` and read exactly 5 bytes.

That is why you cannot write a parser that "reads until an empty line to finish a request, then waits for another CRLF to start the next request." Message boundaries must be calculated from semantics and framing, not intuition about text layout.

### A Simple State Machine to Visualize

```text
START_LINE
  └─ encounter CRLF → HEADER_LINES
                        ├─ field line + CRLF → HEADER_LINES
                        └─ empty line CRLF → BODY_FRAMING
                                               ├─ no body → MESSAGE_DONE
                                               ├─ content-length → READ_N_BYTES → MESSAGE_DONE
                                               ├─ chunked → READ_CHUNKS_AND_TRAILERS → MESSAGE_DONE
                                               └─ close-delimited response → READ_UNTIL_CLOSE
MESSAGE_DONE
  └─ if valid bytes remain on connection → START_LINE of next message
```

This is a **mental model**, not a production parser: real implementations must enforce start-line/header size limits, handle malformed messages, limit resources, and cover RFC 9112 edge cases.

## 8. What Bugs Can CRLF Discrepancies Cause?

HTTP systems commonly traverse multiple components: client → proxy/load balancer → gateway → server. If those components **disagree on where lines, headers, or bodies end**, the exact same byte stream can be parsed into different messages.

| Discrepancy | Possible Consequence | Correct Handling |
| --- | --- | --- |
| Sending bare LF (`0A`) instead of CRLF | Strict parsers reject or components parse differently | HTTP/1.1 senders **must emit CRLF**; do not rely on recipient tolerance |
| Space before `:` in header, e.g. `Host : example.test` | Invalid request, likely rejected with `400` | Place field name flush against `:`; validate syntax before sending |
| Indented continuation line (*obs-fold*) | Parsing differences across proxies, metadata corruption risks | Never emit obs-fold; use modern single-line header syntax |
| Missing header terminator | Receiver keeps waiting for field lines, hangs, or reports incomplete message | Emit the exact `CRLF` empty line after the final field |
| Treating CRLF inside body as end of message | Body truncated; remaining bytes misread as next message | Switch to body-reading mode and apply framing |
| `Content-Length` mismatches actual byte count | Under-reading/over-reading, hanging, or corrupting next request | Measure encoded bytes; report errors on truncated streams |
| Both `Transfer-Encoding` and `Content-Length` present | Hops may disagree on message boundary | Follow RFC 9112 and safely handle conflicting messages |

### 8.1. Is a Bare LF Acceptable?

RFC 9112 allows **some recipients** to recognize a single `LF` byte as a line terminator for compatibility, ignoring an immediately preceding `CR`. However, that is **bounded recipient tolerance**; senders must generate HTTP/1.1 with standard `CRLF`. Never design a system assuming every proxy accepts bare LF.

### 8.2. CRLF Injection and Message Misdelimitation

If an application takes untrusted user input and concatenates it directly into **header names/values or start-lines**, CRLF bytes can be abused to inject extra field lines or alter boundary parsing. Likewise, parsers disagreeing on body length can lead to **request smuggling**.

At the application layer, use a reliable HTTP library to build headers and messages, validate values placed into fields, and avoid concatenating raw HTTP strings from untrusted input. At the proxy/server layer, enforce consistent RFC 9112 message delimitation, cap line/field sizes, and handle conflicting requests unambiguously.

## 9. Distinguishing HTTP/1.1 Boundaries from HTTP/2, HTTP/3, and TLS

CRLF belongs to **HTTP/1.1 line serialization syntax**, not a universal delimiter across all HTTP versions.

| Environment | How Control Data / Fields Are Carried | Is CRLF the HTTP Header Delimiter? |
| --- | --- | --- |
| HTTP/1.1 | Textual start-line and field lines, terminated by CRLF | **Yes** |
| HTTP/2 | HEADERS frame with pseudo-headers `:method`, `:path`, `:status`; DATA frame for body | **No**; HTTP/2 framing defines boundaries |
| HTTP/3 | HEADERS/DATA frames on QUIC streams, fields compressed with QPACK | **No**; HTTP/3 framing defines boundaries |
| HTTP/1.1 over HTTPS | Same HTTP/1.1 syntax, but bytes are encrypted under TLS | **Yes inside decrypted HTTP data**, not directly visible in TLS packets |

HTTP/2 and HTTP/3 preserve request–response semantics: the client sends method, target URI, fields, and optional content; the server returns status, fields, and optional content. Any `CR` or `LF` bytes inside HTTP/2/3 content are merely content data, **never protocol-level header terminators**.

Some DevTools show HTTP/2 "headers" as readable lines. That is **how the tool presents them**; it does not mean `GET /path HTTP/1.1\r\n` was actually sent on the wire.

## 10. Hands-On Observation and Self-Check

To observe an HTTP/1.1 transaction using `curl`:

```bash
curl --http1.1 -v -i https://example.org/
```

- `--http1.1`: requests HTTP/1.1.
- `-v`: shows request/response info and connection progress in log form.
- `-i`: prepends response headers to the output.

On Windows PowerShell, use `curl.exe` to call the actual curl executable. With HTTPS, the log displayed by `curl` is data **decrypted and interpreted** by the tool, not literal plaintext HTTP lines inside encrypted network packets. Traces can contain cookies, tokens, and sensitive info, so redact them before sharing.

When inspecting a message, answer step by step: (1) which CRLF ends the start-line, (2) which lines are fields, (3) which CRLF creates the empty line ending the headers, (4) whether the method/status permits a body, (5) which rule determines the final byte of the body, and (6) when it is safe to read the next message.

### Exercise 1 — Identify the Empty Line

```text
GET /x HTTP/1.1\r\n
Host: example.test\r\n
Accept: text/plain\r\n
\r\n
```

**Question:** Which `CRLF` marks the end of the header section?

**Answer:** The standalone `CRLF` **after the `Accept` line**. The CRLFs at the end of the request line and fields only terminate their own respective lines.

### Exercise 2 — Empty Value

```text
X-Flag: \r\n
\r\n
```

**Question:** How many field lines and how many empty lines are there?

**Answer:** One **field line** `X-Flag: ` with an empty value and one **empty line** terminating the header section. The two lines play different roles.

### Exercise 3 — CRLF Inside the Body

A request body is `hello\r\n\r\nworld`, with `Content-Length: 14`.

**Question:** Can the parser stop after `hello\r\n\r\n`?

**Answer:** No. The body is 14 bytes long: `hello` (5) + two CRLFs (4) + `world` (5). All 14 bytes must be read.

### Exercise 4 — Back-to-Back Messages

```text
POST /x HTTP/1.1\r\n
Host: example.test\r\n
Content-Length: 3\r\n
\r\n
abcGET /y HTTP/1.1\r\n
Host: example.test\r\n
\r\n
```

**Question:** Which message does the `G` byte after `abc` belong to?

**Answer:** The `G` byte begins the second request because the first request has a body of exactly **3 bytes**. No CRLF needs to be inserted between the body `abc` and the next request line.

### Exercise 5 — Contentless Response

```http
HTTP/1.1 304 Not Modified
ETag: "catalog-v7"

```

**Question:** Should the client wait for JSON after the empty line?

**Answer:** No. `304` has no response body; cache revalidation uses metadata like `ETag` and the matching stored representation.

### Exercise 6 — Chunked vs. Application Data

After a `Transfer-Encoding: chunked` header, the body bytes are:

```text
3\r\n
abc\r\n
0\r\n
\r\n
```

**Question:** How many bytes of content are passed to the application?

**Answer:** **3 bytes** `abc`. The size line, framing CRLFs, and last-chunk are not application content.

## Key Takeaways

In HTTP/1.1, **CRLF (`0D 0A`) terminates the start-line and every field line**; an **empty CRLF line** terminates the header section. From there, **framing** determines whether a body exists and how long it is—via method/status, `Content-Length`, chunked encoding, or connection closure. A body can perfectly well contain CRLF, so you must never rely on an empty line to find the end of the whole message. Accurate delimitation prevents under-reading, over-reading, mismatched responses, and processing inconsistencies across client–proxy–server hops.

### Standards References

- [RFC 9112 — HTTP/1.1](https://www.rfc-editor.org/rfc/rfc9112): line syntax, CRLF, whitespace, message framing, `Content-Length`, chunked encoding, and trailers.
- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110): methods, statuses, fields, and content.
- [RFC 9113 — HTTP/2](https://www.rfc-editor.org/rfc/rfc9113): frames, header blocks, and pseudo-headers.
- [RFC 9114 — HTTP/3](https://www.rfc-editor.org/rfc/rfc9114): HTTP messages over QUIC.
