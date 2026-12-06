# Content-Encoding and Transfer-Encoding: Representation vs. Transfer

## 1. Why can one JSON body appear in multiple byte forms?

A client sends a request to look up a product:

```http
GET /v1/products/P-42 HTTP/1.1
Host: api.shop.example
Accept: application/json
Accept-Encoding: gzip

```

The server might return uncompressed JSON, gzip-compressed JSON, or those same JSON/gzip bytes split into multiple HTTP/1.1 chunks. Looking at the Network panel, you might even see a `Content-Length` different from the length of the JSON string after the browser displays it.

**There are three separate questions:**

1. **What does the content mean?** For example, `Content-Type: application/json` identifies the representation's media type.
2. **How is the representation encoded/compressed?** For example, `Content-Encoding: gzip` indicates the content coding applied to the representation.
3. **How are the bytes delimited into an HTTP message?** In HTTP/1.1, `Transfer-Encoding: chunked` is a transfer coding serving message framing. In HTTP/2–3, it is dedicated DATA/stream framing.

> **Central rule:** `Content-Encoding` describes **how the content representation has been encoded**; `Transfer-Encoding` describes **codings applied during message transmission on an HTTP/1.1 hop**, typically to determine boundaries via chunked. The two fields are not synonymous, cannot replace each other, and must not be combined by guessing.

This lesson belongs to the **Content Transfer** chapter in the `INTEGRATION_HTTP_REQUEST_RESPONSE_FUNDAMENTALS` module. The module's goal is to understand the HTTP request–response journey across URLs, methods, status codes, headers, bodies, versions, and connections, enabling semantically accurate caching, redirects, content negotiation, and transport error diagnostics.

### After this lesson, you can

- Correctly read `Content-Type`, `Content-Encoding`, `Accept-Encoding`, `Transfer-Encoding`, `TE`, and `Content-Length`.
- Describe the **order of applying/removing compression and dechunking** when gzipped content is sent via chunked.
- Explain why `Content-Length` counts **encoded content bytes**, not characters of decompressed JSON.
- Distinguish H1 chunked from HTTP/2–3 stream framing, avoiding chunked in newer versions.
- Analyze compression's impact on caching, ETags, `Vary`, byte ranges, and gateway transformations.
- Write Java or JavaScript clients that receive representations properly, inspect with `curl`, and recognize gzip/truncation/memory errors.

## 2. Placing concepts on the right layer: resource, representation, content, and transfer

Suppose the system has product `P-42`, accessed at URI `https://api.shop.example/v1/products/P-42`.

- **Resource**: the product information identified by the URI.
- **Representation**: the selected expression of the resource, such as a JSON document.
- **Media type**: `application/json`, telling the receiver how to interpret JSON.
- **Content coding**: `gzip` if the JSON representation is compressed.
- **Transfer coding**: `chunked` if the HTTP/1.1 message needs to split content into chunks to signal its endpoint.
- **Transport/security**: TCP/TLS for HTTP/1.1 or QUIC for HTTP/3, neither of which is one of the two HTTP encoding fields above.

| Layer | Example | What it answers |
|---|---|---|
| Business domain | Product `P-42` costs 120000 | What does the data mean? |
| Representation/media type | `{"id":"P-42","price":120000}`, `Content-Type: application/json` | What kind of content is the body? |
| Content coding | `Content-Encoding: gzip` | How were representation bytes encoded/compressed? |
| H1 transfer coding | `Transfer-Encoding: chunked` | How are HTTP/1.1 message bytes framed? |
| Transport | TCP segments, TLS records | How do bytes cross the network? |

**There is no 1–1 mapping** among an HTTP chunk, a TCP packet, and a business record. One chunk may contain multiple NDJSON lines; one UTF-8 character may be split across two chunks. The HTTP parser must strip transfer coding before the business data parser runs.

## 3. What is `Content-Encoding`?

`Content-Encoding` indicates the content coding applied to the representation. Common content codings:

| Coding | Purpose | Notes |
|---|---|---|
| `gzip` | Compression in gzip format | Common for text/JSON |
| `br` | Brotli compression | Common for web content; compatibility depends on client |
| `deflate` | Deflate format per HTTP coding registry | Has historical implementation quirks; follow standard/libraries |
| `zstd` | Zstandard content coding when supported by peers | Must not assume every HTTP client understands it |
| `identity` | No content coding applied | Mainly encountered in negotiation; normally **no need** to emit `Content-Encoding: identity` |

Example where the server picks gzipped JSON:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Content-Encoding: gzip
Content-Length: 135

[135 actual gzip bytes, not the characters in square brackets]
```

**This is an illustrative response:** the bracketed part is a comment, not 135 real gzip bytes. When compressed, the content transmitted over HTTP is gzip bytes. To read JSON, the application must decode content coding before character decoding and JSON parsing.

### Does compression change the "content type"?

Not in the sense an application developer typically thinks of it. `Content-Type: application/json` still describes the JSON media type; `Content-Encoding: gzip` states the bytes must be **decompressed** to recover the JSON representation for the parser.

Because content coding is metadata of the **representation**, it matters greatly for caching, validators, and range requests. A gzipped JSON representation and the same uncompressed JSON can have different byte sequences, content lengths, and ETags.

## 4. What is `Transfer-Encoding`?

`Transfer-Encoding` indicates the **transfer codings applied to the message body** for proper transmission over **HTTP/1.1**. The most common:

```http
HTTP/1.1 200 OK
Content-Type: text/plain
Transfer-Encoding: chunked

5
hello
0

```

At the byte level, the transfer-coded body is:

```text
5\r\nhello\r\n0\r\n\r\n
```

This part is **15 bytes** long, whereas the content delivered to the application after dechunking is only the **5 bytes** `hello`.

Chunked lets the receiver locate the **end of the message** without knowing the total content byte count beforehand. Each chunk has hex `chunk-size` + CRLF + exact N data bytes + CRLF; a zero-sized last chunk and terminating trailer section signal the body is complete.

### Transfer coding is not business content

- Chunk size `5` is not a character of content `hello`.
- Chunk framing CRLFs do not belong to the dechunked body text.
- Trailer fields are HTTP metadata at the end of a message, not final JSON lines.
- Receivers **must not parse JSON directly from raw chunked bytes** without removing transfer coding first.

### Can transfer codings other than chunked appear?

Under HTTP/1.1 semantics, `Transfer-Encoding` can list multiple codings, such as `gzip, chunked`, when supported by peers/hops. However, web applications normally express compression via **`Content-Encoding: gzip`**, while `Transfer-Encoding: chunked` handles framing. Never assume `Transfer-Encoding: gzip` is identical to `Content-Encoding: gzip`.

## 5. End-to-end diagram: from JSON to bytes on the connection

```mermaid
flowchart TD
    A["Product object in application"] --> B["Serialize into JSON text"]
    B --> C["Encode characters into UTF-8 bytes"]
    C --> D{"Chosen Content-Encoding?"}
    D -- "gzip" --> E["Compress content bytes → gzip representation"]
    D -- "Uncompressed" --> F["Content bytes in JSON form"]
    E --> G{"HTTP version / transmission mode?"}
    F --> G
    G -- "HTTP/1.1 chunked" --> H["Produce chunk-size, chunk-data, last chunk"]
    G -- "HTTP/1.1 length" --> I["Content-Length matching content bytes"]
    G -- "HTTP/2 or HTTP/3" --> J["DATA frames and stream end"]
    H --> K["Transport: TCP / TLS"]
    I --> K
    J --> L["Version-specific transport"]
```

On the receiving side, the logical flow runs in reverse:

```mermaid
flowchart LR
    A["Received bytes"] --> B["HTTP parser identifies message/stream"]
    B --> C["Remove transfer coding if any (dechunk)"]
    C --> D["Content bytes per Content-Encoding"]
    D --> E["Decompress gzip/br if selected"]
    E --> F["Decode UTF-8"]
    F --> G["Parse JSON, CSV, HTML..."]
    G --> H["Validate schema and run business logic"]
```

This is a **logical** diagram: H2/H3 have no chunked to strip; browsers or frameworks may decompress automatically before returning `Response.body`/`InputStream`. Always check **at which layer a specific API delivers bytes** before decompressing a second time.

## 6. Three responses for the same content: identity, gzip, gzip + chunked

Take compact JSON:

```json
{"id":"P-42","price":120000}
```

This string is **28 UTF-8 bytes** if there is no trailing newline, re-serialization, or compression.

### Case A — uncompressed representation, HTTP/1.1 length

```http
HTTP/1.1 200 OK
Content-Type: application/json
Content-Length: 28

{"id":"P-42","price":120000}
```

The H1 parser reads exact 28 content bytes. The JSON parser sees the exact same 28 ASCII bytes after the framing step.

### Case B — gzip and Content-Length

```http
HTTP/1.1 200 OK
Content-Type: application/json
Content-Encoding: gzip
Content-Length: N

[N actual gzip bytes]
```

This is a **schematic**: `N` must be replaced by the server with **an actual decimal integer**, and the comment line replaced by actual gzip bytes. N is the **post-gzip byte length**, not 28 and not the character count of decompressed content.

### Case C — gzip and chunked

```http
HTTP/1.1 200 OK
Content-Type: application/json
Content-Encoding: gzip
Transfer-Encoding: chunked

[hex chunk-sizes, chunk-data containing gzip bytes, last chunk 0]
```

This is also a schematic, not a complete raw message. The server produced gzip content bytes and then applied **chunked transfer coding**. The receiver dechunks first, decompresses gzip second, and only then parses JSON.

| Question | A: Uncompressed JSON | B: Gzip JSON + CL | C: Gzip JSON + chunked |
|---|---|---|---|
| `Content-Type` | `application/json` | `application/json` | `application/json` |
| `Content-Encoding` | Absent/identity | `gzip` | `gzip` |
| `Transfer-Encoding` | Absent | Absent | `chunked` |
| `Content-Length` | 28 | N = gzip bytes | **Must not send** with TE |
| H1 body endpoint | Exact 28 bytes | Exact N gzip bytes | Last chunk and trailer end |
| Bytes passed to JSON parser | JSON after framing | JSON after decompression | JSON after dechunk + decompression |

**Same resource does not mean same representation bytes.** Do not guess N from the initial 28 bytes: gzip length includes overhead, encoding structure, and varies by content and implementation.

## 7. Which layer's bytes does `Content-Length` count?

When `Content-Length` is used to delimit the content of an HTTP/1.1 message **without `Transfer-Encoding`**, it represents the **number of content octets currently being sent**. If `Content-Encoding` is present, these content bytes are the coding-applied representation.

| Item measured | Use to declare CL when gzipped? |
|---|---|
| Java/JavaScript object size before serialization | **No** |
| Character count of JSON string | **No** |
| Uncompressed UTF-8 JSON length | **No**, if actually sending gzip |
| Length of gzip bytes handed to HTTP stack | **Yes**, if CL applies and framing uses CL |
| Sum of chunk-size lines + CRLF + gzip chunks | **No**; never declare CL alongside TE |
| Bytes of TLS records/TCP segments | **No** |

### Extra divergence with Vietnamese and emojis

```text
Sổ tay A5   = 9 UTF-16 code units, 11 UTF-8 bytes
😊           = 2 UTF-16 code units, 4 UTF-8 bytes
```

Even **before the gzip step**, UTF-8 byte count can differ from `String.length()` or `string.length`. After gzip, the byte count changes again. Therefore, if you must compute a CL number, measure **the final byte array that the HTTP layer treats as content**, rather than taking a number from an earlier step and copying it.

### If the gzip stream is not finished yet, is N known?

If content is generated and compressed incrementally, the server may **not know the total gzip byte count** before sending headers. In HTTP/1.1, chunked is a valid framing method for this case. Buffering the entire output just to compute CL can consume excessive RAM and add latency; streaming requires limits, backpressure, and cancellation/timeout handling.

## 8. `Content-Encoding: gzip` differs from `Transfer-Encoding: gzip`

The two lines below **do not share the same semantics**:

```text
Content-Encoding: gzip
Transfer-Encoding: gzip
```

| Perspective | `Content-Encoding: gzip` | `Transfer-Encoding: gzip` |
|---|---|---|
| Belongs to layer | Representation/content coding | Message transfer coding in H1 |
| Purpose | Describes gzipped representation | Describes encoding applied during transfer |
| Cache/validator impact | Crucial: representation is encoded | Not treated as persistent representation metadata like CE |
| Negotiation relation | `Accept-Encoding` | `TE` carries transfer-coding acceptance semantics |
| Decode order | After stripping transfer coding | Before decoding `Content-Encoding` |
| Real-world prevalence | Very common | Rare; must verify hop support |

Conceptual example:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Transfer-Encoding: gzip, chunked

[chunked frames containing bytes after transfer gzip]
```

With that list of transfer codings, the sender applies `gzip` then `chunked`; the receiver **dechunks first and then decodes transfer gzip**. This is not a universal substitute for `Content-Encoding: gzip`; clients/gateways may not support that transfer coding and may respond with an appropriate error.

**Do not implement transfer gzip yourself just to compress JSON** in normal integration systems. Compressing the representation via `Content-Encoding` and using HTTP-version-appropriate framing is clearer, more compatible, and cache-friendly.

## 9. Multiple content codings: order in the header is meaningful

HTTP allows expressing a chain of content codings. If a representation had `gzip` applied and then `br`, metadata might state:

```http
Content-Encoding: gzip, br
```

Reading left to right gives the **order in which codings were applied** to the representation. The receiver must **unwind from right to left**: decode `br` first, decode `gzip` second. This is an educational example about ordering; **most HTTP APIs do not need double-layered compression**.

```mermaid
flowchart LR
    A["JSON bytes"] -->|"Content coding gzip"| B["Gzip bytes"]
    B -->|"Content coding br"| C["Brotli bytes"]
    C -->|"Receiver decodes br"| D["Gzip bytes"]
    D -->|"Receiver decodes gzip"| E["JSON bytes"]
```

If outer transfer coding exists, the receiver must strip **transfer coding** before the chain of content codings. Never reverse the decoding order just because "gzip usually comes first."

### Coding-stacking bugs

- Field declares `Content-Encoding: gzip, br` yet payload is only gzip.
- Gateway decompressed gzip yet still forwarded `Content-Encoding: gzip`.
- Client/browser auto-decompressed, and the application wrapped `GZIPInputStream` around already-decompressed bytes.
- A middleware layer compressed a second time without updating metadata or validators.

These bugs typically manifest as `invalid gzip header`, decoder errors, garbled characters, or the JSON parser failing on the payload.

## 10. Client selects content coding using `Accept-Encoding`

For example, a client can send:

```http
GET /v1/reports/R-42 HTTP/1.1
Host: api.shop.example
Accept: application/json
Accept-Encoding: gzip, br

```

The server checks which codings the client supports and selects a representation satisfying resource and content negotiation rules.

```http
HTTP/1.1 200 OK
Content-Type: application/json
Content-Encoding: gzip
Vary: Accept-Encoding
Cache-Control: private, max-age=30
Content-Length: 135

[135 actual gzip bytes]
```

Here the server picked `gzip` rather than being forced to pick both gzip and br. `Vary: Accept-Encoding` tells caches that this request header influences the selected representation.

### Quality values and exceptions

```text
Accept-Encoding: br;q=1.0, gzip;q=0.6, identity;q=0.2
```

`q` is an **acceptance weight** in negotiation, not a compression ratio. `q=0` indicates that coding is **not acceptable**. `*` and `identity` have special rules regarding acceptability of unencoded representations; never write server logic using `header.includes("gzip")` because `gzip;q=0` still contains the substring `"gzip"`.

If the server cannot provide any representation acceptable to the client, it may return `406 Not Acceptable`; some HTTP contexts also allow another handling choice per standard/policy. **Do not assume merely seeing `Accept-Encoding` forces the server to compress**.

### `Accept-Encoding` and `Content-Encoding` apply in opposite directions

| Field | Who typically sends it? | Meaning |
|---|---|---|
| `Accept-Encoding` | Client in request | Codings the client is willing to receive in the **response** |
| `Content-Encoding` | Server in response | Coding **actually applied** to response content |
| `Content-Encoding` in request | Client when request content is encoded | Server must support or reject per contract |
| `Accept-Encoding` in response | May appear with specific semantics when server rejects request content coding | Not a sign that "the response was just gzipped" |

Never guess content coding from `Content-Type: application/json`. That header describes media type, not whether wire bytes are compressed.

## 11. `TE` differs from `Transfer-Encoding` and `Accept-Encoding`

Three easily confused field names:

```http
Accept-Encoding: gzip
TE: trailers
Transfer-Encoding: chunked
```

| Field | Function | Version notes |
|---|---|---|
| `Accept-Encoding` | Negotiation for **content coding** of a representation | Used across HTTP versions per semantics |
| `TE` | Request field specifying transfer codings/trailers the client accepts | In HTTP/2/3 only a very restricted case for `trailers` applies |
| `Transfer-Encoding` | Transfer codings actually applied to an H1 message | Must not be sent in HTTP/2/3 |

In HTTP/1.1, `TE: trailers` relates to willingness to process trailer fields and is managed as information for the current hop. It does **not** mean the request/response is being chunked; to see if chunked is actually used, inspect `Transfer-Encoding`.

**Remember:** `Accept-Encoding` does **not** enable chunked. `Transfer-Encoding: chunked` does **not** require the client to accept gzip. They serve two independent duties.

## 12. HTTP/1.1: avoid conflicting `Content-Length` and `Transfer-Encoding`

An HTTP/1.1 sender **must not** emit a message containing both:

```text
Content-Length: 135
Transfer-Encoding: chunked
```

This is solely an example of an **invalid header pair**, not an exploit request. If both appear, transfer coding takes precedence under H1 receiving rules, yet the sender-produced message is invalid and may indicate risk of divergent boundary parsing across proxies/origins.

### Valid configurations

| H1 configuration | Valid framing? | Reason |
|---|---|---|
| `Content-Encoding: gzip` + `Content-Length: 135`, no TE | **Yes**, if exact 135 gzip bytes | CL describes compressed content bytes |
| `Content-Encoding: gzip` + `Transfer-Encoding: chunked`, no CL | **Yes** | Chunked delimits the gzip bytes sent |
| `Content-Encoding: gzip`, applicable close-delimited response | **Possible** | Content ends on connection close; poorer truncation detection |
| `Transfer-Encoding: chunked` + `Content-Length: 135` | **No** for sender | Two length mechanisms present together |
| Duplicate `Content-Length` with differing values | **No** | Conflicting framing; do not guess |
| Chunk-size 0 absent yet connection closed | **Incomplete** | Missing last chunk |

**Security:** proxies/gateways must reject ambiguous framing or handle per full rules; when forwarding a message with TE, never retain a received CL. Multi-hop parsers determining differing request boundaries on reused connections can cause request desynchronization/smuggling.

## 13. Streaming compression: `flush()` timing does not create record boundaries

Imagine a server with a large CSV report compressing with gzip as it generates:

```mermaid
sequenceDiagram
    participant A as Server application
    participant G as Gzip encoder
    participant H as HTTP/1.1 stack
    participant C as HTTP client
    A->>G: CSV record 1
    G->>H: Partial gzip bytes
    H-->>C: Chunked DATA in H1
    A->>G: CSV records 2 and 3
    G->>H: More gzip bytes
    H-->>C: Chunked DATA in H1
    A->>G: End content
    G->>H: Gzip footer/stream end
    H-->>C: Last chunk 0 + trailers if any
    Note over C: Dechunk → complete decompression → CSV parser
```

**No guarantee**:

- That one CSV row maps to one gzip block.
- That one gzip block maps to one HTTP chunk.
- That one `OutputStream.write()`/`flush()` maps to one TCP packet or one `InputStream.read()`.
- That any single chunk is a self-contained gzip stream able to decompress alone.

Gzip can have a checksum/trailer at the **end of the compressed stream**; if content is cut off mid-way, the decoder may detect an error even when close-delimited HTTP framing saw EOF. Still, a checksum alone is not a promise that all business records were generated completely.

### Backpressure and limits

Streaming can reduce memory, yet requires limits on pre- and post-decompression bytes, time, concurrent connections/streams, buffers, and generation rate. A slow client can cause the server to wait; the gzip encoder and HTTP writer must respect backpressure rather than accumulating unbounded payloads in RAM.

## 14. HTTP/2 and HTTP/3: have Content-Encoding, have no HTTP chunked

HTTP content coding semantics **do not disappear** when upgrading versions, yet transfer framing changes:

| Aspect | HTTP/1.1 | HTTP/2 | HTTP/3 |
|---|---|---|---|
| Content-Type/Content-Encoding | Yes | Yes | Yes |
| Accept-Encoding | Yes | Yes | Yes |
| Content-Length | Yes when applicable; can determine H1 message length | May appear to verify content volume | May appear to verify content volume |
| `Transfer-Encoding: chunked` | **Yes** for applicable H1 messages | **No** | **No** |
| How body end is signaled | CL, chunked, or close and exceptions | Stream framing + `END_STREAM` | Valid QUIC stream termination |
| Multiple concurrent responses on connection | No H2/H3-style multiplexing | Multiple streams | Multiple streams |

An HTTP/2 response can perfectly well have:

```text
:status: 200
content-type: application/json
content-encoding: gzip
content-length: 135

DATA frame(s): 135 bytes gzip content
END_STREAM
```

This is **logical** notation, not a raw wire dump. There are no chunk-size lines `5\r\n...0\r\n\r\n` inside H2 DATA frames.

### Gateway translating H2/H3 to H1

When receiving bytes from an H2/H3 stream and sending to an H1 origin, the gateway must construct **new H1 framing**: CL if total bytes are known, or chunked if streaming without known size. **Never** copy `Transfer-Encoding` into/out of an H2/H3 message or keep a stale CL after transforming content coding.

If an H2/H3 message has a CL mismatching its content byte count, it is malformed per version rules; the gateway must **not** treat it as a normal representation and silently patch it when forwarding.

## 15. No-body responses: still carry Content-Encoding metadata

Special responses must be handled **before** deciding to read a body via CL/TE:

| Response type | Has current body? | Meaning of metadata |
|---|---|---|
| Response to `HEAD` | **No** | Content-Type/Encoding/Length may describe corresponding GET |
| `1xx Informational` | **No** | Provisional info; final response may follow |
| `204 No Content` | **No** | Success without content; must not send CL/TE |
| `304 Not Modified` | **No** | Metadata updating/confirming cached representation |
| `205 Reset Content` | **Must not generate content** | Zero-length must be expressed validly |
| `2xx` for traditional H1 CONNECT | No ordinary HTTP body | Switches to tunnel after headers |

HEAD example:

```http
HEAD /v1/products/P-42 HTTP/1.1
Host: api.shop.example
Accept-Encoding: gzip

```

```http
HTTP/1.1 200 OK
Content-Type: application/json
Content-Encoding: gzip
Content-Length: 135
Vary: Accept-Encoding

```

The HEAD response **does not send 135 gzip bytes**. `Content-Encoding: gzip` describes the selected representation of the corresponding GET, and CL if validly sent must equal the byte length that the corresponding GET would have sent.

Similarly, `304` has no new body; CL if present describes the content length of the corresponding `200 OK` per rules, not N bytes following the `304` response. **Never attempt to decompress a non-existent body**.

## 16. Caching: `Vary: Accept-Encoding` and validators of compressed variants

A cache can store two variants of the same resource:

| Request | Response selected representation | Difference |
|---|---|---|
| `Accept-Encoding: gzip` | `Content-Encoding: gzip` | Gzip body, length N |
| Client does not accept gzip | No Content-Encoding | Identity JSON body, length M |

If the server actually selects the representation based on `Accept-Encoding`, the response usually needs:

```http
Vary: Accept-Encoding
```

This tells caches to distinguish request headers that affect representation selection. Missing an appropriate `Vary` risks serving a variant unsupported by the client.

### ETag also relates to representation bytes

```http
HTTP/1.1 200 OK
Content-Type: application/json
Content-Encoding: gzip
ETag: "p42-gzip-v7"
Vary: Accept-Encoding

[gzip content bytes]
```

```http
HTTP/1.1 200 OK
Content-Type: application/json
ETag: "p42-identity-v7"
Vary: Accept-Encoding

{"id":"P-42","price":120000}
```

These are **diagrams illustrating variants**, not byte-for-byte complete responses: the gzip part is described in prose and framing details are omitted. Core point: a **strong ETag** must not be reused identically for two representations with different bytes merely because their business meaning looks identical. Weak ETags can express semantic equivalence under weak comparison rules where appropriate.

### Cache-Control and Content-Encoding are independent

`Cache-Control: no-store` forbids storing under caching rules; `no-cache` generally permits storing yet requires revalidation before reuse. Gzip compression **does not enable/disable caching**, and chunked **is not a cache directive**.

In a `304 Not Modified` response, metadata may reflect the selected encoded representation being validated; the client/cache reuses the **appropriate stored body** rather than trying to decompress a `304` body.

## 17. Byte ranges and resume: which representation do byte offsets belong to?

A client can request part of a resource:

```http
GET /v1/files/F-42 HTTP/1.1
Host: api.shop.example
Range: bytes=0-99
Accept-Encoding: identity

```

Example response when the server honors a range:

```http
HTTP/1.1 206 Partial Content
Content-Type: application/octet-stream
Content-Range: bytes 0-99/1000
Content-Length: 100

[100 bytes of the selected representation]
```

**This is a diagram:** the bracketed line is not 100 real bytes. `Content-Length: 100` describes the **100-byte body of the current response**; `Content-Range` describes range 0–99 within the 1,000-byte selected representation.

### Why does compression complicate ranges?

If the selected representation has `Content-Encoding: gzip`, **byte ranges apply to the representation bytes in their encoded form**, not directly to byte positions inside the decompressed JSON/CSV. Therefore:

- Byte 100 of a gzip stream does **not** correspond to byte 100 of JSON text.
- A slice of gzip bytes cut from the middle of a stream usually **cannot decompress standalone**.
- A client resuming a download needs to coordinate `ETag`/validators and `If-Range` per contract, never stitching slices belonging to different encoded variants.
- A server may ignore Range and return `200 OK` with the full representation under certain conditions; the client must not blindly append new data to the saved part.

**`Accept-Encoding: identity`** in the example expresses intent to fetch a representation without content coding when supported by the server; it is not an absolute guarantee every server will honor it in all situations. Check the actual received `Content-Encoding`, status, and `Content-Range`.

### Multipart byte ranges

If a server returns multiple ranges under `multipart/byteranges`, the body also contains boundaries and part headers. When the HTTP body has CL, it counts **all bytes of the multipart content**, not just the sum of individual range data parts. When HTTP/1.1 uses chunked, chunk sizes **do not necessarily align with multipart part boundaries**.

## 18. Redirects and content negotiation: each response selects its own metadata

Suppose the client requests `/v1/reports/R-42` and the server returns a redirect:

```http
HTTP/1.1 307 Temporary Redirect
Location: https://api.shop.example/v2/reports/R-42
Content-Length: 0

```

This is a **response with 0-byte content**. If the client follows the redirect, it creates a new request to the URI in `Location`. The target response afterward may choose gzip JSON, identity JSON, or CSV. **Never sum CLs across responses from different turns**, nor treat chunked framing of the target response as a continuation of the redirect response.

| Component | What needs to be decided | What must not be assumed |
|---|---|---|
| `307`/`308` | When following redirect, preserve request method/body per semantics | Do not arbitrarily decompress/alter request content coding when changing URI |
| `303` | Per semantics directs to another resource, typically GET | Do not confuse with `304 Not Modified` |
| `Accept` | Selects media type like JSON/CSV/HTML | Not a gzip choice |
| `Accept-Encoding` | Selects content coding like gzip/br | Not a media type choice |
| `Content-Encoding` | Actual coding of selected representation | Does not mean H1 chunked is used |
| `Transfer-Encoding` | Message transfer coding on current H1 hop | Not a property carried across redirects |

Especially when redirecting to a different origin, clients must protect `Authorization` and cookies per policy, never copying credentials arbitrarily. Compression and chunked do not replace redirect safety rules.

## 19. Requests can also carry `Content-Encoding`

Many lessons only illustrate servers **compressing responses**, yet clients can also send **encoded request content** when supported by the API.

Conceptual example uploading gzipped JSON:

```http
POST /v1/imports HTTP/1.1
Host: api.shop.example
Content-Type: application/json
Content-Encoding: gzip
Content-Length: N

[N gzip bytes representing the JSON request]
```

N must be the actual gzip byte size sent, not the original JSON size. An HTTP/1.1 client streaming a gzip request can select chunked if total length is unknown upfront; still **never send both CL and TE**.

### Server workflow when receiving a gzip request

```mermaid
flowchart TD
    A["HTTP server receives request"] --> B["Validate HTTP framing and limits"]
    B --> C["Read full content bytes via CL/chunked/stream"]
    C --> D{"Content-Encoding supported?"}
    D -- "Yes: gzip" --> E["Bounded decompression"]
    D -- "No" --> F["Reject per contract, typically 415"]
    E --> G["Decode text / parse JSON"]
    G --> H["Validate schema, authorization, and business logic"]
```

**`415 Unsupported Media Type`** can apply to an unsupported request content coding, not just `Content-Type`. The server may provide information about acceptable codings in the response where standard/implementation allows. **`406 Not Acceptable`**, by contrast, generally concerns inability to select a response representation matching client accept requirements.

### Enforce authorization and limits at both layers

A small gzip request of a few KB can decompress into enormous data. Limiting only **compressed bytes** received over HTTP still leaves the server vulnerable to RAM/CPU exhaustion during decompression. Limit all of:

1. Bytes received per HTTP framing.
2. Decompressed bytes.
3. Expansion ratio and processing time where appropriate.
4. JSON depth/size, record count, or string lengths per schema.
5. Access permissions and allowed data types.

**Valid Content-Encoding does not prove a request is trustworthy.** A valid gzip checksum does not replace authentication, authorization, validation, or idempotency.

## 20. Proxies and API gateways: may change transfer coding, should not silently alter representation

A request/response traverses multiple hops:

```mermaid
flowchart LR
    C["Client: HTTP/2 or H1"] --> P["CDN / reverse proxy"]
    P --> G["API gateway: applies policy"]
    G --> O["Origin: H1/H2"]
    O -->|"Response selected representation"| G
    G -->|"May reframe on next hop"| P
    P --> C
```

### Reframing vs. transcoding

- **Reframing**: changing how **the same content bytes** are delimited on the next hop. For example, upstream HTTP/1.1 uses chunked while downstream HTTP/2 uses DATA frames. When content coding is unchanged, representation bytes can stay intact.
- **Content transcoding**: decompressing gzip and sending identity, or compressing identity into gzip/br. This **changes the selected representation bytes** and requires updating related metadata.

| What does the gateway do? | What must be updated/checked |
|---|---|
| Receive H1 chunked, send H2 | Dechunk, use H2 stream framing; never copy `Transfer-Encoding: chunked` |
| Receive H2 stream, send H1 unknown length | Can choose valid H1 chunked |
| Buffer full H1 response then send CL | CL must equal **egress content bytes**, not upstream wire bytes |
| Decompress gzip before sending to client | Remove/update `Content-Encoding`; recompute CL if used; check ETag, caching, range |
| Compress JSON into gzip | Add `Content-Encoding: gzip`, matching metadata/CL, `Vary` when negotiation uses header |
| Select another variant per request header | Check `Vary`, validators, and cache-key |
| Translate H2/H3 to H1 | Verify stream completeness and valid framing; never create TE+CL conflict |

**Security point:** retaining an old `Content-Length` after re-encoding or sending both TE and CL is a bug that can lead to parser disagreement. Proxies/origins parsing different message endpoints on reused connections can cause request/response desynchronization and request smuggling risks.

### Hop-by-hop and end-to-end

Semantically, `Transfer-Encoding` describes the message on the H1 transport hop and must be handled when an intermediary forwards. `Content-Encoding` describes the selected representation; if an intermediary keeps bytes intact, it preserves this metadata accordingly. If it actively transforms the representation, it must not treat all old metadata (CL, validators, range, caching) as invariant.

## 21. Security and resilience: what risks does compression introduce?

### 21.1. Decompression bombs and resource pressure

Compressed content can be small on the wire yet expand vastly. An API checking only `Content-Length: 10000` on gzip bytes cannot infer the decoded body is under 10 KB.

Defenses: cap **compressed input size**, **decoded output size**, CPU time, concurrent streams, allocations, record counts, JSON depth, and rate limits. Avoid holding the entire decompressed dataset in memory unnecessarily.

### 21.2. Compression side channels

In certain security contexts, compressing **secrets in a response** together with **attacker-controlled data** can let response size leak information via a side channel, even over TLS. These issue families are commonly discussed alongside compression-based attacks.

Risk-appropriate mitigations: avoid compressing responses mixing secrets with untrusted input, isolate sensitive data from reflected input, enforce token/CSRF policies, and review security design. **HTTPS does not automatically erase all ciphertext-size risks.**

### 21.3. Framing ambiguity

HTTP/1.1 TE+CL conflicts, conflicting duplicated CLs, malformed chunk-sizes, or invalid trailers can cause proxies and origins to interpret differently. **Reject ambiguous message framing** at ingress, update parsers/gateways, and never write custom parsers relying on `parseInt()` + searching for `}`.

### 21.4. Incomplete compressed data errors

Gzip streams include termination/checksum info allowing decoders to catch certain content errors. However, **reporting full gzip bytes and a valid checksum still does not prove all business records are complete** if the server intentionally or accidentally compressed only part of a dataset. Validate schema, record counts, and business versions/checksums when needed.

## 22. Java 11+ HttpClient: requesting gzip and decompressing at the right layer

The example below uses `java.net.http.HttpClient`, receives response bytes, and inspects `Content-Encoding`. This clearly illustrates the difference between bytes **after HTTP transfer framing** and bytes **after content decoding**.

```java
import java.io.ByteArrayInputStream;
import java.io.InputStream;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;
import java.time.Duration;
import java.util.zip.GZIPInputStream;

public class ProductGzipClient {
    public static void main(String[] args) throws Exception {
        HttpClient client = HttpClient.newBuilder()
            .connectTimeout(Duration.ofSeconds(3))
            .build();

        HttpRequest request = HttpRequest.newBuilder()
            .uri(URI.create("http://127.0.0.1:8098/gzip-fixed"))
            .timeout(Duration.ofSeconds(8))
            .header("Accept", "application/json")
            .header("Accept-Encoding", "gzip")
            .GET()
            .build();

        HttpResponse<byte[]> response = client.send(
            request, HttpResponse.BodyHandlers.ofByteArray());

        if (response.statusCode() != 200) {
            throw new IllegalStateException(
                "HTTP status: " + response.statusCode());
        }

        byte[] encodedBytes = response.body();
        String coding = response.headers()
            .firstValue("Content-Encoding")
            .orElse("identity")
            .trim();

        byte[] decodedBytes;
        if (coding.equalsIgnoreCase("gzip")) {
            try (InputStream gzip = new GZIPInputStream(
                    new ByteArrayInputStream(encodedBytes))) {
                // Use readAllBytes only for small responses in local demo.
                decodedBytes = gzip.readAllBytes();
            }
        } else if (coding.equalsIgnoreCase("identity")) {
            decodedBytes = encodedBytes;
        } else {
            throw new IllegalStateException(
                "Unsupported content coding: " + coding);
        }

        System.out.println("Received HTTP content bytes: " +
            encodedBytes.length);
        System.out.println("Decoded representation bytes: " +
            decodedBytes.length);
        System.out.println(new String(
            decodedBytes, StandardCharsets.UTF_8));
    }
}
```

**Assumption of the example:** uses JDK's Java HttpClient in a configuration where returned content bytes have not been automatically stripped of `Content-Encoding`. With other HTTP clients/frameworks offering **automatic decompression**, the API may already return decoded bytes; wrapping `GZIPInputStream` again would be wrong. Always check the auto-decompression behavior of the client you use.

### Limitations that must be stated

- `ofByteArray()` and `readAllBytes()` **hold all data in RAM**, suitable for small examples, **unsafe by default** for large/untrusted payloads.
- Production should use streaming decoders, limits on **encoded and decoded bytes**, timeouts, and cancellation policies.
- `Content-Encoding` can be a list of codings; this example only supports **one** coding (`gzip` or `identity`) and rejects others.
- Incomplete gzip streams or checksum mismatches can cause `GZIPInputStream` to throw exceptions.
- Never parse JSON or run business logic before content coding is decoded properly.

### Why not set `Content-Length` manually?

For requests, Java HttpClient owns framing. Client code only declares `Accept-Encoding` to **negotiate response content coding**, which does not give it license to manually add `Transfer-Encoding: chunked` or Content-Length. Let BodyPublisher/HTTP stack pick appropriate framing fields.

## 23. Java HttpServer: three ways to send the same JSON

The test server below listens on loopback `127.0.0.1:8098` and provides three endpoints:

- `/plain`: identity JSON + fixed length.
- `/gzip-fixed`: gzip bytes + fixed length.
- `/gzip-stream`: compresses with gzip **while writing to the HTTP/1.1 stream**, causing the HTTP server to send chunked.

```java
import com.sun.net.httpserver.HttpExchange;
import com.sun.net.httpserver.HttpServer;
import java.io.ByteArrayOutputStream;
import java.io.IOException;
import java.io.OutputStream;
import java.net.InetSocketAddress;
import java.nio.charset.StandardCharsets;
import java.util.zip.GZIPOutputStream;

public class ContentCodingDemoServer {
    private enum Mode { PLAIN, GZIP_FIXED, GZIP_STREAM }

    public static void main(String[] args) throws IOException {
        HttpServer server = HttpServer.create(
            new InetSocketAddress("127.0.0.1", 8098), 0);

        byte[] json = "{\"id\":\"P-42\",\"price\":120000}"
            .getBytes(StandardCharsets.UTF_8);

        server.createContext("/plain",
            ex -> serve(ex, json, Mode.PLAIN));
        server.createContext("/gzip-fixed",
            ex -> serve(ex, json, Mode.GZIP_FIXED));
        server.createContext("/gzip-stream",
            ex -> serve(ex, json, Mode.GZIP_STREAM));

        server.start();
        System.out.println("Listening: http://127.0.0.1:8098");
    }

    private static byte[] gzip(byte[] bytes) throws IOException {
        ByteArrayOutputStream buffer = new ByteArrayOutputStream();
        try (GZIPOutputStream gz = new GZIPOutputStream(buffer)) {
            gz.write(bytes);
        }
        return buffer.toByteArray();
    }

    private static void serve(
            HttpExchange exchange, byte[] json, Mode mode)
            throws IOException {
        try {
            if (!"GET".equals(exchange.getRequestMethod())) {
                exchange.sendResponseHeaders(405, -1);
                return;
            }

            exchange.getResponseHeaders().set(
                "Content-Type", "application/json; charset=utf-8");
            exchange.getResponseHeaders().set(
                "Cache-Control", "no-store");

            if (mode != Mode.PLAIN) {
                exchange.getResponseHeaders().set(
                    "Content-Encoding", "gzip");
            }

            if (mode == Mode.GZIP_STREAM) {
                // JDK HttpServer: responseLength=0 -> H1 chunked.
                // Gzip stream completes when GZIPOutputStream closes.
                exchange.sendResponseHeaders(200, 0);
                try (GZIPOutputStream gz = new GZIPOutputStream(
                        exchange.getResponseBody())) {
                    gz.write(json);
                }
            } else {
                byte[] bytes = mode == Mode.GZIP_FIXED
                    ? gzip(json) : json;
                exchange.sendResponseHeaders(200, bytes.length);
                try (OutputStream out = exchange.getResponseBody()) {
                    out.write(bytes);
                }
            }
        } finally {
            exchange.close();
        }
    }
}
```

### What actually differs across the three endpoints?

| Endpoint | Content bytes before HTTP framing | H1 framing |
|---|---|---|
| `/plain` | 28 bytes ASCII JSON | `Content-Length: 28` |
| `/gzip-fixed` | Gzip bytes built completely in memory | CL equals gzip byte size |
| `/gzip-stream` | Gzip bytes generated while writing stream | `Transfer-Encoding: chunked`; no CL |

**Do not guess how many bytes the gzip body has** without running/measuring actual bytes. Depending on implementation/gzip metadata and content, encoded size varies. `/gzip-stream` uses `sendResponseHeaders(200, 0)` per **JDK HttpServer convention** (length unknown upfront → chunked), **not HTTP header `Content-Length: 0`**.

### Limitations of the demo server

- The three endpoints **hardcode** transmission modes for learning and do not perform `Accept-Encoding` negotiation. Thus do not call `/gzip-fixed` with a client lacking gzip support expecting automatic fallback.
- Data is dummy JSON and the server binds only to loopback; lacks auth, TLS, graceful shutdown, compression policy, logging, or production resource limits.
- `GZIPOutputStream.close()` writes the gzip footer; the HTTP stack writes the last chunk when the response stream closes.
- A single `gz.write(json)` does not guarantee one gzip block, one HTTP chunk, or one TCP packet.
- Never write code manually inserting `Transfer-Encoding` or `Content-Length` into headers; let the library manage them.

## 24. Browser `fetch`: responses are typically auto-decompressed

Browsers manage content negotiation and content decoding for many common codings. JavaScript reading via `response.text()`, `response.json()`, or `response.body` **normally receives data already past HTTP framing and content decoding**.

```javascript
async function loadProduct() {
  const response = await fetch("/v1/products/P-42", {
    headers: { Accept: "application/json" }
  });

  if (!response.ok) {
    throw new Error("HTTP " + response.status);
  }

  const coding = response.headers.get("Content-Encoding");
  const length = response.headers.get("Content-Length");
  const product = await response.json();

  console.log("Declared content coding:", coding);
  console.log("Declared encoded byte length:", length);
  console.log("Decoded product object:", product);
  return product;
}
```

### Three things not to do in the browser

1. **Do not try to set `Accept-Encoding` manually via browser Fetch** as an ordinary header: it is a user-agent-controlled header, and the browser manages compression capabilities.
2. **Do not compare `response.text().length` directly against `Content-Length`** of a gzip response: JS strings count UTF-16 code units, whereas CL states encoded content bytes.
3. **Do not decompress gzip a second time** on `response.body` if the browser already decoded content coding before delivering bytes to JavaScript.

In cross-origin responses, script access to certain headers also depends on CORS expose policies. `Content-Length` may be absent when responses use streaming/chunked, and `Response` metadata may be restricted on opaque responses.

### Can the browser read HTTP chunks?

Not in any guaranteed way via `ReadableStream.getReader()`. The `Uint8Array` slices JavaScript receives are **content buffers past the HTTP stack**, not H1 chunk-size lines. Chunk boundaries and TLS packets are not application record boundaries.

## 25. Using `curl` to observe encoding and framing

While the Java test server is running, save the code as `ContentCodingDemoServer.java`, then compile and run in your learning environment:

```bash
javac --add-modules jdk.httpserver ContentCodingDemoServer.java
java --add-modules jdk.httpserver ContentCodingDemoServer
```

In another terminal:

```bash
# Uncompressed JSON
curl --http1.1 -i http://127.0.0.1:8098/plain

# Gzip fixed-length: --compressed lets curl decode body automatically
curl --http1.1 --compressed -i http://127.0.0.1:8098/gzip-fixed

# Gzip + H1 chunked: --compressed decodes content coding for display
curl --http1.1 --compressed -i http://127.0.0.1:8098/gzip-stream

# View headers only without printing binary gzip to terminal
curl --http1.1 -sS -D - -o /dev/null http://127.0.0.1:8098/gzip-stream
```

With Windows PowerShell 5.1, `curl` may be an alias for `Invoke-WebRequest`; use `curl.exe` when you want the actual curl tool:

```powershell
curl.exe --http1.1 --compressed -i http://127.0.0.1:8098/gzip-fixed
curl.exe --http1.1 -sS -D - -o NUL http://127.0.0.1:8098/gzip-stream
```

| Option | Role |
|---|---|
| `--http1.1` | Requests H1 to observe CL or chunked |
| `-i` | Prints response status/headers with output |
| `-D -` | Prints headers to stdout |
| `-o /dev/null` or `-o NUL` | Discards response content in the corresponding OS demo |
| `--compressed` | Requests curl-supported compression and decodes content for output |
| `--raw` | Disables curl's auto-decoding of transfer/content coding; suitable in test environments to view raw bytes |
| `-v` | Inspects request/response headers and connection details |

### Why not use plain `curl -i` with gzip?

A gzip body is **binary data**; printing it straight to the terminal can output garbage characters. With `--compressed`, curl can show **decompressed JSON** while response headers still report `Content-Encoding: gzip` and CL in **encoded bytes**. That is not an HTTP error; two different layers are being observed.

If you want raw coded bytes to inspect with a hex tool during testing, use `--raw` and `-o` pointing to **a test file**, rather than dumping raw binary to the terminal or sensitive logs. Note that `--raw` with chunked will also include chunk framing metadata, so the output is not a clean gzip file ready to feed straight into a gzip decoder.

### Do not confuse `curl -I` with an actual GET

`curl -I` sends **HEAD** to retrieve metadata; a HEAD response has no content. `Content-Length` and `Content-Encoding` in HEAD may describe a hypothetical GET, not downloaded gzip bytes. To compare actual transferred bytes, use GET and observe the corresponding body/framing.

## 26. End-to-end scenario: CSV report API across multiple HTTP hops

System topology: **browser → edge gateway → Java report service**. The user downloads a report at URI:

```text
https://api.shop.example/v1/reports/R-42/download
```

Business contract: on success, the response is CSV representing the output of report `R-42`. The gateway may speak HTTP/2 to the browser and HTTP/1.1 to the Java service.

```mermaid
sequenceDiagram
    autonumber
    participant B as HTTP/2 Browser
    participant G as API Gateway
    participant J as HTTP/1.1 Java service
    B->>G: GET /v1/reports/R-42/download
    Note over B,G: Browser supports gzip/br via user agent
    G->>J: GET report over H1 upstream
    J-->>G: 200, Content-Type text/csv, Content-Encoding gzip, TE chunked
    J-->>G: Chunks containing gzip bytes
    J-->>G: Last chunk and trailer end
    Note over G: Dechunk and receive full gzip content
    G-->>B: :status 200, content-type text/csv, content-encoding gzip
    G-->>B: HTTP/2 DATA frames containing gzip bytes
    G-->>B: END_STREAM
    Note over B: Browser decodes gzip into CSV text
```

### At each hop, what stays preserved?

| Hop | Actual content | Framing |
|---|---|---|
| Java service → Gateway | **Gzip bytes** of CSV | H1 chunked |
| Gateway after dechunking | Still **gzip bytes** if gateway does not transcode | Reassembled content bytes |
| Gateway → Browser | Same gzip bytes (if untransformed) | H2 DATA frames and stream end |
| Browser → CSV parser | **CSV bytes after decompression**, then text | Decoded content, no H1 chunk-sizes left |

**Easy mistake:** the gateway receives 20 upstream chunks and tries to emit 20 HTTP/2 DATA frames "with the same boundaries." There is no mandatory correspondence. The gateway can split or coalesce DATA frames per flow control; the CSV parser simply needs accurate decoded content.

### What happens if the gateway decompresses?

If the gateway proactively decodes gzip to send **identity CSV** down to the browser:

1. It must **not keep `Content-Encoding: gzip`** on the decompressed response.
2. If using `Content-Length`, it must compute the length of the final **identity CSV bytes**.
3. `ETag`, `Vary`, cache/validator, and Range metadata need updating for the new variant.
4. The HTTP/2 response still ends with stream framing, without chunked.
5. The browser must not run a gzip decoder on identity CSV.

### What if the upstream drops mid-gzip-stream?

If the Java service uses chunked yet never sends the last chunk, the gateway must treat the upstream response as **incomplete**. If it already forwarded `200 OK` and part of the body to the browser, changing the status to `500` **is no longer straightforward**. It needs to terminate/cancel the stream appropriately, report the failure in telemetry, and avoid caching an incomplete representation.

If the upstream ended chunked validly yet the gzip bytes are corrupted, the **content decoder** detects the error. That is a **different layer** of error from a missing last chunk.

## 27. Diagnostic workflow when content is corrupted or length mismatches

```mermaid
flowchart TD
    A["Client reports body, JSON, or gzip error"] --> B["Identify HTTP version and hop"]
    B --> C{"Valid status/headers present?"}
    C -- "No" --> D["Investigate DNS, TLS, timeout, network before response"]
    C -- "Yes" --> E{"Does method/status allow content?"}
    E -- "No: HEAD/1xx/204/304..." --> F["Do not read body; check metadata semantics"]
    E -- "Yes" --> G["Check framing: H1 CL/TE or H2/H3 stream"]
    G --> H{"Message body complete per framing?"}
    H -- "No" --> I["Truncated/malformed/timeout: handle HTTP-layer error"]
    H -- "Yes" --> J["Check Content-Encoding and decoder"]
    J --> K{"Coding supported and decoded cleanly?"}
    K -- "No" --> L["Wrong metadata, corrupt gzip, missing footer, or double decoding"]
    K -- "Yes" --> M["Decode charset and parse media type"]
    M --> N["Validate schema, cache/ETag, and business logic"]
```

### Symptom → first check table

| Symptom | First check | Do not jump to conclusions |
|---|---|---|
| `Content-Length: 135` yet `response.text().length` is 500 | Does response have `Content-Encoding: gzip` and did browser decompress? | Server CL is not necessarily wrong |
| Saw `Transfer-Encoding: chunked` yet no Content-Length | Is this valid H1 chunked? | Not a "missing header" |
| Client sees garbled characters reading JSON | Parsing gzip bytes before decoding? | Do not blindly fix with UTF-16 encoding |
| Gzip decoder says `Not in GZIP format` | Was body really encoded, already auto-decoded, or header wrong? | Do not assume attacker tampered bytes |
| Gzip decoder reports EOF/checksum error | Is gzip stream complete? Was HTTP framing interrupted? | Not merely a JSON schema error |
| Chunked missing last chunk | Did EOF happen before chunked termination? | Do not use connection close to validate |
| H2 stream ended yet CL differs from data | Do content bytes and CL match? | Do not arbitrarily pad/trim DATA bytes |
| Gzip ETag differs from identity | Are there two selected representations with different bytes? | Different ETags are not automatically a bug |
| Range-resumed gzip file fails to open | Was the byte range taken mid-gzip-stream? | Do not stitch identity and gzip ranges |
| HEAD response has Content-Encoding | Is it a no-body HEAD? | Do not try to read gzip bytes |
| Gateway returns 502/504 | Did gateway hit an upstream error/timeout? | Does not prove origin skipped business work |
| Valid JSON yet missing report records | Are business row count/checksum/markers checked? | Gzip checksum does not prove business completeness |

### Three measurements that must not be mixed

1. **Transfer-coded wire body bytes:** includes chunk sizes/CRLF if H1 chunked.
2. **Encoded representation/content bytes:** may be gzip or br; this is the layer CL describes when applicable.
3. **Decoded payload bytes:** after decompression; if text, also involves charset, Unicode, serializer, and JSON whitespace.

For example, in a **gzipped and H1-chunked** response, three numbers might be 215, 180, and 500 bytes respectively. Those are **three hypothetical numbers illustrating the three layers**, not measurements of a specific gzip algorithm. Their differing is normal as long as metadata and framing remain consistent.

## 28. Common misconceptions

| Mistaken claim | Why it is wrong | Correct understanding |
|---|---|---|
| "Content-Encoding and Transfer-Encoding are two names for gzip." | Belong to different layers | CE is representation; TE is H1 message transfer |
| "Gzip means chunked must be used." | Compression and framing are independent | Gzip can combine with CL or chunked |
| "Chunked means JSON is compressed." | Chunked is not compression | Use CE when content coding applies |
| "Content-Length is the decompressed JSON character count." | CL counts content octets per field semantics | Count transmitted encoded bytes |
| "Gzip bytes are always smaller than original JSON." | Overhead can exceed small payloads | Never guess size; measure real bytes |
| "Seeing `Accept-Encoding: gzip` guarantees gzip response." | Server picks per negotiation/capability | Inspect response `Content-Encoding` |
| "`Content-Type: application/json` suffices to parse bytes directly." | May be gzipped | Content-decode before JSON parsing |
| "`TE: trailers` is the same as `Transfer-Encoding: chunked`." | Two distinct fields | TE indicates willingness; TE does not alter message coding |
| "Can send both TE and CL to be safe." | H1 senders must not send both | Pick a single valid framing method |
| "One HTTP chunk is always one gzip block or CSV row." | Layers split bytes independently | Dechunk/decompress then parse records |
| "HTTP/2 also sends chunk-size 0." | H2 uses frame/stream end | Do not use H1 chunked |
| "Browser fetch returns raw gzip bytes." | Browser usually auto-decodes | Identify which layer the API delivers bytes from |
| "Any gzip body can be decoded from an arbitrary byte range." | Gzip streams are stateful | Apply ranges on the encoded representation |
| "Switching gzip to identity needs no ETag update." | Representation bytes/validators may change | Handle metadata/caching properly |
| "Small compressed body means decoded body is safe." | Decompression bomb | Bound both byte directions |
| "HTTPS eliminates all compression side channels." | Ciphertext size can leak information | Evaluate sensitive data models |
| "Receiving 200 means full gzip and JSON arrived." | Body can fail after headers | Wait for stream completion and decoder success |
| "204 with Content-Encoding means client must decompress gzip body." | 204 has no content | Check status before content coding |

## 29. Self-check exercises and suggested answers

### Exercise 1 — distinguishing two headers

Do `Content-Encoding: gzip` and `Transfer-Encoding: chunked` describe the same thing or two different things?

**Answer:** Two different things. Content-Encoding describes the gzipped representation; Transfer-Encoding chunked frames the gzip content bytes over H1.

### Exercise 2 — receiving order

An H1 response has both CE gzip and TE chunked. What must the client do before parsing JSON?

**Answer:** HTTP parser **dechunks**, then content decoder **decompresses gzip**, character-decodes per charset/media type, and then parses JSON.

### Exercise 3 — missing CL

An H1 response has `Transfer-Encoding: chunked` without CL. Is that an error from missing length info?

**Answer:** No. Chunked determines body end itself via the last chunk and trailer end.

### Exercise 4 — gzip and CL

Original JSON is 500 bytes; after gzip it is 180 bytes. The server uses CL framing and sends gzip. Should CL be 500 or 180?

**Answer:** **180 bytes** of actual transmitted gzip content.

### Exercise 5 — chunk metadata

Raw chunked body is `5\r\nhello\r\n0\r\n\r\n`. How many content bytes? How many transfer-coded body bytes?

**Answer:** **5 content bytes** `hello`, **15 transfer-coded body bytes**.

### Exercise 6 — Vietnamese JSON

The string `Sổ tay A5` is 9 UTF-16 code units long. Is it 9 UTF-8 bytes before gzip?

**Answer:** No. It is **11 UTF-8 bytes**, because `ổ` takes 3 bytes.

### Exercise 7 — is gzip always smaller?

A JSON body is 10 bytes long; can gzip be longer than 10 bytes?

**Answer:** Yes. Gzip has a header/trailer, and compressing very small data may not offset overhead.

### Exercise 8 — Accept-Encoding

A client sends `Accept-Encoding: gzip`. Can we be certain the server returns gzip?

**Answer:** No. Must inspect the response's `Content-Encoding` and content negotiation rules.

### Exercise 9 — `gzip;q=0`

An API checks `Accept-Encoding.includes("gzip")`. If a request contains `gzip;q=0`, should gzip be chosen?

**Answer:** No. `q=0` means the coding is not acceptable; a grammar-compliant negotiation parser is required.

### Exercise 10 — caching

A server has gzip and identity variants with different byte sequences. Should the exact same strong ETag be used for both?

**Answer:** No. Strong validators must reflect strong representation equivalence; separate variant/ETags and `Vary: Accept-Encoding` must be handled per standard.

### Exercise 11 — byte range

A client wants to resume reading JSON from the 100th decompressed byte and sends `Range: bytes=100-199` to a gzip representation. Do the two offsets match?

**Answer:** No. Range byte offsets apply to the **encoded representation bytes**; they do not match decompressed JSON offsets.

### Exercise 12 — HEAD

A HEAD response has `Content-Encoding: gzip` and `Content-Length: 135`. Does the client download/decompress a 135-byte body?

**Answer:** No. HEAD has no response content; metadata describes a hypothetical GET if valid.

### Exercise 13 — H2/H3

An HTTP/2 response uses `Content-Encoding: gzip`. Should `Transfer-Encoding: chunked` be added?

**Answer:** No. HTTP/2 uses stream framing, not chunked.

### Exercise 14 — decompressing gateway

A gateway receives gzip content, decompresses it to identity, and sends it to the client. Can it keep `Content-Encoding: gzip` and the old CL?

**Answer:** No. Must update/remove CE, recompute CL if used, and re-evaluate ETag/Vary/cache/range metadata.

### Exercise 15 — gzipped request

A client sends `Content-Encoding: gzip` in a POST, and the server does not support that coding. What HTTP error is typically suitable?

**Answer:** `415 Unsupported Media Type` can be suitable for an unsupported request content coding; the server must handle per contract.

### Exercise 16 — truncated gzip stream

A client receives `200 OK` and partial gzip bytes without receiving the last chunk. Can the report be marked complete?

**Answer:** No. Chunked framing is incomplete; even with all chunks, gzip decoding and business data checks are still required.

### Exercise 17 — decompression bomb

An 8 KB gzip request expands to 2 GB. Is a 10 MB cap on encoded body enough protection?

**Answer:** No. Decoded-size, resource/time, and schema limits are required, not just encoded body bytes.

### Exercise 18 — `curl --compressed`

Response headers state `Content-Length: 135`, yet curl prints JSON text of a length different from 135 characters. Why is this not necessarily an error?

**Answer:** Curl automatically decompressed it; CL describes encoded bytes, and text character count is not byte length.

### Exercise 19 — multiple codings

`Content-Encoding: gzip, br` means the receiver removes which coding first?

**Answer:** **`br` first**, then gzip — reverse of application order.

### Exercise 20 — redirect

A `307` response has CL=0, then the client follows the new URI and receives a gzip JSON body. Do we add the CLs of the two responses to define one message?

**Answer:** No. Each response is a separate message with its own framing, and method/redirect follow status semantics.

## 30. Checklist for implementing and troubleshooting Content-Encoding/Transfer-Encoding

1. **Media type:** Does `Content-Type` specify JSON/CSV/HTML data independently of coding/framing?
2. **Negotiation:** Are `Accept-Encoding`/`q` parsed properly rather than just searching for substring `gzip`?
3. **Representation:** Does `Content-Encoding` accurately describe the encoded content bytes?
4. **Encoding order:** If multiple codings exist, does the receiver unwind them in **reverse order**?
5. **H1 framing:** Is `Transfer-Encoding: chunked` syntactically valid with last chunk/trailer end?
6. **CL/TE:** Do H1 senders avoid sending both `Content-Length` and `Transfer-Encoding`?
7. **Byte count:** Does CL (when applicable) measure **encoded content bytes**, not decompressed text?
8. **Charset:** Are UTF-8/Unicode bytes calculated accurately before content encoding?
9. **No-body responses:** Are HEAD, `1xx`, `204`, `304`, `205`, and CONNECT 2xx handled per semantics?
10. **HTTP version:** Do H2/H3 use stream framing; does the gateway avoid copying `Transfer-Encoding: chunked`?
11. **Gateway:** When reframing/transcoding, are CL/CE/validators/Vary/Range/cache metadata updated?
12. **Cache:** Is `Vary: Accept-Encoding` present when variant selection depends on that header; do ETags match variants?
13. **Ranges:** Does resume calculate byte offsets of the **selected encoded representation** with needed validators?
14. **Streaming:** Are backpressure, timeouts, buffer limits, and cancellation handled?
15. **Truncation:** Are H1 missing last chunk, H2/H3 stream resets, and gzip footer/checksum errors detected and reported distinctly?
16. **Memory/CPU:** Are both compressed and decompressed bytes bounded to prevent decompression bombs?
17. **Security:** Are compression side channels evaluated on responses mixing secrets and untrusted input?
18. **Java client:** Do you know whether the HTTP library auto-decodes content coding before wrapping `GZIPInputStream`?
19. **Browser:** Do you avoid setting `Accept-Encoding` manually and comparing `response.text().length` with gzip CL?
20. **curl:** Do you distinguish `--compressed` (decode) from `--raw` (raw transfer/content bytes)?
21. **Observability:** Are version, hop, CE/TE, encoded/decoded lengths, and error types logged without leaking credentials?
22. **Business logic:** After HTTP and content decoding, are JSON/schema/record counts/idempotency verified separately?

**Key takeaway:** `Content-Encoding` answers **"how was the representation encoded/compressed?"**, whereas `Transfer-Encoding` in HTTP/1.1 answers **"how are message bytes transmitted and delimited?"**. A response can follow **JSON → gzip content → H1 chunked**, with receiving order **dechunk → decompress → decode characters → parse JSON**. `Content-Length` when applicable refers to **encoded content bytes**, not display characters or chunk overhead; HTTP/2/3 do not use chunked. Across caches, CDNs, proxies, and gateways, preserve or properly update selected representation metadata, enforce pre- and post-decompression limits, and handle stream failures before trusting business data.
