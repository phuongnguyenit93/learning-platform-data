# Compression with gzip or br and Its Impact on Transfer Size

## 1. The real-world problem: does 100 KB of JSON have to transmit 100 KB?

An admin dashboard calls an API to fetch a product list:

```http
GET /v1/products?limit=500 HTTP/1.1
Host: api.shop.example
Accept: application/json
Accept-Encoding: gzip, br

```

Suppose the API serializes the list into **100,000 UTF-8 bytes**. Many field names such as `"id"`, `"sku"`, and `"price"` repeat over and over. The server can use **gzip** or **Brotli** (HTTP token `br`) to reduce the number of bytes sent over the connection.

Example numbers **assumed for learning how to calculate**, not benchmark results from a real product:

| Representation variant | Illustrative content bytes | Reduction vs. original JSON |
|---|---:|---:|
| Uncompressed JSON (identity) | 100,000 | 0% |
| gzip JSON | 30,000 | 70% |
| Brotli (`br`) JSON | 25,000 | 75% |

For the exact same JSON, *content* bytes can differ greatly. Yet the server still must send HTTP headers, framing, TLS records, and packets; the client still needs time to decompress and parse. Hence **"75% fewer content bytes" does not mean "the entire network transaction is 75% faster."**

> **Core idea:** gzip and `br` are **content codings** that reduce the byte count of the representation transmitted in HTTP. Evaluating effectiveness requires looking simultaneously at **bytes, CPU, memory, latency, caching, data type, and client compatibility**, not merely smaller compressed percentages.

This lesson belongs to the **Content Transfer** chapter of the `INTEGRATION_HTTP_REQUEST_RESPONSE_FUNDAMENTALS` module. The module's scope is understanding the full HTTP request–response journey across URLs, methods, status codes, headers, bodies, protocol versions, and connections; practicing message reading, caching, redirects, content negotiation, and transport errors for semantically sound client–server integration.

### Intended learning outcomes

After this lesson, you can:

1. Explain what gzip and Brotli are, their similarities/differences, and when to consider each.
2. Compute **compression ratio**, **percent savings**, and distinguish **absolute byte reduction** from **relative reduction**.
3. Accurately read `Accept-Encoding`, `Content-Encoding`, `Vary`, and `Content-Length`.
4. Distinguish pre-compression JSON bytes, compressed content bytes, HTTP/1.1 chunked overhead, and transport bytes.
5. Evaluate compression/decompression time, network throughput, TTFB, total download time, and caching.
6. Understand the impact of gzip/br on ETag, `304`, HEAD, byte-range downloads, proxies/CDNs, and HTTP/2–3.
7. Use Java, `curl`, and DevTools to measure at the right layer; recognize truncated payloads, invalid gzip/br, and decompression-bomb risks.

## 2. The byte journey: from Java object to the JSON the client reads

A JSON response can pass through the following pipeline:

```mermaid
flowchart TD
    A["Product object / record set in application"] --> B["Serialize into JSON text"]
    B --> C["Encode JSON into UTF-8 bytes"]
    C --> D{"Choose content coding?"}
    D -- "No: identity" --> E["Original JSON content bytes"]
    D -- "gzip or br" --> F["Compress UTF-8 bytes into encoded content"]
    E --> G["HTTP version and message framing"]
    F --> G
    G --> H["HTTP/1.1 CL/chunked or HTTP/2–3 DATA/stream"]
    H --> I["TCP/TLS or QUIC transmits data"]
    I --> J["HTTP client recovers content bytes"]
    J --> K["Decode content coding if present"]
    K --> L["Decode UTF-8 and parse JSON"]
    L --> M["Validate schema / run business logic"]
```

**Three layers that must be clearly separated:**

- **`Content-Type: application/json`:** the type of the representation after decoding any applicable content codings.
- **`Content-Encoding: gzip` or `br`:** how the representation is encoded/compressed.
- **`Transfer-Encoding: chunked`:** an **HTTP/1.1** mechanism for delimiting a message during transfer; it does not mean the content is gzipped.

Gzip or Brotli compression does not turn business records into "one record per chunk." Neither a compressed block/slice, an HTTP chunk, nor an `InputStream.read()` is **guaranteed** to align with JSON objects, CSV rows, or SSE events.

## 3. How does gzip work at the level needed for HTTP?

**gzip** is a lossless compression format using **DEFLATE** for compressed data, along with a gzip header and trailer. Upon valid decompression, the client recovers the exact original bytes.

### Notable components

| Component of a gzip stream | Role |
|---|---|
| gzip header | Identifies format and holds control information |
| DEFLATE-compressed payload | Represents compressible data via dictionary/entropy techniques |
| Trailer with CRC32 and ISIZE | Lets decoder verify certain content errors and uncompressed size modulo 2³² |

A minimal gzip header is normally **10 bytes** and the trailer is **8 bytes**, excluding compressed DEFLATE data; thus gzip carries built-in overhead. For a tiny body, **gzip can be larger than the original data**.

```mermaid
flowchart LR
    A["UTF-8 JSON bytes"] --> B["gzip header"]
    A --> C["DEFLATE payload"]
    A --> D["gzip trailer: CRC32 + ISIZE"]
    B --> E["Single gzip stream"]
    C --> E
    D --> E
```

The diagram shows logical parts; it does not imply compressing JSON bytes into three independent streams. **CRC32 is not a digital signature or origin authentication mechanism.** Gzip detects certain byte corruptions yet never replaces HTTPS, message authentication, authorization, or application-trusted checksums per contract.

### When is gzip useful?

Gzip usually provides strong benefits for **HTML, CSS, JavaScript, JSON, XML, CSV, SVG, and repetitive text formats**. It enjoys broad support across the HTTP ecosystem, Java libraries, and tooling.

There is no fixed compression ratio for "all JSON." A JSON document full of random IDs or already-encoded strings may compress much less than JSON repeating many objects with identical keys.

## 4. How does Brotli (`br`) differ from gzip?

**Brotli** is a lossless compression algorithm with its own encoder and dictionary/context modeling techniques distinct from DEFLATE. In HTTP, the content coding token is **`br`**, never `Content-Encoding: brotli`.

```http
Content-Encoding: br
```

Brotli often yields smaller **web text representations** than gzip at matching configurations, especially for precompressed static assets. Yet that is **not a universal law** across every data type or compression quality level.

| Criterion | gzip | Brotli (`br`) |
|---|---|---|
| Algorithm family | DEFLATE in gzip container | Brotli with its own encoder/dictionary/context |
| HTTP content coding | `gzip` | `br` |
| Typical advantage | High compatibility, good speed at common settings | Often achieves smaller sizes on web text at certain quality levels |
| Encode cost | Depends on compression level, CPU, and data | High quality levels can be much more CPU/time expensive |
| Decoding | Needs gzip decoder | Needs Brotli decoder |
| Standard Java JDK support | Has `GZIPInputStream`/`GZIPOutputStream` | **No built-in Brotli decoder/encoder in Java 11 standard library** |
| Static assets | Suitable | Very worth considering precompression |
| Dynamically generated JSON | Often an easy baseline | Needs quality/CPU/latency benchmarking |

**Never treat "Brotli is better than gzip" as a blanket setting for everything.** Within the same CPU/throughput budget, gzip may make more sense for dynamic APIs, small payloads, or constrained infrastructure. High Brotli quality levels shine when **precompressing static files once and serving many times**.

### `br` is not synonymous with "`.br` file extension"

HTTP `Content-Encoding: br` is representation metadata. Some build pipelines/CDNs store precompressed assets with names ending in `.br`, yet **filenames never replace HTTP headers**. Clients decode based on the announced coding and supported decoder, not on URL path extensions.

## 5. Four compression metrics you must use accurately

Suppose:

- `U` = uncompressed representation byte count.
- `C` = compressed representation byte count (gzip or br).

Formulas:

```text
Compression ratio (C/U)   = C / U
Savings bytes             = U - C
Savings percent           = (U - C) / U × 100%
Compression factor (U/C)  = U / C
```

The term "compression ratio" in other documents sometimes uses **U/C** instead of **C/U**. Technical reports should state the formula explicitly or write **encoded/original bytes** to avoid confusion over conventions.

### Concrete calculation on hypothetical numbers

Given the same 100,000 bytes of JSON:

| Metric | gzip: 30,000 bytes | br: 25,000 bytes |
|---|---:|---:|
| `C/U` | 0.30 | 0.25 |
| Savings vs. original | 70,000 bytes | 75,000 bytes |
| Percent savings | 70% | 75% |
| `U/C` | ≈ 3.33× | 4× |

Difference of Brotli vs. gzip: `30,000 − 25,000 = 5,000` bytes. There are two **valid ways to state this with different denominators**:

- **5 percentage points** extra savings vs. original: 75% − 70%.
- **≈16.7% fewer bytes than gzip**: 5,000 / 30,000 × 100%.

**Never write "Brotli saved 16.7 percentage points more"**: that confuses % relative to gzip with **percentage points** relative to the original data.

### Crucial: measuring content only

The figures above **exclude** HTTP status/header bytes, H1 chunk-size/CRLF, HTTP/2 frame metadata, TCP/IP headers, TLS records, or QUIC. These are **payload savings estimates**, not exact wire-transferred byte counts.

## 6. What does actual transfer size include?

In HTTP/1.1:

```text
HTTP/1.1 message bytes
 = status-line + header section + CRLF + transfer-coded body
```

If the body uses `Content-Length`, the transfer-coded body is essentially the **content bytes** of the declared length. If the body uses `Transfer-Encoding: chunked`, it also includes **chunk-size lines, CRLFs, last chunk, and trailer fields**.

```text
H1 chunked body example:
5\r\nhello\r\n0\r\n\r\n
```

| Byte category | Byte count |
|---|---:|
| Content `hello` | 5 |
| `5\r\n`, `\r\n`, `0\r\n\r\n` | 10 |
| **Transfer-coded body** | **15** |

When sending gzip or br under chunked, chunk metadata overhead similarly applies, yet **chunk-size is the encoded content byte count**, not decompressed JSON character count.

### HTTP/2 and HTTP/3

H2/H3 use **DATA frames / stream termination**, without `Transfer-Encoding: chunked`. Header bytes may also be compressed at the **header compression** layer (HPACK for H2, QPACK for H3), which is a **different concept** from `Content-Encoding: gzip/br`. Never add or convert header-compression bytes into `Content-Length`.

### TLS, TCP, QUIC

Packet headers, transport encryption, retransmissions, and handshakes can push total network bytes above content bytes. An HTTP/2 connection multiplexes multiple streams, so measuring per-request bytes also requires observing at the proper layer.

> **When building dashboards:** name metrics unambiguously such as `uncompressed_payload_bytes`, `encoded_content_bytes`, `http_wire_bytes`, and `decoded_output_bytes`. Never use a vague label like "response size" undefined.

## 7. Which data is worth compressing and which usually yields little benefit?

| Content form | Potential benefit | Main reason |
|---|---|---|
| Textual HTML, CSS, JavaScript | Usually high | Many repeated keywords, structures, and patterns |
| Multi-object JSON lists | Usually high | Repeated field names and patterns |
| XML, CSV, and text logs | Usually high | Repeated structure/columns |
| Textual SVG | Usually high | XML-like with repeated paths/text |
| JSON of only a few dozen bytes | Can be **negative** | Compression header/stream overhead |
| JPEG, PNG, WebP, AVIF | Usually not worth extra compression | Already domain-compressed; measure first |
| MP4, MP3, ZIP, PDF with compressed streams | Usually poor or varies by content | Entropy already high; PDFs may hold uncompressed text streams worth testing |
| Random/token/base64 strings | Usually poor, depends on source | Few useful repeating patterns |
| Responses mixing secrets with untrusted input | Consider **not compressing** | Size side-channel risks |

**Never assume rigidly from MIME type.** For instance, a PDF may contain many compressed or uncompressed object streams; a metadata-heavy PNG might shrink slightly, yet compressing again burns CPU for tiny savings. **Measure sample payloads from your own system.**

### JSON and repetition

Two 50 KB JSON payloads can compress very differently:

- JSON A: 500 identically structured records with repeating keys `"id"`, `"name"`, `"price"`.
- JSON B: one field holding long random tokens or already-compressed base64 data.

Content structure, not raw length alone, governs compressibility.

## 8. Small payloads: compression can make the body larger

Compression is not free. Gzip has header/trailer bytes; Brotli also has coding overhead and encoder/decoder initialization costs. For `{"ok":true}` at just 11 ASCII bytes, you cannot assume the gzip representation will be smaller than 11 bytes.

Costs of enabling compression on every response:

1. CPU to produce the compressed stream.
2. Encoder/decoder initialization and extra memory.
3. Format metadata or framing overhead.
4. Possible first-byte delay due to buffering.
5. Caches having to store/manage multiple variants.

A common strategy is a **minimum threshold**: compress only when the response is large enough, has an appropriate data type, and the client supports it. However, the threshold value (a few hundred bytes, a few KB...) must be **benchmarked on real traffic**; no universal number fits every system.

### Do not trade unbounded CPU for a few bytes

If a 200-byte JSON body shrinks by only 10 bytes yet costs compression CPU on every request, **not compressing** may be better. Conversely, a 400 KB JavaScript asset cached long-term and served millions of times is well worth high-quality compression **once at build time**.

## 9. Compression level, CPU, memory, and latency

Both gzip and Brotli have configuration levels trading off compression ratio against cost:

| Goal | Worth testing | Notes |
|---|---|---|
| Dynamic API, fast response | Moderate encode level gzip or br | Watch CPU and P95/P99 latency |
| Static JS/CSS files, rarely updated | High-quality precompressed Brotli | Encode once, serve many times |
| Server CPU already saturated | Serve cached/precompressed assets, lower quality, or disable for small payloads | Do not optimize network bytes alone |
| Slow mobile links | Usually worthwhile to shrink text bytes | Measure decode/render time too |
| Already-compressed payloads (JPEG/ZIP/video) | Usually skip HTTP compression | Check MIME and actual results |
| Millions of similar responses | CDN caches compressed variants | Handle `Vary` and validators properly |

### Time estimation model: aids decisions, never replaces benchmarks

A simplified model:

```text
T_raw ≈ T_network(U) + T_other
T_compressed ≈ T_encode(U) + T_network(C) + T_decode(C) + T_other
```

This model ignores overlap/pipelining, handshakes, congestion, proxy buffering, caching, flow control, and HTTP framing. With streaming, compression and transmission can **run concurrently**, so simple additive math should not pass for real measurements.

**Metrics to inspect:** encoded bytes/request, compression CPU time, throughput, memory, TTFB, total download time, P95/P99 end-to-end latency, and decompression error rate.

## 10. Negotiation: client requests gzip/br via `Accept-Encoding`

The client advertises which content codings it accepts:

```http
GET /v1/products?limit=500 HTTP/1.1
Host: api.shop.example
Accept: application/json
Accept-Encoding: br, gzip

```

The server may choose Brotli:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Content-Encoding: br
Vary: Accept-Encoding
Cache-Control: private, max-age=30
Content-Length: 25000

[25,000 bytes of Brotli content per hypothetical example]
```

This is a **schematic**, not a byte-for-byte HTTP response: the bracketed line is a comment and the 25,000-byte figure is the hypothetical example from section 1. Even when the server selects Brotli, `Content-Type` remains `application/json`.

### q-values indicate preference weight, not compression level

```http
Accept-Encoding: br;q=1.0, gzip;q=0.7, identity;q=0.3
```

Interpretation:

- Client prefers `br` with weight 1.0.
- Client also accepts `gzip` with weight 0.7.
- Client still accepts uncompressed (`identity`) with weight 0.3.
- `q=0` indicates the coding is not acceptable.

The server is **not forced** to always pick the highest-q coding if valid considerations (policy/capability) dictate otherwise. However, the server must never ignore `q=0` just because the header **contains the substring** `"gzip"`.

### Identity, `*`, and absent header

`identity` means no content coding is applied. An absent header, empty list, wildcard `*`, and `identity;q=0` follow distinct acceptability rules in HTTP semantics; production parsers must apply full rules rather than guessing "no br seen so force gzip."

If the server has no acceptable selected representation, it may return `406 Not Acceptable` per policy/semantics. Never treat `Accept-Encoding` as an obligation forcing the server to compress.

### Distinguishing `Accept` and `Accept-Encoding`

- `Accept: application/json`: negotiates **media type**.
- `Accept-Encoding: br, gzip`: negotiates **content coding**.
- `Content-Type: application/json`: media type selected by server.
- `Content-Encoding: br`: actual coding applied by server.

## 11. Does the browser compress requests or decompress responses automatically?

In common browsers, the user agent manages `Accept-Encoding` and decodes supported content codings when receiving responses. JavaScript via `fetch()` normally receives **already-decompressed content**, not a raw gzip/br stream.

```javascript
async function loadProducts() {
  const response = await fetch("/v1/products?limit=500", {
    headers: { Accept: "application/json" }
  });

  if (!response.ok) {
    throw new Error("HTTP " + response.status);
  }

  const coding = response.headers.get("Content-Encoding");
  const declaredLength = response.headers.get("Content-Length");
  const products = await response.json();

  console.log("Content coding:", coding);
  console.log("Encoded content byte length:", declaredLength);
  console.log("Parsed JSON:", products);
  return products;
}
```

**Warnings when reading numbers:**

- Browser JavaScript cannot arbitrarily set `Accept-Encoding` as an ordinary request header; the user agent controls it.
- `response.json()` operates on content after browser processing steps and does not expose raw gzip/br bytes.
- `Content-Length` on a compressed response, if present, describes **encoded content bytes**, not the JS JSON object size.
- CORS may restrict which response headers scripts can read. Seeing a header in DevTools does not mean JavaScript can read every field.
- The browser may serve from cache; a cached response does not equal transferring all bytes over the network.

### Reading metrics in DevTools

Panels typically distinguish **Transferred / Transfer Size** from **Resource Size / Decoded Body Size**, though exact calculations vary across browsers, caches, Service Workers, and HTTP versions. Check the column definitions for your tool. Never use an in-memory JavaScript object size as the transferred byte count.

## 12. `Content-Length` when compressed: count encoded bytes

Suppose raw JSON is 100,000 bytes and the server compresses with gzip down to **30,000 bytes**. With HTTP/1.1 `Content-Length`, the right header describes the **30,000 encoded content bytes**:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Content-Encoding: gzip
Content-Length: 30000

[30,000 bytes gzip content]
```

Never send `Content-Length: 100000` when **actually sending 30,000 gzip bytes**. If the client reads per CL=100000, it may wait for more bytes, report an incomplete body, or misread subsequent message bytes.

### UTF-8 introduces an earlier discrepancy layer before compression

Example `Sổ tay A5`:

| Representation | Length |
|---|---:|
| Java/JS string in UTF-16 code units | 9 |
| UTF-8 bytes | 11 |
| Gzip bytes | Depends on encoder and actual data; **cannot derive from 9 or 11** |

Pre-compression byte count must be measured after **serialization + charset encoding**. Post-compression byte count must be measured on the **encoded representation** handed to the HTTP stack.

### When encoded size is unknown upfront

A server generating a large report and compressing as a stream often does not know total gzip/br bytes before sending headers. HTTP/1.1 can use `Transfer-Encoding: chunked`; HTTP/2/3 use their own stream framing. Avoid buffering everything just to compute CL if doing so adds unnecessary RAM or latency.

## 13. Gzip/br and HTTP/1.1 chunked: two different jobs

Suppose the server compresses JSON to 30,000 gzip bytes yet produces bytes incrementally. It can return:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Content-Encoding: gzip
Transfer-Encoding: chunked
Vary: Accept-Encoding

[chunks containing gzip bytes; last chunk has size 0]
```

This is **illustrative notation**, not a valid raw HTTP message with real chunk-sizes. The real byte stream must have hex chunk-sizes, CRLFs, exact N bytes of chunk-data, CRLF, last chunk `0`, and trailer termination.

### Order on the server side

1. Serialize JSON into UTF-8.
2. **Compress** UTF-8 into gzip/br content bytes.
3. Hand the compressed content bytes to the HTTP/1.1 stack.
4. HTTP stack **chunks** the transmitted bytes.
5. Close the gzip/br stream properly to flush the content coding footer, then terminate the H1 chunked message.

### Order on the client side

1. HTTP parser reads body per **chunked framing**, up through last chunk and trailers.
2. Dechunk to recover the **gzip/br content bytes**.
3. Remove content coding with the matching decoder.
4. Decode UTF-8 and parse JSON or business format.

```mermaid
flowchart LR
    A["UTF-8 JSON"] -->|"gzip/br"| B["Encoded content bytes"]
    B -->|"HTTP/1.1 chunked"| C["Chunk-size + data + last chunk"]
    C -->|"HTTP client dechunk"| D["Encoded content bytes"]
    D -->|"gzip/br decode"| E["UTF-8 JSON"]
```

**Must not** send both `Transfer-Encoding: chunked` and `Content-Length` in the same HTTP/1.1 sender-generated message. That conflict is an **HTTP framing** error and can cause proxy/origin parser divergence.

### Does chunked compress?

No. `Transfer-Encoding: chunked` uses size metadata to delimit a message. A chunked response can carry identity (uncompressed), gzip, or br content. A gzip response can use CL **without chunked**.

## 14. HTTP/2 and HTTP/3: still gzip/br, yet no chunk-sizes

HTTP/2 and HTTP/3 retain HTTP content coding semantics while changing **stream framing**:

| Item | HTTP/1.1 | HTTP/2 | HTTP/3 |
|---|---|---|---|
| `Content-Encoding: gzip/br` | Yes | Yes | Yes |
| `Accept-Encoding` | Yes | Yes | Yes |
| `Content-Length` | Yes when applicable; can determine H1 message length | May appear to verify content length | May appear to verify content length |
| `Transfer-Encoding: chunked` | Yes for applicable messages | **No** | **No** |
| End of content | CL, chunked, close, and exceptions | DATA/HEADERS and `END_STREAM` | DATA/HEADERS and QUIC stream end |
| Header compression | No HPACK/QPACK | **HPACK** | **QPACK** |

Logical HTTP/2 example:

```text
:status: 200
content-type: application/json
content-encoding: br
content-length: 25000
vary: accept-encoding

DATA frames: total 25000 bytes Brotli content
END_STREAM
```

This is a semantic diagram, not a raw H2 frame dump. H2/H3 **do not use last chunk `0\r\n\r\n`**. HPACK/QPACK compress **headers**, not the JSON body; never compare HPACK/QPACK size with `Content-Encoding: br`.

### HTTP version translation via gateway

A gateway receiving H2 `br` can send those exact encoded content bytes to an H1 origin using `Content-Length` or chunked depending on context. It must build valid H1 framing; **never emit `Transfer-Encoding` inside H2/H3**. If the gateway decompresses/transcodes, that is a representation transformation **distinct** from converting H2 DATA to H1 chunked.

## 15. Streaming and TTFB: compression can make users wait longer

A large report generated incrementally:

```mermaid
sequenceDiagram
    participant A as Java report producer
    participant C as Compression encoder
    participant H as HTTP stack / proxy
    participant B as Browser
    A->>C: First CSV portion
    Note over C: Encoder may buffer to compress efficiently
    C->>H: First encoded bytes when ready
    H-->>B: Deliver partial response
    A->>C: Subsequent CSV portions
    C->>H: More encoded bytes
    H-->>B: More encoded content
    A->>C: End of report
    C->>H: Finish encoder / footer
    H-->>B: End HTTP message/stream
    Note over B: Complete decode, parse, and verify data
```

### Two different latencies

- **TTFB (Time To First Byte):** time to the first response byte as defined by the measurement tool, which may include headers and depends on proxies.
- **Time to first processable record:** also depends on encoder flushing, content decoder, NDJSON/CSV/SSE delimiters, and when the parser gets complete records.

Gzip/Brotli encoders may buffer bytes before emitting useful output. An application-level `flush()` **does not guarantee** the client receives a record right away: compressor, HTTP stack, TLS, proxies, and OS all sit in between.

### Finalizing the encoder is mandatory

- A gzip stream must be finalized properly to write the trailer for decoder verification.
- A Brotli stream must also be closed cleanly per the API/codec; seeing "some bytes decoded" does not mean the representation is complete.
- In H1 chunked, a valid last chunk is also required; without it, the HTTP message is incomplete even if the decoder produced some text.
- In H2/H3, valid stream termination is required; a stream reset is an error, not a successful completion signal.

**Choosing very high compression quality can increase startup latency.** For real-time SSE or NDJSON, test appropriate encode levels, codec flush policies, and even **no compression**. Purely optimizing byte count can worsen user-perceived latency.

## 16. Network speed: formula for estimating time savings

Suppose a JSON response is 100,000 bytes, br shrinks it to 25,000 bytes, and the link downloads at **1,000,000 bits/second**, ignoring protocol overhead, RTT, and congestion.

```text
Raw transfer time   = (100000 × 8) / 1000000 = 0.80 s
Br transfer time    = ( 25000 × 8) / 1000000 = 0.20 s
Network saving      = ( 75000 × 8) / 1000000 = 0.60 s
```

If compression + decompression costs **0.08 seconds total without overlapping transmission**, the theoretical benefit is roughly **0.52 seconds** before other costs. This is a **hypothetical calculation example**, not a guaranteed prediction for real systems.

Keeping the same byte savings while raising link speed to **100 Mbps**, the transfer benefit drops to only **0.006 seconds**; at that point encode CPU/latency can dominate.

| Context | Factor likely to dominate |
|---|---|
| Slow network, large JSON | Byte reduction is significant |
| Fast network, small payload | Encode CPU/TTFB and overhead |
| Heavily cached static assets | Precompression usually pays off strongly |
| Real-time record-streaming API | Buffering, flush, and per-record latency |
| Weak-CPU or battery-constrained clients | Decode cost needs measurement |
| Proxy/CDN close to client | Cache hits, edge compression, TLS, and RTT |

**Do not apply additive timing models mechanically:** encode, network, and decode can overlap; throughput also varies with congestion, TCP/TLS/QUIC, and browser behavior. Benchmark with identical payloads/infrastructure, reporting P50/P95/P99 rather than just a single mean.

## 17. Caching and `Vary: Accept-Encoding`: storing the right variant

An origin can serve the **same URI** with two representations:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Content-Encoding: gzip
ETag: "products-v12-gzip"
Vary: Accept-Encoding
Cache-Control: public, max-age=600

[gzip bytes]
```

Or:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Content-Encoding: br
ETag: "products-v12-br"
Vary: Accept-Encoding
Cache-Control: public, max-age=600

[Brotli bytes]
```

Both examples are **schematics**, omitting framing and using descriptive comments in place of raw binary. `Vary: Accept-Encoding` tells caches that this request header participates in representation selection.

### If an appropriate Vary is missing

A cache could serve a br body to a client that does not support br, or validate ETag/range against the wrong encoded representation. Consequences include decoding failures, corrupted bodies, or erratic cache behavior.

### Strong and weak validators

If two variants have **different byte representations**, you should not assign the **exact same strong ETag** as if their bytes were identical. Weak ETags have weak-comparison rules representing semantic equivalence in certain cases; pick validators per HTTP semantics and caching design.

**Important point:** gzip/br does not automatically make a response cacheable. Cacheability still depends on status, method, `Cache-Control`, `Expires`, validators, authentication, privacy, and HTTP caching rules.

### Choosing static precompression vs. dynamic compression

A CDN can store prebuilt gzip and br files for JS/CSS, or the origin can generate variants on demand. Systems should decide where CPU cost belongs so the same content is not recompressed repeatedly across hops. If a CDN compresses/decompresses itself, inspect `Vary`, `ETag`, and per-variant metadata.

## 18. `304 Not Modified`, HEAD, `204`: there is not always content to decompress

No-body responses must be handled **by request method/status before reading Content-Length or Content-Encoding**:

| Case | Response body? | What should be read |
|---|---|---|
| `HEAD 200` | **None** | Content-Type, Encoding, Length, ETag, Cache-Control of corresponding GET if present |
| `304 Not Modified` | **None** | Validators/metadata to use cached representation |
| `204 No Content` | **None** | Status and appropriate metadata; must not send CL/TE |
| `1xx Informational` | **None** | Provisional info; final response may follow |
| `205 Reset Content` | Must not generate content | Zero-length expressed per H1 rules |
| Traditional H1 `2xx CONNECT` | No ordinary HTTP response body | Switches to tunnel after headers |

HEAD example:

```http
HEAD /v1/products?limit=500 HTTP/1.1
Host: api.shop.example
Accept-Encoding: br

```

```http
HTTP/1.1 200 OK
Content-Type: application/json
Content-Encoding: br
Content-Length: 25000
ETag: "products-v12-br"
Vary: Accept-Encoding

```

**Do not download 25,000 Brotli bytes in a HEAD response.** `Content-Length` on HEAD, when valid, describes the length of a hypothetical GET representation. The client finishes the response at the header section. HEAD may omit CL when length is unknown; **never infer an absent CL means 0**.

Similarly, `304` may carry metadata related to the encoded representation yet **has no new body** to decompress. The cache reuses the appropriate stored representation. A client managing its own cache without a stored body must have a strategy to re-fetch content.

## 19. Byte ranges: gzip/br offsets differ from decompressed JSON offsets

A range GET request:

```http
GET /v1/reports/R-42/download HTTP/1.1
Host: api.shop.example
Range: bytes=100-199
Accept-Encoding: identity

```

If the server returns `206 Partial Content`, `Content-Range` indicates positions **in bytes of the selected representation**. If the selected representation has `Content-Encoding: gzip` or `br`, the byte range belongs to the **encoded representation**, not an offset inside decompressed JSON/CSV text.

### Consequences when resuming downloads

1. A slice from the middle of a gzip/br stream normally cannot decompress standalone from its first byte.
2. Byte offset `100` of gzip/br **does not mean** byte offset `100` of JSON.
3. Clients must combine slices from the **same representation version and same content coding**.
4. Use strong validators and `If-Range` appropriately when ensuring the exact same data version.
5. If the server ignores Range and returns `200 OK`, never append the full response to an existing partial file as a continuation range.

For record-streaming APIs, an HTTP byte range can also cut **mid-JSON line or mid-UTF-8 character**, so the record parser layer must handle boundaries separately.

### Why is identity often chosen for range downloads?

Some systems choose uncompressed representations or random-access-friendly formats to make resuming easier. That is a **design/contract decision**, not a mandatory rule for all Range requests. `Accept-Encoding: identity` expresses preference/restriction, yet you must inspect the actual selected response.

## 20. Proxy/CDN reframing and transcoding: two different changes

Suppose the path is:

```mermaid
flowchart LR
    B["HTTP/2 Browser"] --> E["Edge CDN"]
    E --> G["API Gateway"]
    G --> O["HTTP/1.1 Java origin"]
    O --> G
    G --> E
    E --> B
```

**Reframing** changes how **the same encoded content bytes are transmitted**. For example, upstream H1 chunked gzip → downstream H2 DATA gzip. The gzip content stays intact while chunk-size lines disappear in H2.

**Transcoding** changes **content coding / representation bytes**. For example, origin gzip → CDN decompresses → CDN Brotli → browser. Then the encoded bytes differ completely, even though decompressed JSON conveys the same business data.

| Action by Gateway/CDN | What must be checked |
|---|---|
| H1 chunked → H2 | Dechunk, use H2 DATA/END_STREAM, never keep `Transfer-Encoding: chunked` |
| H2 → H1 unknown total bytes | Can send valid H1 chunked |
| gzip → br | Update `Content-Encoding`, CL if present, ETag/Vary/cache, and range metadata |
| gzip → identity | Strip/change `Content-Encoding`, measure exact new bytes |
| identity → gzip | Add `Content-Encoding: gzip`, pick matching validator and Vary if negotiated |
| Compress completely then buffer | CL can be actual encoded byte length |
| Stream-compress while sending H1 | Chunked is more suitable when encoded size is unknown upfront |
| Upstream fails mid-stream | Never treat an incomplete message as a valid cached representation |

**Never** retain an old CL after changing content coding. In HTTP/1.1, senders must not send both `Transfer-Encoding` and `Content-Length`. If hops parse boundaries differently, request/response desynchronization risks arise.

### One HTTP connection is not the entire journey

Actual traffic can cross multiple HTTP connections and versions. Never assume that because the browser sees HTTP/2, the Java origin also uses HTTP/2. When diagnosing transfer sizes, record **which hop**, **which coding**, **which framing**, and **content bytes before/after transformation**.

## 21. Clients can also compress request bodies, not just servers compressing responses

Most HTTP examples focus on **response compression**, yet an ingestion API can accept gzip- or br-compressed request content when permitted by contract.

```http
POST /v1/imports HTTP/1.1
Host: api.shop.example
Content-Type: application/json
Content-Encoding: gzip
Content-Length: N

[N bytes of gzipped request content]
```

This is a **schematic**, not a byte-for-byte message. A real request must replace N with the valid gzip byte count and the comment line with real bytes.

### In what order does the server process it?

1. HTTP parser verifies **valid framing**: Content-Length, chunked, or version-specific stream framing.
2. Reads full **encoded request content** within allowed limits.
3. Verifies `Content-Encoding` is supported by the server.
4. Decompresses with **limits on decoded size/CPU/time**, then decodes UTF-8 and parses JSON.
5. Validates schema, checks authorization, applies idempotency policy, and runs business logic.

If the server does not support the request's content coding, `415 Unsupported Media Type` may be the right status. **Do not** mechanically use `406 Not Acceptable`: 406 normally concerns the server's inability to produce a *response representation* acceptable to the client.

### Does request compression happen automatically when sending `Accept-Encoding`?

**No.** `Accept-Encoding` in a request announces codings the client wants to **receive in the response**. It does not mean the JSON the client is sending is gzipped. To send a gzipped request, the client/HTTP library must generate compressed bytes and properly declare `Content-Encoding: gzip` per the API contract.

## 22. Java: measure gzip on the exact payload, not using `String.length()`

JDK 11 provides `GZIPOutputStream` and `GZIPInputStream`. The standalone example below **generates repetitive JSONL data**, measures bytes before/after gzip, and verifies decompression restores exact original data:

```java
import java.io.ByteArrayInputStream;
import java.io.ByteArrayOutputStream;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.util.Arrays;
import java.util.Locale;
import java.util.zip.GZIPInputStream;
import java.util.zip.GZIPOutputStream;

public class GzipSizeDemo {
    public static void main(String[] args) throws IOException {
        String record = "{\"sku\":\"P-42\",\"price\":120000}\n";
        StringBuilder jsonl = new StringBuilder();
        for (int i = 0; i < 5_000; i++) {
            jsonl.append(record);
        }

        byte[] raw = jsonl.toString().getBytes(StandardCharsets.UTF_8);
        ByteArrayOutputStream buffer = new ByteArrayOutputStream();
        try (GZIPOutputStream gzip = new GZIPOutputStream(buffer)) {
            gzip.write(raw);
        } // close() finalizes gzip stream and writes trailer.
        byte[] encoded = buffer.toByteArray();

        byte[] decoded;
        try (GZIPInputStream gzip = new GZIPInputStream(
                new ByteArrayInputStream(encoded))) {
            decoded = gzip.readAllBytes(); // Use only for small demos.
        }

        if (!Arrays.equals(raw, decoded)) {
            throw new IOException("Data changed during gzip roundtrip");
        }

        double saving = 100.0 * (raw.length - encoded.length)
                / raw.length;
        System.out.println("Raw UTF-8 bytes: " + raw.length);
        System.out.println("Gzip bytes: " + encoded.length);
        System.out.printf(Locale.ROOT,
                "Saving: %.2f%%%n", saving);
    }
}
```

### Why is this example more reliable than measuring strings?

- `raw.length` is **actual UTF-8 bytes** after serialization.
- `encoded.length` is **actual gzip bytes** produced by the JDK encoder in that run.
- `Arrays.equals(raw, decoded)` verifies **lossless roundtrip**.
- The resulting gzip byte count **is not guessed in advance** in the docs; it depends on the data and encoder.
- No HTTP is involved here, so HTTP headers/framing, TLS, and caching are excluded.

### Do not misinterpret extremely high compression ratios

5,000 identical records compress very aggressively. Real product data with varied names/IDs/descriptions may compress noticeably less. For fair benchmarks, use **representative sample payloads**, not an all-repeating file or 5,000 identical records extrapolated to every API.

**Example limitations:** `ByteArrayOutputStream` and `readAllBytes()` hold all bytes in RAM; never use them directly for untrusted request/body sizes. Production needs streaming decoders, hard limits, and cancellation.

## 23. Java HttpServer: observing gzip + Content-Length and gzip + chunked

A loopback demo server exposes three endpoints:

| Endpoint | Content coding | HTTP/1.1 framing |
|---|---|---|
| `/identity` | Uncompressed | Content-Length equal to UTF-8 JSON length |
| `/gzip-fixed` | gzip | Content-Length equal to gzip byte length |
| `/gzip-stream` | gzip | Transfer-Encoding: chunked, no Content-Length |

```java
import com.sun.net.httpserver.HttpExchange;
import com.sun.net.httpserver.HttpServer;
import java.io.ByteArrayOutputStream;
import java.io.IOException;
import java.io.OutputStream;
import java.net.InetSocketAddress;
import java.nio.charset.StandardCharsets;
import java.util.zip.GZIPOutputStream;

public class GzipHttpServerDemo {
    private enum Mode { IDENTITY, GZIP_FIXED, GZIP_STREAM }

    public static void main(String[] args) throws IOException {
        HttpServer server = HttpServer.create(
            new InetSocketAddress("127.0.0.1", 8099), 0);
        byte[] json = "{\"id\":\"P-42\",\"price\":120000}"
                .getBytes(StandardCharsets.UTF_8);

        server.createContext("/identity",
                exchange -> respond(exchange, json, Mode.IDENTITY));
        server.createContext("/gzip-fixed",
                exchange -> respond(exchange, json, Mode.GZIP_FIXED));
        server.createContext("/gzip-stream",
                exchange -> respond(exchange, json, Mode.GZIP_STREAM));

        server.start();
        System.out.println("Demo server: http://127.0.0.1:8099");
    }

    private static byte[] gzip(byte[] raw) throws IOException {
        ByteArrayOutputStream buffer = new ByteArrayOutputStream();
        try (GZIPOutputStream encoder = new GZIPOutputStream(buffer)) {
            encoder.write(raw);
        }
        return buffer.toByteArray();
    }

    private static void respond(
            HttpExchange ex, byte[] json, Mode mode) throws IOException {
        try {
            if (!"GET".equals(ex.getRequestMethod())) {
                ex.getResponseHeaders().set("Allow", "GET");
                ex.sendResponseHeaders(405, -1);
                return;
            }
            ex.getResponseHeaders().set(
                    "Content-Type", "application/json; charset=utf-8");
            ex.getResponseHeaders().set("Cache-Control", "no-store");

            if (mode != Mode.IDENTITY) {
                ex.getResponseHeaders().set("Content-Encoding", "gzip");
            }

            if (mode == Mode.GZIP_STREAM) {
                // JDK HttpServer: 0 means H1 stream/chunked,
                // NOT HTTP header Content-Length: 0.
                ex.sendResponseHeaders(200, 0);
                try (GZIPOutputStream encoder = new GZIPOutputStream(
                        ex.getResponseBody())) {
                    encoder.write(json);
                }
            } else {
                byte[] payload = mode == Mode.GZIP_FIXED
                        ? gzip(json) : json;
                ex.sendResponseHeaders(200, payload.length);
                try (OutputStream out = ex.getResponseBody()) {
                    out.write(payload);
                }
            }
        } finally {
            ex.close();
        }
    }
}
```

To run on a JDK with the HTTP server module:

```bash
javac --add-modules jdk.httpserver GzipHttpServerDemo.java
java --add-modules jdk.httpserver GzipHttpServerDemo
```

### Limitations to keep in mind

- The server binds only to loopback `127.0.0.1:8099` for practice, lacking production TLS/auth/rate limits/graceful shutdown.
- `/gzip-fixed` and `/gzip-stream` **always force gzip** for observation and **do not perform `Accept-Encoding` negotiation**; do not treat this as a real-world configuration template for all clients.
- This example uses gzip because Java 11's standard library includes an encoder. **No standard Brotli encoder ships with JDK 11**; testing `br` requires a suitable library or a reverse proxy/CDN that supports it.
- `GZIPOutputStream.close()` finishes the gzip stream. The HTTP stack closes the chunked message when the response body stream closes.
- A single `encoder.write(json)` **does not guarantee** one gzip block, one HTTP chunk, or one TCP packet.
- The endpoint's raw JSON body is **28 UTF-8 bytes**; the actual gzip body may be **larger than 28 bytes** because the payload is tiny.

### Why not set Content-Length and Transfer-Encoding manually?

JDK `HttpServer` determines headers/framing from `sendResponseHeaders` and the response stream. Manually injecting CL/TE headers when the library manages them can create conflicts. For production servers, rely on middleware/server connectors with standard HTTP implementations.

## 24. Java HttpClient: read exact gzip bytes then decode

Java 11+ example receiving content bytes of the gzip endpoint and decoding **once**, after the HTTP client has handled message framing:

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

public class GzipHttpClientDemo {
    public static void main(String[] args) throws Exception {
        HttpClient client = HttpClient.newBuilder()
                .connectTimeout(Duration.ofSeconds(3))
                .build();
        HttpRequest request = HttpRequest.newBuilder()
                .uri(URI.create("http://127.0.0.1:8099/gzip-fixed"))
                .timeout(Duration.ofSeconds(8))
                .header("Accept-Encoding", "gzip")
                .GET()
                .build();

        HttpResponse<byte[]> response = client.send(
                request, HttpResponse.BodyHandlers.ofByteArray());

        if (response.statusCode() != 200) {
            throw new IllegalStateException(
                    "HTTP status: " + response.statusCode());
        }
        String coding = response.headers()
                .firstValue("Content-Encoding")
                .orElse("identity");
        byte[] content = response.body();
        byte[] plain;

        if ("gzip".equalsIgnoreCase(coding.trim())) {
            try (InputStream decoded = new GZIPInputStream(
                    new ByteArrayInputStream(content))) {
                plain = decoded.readAllBytes(); // Small demo.
            }
        } else if ("identity".equalsIgnoreCase(coding.trim())) {
            plain = content;
        } else {
            throw new IllegalStateException(
                    "Unsupported content coding: " + coding);
        }

        System.out.println("Encoded bytes: " + content.length);
        System.out.println("Decoded bytes: " + plain.length);
        System.out.println(new String(plain, StandardCharsets.UTF_8));
    }
}
```

**Conditions of the example:** JDK HttpClient is used in a mode that delivers content bytes without automatically stripping `Content-Encoding`. With other client libraries or middleware featuring **automatic decompression**, `response.body()` may already hold decompressed bytes. **Never wrap another GZIPInputStream when the client already decoded**, or you will hit errors like "Not in GZIP format."

### What about Brotli in Java?

Java 11's standard library does not provide `BrotliInputStream`. You need a **maintained Brotli implementation** or an HTTP client with br content-decoding support. APIs, packages, and dependencies vary by library; you cannot simply swap the name `GZIPInputStream` for `BrotliInputStream` when the JDK lacks that class.

**In production**, avoid `ofByteArray()` + `readAllBytes()` for large bodies: enforce encoded and decoded byte limits, streaming, cancellation, and deadlines. Measure decode CPU/memory on real devices and data.

## 25. `curl`: measuring and observing gzip/br without mixing byte counts

In your test environment, while the Java server from section 23 is running:

```bash
# Raw JSON: inspect headers and identity body
curl --http1.1 -i http://127.0.0.1:8099/identity

# Gzip fixed-length: --compressed requests and decodes supported content codings
curl --http1.1 --compressed -i http://127.0.0.1:8099/gzip-fixed

# Gzip streaming/chunked: curl dechunks and decodes content
curl --http1.1 --compressed -i http://127.0.0.1:8099/gzip-stream

# Inspect headers only, avoiding printing binary gzip to terminal
curl --http1.1 -sS -D - -o /dev/null http://127.0.0.1:8099/gzip-stream
```

With Windows PowerShell 5.1, `curl` may be an alias for `Invoke-WebRequest`; to run the real curl binary:

```powershell
curl.exe --http1.1 --compressed -i http://127.0.0.1:8099/gzip-fixed
curl.exe --http1.1 -sS -D - -o NUL http://127.0.0.1:8099/gzip-stream
```

### What do these flags mean?

| Option | Purpose |
|---|---|
| `--http1.1` | Forces H1 to observe CL or chunked |
| `-i` | Prints status/headers with body |
| `-D -` | Prints response headers to stdout |
| `-o /dev/null`/`-o NUL` | Suppresses binary output on screen |
| `--compressed` | Sends curl-supported coding list and automatically decodes received content coding |
| `--raw` | Disables automatic transfer/content decoding; use carefully when inspecting raw bytes |
| `-v` | Views connection metadata and request/response headers |
| `-w` | Outputs named metrics, e.g., bytes/timing per curl's definitions |

### Why must `--raw` be understood carefully?

If you combine `--raw` with a **chunked + gzip** response, raw output may still contain **chunk-size lines/CRLF**. It is **not** a clean gzip file; you must dechunk with an H1 parser first before gzip decompression. Never feed raw chunked bytes directly into a gzip decoder.

### Measuring with curl using the same URL and different headers

Against a **live endpoint that supports gzip/br negotiation** in an authorized environment, you can measure:

```bash
curl -sS -H 'Accept-Encoding: identity' -o /dev/null \
  -w 'identity: downloaded=%{size_download} bytes; total=%{time_total}s\n' \
  'https://api.example.test/v1/reports/R-42'

curl -sS -H 'Accept-Encoding: gzip' -o /dev/null \
  -w 'gzip: downloaded=%{size_download} bytes; total=%{time_total}s\n' \
  'https://api.example.test/v1/reports/R-42'

curl -sS -H 'Accept-Encoding: br' -o /dev/null \
  -w 'br: downloaded=%{size_download} bytes; total=%{time_total}s\n' \
  'https://api.example.test/v1/reports/R-42'
```

**These commands are illustrative instructions**; `api.example.test` is not a live API. When measuring for real, inspect **response status, Content-Encoding, Vary, and Content-Length** before labeling something "gzip/br," since the server might pick identity. Also verify how your curl version defines `size_download`: it is curl's reported download metric, **not automatically equal to total TCP/TLS wire bytes**.

For fair comparisons, keep the same resource version/ETag, query, authentication, cache policy, and HTTP version where possible, and run multiple iterations. A single connection or cache hit cannot prove which compression algorithm is faster.

### Do not use `curl -I` to measure downloaded body size

`curl -I` sends HEAD; you may see `Content-Encoding: br` and `Content-Length` of a hypothetical GET, yet **no representation bytes are downloaded**. Use GET to observe real payload transfer.

## 26. When compressed bodies are corrupted or incomplete: separate error layers

Compression adds an extra decoder layer, so when a request/response fails, classify the error before retrying:

| Scenario | Primary error layer | Must not conclude |
|---|---|---|
| H1 CL=30,000 yet EOF after 20,000 bytes | Incomplete HTTP message | "Partial decompression worked so body was enough" |
| H1 chunked missing last chunk | HTTP transfer framing | "Socket closing is a valid chunked end" |
| H2/H3 stream reset | HTTP/transport stream | "Received status 200 so download finished" |
| H1 close-delimited ended via EOF | May be framing-complete | "Gzip/JSON/business data must be complete" |
| Invalid gzip trailer/CRC | Content decoder or corrupted bytes | "Merely a JSON parser error" |
| Header `Content-Encoding: br` yet gzip sent | Metadata/content coding mismatch | "Try every decoder and ignore contract" |
| Header `Content-Encoding` says gzip yet client auto-decoded | Double-decompression | "Server definitely sent corrupt gzip" |
| JSON parse failed after valid decompression | Media type/schema/content | "HTTP framing is definitely broken" |
| DNS/TLS error before response | Network/security connection | "Server returned HTTP 500" |

**An HTTP response status can arrive while the body remains incomplete.** For example, Java HttpClient can receive headers/metadata before reading the body stream; gzip or chunked errors surface afterward.

### Do not invent statuses for network errors

`502 Bad Gateway` or `504 Gateway Timeout` are **HTTP statuses** emitted when a gateway actually produces a response. DNS failure, TCP reset, TLS handshake failure, or client timeouts can happen **before any HTTP status exists**. A timed-out `POST` request **does not prove the server did not commit**; a dedicated idempotency/status lookup policy is needed.

### Caches and incomplete encoded representations

Never cache a representation whose HTTP framing is incomplete or whose codec reports an error. Even when gzip CRC passes, the application must still verify record count, schema, business checksum, or version when required by contract; the codec has no idea how many products the server **intended to generate**.

## 27. Security: decompression bombs, side channels, and untrusted content

### 27.1. Strong compression can produce extreme expansion ratios

Suppose a gzip request is only **20 KB** yet decompresses to **200 MB**. A `Content-Length <= 1 MB` limit on the **encoded body** does not protect the server from 200 MB of decoded output.

At minimum, enforce limits on:

1. **Encoded bytes** received over HTTP.
2. **Decoded bytes** allowed to be produced.
3. Decoder CPU time and memory.
4. Excessive expansion ratio where appropriate.
5. JSON array/string sizes, record counts, structural depth, and concurrency.

Place limits across hops: edge, gateway, HTTP server, content decoder, and application validator. A validly encoded body **does not mean** it is safe to process unbounded.

### 27.2. Compression side channels even with HTTPS

When a response mixes a **secret** (such as a sensitive token) with **text controllable by an untrusted party**, compressed ciphertext size can leak relationships between input and secret under certain attack models. TLS encrypts **content**, yet does not necessarily conceal **size**.

Design-dependent mitigations:

- Avoid reflecting attacker input and secrets in the same compressed response when risk exists.
- Consider disabling compression on specific sensitive endpoints.
- Avoid embedding tokens/credentials unnecessarily in HTML/JSON; apply proper CSRF/authorization controls.
- Evaluate your real threat model rather than unconditionally disabling compression app-wide.

### 27.3. Inconsistent metadata and framing

A gateway changing content coding while forgetting CL, a server sending both H1 CL/TE, or a proxy/origin parsing duplicate headers differently can cause desynchronization. Solution: use standard HTTP parsers, **reject ambiguous framing**, reframe properly per hop, and never return errored connections to pools.

### 27.4. Logs and personal data

Do not log raw gzip/br bodies, cookies, `Authorization`, or customer data merely to measure compression ratios. Record **aggregated metrics** by media type, route, coding, and byte counts; redact sensitive fields when capturing traces. Compressed payloads are not a data-confidentiality control.

## 28. Integration scenario: CDN chooses Brotli, Java origin chooses gzip

An application serves two kinds of content: **static UI assets** (JS/CSS) and **dynamic product APIs**. Operations wants to reduce bandwidth costs without slowing down the API.

```mermaid
sequenceDiagram
    autonumber
    participant B as Browser
    participant D as CDN
    participant A as Java API
    B->>D: GET /assets/app.js, Accept-Encoding br/gzip
    Note over D: Static asset already precompressed with br
    D-->>B: 200 + Content-Encoding br + fewer bytes
    B->>D: GET /v1/products?limit=500
    D->>A: Request to origin
    A-->>D: Gzip JSON content per contract
    Note over D: CDN may keep gzip or transcode if permitted
    D-->>B: 200 + valid selected content coding
    Note over B: Browser auto-decodes; app parses JSON
```

### Recommended architectural choices per content type

| Resource | Worth trying first | Why |
|---|---|---|
| Versioned, long-cached JS/CSS | Precompressed `br`, fallback gzip/identity | High-quality encode once, serve many times |
| Dynamic HTML with sensitive elements | Moderate gzip/br quality or off if side-channel risk | Balances bytes/CPU/latency/security |
| Multi-record, rarely changing JSON | gzip/br + cache with proper `Vary: Accept-Encoding` | Can cut bytes significantly |
| Tiny JSON / health responses | Usually uncompressed | Overhead and CPU can outweigh savings |
| Video/images/ZIP | Usually skip extra HTTP compression | Data already domain-compressed |
| Continuous SSE/NDJSON | Test no-compression or tuned codec/flush strategy | Needs predictable record latency and backpressure |

**Measurement plans** should test the same payload version across identity, gzip, and br variants: encoded byte count; encode/decode CPU; P50/P95/P99 latency; cache hit rate; error rate; and throughput. Roll out broadly only after meeting capacity and latency goals.

### If the CDN decides to convert origin gzip to br for the browser

Never just swap the header `Content-Encoding: gzip` to `br`. The CDN must **decompress gzip and genuinely Brotli-encode**; updating size, validator/ETag, Vary/cache, and range metadata for the new representation. If the CDN did not alter bytes, it **must not claim a different coding**.

## 29. Common misconceptions

| Claim | True/False | Explanation |
|---|---|---|
| "Gzip always shrinks JSON by 70%." | **False** | Ratio depends on data and encoder |
| "Brotli is always smaller than gzip." | **False** | Often better on certain web text/settings, yet must be measured |
| "75% compression means 75% faster download." | **False** | CPU/RTT/TLS/proxy/cache/latency still apply |
| "Maximum Brotli quality is a good default for every POST API." | **False** | Encode cost can be prohibitive for real-time |
| "A gzip body is always smaller than the original." | **False** | Small payloads suffer format overhead |
| "Content-Length of gzip = JSON UTF-8 length." | **False** | CL uses encoded content byte length when applicable |
| "Content-Length is visible character count." | **False** | Bytes differ from Unicode code units |
| "Chunked and gzip are the same kind of compression." | **False** | Chunked is H1 transfer framing |
| "HTTP/2/3 use Transfer-Encoding: chunked." | **False** | H2/H3 use stream framing |
| "HPACK/QPACK compress JSON bodies." | **False** | They compress header fields |
| "Sending `Accept-Encoding: br` guarantees receiving br." | **False** | Server selects representation per semantics |
| "Client sending `Accept-Encoding` means request body is gzipped." | **False** | Request compression requires applying coding and declaring CE |
| "Browser fetch must wrap `GZIPInputStream` on responses." | **False** | Browsers usually auto-decode responses |
| "The same strong ETag can be shared arbitrarily across gzip/br." | **False** | Encoded representation bytes differ |
| "Post-decompression range offset equals gzip/br offset." | **False** | Ranges apply to selected representation bytes |
| "HEAD having CL means content was downloaded." | **False** | HEAD has no body |
| "304 having Content-Encoding means there is a new gzip body." | **False** | 304 has no response content |
| "Gzip CRC32 replaces digital signatures." | **False** | CRC detects certain errors, not authenticity |
| "20 KB gzip expanding to 200 MB is safe since CL is small." | **False** | Must bound decoded output and CPU |
| "HTTPS eliminates all compression side channels." | **False** | Size can still leak in certain models |
| "One HTTP chunk is one JSON record." | **False** | Framing and record parsing are separate layers |

## 30. Self-check exercises and suggested answers

### Exercise 1 — savings rate

Original JSON is 100,000 bytes, gzip is 30,000 bytes. How many bytes and what percentage does gzip save?

**Answer:** 70,000 bytes and 70% vs. original.

### Exercise 2 — Brotli vs. gzip difference

With original 100,000 bytes, gzip 30,000 bytes, br 25,000 bytes: by how many **percentage points of savings** and what **percentage fewer bytes vs. gzip** does Brotli reduce?

**Answer:** 5 percentage points; about 16.7% fewer bytes than gzip (5,000/30,000).

### Exercise 3 — compression ratio

What does `C/U = 0.25` mean?

**Answer:** Encoded content is 25% of original bytes, a 75% reduction; expressed as `U/C` that is 4×. Always state the ratio convention.

### Exercise 4 — Content-Length with gzip

UTF-8 JSON is 100,000 bytes, actual gzip body is 30,000 bytes, HTTP/1.1 uses CL. What must the header be?

**Answer:** `Content-Length: 30000`, if exact 30,000 bytes of encoded content are sent.

### Exercise 5 — gzip and chunked

Server sends `Content-Encoding: gzip` with `Transfer-Encoding: chunked`. Which does the client strip first?

**Answer:** Dechunk at the HTTP layer, then decompress gzip, decode charset, and parse data.

### Exercise 6 — chunked overhead

Wire body `5\r\nhello\r\n0\r\n\r\n` has how many transfer-coded bytes and how many content bytes?

**Answer:** 15 transfer-coded body bytes, 5 content bytes.

### Exercise 7 — small payload

Body `{"ok":true}` is 11 ASCII bytes. Will gzip definitely be smaller?

**Answer:** No. Gzip format overhead can make it larger than the original.

### Exercise 8 — compression threshold

Why not enable maximum Brotli quality for every dynamic response?

**Answer:** Encode CPU cost, memory, and TTFB can slow the app down; benchmark while weighing static/dynamic and network savings.

### Exercise 9 — `Accept-Encoding`

Client sends `Accept-Encoding: br, gzip`. Must the server return Brotli?

**Answer:** No. It lists codings the client accepts; the server selects representation per semantics/policy.

### Exercise 10 — q=0

Client sends `Accept-Encoding: gzip;q=0`. Is checking `includes("gzip")` and compressing with gzip valid?

**Answer:** No. q=0 marks the coding unacceptable; a standard negotiation parser is needed.

### Exercise 11 — gzipped request API

Client sends `Accept-Encoding: gzip` yet the JSON request remains uncompressed. What is missing to **send** a compressed request?

**Answer:** Actually compress request content bytes and declare `Content-Encoding: gzip` per contract; do not confuse with response Accept-Encoding.

### Exercise 12 — media type

Response has `Content-Type: application/json` and `Content-Encoding: br`. Can the receiver parse raw br bytes straight as JSON?

**Answer:** No. Content coding br must be decoded first.

### Exercise 13 — caching

Same URL has gzip and br variants. Which header is critical so caches distinguish by the request header?

**Answer:** `Vary: Accept-Encoding` if selection actually depends on Accept-Encoding; validators/ETags must also align.

### Exercise 14 — strong ETag

Two variants gzip and br hold equivalent JSON yet different bytes. Should they share the same strong ETag?

**Answer:** Not arbitrarily. Strong validators must follow representation semantics; distinct strong ETags are normally needed for encoded variants.

### Exercise 15 — Range

Client wants to resume at byte 100 of decompressed JSON and sends `Range: bytes=100-199` to a gzip representation. Is that the matching position?

**Answer:** No. Range uses offsets of the **encoded selected representation**, not plaintext offsets.

### Exercise 16 — HEAD

HEAD returns `Content-Encoding: br`, `Content-Length: 25000`. Does the client actually receive 25,000 compressed body bytes?

**Answer:** No. HEAD has no body; metadata describes a hypothetical GET when valid.

### Exercise 17 — errored stream

Gzip data decodes a few records, yet HTTP/1.1 chunked is missing the last chunk. Is the message complete?

**Answer:** No. Full framing and valid codec termination must both be verified; received records do not prove the whole message finished.

### Exercise 18 — Java Brotli

Does Java 11 include a built-in `BrotliInputStream` like `GZIPInputStream`?

**Answer:** Not in the standard library. Needs a Brotli implementation/library or an HTTP client/edge with Brotli support.

### Exercise 19 — side channel

Why doesn't TLS automatically eliminate every risk of compressing a response mixing secrets and attacker input?

**Answer:** Encoded/ciphertext length remains observable in some models; compression makes length content-dependent, requiring evaluation and isolation/disabling compression where appropriate.

### Exercise 20 — bandwidth

Shrinking from 100,000 bytes to 25,000 bytes over an ideal 1 Mbps link saves how much time **counting content bytes alone**?

**Answer:** 75,000 bytes × 8 / 1,000,000 bit/s = **0.6 seconds**, excluding encode/decode and overhead.

### Exercise 21 — gateway

A gateway decompresses gzip and recompresses with br, keeping gzip's old `Content-Length`. True or false?

**Answer:** False. It altered representation bytes; it must check and emit matching CL/Content-Encoding/ETag/Vary/cache/range metadata.

### Exercise 22 — decompression bomb

A 20 KB encoded request expands to 200 MB. Is a 1 MB max body size at the HTTP parser enough?

**Answer:** Not enough. Decoded bytes, CPU/time, memory, and post-decompression schema/record limits are needed.

## 31. Checklist for choosing, implementing, and measuring gzip/br

1. **Content profile:** Is this truly compressible JSON/text or already-compressed JPEG/ZIP/video?
2. **Encoded variants:** Do you know how `Content-Encoding: gzip` and `br` differ from identity?
3. **Byte accounting:** Did you measure raw UTF-8 bytes, encoded bytes, and network overhead as three distinct layers?
4. **Compression math:** Did you distinguish savings percent, compression factor, and percentage points?
5. **Small payloads:** Do small responses save enough to outweigh compression overhead/CPU?
6. **Encode quality:** Did you benchmark gzip/br quality on representative payloads instead of assuming br always wins?
7. **Static/dynamic:** Can static assets be precompressed; do dynamic responses measure CPU/TTFB?
8. **Latency:** Did you measure TTFB, time-to-first-record, total time, and P95/P99?
9. **Negotiation:** Are `Accept-Encoding` and q-values handled accurately rather than substring-matching `gzip`?
10. **Selected representation:** Does `Content-Encoding` accurately reflect the bytes being sent?
11. **CL:** Does `Content-Length` (when applicable) equal **encoded content bytes**, not text length?
12. **H1 framing:** Are CL and TE never sent together; does chunked have valid last chunk/trailers?
13. **H2/H3:** Avoid chunked; verify valid stream end and CL consistency?
14. **Cache:** Is `Vary: Accept-Encoding` present when coding selection depends on the header; do ETags match variants?
15. **HEAD/304:** Do you avoid reading bodies on HEAD, 304, or 204 and avoid confusing metadata with content?
16. **Ranges:** Does resume use byte offsets of the right selected encoded representation and validators?
17. **Proxy/CDN:** Reframing differs from transcoding; after transforms, are CL/CE/ETag/Vary/Range updated properly?
18. **Request compression:** Are encoded+decoded bodies supported/bounded, returning errors on unsupported codings?
19. **Client behavior:** Does the browser auto-decode; does your Java library auto-decode or need an explicit decoder?
20. **Brotli support:** Does your Java/JDK or tooling actually have a compatible Brotli decoder/encoder?
21. **Stream completeness:** Are H1 last chunk, CL byte count, H2/H3 stream end, and gzip/br stream end all verified?
22. **Resource limits:** Are decoded output, CPU, RAM, time, concurrency, and record sizes bounded?
23. **Security:** Should compression be disabled on responses mixing secrets with untrusted input?
24. **Observability:** Are metrics defined at the right layer; do logs capture coding/version/hop without leaking tokens or bodies?
25. **Business logic:** Are JSON/schema/counts/validators and commit status checked after decoding?

**Key takeaway:** gzip and Brotli (`br`) can greatly reduce **representation bytes**, especially for structurally repetitive JSON, HTML, CSS, and JavaScript; however, **savings are not fixed and do not scale linearly with speed**. Distinguish **uncompressed UTF-8 bytes**, **encoded content bytes**, **HTTP framing overhead**, and **network bytes**. `Content-Encoding` indicates applied coding; `Accept-Encoding` assists selection; `Content-Length` when present must match encoded content bytes; H1 chunked and H2/H3 stream framing are separate mechanisms. Choose gzip/br only after measuring on real data and infrastructure, while safeguarding cache variants, byte ranges, stream completeness, decompression limits, and sensitive data.
