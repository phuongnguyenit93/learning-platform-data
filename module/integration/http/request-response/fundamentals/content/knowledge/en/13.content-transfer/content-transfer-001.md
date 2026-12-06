# Message Framing and Why the Receiver Needs to Know Where a Message Ends

## 1. The core problem: how do we know an HTTP message has ended?

Suppose a Java application sends an order-creation request:

```http
POST /v1/orders HTTP/1.1
Host: api.shop.example
Content-Type: application/json
Content-Length: 27

{"sku":"P-42","quantity":2}
```

The server needs to determine **where the header section is**, **where the request data section is**, and **where the last byte of the request is located**. If it reads too few bytes, the server may fail to parse the JSON; if it reads past the allowed byte count, data belonging to the next request may be misinterpreted as the body of the current request.

That is the problem of **message framing** — determining the boundaries of a message on a transport connection. In HTTP/1.1, message framing is especially important because **a single TCP connection can carry multiple consecutive HTTP messages**. In HTTP/2 and HTTP/3, the protocol organizes messages into frames on streams and uses stream-end signals to determine boundaries.

> **Message framing is not parsing JSON content.** A JSON closing brace `}` cannot serve as a general rule for ending an HTTP body: the body might be an image, a ZIP file, multi-line text, compressed data, or an event stream. The receiver must determine boundaries according to the **HTTP protocol**, never by guessing from payload syntax.

This lesson belongs to the **Content Transfer** chapter of the `INTEGRATION_HTTP_REQUEST_RESPONSE_FUNDAMENTALS` module. It connects knowledge of URLs, methods, status codes, headers, bodies, HTTP versions, and connections with practical concerns such as streaming, caching, redirects, and transport errors.

### What should you be able to do after this lesson?

- Read an HTTP/1.1 message and identify the boundaries **header → body → next message**.
- Calculate body length in **bytes**, using `Content-Length` with its true meaning.
- Explain how `Transfer-Encoding: chunked` signals the end of a body, as distinct from closing the connection.
- Recognize responses that **semantically have no body**, such as `HEAD`, `1xx`, `204`, `304`, and a tunnel after `CONNECT 2xx`.
- Distinguish framing boundaries in **HTTP/1.1** from **HTTP/2** and **HTTP/3**.
- Identify the consequences when a body is missing bytes, framing is ambiguous, a timeout occurs, or a proxy misinterprets the length.

## 2. Why doesn't TCP itself indicate HTTP request boundaries?

TCP provides an **ordered byte stream**, not separate application messages per `send()` or `read()` call. The sender may write 100 bytes in one call, while the receiver may read 40 bytes and then 60 bytes; or two application writes may be received in a single read. This is a normal property of a byte stream.

Importantly: **a TCP segment, a `read()` call, and an HTTP message are not the same unit**.

```mermaid
flowchart TD
    A["Client creates request A and request B"] --> B["Data is placed into the TCP stream"]
    B --> C["Server reads bytes in chunks depending on network delivery"]
    C --> D["HTTP parser finds boundaries of A and B using framing"]
    D --> E["Delivers A's exact body to handler A"]
    D --> F["Delivers B's exact body to handler B"]
```

| Concept | Where does the boundary come from? | What must not be assumed |
|---|---|---|
| **TCP segment** | TCP segmentation and transport mechanism | One segment = one request |
| **Socket read** | How many bytes are available in the buffer at read time | One read returns the entire body |
| **HTTP/1.1 message** | Message syntax and body length rules | Using a JSON closing brace to delimit a message |
| **HTTP/2/3 message** | Frames and stream-end signals per version | Using a TCP/QUIC packet as the end of a request |

### Why isn't closing the connection after every message the default choice?

HTTP/1.1 typically uses **persistent connections**: one connection can serve multiple requests and responses. Closing the connection immediately after each response increases connection/TLS setup overhead. Therefore, HTTP needs rules to recognize when **the body has ended** even while the connection remains open.

Simple model:

```text
Open TCP connection
   [HTTP response A: headers | body A] [HTTP response B: headers | body B]
                               ^ the receiver must know where A ends
```

In HTTP/1.1 practice, requests and responses on a connection follow corresponding rules, and subsequent bytes cannot arbitrarily be treated as a new message before the current message has finished.

## 3. HTTP/1.1: how is the header section boundary determined?

An HTTP/1.1 request has the logical form:

```text
request-line CRLF
header-field CRLF
header-field CRLF
...
CRLF
[message body if present]
```

An HTTP/1.1 response has a similar form, replacing `request-line` with `status-line`:

```text
status-line CRLF
header-field CRLF
...
CRLF
[message body if present]
```

The symbol **CRLF** is the byte pair `\r\n`, and the **empty line CRLF** after the last header line ends the **header section**. However, **the empty line only marks where the body begins**; by itself it does not determine **how long the body is**.

Example:

```http
HTTP/1.1 200 OK
Content-Type: text/plain
Content-Length: 5

hello
```

In this example, two rules work together:

1. The empty line after `Content-Length: 5` states that the header section has ended.
2. The value `5` states that the body contains **exactly 5 octets (bytes)**: `hello`.

Whether the body contains newlines, curly braces, binary data, or characters that look like headers **does not affect** the boundary established by framing.

### A request is not required to have a body

```http
GET /v1/products/P-42 HTTP/1.1
Host: api.shop.example
Accept: application/json

```

In HTTP/1.1, if a request is not a special case and has **neither `Transfer-Encoding` nor `Content-Length`**, the request body length is **0 bytes**. It is not "read until the connection closes." This allows the server to receive the next request on the same connection.

## 4. `Content-Length`: stating the exact number of content octets

`Content-Length` is an HTTP field whose value is a **non-negative decimal integer**, representing the number of content bytes according to the active semantics. In HTTP/1.1, when not overridden by a higher-precedence rule, it tells the receiver **how many bytes to read** before stopping at the message boundary.

Order creation example:

```http
POST /v1/orders HTTP/1.1
Host: api.shop.example
Content-Type: application/json
Content-Length: 27

{"sku":"P-42","quantity":2}
```

The ASCII body `{"sku":"P-42","quantity":2}` is exactly **27 UTF-8 bytes** long; because all characters are ASCII, the byte count equals the character count in this example.

| Case | Meaning |
|---|---|
| `Content-Length: 0` | Body has length 0 bytes when framing by `Content-Length` applies |
| `Content-Length: 27` | Must receive all 27 content bytes before ending the body |
| Header has `Content-Length` but body is missing bytes | Message is truncated or incomplete; must not silently be treated as a successful message |
| Body is longer than declared value | Extra bytes **do not belong to the declared body**; can cause the parser to misinterpret the next message |
| Negative, invalid, or conflicting values | Invalid framing; must be handled as a protocol error rather than guessed |

**Do not manually set `Content-Length` to the character count of a string.** With UTF-8, a Vietnamese character with diacritics can occupy multiple bytes; a string compressed with `gzip` also has a different byte count from the original string.

Conceptual example:

```text
Character string: "á"                  → 1 Unicode character
UTF-8 encoding of á                    → 2 bytes
Content-Length if body is only á, uncompressed → 2
```

In Java or JavaScript applications, **letting the HTTP client library compute framing** is usually safer than writing length fields manually. When testing actual bytes, you must determine the charset and content coding.

### `Content-Length` is not the header length or network wire volume

This field does **not** count the request/status line or header fields. Nor does it include TCP/TLS overhead, frames, chunk metadata, or other framing overhead. For a body with `Content-Encoding: gzip`, the message's `Content-Length` matches the **number of encoded content bytes** transmitted, not the size of the decompressed JSON text.

## 5. How does the receiver process `Content-Length`?

Suppose the server has parsed the headers and determined the body length is 27:

```mermaid
flowchart TD
    A["Receive and parse HTTP/1.1 headers"] --> B["Determine framing: Content-Length = 27"]
    B --> C["Count content bytes received"]
    C --> D{"Received all 27 bytes?"}
    D -- "No" --> E["Continue reading or wait subject to timeout"]
    E --> C
    D -- "Yes" --> F["Pass exact 27 bytes to body handler"]
    F --> G["Next byte belongs to next message if any"]
```

When an HTTP library delivers data to the application, this byte counting is usually handled by the HTTP parser; controller code simply receives the framed body or body stream.

**Important error cases:**

- **EOF while bytes are still missing:** the connection closes before reading the full declared length → incomplete content.
- **Timeout while waiting:** the server does not receive enough data within the allowed deadline → the partial body must not be treated as a valid request.
- **Length does not match payload:** the HTTP parser may receive the declared number of bytes while the JSON parser reports an error, or extra bytes corrupt the next request.
- **Excessively large length:** request body size and buffer limits must be enforced to prevent excessive resource consumption.

You must distinguish **HTTP parsing** from **JSON parsing**: a request may have valid framing while having invalid JSON; or JSON may look valid at a glance while framing is incomplete. Both kinds of errors must be handled at their respective layers.

## 6. Chunked transfer coding: when the total length is not known in advance

The sender does not always know the total body size before starting transmission. For example, a server may emit data incrementally, or a client may stream data as it is generated.

In **HTTP/1.1**, `Transfer-Encoding: chunked` allows content to be split into chunks, each declaring **its own size**. The final chunk has size **0**, marking the end of the chunk sequence; it is followed by an optional trailer section and a terminating empty line.

Example with logical body `hello world`:

```http
HTTP/1.1 200 OK
Content-Type: text/plain; charset=utf-8
Transfer-Encoding: chunked

5
hello
6
 world
0

```

To read this example properly:

1. `5` is a **hexadecimal** (base-16) number, corresponding to 5 bytes.
2. Read the 5 bytes `hello`, followed by the CRLF ending the chunk data.
3. `6` means the next chunk is 6 bytes long: a space and `world`.
4. `0` is the **last-chunk marker**; after it is an optionally empty trailer section and the final CRLF.
5. The content is reconstructed as `hello world`, **without containing the lines `5`, `6`, `0`, or the framing CRLFs**.

### Byte-level structure of chunked encoding

```text
chunk-size [chunk-extensions] CRLF
chunk-data CRLF
chunk-size [chunk-extensions] CRLF
chunk-data CRLF
0 [chunk-extensions] CRLF
[trailer fields] CRLF
```

Chunk size is written in **hexadecimal**: for example, `A` corresponds to 10 bytes, and `10` corresponds to 16 bytes. Never interpret chunk size as Unicode characters or a count of JSON elements.

### A chunk is not a TCP packet

One HTTP chunk can be split across multiple TCP segments; conversely, multiple HTTP chunks can arrive in a single socket read. The receiver uses **chunk syntax** to delimit chunks, not how the kernel returns individual buffers.

### When is chunked used?

- The response is generated incrementally and the server does not yet know the total content size.
- The server wants to stream data while keeping the connection alive.
- HTTP/1.1 needs a clear body boundary without closing the connection.

A server is **not required** to use chunked for every dynamic response; if the length is known beforehand, `Content-Length` may be appropriate. HTTP/2 and HTTP/3 **do not use chunked transfer coding for framing**.

## 7. How does `Transfer-Encoding` differ from `Content-Encoding`?

These two names are very easy to confuse:

| Header | Semantic layer | Example |
|---|---|---|
| **`Transfer-Encoding`** | Transfer coding used in HTTP/1.1 to transmit and delimit the message body | `Transfer-Encoding: chunked` |
| **`Content-Encoding`** | Content coding applied to the representation before transmission | `Content-Encoding: gzip` |
| **`Content-Type`** | Media type of the representation | `Content-Type: application/json` |
| **`Accept-Encoding`** | Content codings the client is willing to accept | `Accept-Encoding: gzip, br` |

Example of a response where JSON is compressed and then transmitted in chunks:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Content-Encoding: gzip
Transfer-Encoding: chunked

[chunks containing encoded gzip bytes, not human-readable JSON]
```

**The body line in square brackets is explanatory notation**, not valid chunked bytes to send directly on the wire. In a real trace, there will be chunk-size, chunk-data, last chunk, and trailer according to the syntax in the previous section.

Conceptual sequence on the receiving side:

1. **Remove chunked transfer coding** to recover the content bytes.
2. **Decode `gzip`** according to `Content-Encoding` if supported by the client.
3. **Parse JSON** according to `Content-Type` and the API schema.

If step 1 is skipped, the JSON parser may see the chunk-size lines. If step 2 is skipped, the JSON parser receives unreadable compressed bytes. Framing must be resolved **before** the application interprets the body.

## 8. Do not send conflicting `Content-Length` and `Transfer-Encoding`

An HTTP/1.1 sender **must not send both** `Content-Length` and `Transfer-Encoding` in the same message under valid message-generation rules.

Example of an **invalid** configuration:

```http
POST /v1/orders HTTP/1.1
Host: api.shop.example
Content-Length: 27
Transfer-Encoding: chunked

[content]
```

Just because `Content-Length` and `chunked` are not physically impossible to put on the wire does not make combining them valid: this produces an **ambiguous/dangerous** message. Under HTTP/1.1 processing rules, when both appear, `Transfer-Encoding` takes framing precedence; the server may reject the request, and a forwarding proxy must avoid retaining a conflicting `Content-Length` value.

**Implementation recommendation:** reject ambiguous framing inputs, use a standard up-to-date HTTP parser, ensure proxies and origins share consistent interpretations, and do not "patch up" headers in ways that cause two layers to interpret them differently.

### Duplicate or malformed Content-Length

If there are multiple **different** `Content-Length` fields, or the value is not a valid non-negative integer, the receiver must not pick an arbitrary value. The HTTP/1.1 specification has a narrow rule for **identical** duplicate values when they can be normalized, though implementations may reject them to stay safe. Different values constitute invalid framing.

The security rationale will be explained in the section on request smuggling; the core principle is **never allow two components along a request path to reach two different interpretations of where a message ends**.

## 9. Connection close: the fallback boundary for certain HTTP/1.1 responses

HTTP/1.1 has one more mechanism for determining message body length for **responses**: in certain cases where neither `Transfer-Encoding` nor `Content-Length` applies, the response body extends **until the server closes the connection**.

Conceptual example:

```http
HTTP/1.1 200 OK
Content-Type: text/plain
Connection: close

Returned content...
```

With a **close-delimited response**, connection EOF signals the end of the body. This has a downside: if the network drops prematurely, the receiver can find it hard to distinguish "the server intentionally ended at the right point" from "transmission was cut off before all data arrived."

Comparison:

| Framing method | How does the receiver know the body ended? | When the connection drops early? |
|---|---|---|
| `Content-Length` | Received the exact number of declared bytes | Missing bytes → detects incomplete message |
| `Transfer-Encoding: chunked` | Read the `0` chunk and chunked/trailer termination | Last chunk missing → detects incomplete chunked body |
| **Close-delimited response** | Connection closed | Hard to determine whether content was truncated or validly ended |

**An HTTP/1.1 request without Content-Length/Transfer-Encoding must not be interpreted as having a body lasting until EOF.** The default rule for a request without these framing fields is a body length of **0 bytes**. This is an important difference between requests and responses.

In new systems, when the length is known, prefer explicit framing over relying unnecessarily on connection close. This makes it possible to detect missing content and reuse connections efficiently.

## 10. Precedence order for determining framing in HTTP/1.1

When receiving a message, a parser does not simply check whether `Content-Length` is present; it must follow a **precedence order** based on the request/response type and the fields present.

### General decision diagram

```mermaid
flowchart TD
    A["Status/request line and header section read"] --> B{"Special no-body response?"}
    B -- "HEAD, 1xx, 204, 304" --> Z["Ends at empty line after headers"]
    B -- "No" --> C{"2xx response to CONNECT?"}
    C -- "Yes" --> T["HTTP response ends; switch to tunnel"]
    C -- "No" --> D{"Transfer-Encoding present?"}
    D -- "Yes" --> E{"Chunked is final coding?"}
    E -- "Yes" --> F["Read until last chunk and terminating trailer"]
    E -- "No: response" --> G["Response body lasts until connection close"]
    E -- "No: request" --> H["Invalid request framing"]
    D -- "No" --> I{"Valid Content-Length?"}
    I -- "Yes" --> J["Read exact N bytes"]
    I -- "No: request without field" --> K["Request body = 0 bytes"]
    I -- "No: response without field" --> L["Response body lasts until connection close"]
    I -- "Malformed / conflicting" --> M["Framing error; reject / do not reuse ambiguous connection"]
```

The diagram simplifies validation: `Transfer-Encoding` and `Content-Length` appearing together is an invalid message produced by the sender; the receiver has precedence rules and may reject it. Production parsers must follow the full specification details and rely on a trusted HTTP stack rather than using the diagram as complete parser code.

### Quick-reference checklist table

| Condition | Framing outcome |
|---|---|
| Response to `HEAD` or status `1xx`/`204`/`304` | No message body; ends immediately after headers |
| Successful `2xx` response to `CONNECT` (conventional HTTP/1.1) | Switches to tunnel after headers; subsequent bytes are not an HTTP response body |
| `Transfer-Encoding` with `chunked` as the final transfer coding | Chunked defines the boundary |
| `Transfer-Encoding` not ending with chunked, in a response | Read until connection close |
| `Transfer-Encoding` not ending with chunked, in a request | Message has invalid framing |
| No TE, valid CL present | Read exact CL bytes |
| Request with neither TE nor CL | Body length = 0 |
| Ordinary response with neither TE nor CL | Close-delimited body |
| Invalid/conflicting CL | Framing error; do not guess the length |

## 11. Special responses: no body even when headers make you think there is one

Some responses **have no body under HTTP semantics**, even though a reader sees headers describing a representation.

### `HEAD`: asking about a resource without retrieving its content

```http
HEAD /v1/products/P-42 HTTP/1.1
Host: api.shop.example

```

Response:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Content-Length: 120
ETag: "p42-v8"

```

`HEAD` carries no response content. If `Content-Length` is present, that number can describe the representation length that a corresponding `GET` request **would have returned**, not that the server will transmit 120 bytes after the empty line in the HEAD response. The header in the example only illustrates when the server can determine the corresponding length.

### `1xx`, `204`, and `304`

- **`1xx Informational`:** provisional response with no message body; a final response may follow. `101 Switching Protocols` has protocol-switching semantics, not a JSON response with content.
- **`204 No Content`:** succeeded with no response content.
- **`304 Not Modified`:** indicates a cached selected representation can be reused when conditions match; **has no response content**.

Example:

```http
HTTP/1.1 304 Not Modified
ETag: "p42-v8"
Cache-Control: private, max-age=30

```

Do not read bytes from the next response as the body of `304`. If `Content-Length` appears in a `304` response, it is only permitted to reflect the length of the corresponding representation under the conditions defined by the standard, **not the number of body bytes that will follow**.

### `CONNECT 2xx`: boundary switching to a tunnel

With traditional `CONNECT` over HTTP/1.1:

```http
CONNECT example.org:443 HTTP/1.1
Host: example.org:443

```

When the proxy returns a `2xx` response, the bytes **after the response headers** belong to the **tunnel** connected to the destination and must not be interpreted as ordinary HTTP response content. This rule differs from responses like `200 OK` to a `GET` request. HTTP/2 and HTTP/3 have per-stream `CONNECT` mechanisms; the HTTP/1.1 socket-switching rule should not be applied mechanically across all versions.

### `205 Reset Content`

Beyond the typical cases above, `205 Reset Content` also has the semantic **must not generate content** in the HTTP standard. When designing a client, do not assume every `2xx` status means parsing a JSON body.

## 12. Responses, streaming, and when the application knows everything has been received

An HTTP client can report "status and headers received" **before the entire body has finished being read**, especially with streaming handlers. Distinguish three moments:

1. **Headers received:** the client knows the status code, some metadata, and the framing method.
2. **Receiving body:** content may arrive incrementally across multiple buffers/frames.
3. **Body/message complete:** the client has seen the required byte count, last chunk, or valid stream-end signal depending on the version.

In the browser:

```javascript
const response = await fetch("/v1/products/P-42", {
  headers: { Accept: "application/json" }
});

if (!response.ok) {
  throw new Error("HTTP " + response.status);
}

// Having a Response does not mean the body has been fully read and parsed.
const product = await response.json();
console.log(product.id);
```

Here:

- `await fetch(...)` typically resolves once response headers arrive per Fetch API behavior.
- `await response.json()` reads the body and parses JSON; it can fail if transport is interrupted, the body is empty, or the format is invalid.
- HTTP caching or redirects may be handled at a lower layer by the browser, so what JavaScript sees does not necessarily map 1–1 to individual messages on the origin connection.

For large content or event streams, the application can process **data incrementally**; however, it must still know when the stream succeeded or broke, rather than treating "received at least one chunk" as the whole message being complete.

## 13. HTTP/2: frames and END_STREAM instead of chunked

HTTP/2 **preserves the semantics** of methods, statuses, headers, and content, but changes how they are transmitted: each stream carries **frames** such as `HEADERS` and `DATA`, and uses the `END_STREAM` flag to indicate the sender has finished the stream.

Overview diagram of an HTTP/2 response:

```mermaid
sequenceDiagram
    participant C as Client
    participant S as Server
    C->>S: HEADERS :method=GET :path=/v1/products/P-42, END_STREAM
    S-->>C: HEADERS :status=200, content-type=application/json
    S-->>C: DATA frame: first part of body
    S-->>C: DATA frame: final part of body + END_STREAM
    Note over C: Response on the stream has ended
```

In HTTP/2:

- There is no textual `GET ... HTTP/1.1` request line or textual status line on the wire; pseudo-headers such as `:method`, `:path`, and `:status` are used.
- **Each DATA frame has a length defined by HTTP/2 framing**, though a single frame does not have to contain the entire body.
- **`END_STREAM`** marks that the sender has no further content on that stream; it can appear on HEADERS or DATA as appropriate.
- **Trailing HEADERS** can carry trailers; stream termination must follow HTTP/2 rules.
- **`Transfer-Encoding: chunked` is not used** to delimit the body. An HTTP/2 message can carry `Content-Length`, and when present it must be consistent with the total content data transmitted per specification.

**Do not confuse END_STREAM with closing the TCP connection.** One HTTP/2 connection can hold many active streams simultaneously; ending stream A does not close stream B.

### Framing vs. flow control

HTTP/2 also has a **flow control** mechanism. Flow control determines **how much more data may be sent when the receiver is not ready**, not whether the content is complete. A stream can pause due to flow control even before END_STREAM arrives.

## 14. HTTP/3: QUIC streams and end signals

HTTP/3 carries HTTP semantics over QUIC. QUIC uses streams that are more independent with respect to packet-loss recovery, and HTTP/3 defines frames such as `HEADERS` and `DATA` inside a request/response **QUIC stream**.

At a conceptual level:

```mermaid
flowchart LR
    A["HTTP/3 HEADERS frame"] --> B["HTTP/3 DATA frame(s)"]
    B --> C["QUIC stream closes per rules"]
    C --> D["Receiver determines message is complete"]
```

Key points to remember:

1. **There is no `Transfer-Encoding: chunked`** like in HTTP/1.1.
2. HTTP/3 frames indicate the data boundaries of each frame; stream termination (QUIC stream FIN or appropriate completion state) indicates there is no more message data.
3. `Content-Length` may appear as metadata describing content length. If present, it must match the amount of content data transmitted per HTTP/3 rules, rather than replacing all frame/stream boundaries.
4. A stream terminated abnormally due to reset/error must not arbitrarily be treated as complete response content.

**HTTP/3 uses QUIC over UDP with integrated TLS 1.3; HTTPS does not mean the body is JSON or business-valid.** Framing only solves which bytes belong to which message, whereas `Content-Type`/schema govern the meaning of those bytes.

## 15. Accurate comparison of HTTP/1.1, HTTP/2, and HTTP/3

| Question | HTTP/1.1 | HTTP/2 | HTTP/3 |
|---|---|---|---|
| How is the end of headers found? | Empty CRLF line after header section | HEADERS frame and protocol flags/length | HTTP/3 HEADERS frame |
| How is the end of the body determined? | Special rules, Content-Length, chunked, or connection close | Stream end via END_STREAM flag; DATA frames carry lengths | QUIC request stream end; HTTP/3 DATA frames carry lengths |
| Has `Transfer-Encoding: chunked`? | Yes, in valid cases | No | No |
| Can `Content-Length` be used? | Yes; used for framing where applicable | Yes, checked for consistency | Yes, checked for consistency |
| Connection carries multiple exchanges? | Reusable sequentially | Can multiplex multiple streams | Can multiplex multiple QUIC streams |
| Is connection close always body end? | Only for valid close-delimited responses | No; streams have their own boundaries | No; streams have their own boundaries |
| Data interrupted mid-body | Detected when CL/chunk is incomplete; close-delimited is hard to distinguish | Stream reset/error or missing content per framing | Stream reset/error or missing content per framing |

Differences in **framing** do not change the semantics of `200 OK`, `201 Created`, `204 No Content`, `304 Not Modified`, `Content-Type`, or API contracts.

## 16. How do framing, content negotiation, and caching relate?

Message framing answers **"how many bytes belong to the message?"** Other HTTP mechanisms answer separate questions:

| Mechanism | Question it answers | Relation to framing |
|---|---|---|
| **Content negotiation** | Which JSON, HTML, language, or encoding does the client want? | The selected representation may have a different length |
| **`Content-Encoding: gzip`** | Which algorithm compressed the content? | Transmitted byte length differs from decompressed length |
| **Cache/ETag** | Can a stored representation be reused? | A `304` response carries no new body |
| **Redirect/Location** | Which URI should the client call next? | A redirect turn is a separate response that may lead to a next request |
| **Range request** | Fetch only part of a representation? | The transmitted content portion has a different size from the whole resource |

### `304 Not Modified` has no body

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

The client/cache reuses the stored representation; it must not wait for a new JSON body after the empty line of a `304` response.

### A redirect is typically one complete response followed by another request

```http
HTTP/1.1 307 Temporary Redirect
Location: https://api.shop.example/v2/products/P-42
Content-Length: 0

```

The `307` response in this example has a 0-byte body. If the client chooses to follow the redirect, it sends **a new request** to the URL in `Location`, preserving method/body per `307` rules. Even though `304` is also in the `3xx` range, it is **not a redirect**.

### Range and multipart boundaries belong to a different layer

With `Range`, a `206 Partial Content` response can carry a byte range or multiple parts under `multipart/byteranges`. Boundaries inside the media type **separate representation parts**; they do not replace HTTP message framing. HTTP still needs to know **where the message content ends** via the protocol version's mechanism.

## 17. Trailer fields: end-of-message metadata, not JSON data

An HTTP/1.1 chunked message can include **trailer fields** after the last chunk:

```http
HTTP/1.1 200 OK
Content-Type: text/plain
Transfer-Encoding: chunked
Trailer: Example-Checksum

5
hello
0
Example-Checksum: abc123

```

The `Example-Checksum` lines **illustrate an extension field**, not a checksum standard recognized by all clients. Trailer field names and meanings must follow a contract, and certain fields sensitive to framing/routing **must not be placed in trailers**.

Reading it properly:

1. The chunk data is `hello`.
2. Chunk `0` begins the end-of-content section.
3. The trailer field appears after that.
4. The final empty line completes the chunked body.

These trailers are not part of the string `hello`, are not inside a JSON payload, and are not allowed to alter the body length already determined by framing. In HTTP/2 and HTTP/3, trailers can be transmitted via trailing HEADERS at the end of the stream per version rules.

### Not every proxy/client uses trailers

Applications should not assume all intermediaries preserve and process every trailer extension. For business-required data such as an order ID or transaction status, place it in an explicit request/response contract rather than relying on a trailer that infrastructure may not support.

## 18. Request smuggling: when a proxy and server disagree on boundaries

**HTTP request smuggling** is a security risk class tied to **framing disagreement** between components: for example, a proxy thinks a request ends at one position while the origin server thinks it ends at another. Leftover bytes can be misinterpreted as part of the next request, leading to confusion across user or request boundaries.

```mermaid
flowchart LR
    C["Client sends ambiguous message"] --> P["Front proxy"]
    P -->|"Boundary interpretation A"| O["Origin server"]
    O -->|"Boundary interpretation B differs from A"| X["Risk of request/response desynchronization"]
```

Risk sources include:

- Both `Content-Length` and `Transfer-Encoding` present simultaneously.
- Multiple conflicting `Content-Length` values or invalid syntax.
- Proxy and server differing on header parsing, whitespace, and normalized values.
- Inconsistent HTTP/2 ↔ HTTP/1.1 translation regarding content length or malformed messages.
- Custom-written parsers that merely search for `\r\n\r\n` and guess the body using `}`.

**Prevention principles:** use well-tested, up-to-date HTTP parsers; reject unclear framing; enforce length limits and timeouts; configure proxy/upstream consistently; never forward conflicting framing headers; and safely test version-translation paths.

This lesson does not ask you to craft exploit payloads; what learners need to understand is that **message boundaries are part of system correctness and security**, not merely a transport optimization detail.

## 19. When content is truncated or incomplete: how to handle it?

Three common scenarios:

### Scenario A — 100 bytes declared, but connection closes after 70 bytes

If an ordinary response uses `Content-Length: 100` and only 70 bytes are received, the client **knows the content is incomplete**. It must not parse it as a complete representation and cache it as a successful response.

### Scenario B — chunked without seeing the last chunk

If the server sends a few chunks and the connection drops before chunk `0` and trailer termination, the client did not receive the complete **chunked message**. Even if part of the body was seen, framing has not confirmed completion.

### Scenario C — close-delimited response interrupted unexpectedly

If a response is delimited solely by connection close, the client may be unable to distinguish a valid close from a mid-content network drop. This is why close-delimited framing makes completeness hard to verify and is usually not a good choice for important responses.

### HTTP status may have arrived, yet the body still fails

The client receives `HTTP/1.1 200 OK` before finishing reading the body. That **does not automatically guarantee complete content**. If the body is truncated:

- The library may throw an error while reading the body even though the initial status arrived.
- The JSON parser may error because the closing portion is missing.
- Caching and displaying content must check whether the body is complete.
- When retrying a state-changing request, distinguish **a lost/truncated response** from **the server not having executed the operation**.

For `GET`, retrying to read the representation is usually reasonable given idempotency and error policies. For an order-creating `POST`, a truncated response **does not prove** the server did not create the order: you must look up status or use genuine API-supported idempotency mechanisms.

## 20. Data layers that must not be confused with message framing

| Layer or delimiter | Where does it usually appear? | Why doesn't it replace HTTP framing? |
|---|---|---|
| JSON closing brace `}` | `application/json` body content | Body may be an array, string, other media type, or binary data; JSON parser runs after framing |
| `\n` in CSV | Text data | CSV has multiple lines; newline is not HTTP message end |
| `multipart/form-data` boundary | Inside form upload representation | Separates form parts; does not delimit the overall HTTP message |
| `multipart/byteranges` boundary | Inside a 206 response | Separates ranges; does not define message end |
| TCP segment or `read()` call | Socket layer | Not guaranteed to match one chunk or message |
| HTTP/1.1 chunk size | Transfer coding | Is **one** HTTP/1.1 framing method, not an application data format |
| HTTP/2 DATA frame | HTTP/2 layer | Frame has its own length, yet the message still needs END_STREAM |
| QUIC packet | HTTP/3 transport layer | A packet can hold multiple frames; messages follow QUIC stream/HTTP/3 frames |
| SSE blank line | Inside `text/event-stream` | Separates an SSE event, **does not end the HTTP response** |

For example, SSE can deliver many events over **a single long-lived HTTP response**:

```http
HTTP/1.1 200 OK
Content-Type: text/event-stream
Cache-Control: no-cache
Transfer-Encoding: chunked

[event-stream content chunked-encoded over HTTP/1.1]
```

The line in square brackets is an illustrative diagram, not full chunked syntax. If the server uses HTTP/2 or HTTP/3 to stream SSE, there is no `Transfer-Encoding: chunked`; separating **SSE events** still happens inside the DATA of the HTTP stream.

## 21. Practice: observing message framing with curl

The examples below use the host `api.shop.example` (a fictitious documentation domain). To run them against a real target, substitute an authorized test API; never send invalid framing payloads to production systems.

### Viewing response headers and HTTP version selection

```bash
curl --http1.1 -i 'https://api.shop.example/v1/products/P-42' \
  -H 'Accept: application/json'
```

`--http1.1` tells curl to use HTTP/1.1 when possible; `-i` prints status, headers, and body. Look for `Content-Length`, `Transfer-Encoding`, or see whether the infrastructure uses a close-delimited response.

### Viewing request/response and connection details

```bash
curl --http1.1 -v 'https://api.shop.example/v1/products/P-42'
```

`-v` helps observe how curl communicates, though verbose output **is not guaranteed to show every raw framing byte like a packet capture**; the library may decode transfer coding automatically. Do not share logs containing real tokens or cookies.

### Sending JSON and letting the library compute length

```bash
curl --http1.1 -i 'https://api.shop.example/v1/orders' \
  -H 'Content-Type: application/json' \
  -H 'Accept: application/json' \
  --data '{"sku":"P-42","quantity":2}'
```

With `--data`, curl uses POST by default and handles framing when sending. Do not manually add `Content-Length` unless necessary. Order-creation calls have business side effects; do not run them against production without understanding permissions and idempotency.

### If you have access to a test environment

Compare:

1. How a small response emits `Content-Length`.
2. Whether a streamed or incrementally generated response uses chunked over HTTP/1.1.
3. Using HTTP/2 if both curl and the server support it: does the response still contain `Transfer-Encoding: chunked`?
4. A `HEAD` request can return `Content-Length` yet **have no body**.
5. When a connection drops mid-body, how the library reports the error.

Good practice uses a **test server you control** and parser logs, rather than sending conflicting framing messages over unauthorized networks.

## 22. Java HttpClient: do not manage HTTP boundaries manually

Java 11+ provides `java.net.http.HttpClient`. Example:

```java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;

public class FramingClientDemo {
    public static void main(String[] args) throws Exception {
        HttpClient client = HttpClient.newBuilder()
            .connectTimeout(Duration.ofSeconds(3))
            .build();

        HttpRequest request = HttpRequest.newBuilder()
            .uri(URI.create("https://api.shop.example/v1/orders"))
            .timeout(Duration.ofSeconds(5))
            .header("Content-Type", "application/json")
            .header("Accept", "application/json")
            .POST(HttpRequest.BodyPublishers.ofString(
                "{\"sku\":\"P-42\",\"quantity\":2}"))
            .build();

        // The HTTP client manages request framing based on the negotiated version.
        HttpResponse<String> response = client.send(
            request, HttpResponse.BodyHandlers.ofString());

        System.out.println("HTTP version: " + response.version());
        System.out.println("Status: " + response.statusCode());
        System.out.println("Content-Type: " +
            response.headers().firstValue("Content-Type").orElse("(none)"));
        System.out.println("Body: " + response.body());
    }
}
```

**Do not try to manually set `Content-Length` or `Transfer-Encoding` when using standard HttpClient.** Java HttpClient manages those restricted headers and body transmission according to the library's mechanisms and protocol version. The application should only supply the payload, media type, and handle the result per contract.

`BodyHandlers.ofString()` receives the body and converts it to a string; if the body is truncated, the call may fail before the program receives a complete string. For large data, consider a streaming handler such as `ofInputStream()`, while ensuring your code **properly reads and closes the stream**, enforces resource limits, and handles mid-stream errors.

**Distinguish HTTP errors from transport errors:**

- Server returns `400` or `500`: a typical Java client receives an `HttpResponse` with that status.
- DNS/TLS/disconnect/truncation: the client may receive an exception or error while reading the body, without any new HTTP status being synthesized.

The example domain is non-functional; the code illustrates framing concepts and has no live data to fetch.

## 23. Common mistakes

| Incorrect claim or practice | Issue | Correct understanding |
|---|---|---|
| "Each TCP packet is one request." | TCP is a byte stream. | The HTTP parser must rely on the version's framing. |
| "Reading `}` ends the HTTP message." | The body may not be JSON. | Use `Content-Length`, chunked, or valid stream end. |
| "The empty line after headers always tells you how long the body is." | It only separates headers from body. | Message body length rules are required. |
| "`Content-Length` is the number of Unicode characters." | UTF-8 has multi-byte characters. | Count octets of the content being sent. |
| "Chunk size is decimal." | HTTP/1.1 chunk size uses hex. | `A` = 10 bytes. |
| "A chunk equals a TCP segment." | TCP can split or coalesce arbitrarily. | A chunk is an HTTP/1.1 transfer-coding unit. |
| "HTTP/2 also uses chunked." | HTTP/2 uses frames and END_STREAM. | Do not send `Transfer-Encoding: chunked` in H2/H3. |
| "Without CL, every request reads until EOF." | Risks consuming bytes of the next request. | An HTTP/1.1 request without TE/CL has body length 0. |
| "`HEAD 200` with CL means wait for a body." | HEAD has no response content. | CL may describe the corresponding GET, not following bytes. |
| "`304` has a new JSON body." | 304 is cache validation. | Reuse the stored representation. |
| "Receiving `200` means the body is definitely complete." | The body can be truncated mid-transfer. | Must read completely per framing and check for errors. |
| "`Content-Type: application/json` determines message end." | It only describes media type. | Framing is independent of the JSON parser. |
| "Having both CL and TE is normal." | Ambiguous; request smuggling risk. | Senders must not generate it; receivers must handle safely. |
| "Connection close always proves the body is not missing anything." | Close-delimited can truncate invisibly. | Use explicit framing whenever possible. |

## 24. Self-check exercises and suggested answers

### Exercise 1 — header/body boundary

Given the response:

```http
HTTP/1.1 200 OK
Content-Type: text/plain
Content-Length: 4

test
```

What are the roles of the empty line and the number `4`?

**Answer:** the empty line ends the header section; `4` specifies the number of content bytes; the body is exactly the 4 ASCII bytes `test`.

### Exercise 2 — UTF-8

The body contains only the character `á` encoded in UTF-8, uncompressed. Should `Content-Length` be 1 or 2?

**Answer:** 2 bytes, not 1 character. If another encoding or compression is applied, calculate the final byte length sent as content.

### Exercise 3 — chunked

A chunked body has chunk `A`, followed by chunk `0` and a valid trailer termination. How many total data bytes precede the last chunk?

**Answer:** 10 bytes, because `A` is hexadecimal. Chunk `0` signals no more chunk data; trailers, if any, are not content data.

### Exercise 4 — HEAD response

The server returns `HTTP/1.1 200 OK` for a `HEAD` request with `Content-Length: 150`. Should the client read 150 bytes of response body?

**Answer:** No. A HEAD response has no body; when valid, CL describes the representation size of the corresponding GET.

### Exercise 5 — request without CL/TE

An HTTP/1.1 request ends its headers without `Content-Length` or `Transfer-Encoding`. Must the server wait for the connection to close to finish the request body?

**Answer:** No. The default request body length under framing is 0 bytes.

### Exercise 6 — HTTP/2

An HTTP/2 response has three DATA frames and the final frame carries `END_STREAM`. Is a `0` chunk needed as in HTTP/1.1?

**Answer:** No. HTTP/2 uses frames and stream-end signals, not chunked transfer coding.

### Exercise 7 — missing body

A response declares `Content-Length: 100`, but the client receives only 80 bytes before the connection drops. Can the 80 bytes be treated as a complete body because `200 OK` was seen?

**Answer:** No. The body is incomplete per framing; `200` is only the status in the received headers and does not guarantee full content delivery.

### Exercise 8 — close-delimited

An HTTP/1.1 response has no CL/TE and ends when the server closes the connection. Why is it difficult to verify integrity?

**Answer:** Both a normal completion and an abrupt network drop can produce EOF, making them hard to distinguish from framing alone.

### Exercise 9 — ambiguity across a proxy

A front proxy and an origin server interpret a request's length differently. What is the danger?

**Answer:** Request boundaries can become misaligned, causing bytes to be processed as part of another request and creating a request smuggling risk. Standard parsers and rejection of ambiguous framing are required.

### Exercise 10 — 304 and cache

`304 Not Modified` has a valid ETag and no body. Where does the displayed product data come from?

**Answer:** from the corresponding representation already stored in the cache, revalidated by the `304` response.

### Exercise 11 — SSE

Does every blank line separating an SSE event mean the entire HTTP response has ended?

**Answer:** No. A `text/event-stream` response can contain many SSE events and remain open for a long time; HTTP framing determines when the stream ends.

### Exercise 12 — retrying POST

A client sends an order-creation `POST` and receives `201` headers, but the JSON body is interrupted mid-stream. Should it immediately resend `POST` with a new key?

**Answer:** No. The order resource may already have been created; use `Location`/ID if available, query status, or use a server-supported idempotency key to avoid duplicate orders.

## 25. Checklist when developing or troubleshooting content transfer issues

1. **HTTP version:** Is this HTTP/1.1, HTTP/2, or HTTP/3? What is the corresponding framing mechanism?
2. **Message type:** Request or response? Does it fall under HEAD, 1xx, 204, 304, or CONNECT 2xx?
3. **Header boundary:** Did the parser read the entire header section accurately?
4. **Body length:** Does HTTP/1.1 use Content-Length, chunked, connection close, or 0-byte request body length?
5. **Validity:** Are there malformed length fields, conflicting duplicates, co-occurring TE/CL, or oversized values?
6. **Actual bytes received:** Were all bytes read per framing, or did the connection drop/timeout mid-body?
7. **Encoding:** Distinguish `Content-Type`, `Content-Encoding`, and `Transfer-Encoding`; are pre- and post-compression byte counts confused?
8. **Streaming:** Does the application need to read the complete body or process incrementally with backpressure and memory limits?
9. **Proxy/gateway:** Do the HTTP/1.1–2–3 hops agree on boundaries; is there a request smuggling risk during version translation?
10. **Header/status:** Is a body mistakenly read for `204`/`304`; is `HEAD` Content-Length misinterpreted?
11. **Cache/redirect:** Is the response validating cache, redirecting URL, or actually delivering a new representation?
12. **Retry safety:** Incomplete messages or client timeouts can occur **after the server has already executed business logic**; are deduplication and status lookup in place?

**Key takeaway:** for client–server HTTP communication to work properly, the receiver must know **where a message begins, where headers end, and at which byte content ends**. In HTTP/1.1, that depends on special exceptions, `Content-Length`, `Transfer-Encoding: chunked`, or occasionally connection close; HTTP/2 and HTTP/3 use frames with stream-end signals. Proper message framing ensures bodies are read without missing or leftover bytes, enables connection reuse, detects truncated data, and prevents intermediaries from disagreeing on boundaries. **A `200` status or a JSON `}` cannot replace HTTP framing rules.**
