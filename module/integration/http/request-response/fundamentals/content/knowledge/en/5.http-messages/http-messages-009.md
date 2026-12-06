# Trailer Fields and Where They Are Used in HTTP

Normally, when reading HTTP request–response exchanges, you see fields like `Host`, `Content-Type`, or `ETag` placed **before the content** inside the header section. However, HTTP also supports **trailer fields**: HTTP fields transmitted **after the content** of a message, in a region called the *trailer section*.

Trailers are useful when **a field's value can only be known after sending or processing all of the content**, such as timing metrics for a streaming task. A trailer is **not** a new request or response, not JSON data inside the body, and not a "final header" before the ordinary empty line.

In this lesson, we will locate exactly where trailers sit in HTTP/1.1, why they are tied to *chunked framing*, how trailers are represented in HTTP/2 and HTTP/3, how a client signals readiness to accept trailers, and what information **must not depend on trailers**. This helps diagnose issues when reading requests, responses, caching, redirects, content negotiation, and mid-stream truncation.

## 1. Where Do Trailers Sit? Comparing Headers, Content, and Trailers

Semantically, an HTTP message can contain:

1. **Control data:** a request carries method and target resource; a response carries status code.
2. **Header section:** HTTP fields available at the start of the message.
3. **Content:** the message's data bytes, if any.
4. **Trailer section:** HTTP fields sent at the end, after content, if present and permitted.

```mermaid
flowchart TD
    A["Start HTTP message"] --> B["Control data: method/target or status"]
    B --> C["Header section: known upfront"]
    C --> D["Content: transferred data"]
    D --> E["Trailer section: extra info known late"]
    E --> F["End of message"]
```

| Component | When Does It Appear? | Examples | Role |
| --- | --- | --- | --- |
| **Request/status line** (HTTP/1.1) | Start of message | `GET /report HTTP/1.1`, `HTTP/1.1 200 OK` | Control data, not a trailer |
| **Header field** | Before content | `Content-Type: text/plain` | Metadata or instructions needed upfront |
| **Content** | After headers, if present | `HelloWorld` | Message data bytes |
| **Trailer field** | After content, if present | `Server-Timing: db;dur=12.5` | Supplementary info supplied at the end of the message |

Key takeaway: **header fields and trailer fields both share the name/value semantics of HTTP fields**, yet **differ in position and when they become usable**. Recipients must never assume trailer information is available when beginning to process content.

## 2. HTTP/1.1: Trailers Appear in Chunked-Encoded Messages

To see exactly where trailers live in HTTP/1.1, you must understand `Transfer-Encoding: chunked`. Chunked framing breaks the **message body on the wire** into individual sized chunks. After the final chunk, a trailer section may be sent.

### 2.1. Example Response with a Trailer

Client requests:

```http
GET /report HTTP/1.1
Host: api.example.test
Accept: text/plain
TE: trailers
Connection: TE

```

Server returns response:

```http
HTTP/1.1 200 OK
Content-Type: text/plain
Transfer-Encoding: chunked
Trailer: Server-Timing

5
Hello
5
World
0
Server-Timing: db;dur=12.5

```

In the two code blocks above, blank lines and line breaks are formatted for readability. On a real HTTP/1.1 byte stream, syntactic line endings are **CRLF**.

**Breakdown in order of receipt:**

1. `HTTP/1.1 200 OK` is the response **status line**.
2. `Content-Type: text/plain` is a **header field** describing the media type.
3. `Transfer-Encoding: chunked` specifies HTTP/1.1 message body framing.
4. `Trailer: Server-Timing` is a **header field announcing the field name expected to appear in the trailers**. It **does not contain the value** `db;dur=12.5`.
5. The empty line ends the **header section**.
6. A chunk of size `5` carries the five bytes `Hello`; the next chunk carries five bytes `World`.
7. A chunk of size `0` marks the **end of the data chunks**, after which the **trailer section** begins.
8. `Server-Timing: db;dur=12.5` appears inside the trailer section.
9. The final empty line terminates the trailer section and the message.

After stripping chunked framing, **the application content is solely `HelloWorld`, 10 ASCII bytes long**. The `5`, `0`, and trailer field lines **are not content characters**.

### 2.2. Exact Byte-Level View

The chunked-encoded response body written with escape notation:

```text
5\r\n
Hello\r\n
5\r\n
World\r\n
0\r\n
Server-Timing: db;dur=12.5\r\n
\r\n
```

In this example, each `\r\n` represents **two bytes CR (0D) and LF (0A)**, not four printed characters.

| Byte Sequence or Line | Which Section? | Is It Application Content? |
| --- | --- | --- |
| `5\r\n` | Chunk-size line | No |
| `Hello` | Chunk 1 data | **Yes**, 5 bytes |
| `\r\n` after `Hello` | Chunked framing delimiter | No |
| `5\r\n` and `World\r\n` | Chunk 2 and its framing | Only `World`, 5 bytes |
| `0\r\n` | Last-chunk | No |
| `Server-Timing: db;dur=12.5\r\n` | Trailer field line | No |
| Final `\r\n` | Terminates trailer section | No |

Abridged grammar per RFC 9112:

```abnf
chunked-body    = *chunk last-chunk trailer-section CRLF
chunk           = chunk-size [ chunk-ext ] CRLF chunk-data CRLF
last-chunk      = 1*("0") [ chunk-ext ] CRLF
trailer-section = *( field-line CRLF )
```

These rules give a precise answer to "where do trailers sit?": **after the `0` last-chunk and before the CRLF line terminating the trailer section**. The trailer section can be empty; an ordinary chunked response is not required to contain trailers.

### 2.3. Trailers Are Not Part of the Downloaded JSON, Image, or File

Suppose a message body contains JSON `{"ok":true}`. When sent via chunked encoding, that JSON string is **11 ASCII bytes**. Any trailer fields appearing after the last-chunk **must not be appended to the JSON string** before parsing:

```text
HTTP/1.1 200 OK\r\n
Content-Type: application/json\r\n
Transfer-Encoding: chunked\r\n
Trailer: Server-Timing\r\n
\r\n
B\r\n
{"ok":true}\r\n
0\r\n
Server-Timing: app;dur=9\r\n
\r\n
```

`B` here is `11` in hexadecimal, matching the exact JSON length. The JSON parser receives **only** `{"ok":true}`; the `B`, `0`, and `Server-Timing` bytes belong to framing and trailers. If a parser appends trailers onto JSON, it creates invalid data itself.

## 3. Three Easily Confused Names: `Trailer`, Trailer Field, and `TE`

In the HTTP/1.1 example, we saw `Trailer: Server-Timing`, `Server-Timing: db;dur=12.5`, and `TE: trailers`. They serve **distinct purposes**.

| Component | Where? | Who Typically Sends It? | Purpose |
| --- | --- | --- | --- |
| **`Trailer` header field** | **Header section** before body | Sender of a message with trailers | Announces the **names** of fields expected to appear after content |
| **Actual trailer field** | **Trailer section** after content | Sender of a message with trailers | Carries the trailing **value**, e.g., `Server-Timing: db;dur=12.5` |
| **`TE: trailers`** | **Request header** | Client | Signals willingness/ability to handle trailers in the response; does not force the server to send them |
| **`Connection: TE`** (HTTP/1.1) | Request header | Client sending `TE` | Marks `TE` as hop-by-hop for the current connection hop |
| **`Transfer-Encoding: chunked`** | HTTP/1.1 message header | Sender | Defines chunked transfer framing and the trailer section location |

### 3.1. `Trailer: Name` Is Advance Notice, Not a Trailer

```http
Trailer: Server-Timing
```

This line belongs to the **header section**. It only states *which field name is expected at the end*; it does not replace the `Server-Timing: ...` line appearing at the end. A name listed in `Trailer` is no guarantee that the recipient will actually receive that trailer in every case: the message might be cut off mid-stream, or an intermediary might strip trailers.

Senders **should** list expected trailer names via `Trailer` where appropriate, yet applications must not treat this as enforcing a hard requirement that the trailer must arrive for the request to succeed.

### 3.2. `TE: trailers` Is a Reception-Capability Signal

In an HTTP/1.1 request:

```http
GET /report HTTP/1.1
Host: api.example.test
TE: trailers
Connection: TE

```

The client indicates it can accept trailers in the response. `TE` is a **hop-by-hop** field in HTTP/1.1, so the request also includes `Connection: TE`. A proxy may need to handle this signal **per hop**; you cannot assume the initial client's support for trailers guarantees every server or proxy along the path will supply or preserve trailers.

**Do not confuse `TE` with `Transfer-Encoding`:**

- `TE` describes transfer coding / trailer acceptance in responses in HTTP/1.1.
- `Transfer-Encoding` describes the transfer coding **currently applied to a specific message**.
- The token `trailers` in `TE` **is not** a transfer coding and does not mean the message is chunked.

In HTTP/2 and HTTP/3, `TE: trailers` has an **explicitly permitted exception**, yet **never send `Connection: TE`**, because `Connection` and HTTP/1.1 connection-specific fields are forbidden in HTTP/2/3.

## 4. When Should Information Be Placed in Trailers?

Trailers fit best when **a value cannot be known until near or after processing all of the content**, and that value is strictly **supplementary**, not essential to safely understanding or processing the message.

| Scenario | Why Sent Late? | Example Field | What to Keep in Mind |
| --- | --- | --- | --- |
| **Measuring streaming processing time** | Total duration or stage timing is known only upon completion | `Server-Timing` | Client must support reading trailers to use it |
| **Upload/download summary stats** | Processed record or byte counts known only at the end | An application-defined field | Never make summary stats a prerequisite for HTTP framing |
| **Integrity info computed as stream finishes** | Value must be computed across the full content | A digest field defined for this purpose, when used per spec | Does not replace TLS or authentication/authorization; verify per field spec |
| **Post-workflow auxiliary info** | Unavailable when headers were emitted | Well-defined supplementary metadata | May be stripped, ignored, or unexposed in client APIs |

Example where a server learns database query duration after streaming data:

```http
HTTP/1.1 200 OK
Content-Type: text/plain
Transfer-Encoding: chunked
Trailer: Server-Timing

4
done
0
Server-Timing: db;dur=12.5

```

The application content is `done` (4 ASCII bytes); `Server-Timing: db;dur=12.5` simply adds performance telemetry. The main outcome of the request must **never depend solely** on whether the client sees this trailer.

### 4.1. Trailers Can Also Appear in Requests

Not just responses—an HTTP/1.1 **chunked request** can also carry trailers:

```http
POST /ingest HTTP/1.1
Host: api.example.test
Content-Type: text/plain
Transfer-Encoding: chunked
Trailer: X-Upload-Stats

4
data
0
X-Upload-Stats: records=1

```

`X-Upload-Stats` is an **application-defined example name**, not a standard HTTP field. The request content is the four bytes `data`; the trailer supplies extra info after all content is sent. Depending on the environment, servers or proxies might not support request trailers, so critical data for authentication or deciding whether to accept a request **must not go here**.

## 5. What Should Not or Must Not Be Sent in Trailers?

Trailers arrive **too late** to affect decisions that must finish when message processing starts, such as routing, access control, or choosing how to parse content bytes. RFC 9110 restricts which fields may appear in the trailer section; recipients may also discard disallowed fields.

| Information Group | Why Not Rely on Trailers? | Examples |
| --- | --- | --- |
| **Framing** | Parser must know message boundaries before it can even locate trailers | `Content-Length`, `Transfer-Encoding` |
| **Routing / authority** | Server/proxy has already chosen the destination at the start of the request | `Host`, routing metadata |
| **Authentication / authorization** | Permission to receive/process data must be checked before ingesting the whole upload | `Authorization` and critical auth data |
| **Response control** | Client needs status and handling direction upfront | Status code, redirect control info |
| **Content interpretation** | Recipient needs to know how to decode and parse the data | `Content-Type`, `Content-Encoding` |
| **Core cache metadata** | Caches or proxies may drop trailers | Validators, cache directives needed for store/reuse decisions |

These patterns **are invalid to use**:

```text
WRONG: sending Transfer-Encoding: chunked at the end hoping the client figures out framing.
WRONG: putting Content-Length: 500 in a trailer to state how long the already-read body was.
WRONG: sending Authorization only in a trailer after the server received the entire upload.
WRONG: putting Content-Type only in a trailer and expecting the client to choose a parser upfront.
```

In a single HTTP/1.1 message, **never send both `Transfer-Encoding` and `Content-Length`** to describe body length. Intermediaries disagreeing on the two framing signals can misdelimit messages and even enable HTTP request smuggling.

### 5.1. Do Not Rely on Trailers to Signal Success or Failure

A response status like `200 OK` or `500 Internal Server Error` belongs to **control data at the start of the response** and cannot be retroactively altered once sent. If a server begins streaming `200 OK` and then encounters an error, it cannot turn the already-sent status line into `500` by writing a trailer.

An application can design an **auxiliary trailer** describing streaming outcome, yet must document its own convention clearly and **never assume every client/proxy will receive it**. If task success depends on mandatory acknowledgment, use a protocol or application mechanism explicitly designed for that purpose.

## 6. Why Can Trailers Disappear Between Hops?

A real-world path may look like:

```mermaid
flowchart LR
    C["Client"] --> P["Proxy / CDN / Gateway"]
    P --> S["Origin server"]
    S -->|"content + trailer"| P
    P -->|"content; trailer may be dropped"| C
```

Trailers are optional and depend on each party's support:

1. An **intermediary** may receive trailers without forwarding them, or alter framing while translating HTTP versions.
2. An HTTP library may consume the body internally yet **provide no API** for the application to read trailer fields.
3. A message may be **aborted mid-transfer** before the last-chunk or trailer section; in that case you cannot confirm trailers arrived intact.
4. An HTTP cache may choose to **ignore trailer metadata**, since it cannot rely on fields that might not survive across hops.

Therefore, when designing client–server interactions, treat trailers as **supplementary metadata that may be unavailable**. For data needed to determine the target URL, select a parser, authenticate, cache, or redirect, use standard mechanisms positioned **before** content.

## 7. Where Do HTTP/2 and HTTP/3 Put Trailers?

Trailers remain an **HTTP semantics** concept, though their wire serialization differs from HTTP/1.1:

| Aspect | HTTP/1.1 | HTTP/2 | HTTP/3 |
| --- | --- | --- | --- |
| Leading headers | Start-line and CRLF-terminated field lines | Header block in **HEADERS frame** | Header block in **HEADERS frame** |
| Content | Message body, optionally chunked | **DATA frames** on an HTTP/2 stream | **DATA frames** on a QUIC request stream |
| Trailer section | After last-chunk when using chunked | **Trailing HEADERS** at stream end | **Trailing HEADERS** at request stream end |
| End of message | Via framing and final empty line after trailers | Stream end, typically with `END_STREAM` | Request stream end (QUIC FIN) |
| `Transfer-Encoding: chunked` | Usable per HTTP/1.1 | **Forbidden** | **Forbidden** |
| Pseudo-headers like `:status` | No pseudo-header syntax | Allowed only in designated initial header block, **never in trailers** | Same |

Logical example of an HTTP/2 response (solely to understand placement, **not an actual byte dump**):

```text
HEADERS
  :status: 200
  content-type: text/plain
DATA
  Hello
DATA
  World
HEADERS (trailing, END_STREAM)
  server-timing: db;dur=12.5
```

Application content remains `HelloWorld`, **10 bytes**; the `server-timing` trailer arrives in the **final header block**. HTTP/3 likewise uses a final header block carrying trailers, except the stream runs over QUIC and finishes with FIN.

**Note:** HTTP/2/3 require field names to be encoded in lowercase. Pseudo-headers like `:method`, `:path`, or `:status` **are invalid in a trailer section**. A trailing HEADERS block does not start a new HTTP response.

### 7.1. Why Is `Transfer-Encoding: chunked` Not Used in HTTP/2/3?

HTTP/2 and HTTP/3 have **native framing** and know when streams end, so they do not need HTTP/1.1 chunk-size lines or the `0\r\n` last-chunk. Trailers travel in **trailing HEADERS** instead of following a `0` chunk. This changes the **wire representation**, without changing the semantic purpose of trailer fields.

When a proxy translates HTTP/1.1 to HTTP/2 or vice versa, it may convert an HTTP/1.1 **trailer section into trailing HEADERS** if supported and permitted; there is no guarantee every field survives every proxy.

## 8. Distinguishing Trailers from Caching, Redirects, and Content Negotiation

### 8.1. Caching: `304` Has No Content for Streaming-Style Trailers

```http
GET /catalog HTTP/1.1
Host: api.example.test
If-None-Match: "catalog-v4"

```

```http
HTTP/1.1 304 Not Modified
ETag: "catalog-v4"
Cache-Control: max-age=120

```

A `304` response **has no content**. Here `ETag` and `Cache-Control` are **header fields for caching**, not trailers after content. The client/cache can reuse a matching stored representation per caching rules. Never attach a "must wait for trailers" mechanism to a response that carries no content.

### 8.2. Redirects: `Location` Must Be Meaningful Before Proceeding

```http
HTTP/1.1 302 Found
Location: /login
Content-Length: 0

```

Clients use status `302` and `Location` in the **header section** to consider a follow-up request. Do not put essential redirect `Location` data into a trailer and expect clients to discover a redirect only after reading the entire body.

### 8.3. Content Negotiation: `Accept` and `Content-Type` Do Not Belong in Trailers

```http
GET /report HTTP/1.1
Host: api.example.test
Accept: application/json

```

`Accept` is a request field expressing the media type the client wants; `Content-Type` in the response describes the media type of the selected representation. Clients need this metadata **before parsing content**, so placing it only in a trailer puts it in the wrong place for use. Trailers such as `Server-Timing` can add telemetry **after** receiving the data, yet cannot replace fields governing decoding.

## 9. Process for Reading and Diagnosing an HTTP Message with Trailers

When using logs, TLS-decrypted packet captures, or an HTTP library, inspect in this order:

1. **Identify the version:** HTTP/1.1 uses CRLF lines and chunked encoding; HTTP/2/3 use frames and streams.
2. **Read the start-line or pseudo-headers:** request has method and target; response has status. Trailers never alter these values.
3. **Read the header section:** in HTTP/1.1, check `Transfer-Encoding: chunked`, which field names `Trailer` announces, and whether the request sent `TE: trailers`.
4. **Read the body per framing:** with chunked, read chunk-size, chunk-data, and last-chunk sequentially; **do not** stop at blank lines inside content.
5. **Read the trailer section:** after last-chunk; in HTTP/2/3, inspect trailing HEADERS at stream end. There may be 0 or more fields.
6. **Separate content from metadata:** never concatenate trailer fields into JSON/text/binary data; apply each field's definition.
7. **Verify message completeness:** a missing last-chunk, missing terminating empty line, or reset stream indicates a transport error.
8. **Check intermediaries and libraries:** a trailer present on the wire yet missing from your API object may have been dropped by a proxy or unexposed by the client library.

| Symptom | What to Check | Conclusion to Avoid |
| --- | --- | --- |
| `Trailer: Server-Timing` in headers yet no timing values found | Did the stream reach last-chunk? Did the server actually emit the trailer? | "The `Trailer` header already holds the value" |
| JSON parser reports stray `0` or `Server-Timing` | Are raw chunk framing/trailers being concatenated into JSON? | "The server sent invalid JSON" when the bug is in the chunked parser |
| Download hangs after final content bytes | Is last-chunk or trailing CRLF missing or truncated? | "The body is complete because all visible text arrived" |
| Trailers vanish behind a proxy | Trailer support and HTTP version translation on each hop | "The server definitely never sent trailers" |
| HTTP/2 lacks `Transfer-Encoding: chunked` | Trailing HEADERS and DATA/stream termination | "HTTP/2 does not support trailers" |
| Client sees `302` without redirecting | Status, `Location` in headers, client policy | "Look for the redirect inside trailers" |

### 9.1. Practice with `curl` and a Test Server

To observe the difference between headers and trailers, you need a **test server that genuinely sends chunked/trailing HEADERS**; you cannot force an arbitrary server to emit trailers just by sending a header.

```bash
# Request HTTP/1.1 and advertise willingness to receive trailers
curl --http1.1 -v -i \
  -H "TE: trailers" \
  -H "Connection: TE" \
  http://localhost:8080/report
```

`localhost:8080` only works if a matching test server is running. When reading output, check **status**, `Transfer-Encoding`, `Trailer`, content, and any trailers displayed by the tool. Some clients consume trailers at the protocol level yet **do not print or expose** them through ordinary APIs.

Never post logs containing `Authorization`, cookies, or tokens publicly. With HTTPS, the tool must process TLS before displaying HTTP data; raw HTTP text does not appear in plaintext on an encrypted link.

## 10. Knowledge Self-Check

**Question 1.** In a chunked response, is `Trailer: Server-Timing` a trailer field?

**Answer:** No. It is a **header field** announcing the *expected field name* to appear in the trailers. The actual trailer is `Server-Timing: ...` located **after the last-chunk**.

**Question 2.** After HTTP/1.1's `0\r\n` last-chunk, what can appear before the terminating empty line?

**Answer:** A **trailer section** containing 0 or more field lines, followed by a final empty `CRLF` line.

**Question 3.** In the example with two chunks `Hello` and `World` plus trailer `Server-Timing`, how long is the application content?

**Answer:** **10 ASCII bytes** `HelloWorld`. Chunk sizes, framing CRLFs, and trailers are not content.

**Question 4.** Does sending `TE: trailers` force the server to return trailers?

**Answer:** No. The client signals willingness to accept them; the server may choose not to send trailers. HTTP/1.1 also needs `Connection: TE` to mark `TE` as hop-by-hop.

**Question 5.** Can `Content-Length` be placed in a trailer to determine message body length?

**Answer:** No. Framing must be determined before trailers can even be found; `Content-Length` cannot be used that way.

**Question 6.** HTTP/2 has no `0\r\n` chunk, so does HTTP/2 lack trailers?

**Answer:** False. HTTP/2 transmits trailers in **trailing HEADERS** at the end of a stream, without HTTP/1.1 chunked framing.

**Question 7.** Why are trailers unsuitable for `Authorization` or core media types?

**Answer:** That information must be known **before** processing, routing, authenticating, or parsing content. Trailers arrive after content and may be dropped across hops.

**Question 8.** A `304 Not Modified` response has no content yet includes `ETag`; is that a trailer?

**Answer:** No. `ETag` in that example is a **header field** for cache validation; `304` has no response content to stream.

**Question 9.** When an HTTP/1.1 server finishes sending chunked content bytes yet drops the connection before the last-chunk and trailer section, can the message be considered complete?

**Answer:** No. A missing last-chunk makes the chunked message **incomplete**. The client must detect a framing/transport error, never treating missing trailers as a normal end-of-body signal.

## Key Takeaways

- **A trailer field is an HTTP field appearing after content**, inside a trailer section; it differs from header fields appearing before content.
- In **HTTP/1.1**, trailers appear **after the `0` last-chunk and before the final CRLF** of a message using `Transfer-Encoding: chunked`. They do not belong to the unchunked content.
- `Trailer` in the headers only **announces expected names**; `TE: trailers` in a request only **signals capability to accept** and does not force the server to send trailers.
- In **HTTP/2 and HTTP/3**, trailers are sent via **trailing HEADERS** without chunked encoding; pseudo-headers cannot appear in trailers.
- **Do not depend on trailers for framing, routing, authentication, parser selection, redirects, or core caching data.** Trailers can be ignored or dropped by proxies.
- When debugging, treat **method/status, headers, content, framing, and trailers as distinct components** to understand client–server semantics accurately.

### Standards References

- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110): HTTP fields, trailer section, `Trailer`/`TE`, and restrictions on trailer fields.
- [RFC 9112 — HTTP/1.1](https://www.rfc-editor.org/rfc/rfc9112): §7.1 on chunked transfer coding, last-chunk, trailer section, and CRLF framing.
- [RFC 9113 — HTTP/2](https://www.rfc-editor.org/rfc/rfc9113): HEADERS/DATA frames, trailing header blocks, and stream termination.
- [RFC 9114 — HTTP/3](https://www.rfc-editor.org/rfc/rfc9114): trailing HEADERS on QUIC request streams.
