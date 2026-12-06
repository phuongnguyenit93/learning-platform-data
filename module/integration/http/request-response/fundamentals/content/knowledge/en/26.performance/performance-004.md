# Request Size, Response Size, and Compression Impact

A mobile app sends `GET /products` and receives 2 MiB of JSON. Over fast Wi‑Fi, the download time may be acceptable; over a high-latency cellular link, the large body keeps users waiting and consumes data. Enabling `Content-Encoding: gzip` can shrink the JSON down to a few hundred KiB, yet costs CPU to compress and decompress. If the body is already a JPEG or ZIP file, compressing it again may **save zero bytes**—or even make the response larger. For uploads, the story flips: the server must receive, bound, decode, and validate **client-supplied** data, risking exploitation if it blindly trusts declared sizes.

The lesson **"Request Size, Response Size, and Compression Impact"** belongs to the **Performance** chapter of the **INTEGRATION_HTTP_REQUEST_RESPONSE_FUNDAMENTALS** module. We continue along the URL → HTTP method → request headers/body → gateway/server → response status/headers/body → client journey across HTTP/1.1, HTTP/2, and HTTP/3. The focus is **measuring sizes accurately at each layer, negotiating compression with `Accept-Encoding`/`Content-Encoding`, deciding when to compress, and protecting servers against oversized payloads and decompression bombs**, accompanied by hands-on Java 17, browser Fetch, and `curl` exercises.

> **Scope:** Byte counts, latencies, compression ratios, body caps, and configurations in this lesson are **illustrative assumptions**. Localhost examples are bounded in size and request count; they are not recommendations to enable compression on every payload or load-test live systems.

## 1. An HTTP Request/Response Has Multiple Kinds of "Size"

A single HTTP exchange has several byte counts; never call all of them "body size":

| Metric | What Does It Count? | Why Does It Matter? |
|---|---|---|
| **Request URL/target length** | Path + query, including percent-encoded characters | Can hit request-line/`:path` limits and expose sensitive info in URLs |
| **Request headers size** | Field names and values; protocol-specific serialization/framing | Oversized headers/cookies/tokens can be rejected |
| **Request body encoded size** | Representation bytes **after content coding**, before/after transfer framing per metric | Upload caps across gateways and networks |
| **Request body decoded size** | Bytes after stripping `Content-Encoding` if present | Memory/CPU, parsers, and validation |
| **Response headers size** | Fields like `Content-Type`, `Cache-Control`, `Set-Cookie`, etc. | Numerous cookies/metadata cost bytes and latency |
| **Response body encoded size** | Representation body after gzip/br/zstd if applied | Actual payload transferred at the HTTP content layer |
| **Response body decoded size** | Body after decoding content coding | RAM, parsing, and application-usable data |
| **Transfer/framing overhead** | HTTP/1.1 chunk framing, HTTP/2/3 frame metadata | Bytes on transport can exceed the encoded representation |
| **Transport/security overhead** | TCP/IP/TLS or QUIC/UDP/IP packets | Total wire bytes exceed HTTP payload |
| **Application object size** | Objects/maps/DOM/image pixels after parsing | Need not match JSON bytes or decoded body size |

A response with **`Content-Length: 50000`** does not mean the application uses only 50 KB of RAM: a JSON parser can allocate thousands of objects, or a 50 KB compressed image can decode into tens of MiB of pixels.

## 2. Transformation Layers Along the Path from Object to Wire

A JSON response may pass through:

```mermaid
flowchart LR
    A["Objects / DB data"] --> B["Serialize UTF-8 JSON"]
    B --> C["Content coding: gzip/br/zstd (optional)"]
    C --> D["HTTP message/frames"]
    D --> E["TLS/QUIC and network packets"]
    E --> F["Client receives encoded body"]
    F --> G["Decode Content-Encoding"]
    G --> H["Parse JSON / validate schema"]
    H --> I["Application objects"]
```

For requests, the chain runs in reverse: client serializes → optionally compresses → sends → server receives encoded bytes → decompresses → parses/validates → processes.

### Distinguish Three Operations

- **Serialization** converts data structures into representation bytes, such as Java objects → UTF-8 JSON.
- **Compression (content coding)** transforms bytes to shrink representation size, such as gzip/br; the receiver decodes before parsing JSON.
- **Encryption** protects the communication channel via TLS, and **is not compression**. Encrypted data typically resists compression, so content should be compressed **before** TLS protects it on the sender side.

HTTP/2 uses **HPACK** and HTTP/3 uses **QPACK** to compress **header fields**. They **differ from** `Content-Encoding: gzip` used for **bodies**. Enabling HTTP/2/3 does not automatically compress JSON bodies.

## 3. KB, KiB, MB, and MiB Units

Two unit systems are common:

| Unit | Byte Count |
|---|---:|
| 1 kB | 1,000 |
| 1 KiB | 1,024 |
| 1 MB | 1,000,000 |
| 1 MiB | 1,048,576 |

A `1 MiB` file contains 1,048,576 bytes, **not** 1,000,000 bytes. When specifying request size limits, state bytes or MiB explicitly to prevent off-by-unit boundary issues.

Example API cap of **1 MiB**:

```text
maxDecodedBodyBytes = 1_048_576
```

That limit must be enforced at **the right layer on the right quantity**. A reverse proxy may cap **network-received / encoded body bytes**, while the JSON decoder needs to cap **decoded body bytes** after decompression.

### Characters Differ from Bytes

A string with Vietnamese diacritics often takes more than one byte per character in UTF-8. `Content-Length` counts **octets**, not Unicode characters or grapheme clusters. Never use Java's `String.length()` to set `Content-Length` for a UTF-8 string.

```java
String text = "Xin chào HTTP";
int charactersInUtf16 = text.length();
int bytesInUtf8 = text.getBytes(
    java.nio.charset.StandardCharsets.UTF_8
).length;

System.out.println(charactersInUtf16);
System.out.println(bytesInUtf8);
```

Byte counts can differ from code units due to accents and Unicode. For HTTP message framing, measure **actual bytes transmitted**.

## 4. Why Do Large Bodies Affect Latency and Throughput?

To picture body download cost, use a simple estimate:

\[
T_{\mathrm{transfer}}\ \gtrsim\
\frac{S_{\mathrm{wire}}\times 8}{B_{\mathrm{effective}}}
\]

Where `S_wire` is useful bytes transferred at the measured layer and `B_effective` is effective bandwidth in bits/s. The `≳` symbol reminds us that RTT, retransmissions, protocol overhead, scheduling, flow control, and congestion also apply.

Example downloading 2 MiB over a link achieving **4 Mbit/s** effective bandwidth:

\[
2\times 1{,}048{,}576 \times 8 / 4{,}000{,}000
\approx 4.19\ \mathrm{s}.
\]

If content coding shrinks the body to 250 KiB, transfer time under the ideal model drops near **0.52 s**; you still must count compression/decompression cost, network setup, and server time.

### Composite Model Including Compression Costs

\[
T_{\mathrm{total}}
\approx T_{\mathrm{setup}}
+ T_{\mathrm{server}}
+ T_{\mathrm{compress}}
+ T_{\mathrm{wire}}
+ T_{\mathrm{decompress}}
+ T_{\mathrm{parse}}.
\]

Phases can overlap when streaming; this is not a strict sequential addition formula for every implementation.

**Key takeaway:** a smaller compressed body does not automatically mean a faster response. If the raw response is only 200 bytes and the server spends 5 ms compressing it, CPU overhead can outweigh any network savings.

## 5. Compression Ratio and Savings Percentage: Two Different Formulas

Suppose raw UTF-8 JSON is 1,000,000 bytes, and gzip produces 250,000 bytes:

**Encoded-to-raw ratio:**

\[
r=\frac{S_{\mathrm{encoded}}}{S_{\mathrm{raw}}}
=\frac{250000}{1000000}=0.25.
\]

**Size reduction percentage:**

\[
\mathrm{savings}=
100\%\times
\left(1-\frac{S_{\mathrm{encoded}}}{S_{\mathrm{raw}}}\right)
=75\%.
\]

**Decompression expansion factor:**

\[
\mathrm{expansion\ factor}
=\frac{S_{\mathrm{decoded}}}{S_{\mathrm{encoded}}}
=4.
\]

Always specify whether you mean "compression ratio 4:1" (raw/encoded), "encoded ratio 25%", or "savings 75%". Different metric tools define "ratio" differently.

### A Second Example

A 1,000-byte body becomes 1,040 bytes after gzip:

- `r = 104%`;
- `savings = -4%`;
- Compression **made the body 40 bytes larger**, before headers/framing.

Hence a server may choose **not to compress small or incompressible responses**, even when the client advertised `gzip` as an acceptable encoding.

## 6. Which Data Compresses Well vs. Poorly?

| Content Type | Typical Compressibility | Things to Watch |
|---|---|---|
| JSON with repeated keys | Usually good | Parse CPU, post-decode object size |
| HTML/CSS/JavaScript | Usually good | CDN/precompressed assets, cache variants |
| CSV and text logs | Usually good | Repeated values and line structure |
| XML | Usually good | XML parsers and separate expansion limits |
| SVG | Usually good | Often `image/svg+xml`, text-based content |
| Tiny JSON of a few dozen bytes | Often not worth compressing | gzip framing/CPU/header overhead |
| JPEG/PNG/WebP/AVIF | Already compressed / high entropy | Extra gzip can inflate size |
| MP4/MP3 | Already compressed | Low benefit if recompressed |
| ZIP/gzip archives | Already compressed | Outer gzip adds little benefit, may bloat |
| Random/encrypted ciphertext | Virtually incompressible | Never predict solely from `Content-Type` |
| PDF | Depends on internal streams/structure | Measure instead of assuming always good/bad |

**Content-Type is a hint, not an oracle.** Two `application/json` payloads can have wildly different compressibility. Benchmark with representative payloads and include CPU costs.

### When Should You Set a Minimum Size Threshold?

Some servers compress only above a threshold—for instance `≥1 KiB`—and keep the compressed output only if it is meaningfully smaller than raw. Any threshold is an **operational policy**, not an HTTP standard rule. A 500-byte response that shrinks by 90% might still be worth compressing over severely RTT/bandwidth-constrained links; what matters is **measuring output size and CPU**.

## 7. Request and Response: Who Gets to Choose Compression?

Normally response compression starts with what the client accepts:

```http
GET /catalog HTTP/1.1
Host: api.example.test
Accept: application/json
Accept-Encoding: gzip, br
```

The server may choose a compressed representation:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Content-Encoding: gzip
Vary: Accept-Encoding
Content-Length: 13248

... 13248 gzip bytes ...
```

**`Content-Length: 13248` in the example is the length of the encoded representation** carried in the body, not the decompressed JSON. This number is illustrative; do not substitute placeholder text for 13,248 real gzip bytes in an executable HTTP transcript.

Upon receipt, the client checks `Content-Encoding: gzip`, **decodes the content coding**, and then parses JSON according to `Content-Type`.

### What About Request Compression?

A client can proactively send a compressed request body:

```http
POST /bulk-events HTTP/1.1
Host: api.example.test
Content-Type: application/json
Content-Encoding: gzip
Content-Length: 8342

... 8342 gzip bytes of request JSON ...
```

However, **never assume every HTTP server/route supports compressed requests** just because it returns compressed responses. The system must **publish an explicit contract**: which codings are accepted, encoded/decoded byte caps, schemas, authentication, and errors for unsupported codings.

**`Accept-Encoding` in a request** advertises codings the client accepts for the **response**. It **does not automatically mean the server accepts gzip in a request body**.

## 8. `Content-Type` Differs from `Content-Encoding` and `Transfer-Encoding`

These three fields answer separate questions:

| Field | Answers | Examples |
|---|---|---|
| `Content-Type` | What data type and charset (if any) is the representation? | `application/json`, `text/plain; charset=utf-8` |
| `Content-Encoding` | Which content codings were applied to the representation? | `gzip`, `br`, `zstd` |
| `Transfer-Encoding` (HTTP/1.1) | Hop-by-hop framing/transfer coding carrying the message | `chunked` |
| `Accept-Encoding` | Which response content codings does the client accept, and with what preference? | `gzip;q=1, br;q=0.8` |

A valid response can be **gzipped JSON** over **HTTP/1.1 chunked transfer**:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Content-Encoding: gzip
Transfer-Encoding: chunked
Vary: Accept-Encoding

... chunks containing gzip bytes ...
```

The client strips HTTP/1.1 chunk framing first, decodes gzip content coding second, and parses JSON third. **Chunked is not compression.**

### How Do HTTP/2 and HTTP/3 Differ?

HTTP/2 and HTTP/3 use their own frame/stream framing; `Transfer-Encoding: chunked` **is not used the HTTP/1.1 way**. Still, **`Content-Encoding: gzip/br/zstd` retains its HTTP representation meaning** once negotiated.

Never conclude "HTTP/2 compresses the body automatically" because it has **HPACK** header compression; HTTP/3 uses **QPACK** for headers and likewise does not replace gzip on response bodies.

## 9. Key Content Codings: gzip, br, zstd, and identity

| Coding Token | Mechanism | Typical Traits |
|---|---|---|
| `gzip` | DEFLATE inside a gzip container | Wide compatibility, solid for text/JSON |
| `br` | Brotli | Strong compression on text/static assets, CPU depends on level |
| `zstd` | Zstandard | Strong throughput/ratio trade-off across many workloads; requires client/server support |
| `deflate` | HTTP `deflate` coding | Historical interoperability nuances; do not equate raw DEFLATE with gzip |
| `identity` | No content coding applied | Useful for tiny, already-compressed, or incompressible bodies |
| Multiple codings | Layered codings applied in order | Must declare and decode in matching order |

No coding is **always best**. Choices depend on data type, response size, server/client CPU, bandwidth, latency, static vs. dynamic content, and HTTP library support.

### Dynamic vs. Precompressed Static Assets

A CDN or web server can **precompress** static JavaScript/CSS/HTML at build time and store variants, avoiding recompression on every request. For dynamic JSON, on-the-fly compression spends CPU/memory at request time yet can cut wire bytes drastically.

**High-level Brotli** works great for static assets, yet its CPU cost can hurt latency-sensitive dynamic responses. Zstd and gzip offer other trade-offs; benchmark on real workloads.

## 10. `Accept-Encoding` and `q`: "Supported" Differs from "Most Preferred"

Client example:

```http
Accept-Encoding: br;q=1.0, gzip;q=0.8, identity;q=0.5
```

General semantics:

- `br` is accepted with the highest preference in this example;
- `gzip` is also accepted, `q=0.8`;
- `identity` is accepted, `q=0.5`;
- `q=0` indicates a coding is **not acceptable** under selection rules.

`q` is a **quality/preference weight**, **not a percentage of the body to compress**. `gzip;q=0.8` does not tell the server to compress 80% of the bytes.

### Cases to Understand

| Client Header | What to Know |
|---|---|
| No `Accept-Encoding` | Under HTTP semantics, no coding restriction is expressed by this header, though servers typically choose identity for compatibility; do not assume gzip |
| `Accept-Encoding: gzip` | Client declares gzip is acceptable; identity usually remains usable unless excluded |
| `Accept-Encoding: gzip;q=0` | Do not pick gzip by ignoring `q=0` |
| `Accept-Encoding: br, gzip;q=0.7` | Either br or gzip is a valid choice |
| `Accept-Encoding: identity;q=0, gzip` | Client rejects identity; if only identity is available, `406` may be needed per negotiation |
| `Accept-Encoding: *;q=0` | Must evaluate wildcard and identity/default rules carefully; do not assume identical handling everywhere |
| Empty header `Accept-Encoding:` | Per RFC 9110, indicates the client wants no content coding at all |

The server is **not forced to pick the highest-q encoding** if resources/policies dictate otherwise, yet must pick only an acceptable coding; it can return identity when valid. Parse coding tokens and q-values properly rather than writing `header.contains("gzip")`, which wrongly compresses even when the client sends `gzip;q=0`.

## 11. `Content-Length` Is Encoded Body Length, Not Decoded JSON

Suppose raw JSON is 100,000 UTF-8 bytes and gzip shrinks it to 18,000 bytes. The server sends:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Content-Encoding: gzip
Content-Length: 18000
Vary: Accept-Encoding

... 18000 encoded bytes ...
```

For this response, `Content-Length` (when validly sent) gives the **octet count of the encoded content**, not 100,000 decoded bytes. A library or browser may **automatically decompress before handing the body to the application**, so:

```text
HTTP Content-Length           = 18,000 bytes
Application decoded JSON      = 100,000 bytes
Parsed object memory          = parser-dependent, can be much larger
```

### What If `Content-Length` Is Missing?

HTTP/1.1 can use chunked framing for unknown-length bodies, or other termination rules per semantics. HTTP/2/3 use stream framing. **Missing `Content-Length` does not mean the body is 0 bytes long.**

### What If Lengths Mismatch?

- Fewer bytes than declared → incomplete/truncated message.
- More bytes or conflicting framing → protocol/framing error; creates request-smuggling risks if intermediaries disagree.
- With gzip bodies, all encoded bytes might arrive yet the **gzip trailer/checksum fails** → the decoder must treat this as an integrity error.
- A `200` response with missing body bytes **must never be treated as application success** merely because status arrived first.

Never emit conflicting `Content-Length` and `Transfer-Encoding` headers in HTTP/1.1; proxies and servers must obey RFC 9112 framing rules.

## 12. `Vary: Accept-Encoding` Ensures Caches Pick the Right Representation

A resource `GET /catalog` can have **multiple representations**:

```text
URL: /catalog
  ├─ identity (no content coding)
  ├─ gzip
  └─ br
```

Suppose a shared CDN cache stores the gzip variant from client A, then client B arrives **not supporting gzip**. If the cache ignores `Accept-Encoding` in its cache key / variant selection, it may serve the gzip body to B, breaking B's parser.

Response header:

```http
Vary: Accept-Encoding
```

tells caches that **representation selection depends on the `Accept-Encoding` request header**. Caches must use all fields listed in `Vary` per RFC 9111 when checking if a stored response can be reused.

### An HTTP Example

Request A:

```http
GET /styles.css HTTP/1.1
Host: static.example.test
Accept-Encoding: gzip
```

Response A:

```http
HTTP/1.1 200 OK
Content-Type: text/css
Content-Encoding: gzip
Vary: Accept-Encoding
Cache-Control: public, max-age=3600
Content-Length: 1200

... encoded gzip ...
```

Request B:

```http
GET /styles.css HTTP/1.1
Host: static.example.test
Accept-Encoding: identity
```

The cache must not hand A's gzip body to B if negotiation is incompatible. It can serve a cached **identity variant**, revalidate, or fetch from the origin.

### `Vary` Does Not Compress Anything Itself

`Vary: Accept-Encoding` only declares variant selection criteria; **it does not create gzip output**. A server or CDN must actually perform compression and emit the matching `Content-Encoding`.

### Does CDN "Auto-Compression" Change Body Size?

Yes. An authorized intermediary transforming a representation per configuration and HTTP semantics can compress the response at the edge. Thus:

- Body and `Content-Length` seen at the **browser** can differ from those at the **origin**.
- Client-to-CDN compressed bytes differ from CDN-to-origin bytes.
- CDNs may store precompressed variants or compress on the fly.
- Cache hit rates alter origin RPS and CPU.

Never assume "origin sent 2 MiB" means "browser received 2 MiB on the wire". Measure per hop.

## 13. `ETag`, `304`, and Content-Coding Variants

HTTP conditional requests use validators such as `ETag` to verify cached representations.

```http
GET /catalog HTTP/1.1
If-None-Match: "catalog-gzip-v4"
Accept-Encoding: gzip
```

If the client's stored copy remains valid under negotiation, the server can reply:

```http
HTTP/1.1 304 Not Modified
ETag: "catalog-gzip-v4"
Vary: Accept-Encoding
Cache-Control: private, max-age=60
```

**`304` carries no new representation body**; the client/cache merges the response metadata with the matching stored representation. Never parse a `304` body as fresh JSON, and never assume "the server broke compression because there is no body".

### Strong and Weak ETags Must Account for Coding

A **strong ETag** asserts byte-level equivalence of the selected representation per HTTP semantics. **A gzip variant and an identity variant have different bytes**, so **the same strong ETag** should not assert they are byte-for-byte identical.

Illustrative examples:

```http
ETag: "catalog-identity-v4"
```

versus:

```http
ETag: "catalog-gzip-v4"
```

A weak validator such as:

```http
ETag: W/"catalog-v4"
```

can express semantic equivalence when properly designed, yet **weak validators cannot satisfy operations requiring strong comparison**, notably certain range requests.

**Never modify `ETag`, `Content-Encoding`, or `Content-Length` inconsistently at a proxy.** A cache/proxy that recompresses content while leaving metadata describing old bytes can corrupt client downloads.

### Benefit of Revalidation

`304` saves **body transfer bytes** while still costing an RTT and request processing. It is a **distinct optimization** from compression:

- Compression shrinks bytes **when a new body must be sent**.
- Conditional requests **avoid sending a new body** when the representation is still valid.
- Fresh cache hits **avoid sending an HTTP request to the origin**.

All three mechanisms carry distinct latency, CPU, and caching trade-offs.

## 14. `Range`, `206 Partial Content`, and Compressed Content

When downloading a large file, a client can request a byte range:

```http
GET /video.mp4 HTTP/1.1
Host: media.example.test
Range: bytes=1000-1999
Accept-Encoding: identity
```

Illustrative response:

```http
HTTP/1.1 206 Partial Content
Content-Type: video/mp4
Content-Range: bytes 1000-1999/100000
Content-Length: 1000

... 1000 bytes ...
```

Here the request uses **`identity`** to make byte offsets clear. When a representation carries **`Content-Encoding`**, HTTP byte ranges refer to **the encoded representation's bytes** under range request semantics; offsets do not map directly to offsets inside the **decompressed file** or application object.

### Resuming Downloads and Validators

To resume a file download safely, check:

- `Accept-Ranges`/`Range` and whether the server supports `206`;
- `Content-Range` and total representation length;
- `ETag`/`Last-Modified`, plus `If-Range` where appropriate;
- Content coding variants and cache consistency;
- Body integrity after stitching ranges.

**Never take decoded file offsets and apply them directly to gzip-encoded bytes.** Nor do gzip streams generally support random decompression starting mid-stream.

### Why Do Large Downloads Usually Avoid Outer Gzip?

Many media formats are already compressed; wrapping them in gzip rarely shrinks size while complicating byte-range requests, seeking, and resuming. CDNs and file servers typically serve such assets as identity, based on contract and measurement.

## 15. Responses Without Bodies and the Role of `HEAD`

Certain HTTP responses semantically **carry no new content/body**, such as:

- `204 No Content`;
- `304 Not Modified`;
- `HEAD`: returns headers describing the representation an equivalent `GET` would return, without transmitting the body.

Example:

```http
HEAD /assets/app.js HTTP/1.1
Host: static.example.test
Accept-Encoding: gzip
```

Response (illustrative):

```http
HTTP/1.1 200 OK
Content-Type: text/javascript
Content-Encoding: gzip
Vary: Accept-Encoding
Content-Length: 14680
```

`HEAD` has no response body, yet `Content-Length` **may** report the content length of the equivalent `GET` response if known per semantics. **Never report HEAD's downloaded byte count** as GET's body size. Some servers omit `Content-Length` on HEAD if unknown upfront.

To benchmark real representation size, run GET and read the full body; HEAD is only useful when supported by the server and metadata is trustworthy.

## 16. Request Body Compression: Upload Savings and Risks

Suppose a client needs to send 10,000 JSON events via `POST /bulk-events`. The raw body may be large due to repeated keys, so gzipping the request shrinks upload bytes. However, the server must **explicitly support** `Content-Encoding: gzip` on that endpoint.

### Client Sending a Compressed Request

```http
POST /bulk-events HTTP/1.1
Host: api.example.test
Content-Type: application/json
Content-Encoding: gzip
Content-Length: 12288
Authorization: Bearer <redacted>

... 12288 encoded bytes ...
```

The server must:

1. Authenticate/authorize prior to expensive processing depending on pipeline design.
2. Verify endpoint, method, content type, and content encoding are supported.
3. Cap **encoded bytes** arriving from the network.
4. Decompress with a **decoded bytes cap**, CPU/time deadline, and expansion limits.
5. Parse JSON with structure, schema, depth, and array caps.
6. Validate idempotency/side effects before persisting.
7. Respond with HTTP status and body matching the contract.

### Unsupported Request Coding

HTTP `415 Unsupported Media Type` is appropriate when the request content format is unsupported, including unsupported content codings under RFC 9110 semantics. A `415` response may advertise accepted codings per HTTP semantics, e.g., `Accept-Encoding` **in the response** where appropriate.

```http
HTTP/1.1 415 Unsupported Media Type
Accept-Encoding: gzip
Content-Type: application/problem+json

{"title":"Unsupported request content coding"}
```

**`Accept-Encoding` in a `415` response differs in role from `Accept-Encoding` in a request**: it can list the request content codings the server accepts, rather than telling the client to decompress a gzipped `415` body.

If **`Content-Type` is unsupported**, `415` may also fit per contract; if gzipped JSON decompresses cleanly yet has broken syntax, `400 Bad Request` is generally more appropriate.

### Request Compression Is Not "Automatic"

Browser Fetch and Java HttpClient can send gzipped bytes if the app constructs the right bytes and headers. Yet **server frameworks do not decompress request bodies by default** just because response compression is enabled. You need explicit middleware, limits, and integration tests.

## 17. Resource Exhaustion from Decompression Expansion: Compression Bombs

A tiny encoded payload can decompress into a massive volume of data.

Suppose a 50 KiB gzip request expands to a 500 MiB decoded body:

\[
\mathrm{expansion}=
\frac{500\times 1024\ \mathrm{KiB}}{50\ \mathrm{KiB}}
=10{,}240.
\]

If the server checks only `Content-Length ≤ 1 MiB` and then decompresses into memory unrestricted, an attacker can force hundreds of MiB of allocations, heavy CPU burn, and resource exhaustion.

### Layered Defenses

| Defense | Why It Is Needed |
|---|---|
| Maximum **encoded** bytes | Bounds network and input buffers |
| Maximum **decoded** bytes | Prevents memory explosion after decoding |
| Maximum expansion ratio | Flags anomalous compressed payloads, paired with an absolute cap |
| Maximum decompression time/CPU | Stops small payloads that burn excessive CPU |
| Request overall deadline | Prevents processing expired work |
| JSON depth/field/array/item caps | Small decoded bodies can still have huge object counts or nesting |
| Streaming parser with quotas | Avoids holding an entire object graph in RAM |
| Connection/worker concurrency caps | Limits blast radius across concurrent payloads |
| Authentication / rate limits | Stops arbitrary callers from generating unbounded load |
| Error cleanup | Releases streams, temp files, and permits on every error path |

**A ratio cap alone is insufficient**: 500 MiB compressed to 250 MiB (2:1 ratio) can still blow past your memory budget. An **absolute decoded cap** is essential.

### Rejecting with `413 Content Too Large`

When request content exceeds server limits, HTTP `413 Content Too Large` can be appropriate. In real deployments, proxies may return `413` if encoded size exceeds their cap **before reaching the app**, while the app returns `413` if decoded bytes exceed its cap during decompression.

Never return `413` for generic JSON schema errors: distinguish **size limits**, **unsupported coding** (`415`), **malformed JSON** (`400`), **rate limits** (`429`), and **server failures** (`5xx`).

## 18. Byte Limits Across Multiple Hops: Proxy, Backend, Decoder

An upload request travels through:

```text
Mobile app
  → CDN/WAF
  → reverse proxy
  → API gateway
  → application request decoder
  → JSON parser / media processor
  → business storage
```

Layers can define:

```text
CDN max request body:       10 MiB encoded
Gateway max body:            8 MiB encoded
Application max gzip input:  8 MiB encoded
Application max decoded:    16 MiB
JSON item count:            10,000
Request deadline:            5 seconds
```

Values are illustrative. If a caller sends 9 MiB encoded, the CDN passes it and the gateway rejects it; if it sends 2 MiB of gzip expanding to 100 MiB, the gateway's encoded cap misses it, so the application's decoded cap must stop it.

### Never Trust `Content-Length` as the Sole Check

`Content-Length` enables early rejection when over limit, yet:

- Not every message includes `Content-Length`.
- HTTP/1.1 chunked or HTTP/2/3 streaming may not know total body size upfront.
- Malicious clients can send malformed framing or drop connections mid-upload.
- Encoded length **differs from** decoded length.
- Proxies can buffer, reframe, or transform content.

The server must **count actual received bytes while streaming**, never trusting a header value to preallocate memory blindly.

### Request Body Buffering at Proxies

A reverse proxy may buffer the entire request body before forwarding. This can:

- Shield the backend from slow-uploading clients;
- Increase memory/disk consumption on the proxy;
- Add latency before the backend receives the request;
- Prevent early application-level streaming.

Disabling proxy buffering lets the backend read upload streams early, requiring the backend to defend against slow clients and enforce size, idle, and total deadlines itself. It is an architectural trade-off, not an always-good toggle.

## 19. Responses Also Need **Encoded and Decoded** Limits

Many applications cap request uploads yet forget that an **HTTP client** fetching data from another service can also hit an abnormally compressed response.

Suppose a Java service calls an external URL:

```text
Response Content-Length: 40 KiB
Content-Encoding: gzip
Decoded payload: 200 MiB
```

If the Java client automatically or manually decompresses into `byte[]`/`String` with no cap, the client service can OOM even though the wire response was tiny. The client must also enforce:

- URL/origin allowlists to mitigate SSRF;
- Accepted content codings and Content-Type checks;
- Encoded bytes cap from the network;
- Decoded bytes cap and expansion ratio;
- Response body read and overall deadlines;
- Parser nesting/item/field caps;
- Retry policies and redirect caps;
- Cancellation and stream cleanup.

**A client application is also a consumer of untrusted content.** Even calling an "internal service" does not replace validation if a bug or compromised service can emit a massive body.

## 20. Compression and Streaming: Fast First Byte vs. Fast Last Byte?

A 10 MiB response can be:

1. Serialized entirely into RAM;
2. Compressed as one whole block;
3. Only then written as headers and body.

This can shrink **wire bytes**, yet increases **TTFB and peak memory** since the client waits for full serialization and compression.

An alternative is **streaming serialization + streaming compression + controlled flushing**:

```text
Application emits JSON chunks
  → GZIPOutputStream/encoder
  → HTTP response stream
  → client decompress stream
  → parser/consumer
```

Advantages include lower TTFB and lower peak memory; however:

- Compression ratios can drop if flushed too aggressively;
- Gzip keeps internal buffers; "flushing every byte" adds heavy overhead;
- Proxy/CDN buffering may still hold data before forwarding;
- HTTP/1.1 may use chunked framing while HTTP/2/3 use frames;
- The server cannot easily know encoded `Content-Length` upfront;
- Clients must handle **incomplete streams** on mid-transfer timeouts or resets;
- JSON parsers/contracts must support streaming or NDJSON/JSON-seq/SSE rather than assuming partial JSON is a complete object.

**A response that has already sent `200 OK` and part of its body cannot switch to `503`/`504` later** in the same HTTP message. When streaming fails mid-way, the client sees a truncated/incomplete body or protocol stream reset.

## 21. CPU, Memory, Bandwidth, and Concurrency: Compression Shifts Costs

Suppose a server has 8 CPU cores and JSON serialization takes 5 ms CPU/request. Enabling a high compression level adds 12 ms CPU/request while shrinking the body from 300 KiB to 60 KiB.

The net outcome depends on:

- Is the server **CPU-bound** or **network-bound**?
- Is the client a desktop browser or a low-power phone?
- How many requests are compressing concurrently?
- Can payloads be cached or precompressed?
- What are typical body sizes and real user link speeds?
- What compression levels/algorithms does the library support?
- Do p95/p99 and overall API deadlines have enough margin?

Saving wire bytes can **reduce successful throughput** if compression CPU saturates. Conversely, moderate compression can raise total throughput when the server was previously bandwidth-bound.

### Illustrative Workload Calculation

| Metric | Identity | Gzip |
|---|---:|---:|
| Average body | 300 KiB | 60 KiB |
| Extra compression CPU | 0 ms | 3 ms |
| Download at 3 MiB/s (approx.) | 100 ms | 20 ms |
| Extra decompression CPU | 0 ms | 1 ms |
| Total overhead of considered phases | 100 ms | 24 ms |

Numbers are **hypothetical** and **exclude RTT, server base compute, etc.** In this scenario gzip saves considerable time; on a 500 MiB/s LAN, transfer savings can be smaller than compression overhead.

### Do Not Forget Concurrency

If 1,000 requests compress large bodies in memory simultaneously, the server incurs:

- Numerous compression buffers;
- Large object graphs and byte arrays;
- GC pressure;
- CPU contention and executor queues;
- Output backpressure from slow-downloading clients.

Apply **size thresholds, bounded concurrency, streaming, and backpressure** rather than compressing everything unboundedly.

## 22. Risks of Compressing Secrets Alongside Attacker-Controlled Input

Compression can leak information through **ciphertext/encoded response length** when secrets and attacker-controlled data share the same compression context and an attacker can observe lengths across repeated queries. This risk class underlies **BREACH** in HTTP compression and **CRIME** in historical TLS compression.

Dangerous design example:

```text
HTML HTTP response:
  user secret token + attacker-controlled search string

Both are compressed together in the response.
Attacker observes response lengths across repeated probes.
```

**HTTPS/TLS does not automatically hide transmitted payload lengths.** Compression ratios vary with how well strings match.

### Mitigations by Threat Model

- Avoid placing **sensitive secrets** alongside attacker-controlled reflection inside the same compressible response when length side channels are observable.
- Use CSRF protections / secret isolation and restrict an attacker's ability to trigger repeated observable probes.
- Consider disabling **response body compression on sensitive routes** where the threat model warrants it.
- Padding/randomization can add a layer, though it is not automatically a complete cure.
- **Never re-enable legacy TLS-level compression** to "save bandwidth".
- Do not confuse **HPACK/QPACK header compression** with freely compressing arbitrary secret headers unprotected; those protocols include dedicated sensitive-field mechanisms and implementation policies.

**Security is a compression selection criterion**, not just byte ratio. Never enable gzip on responses containing sensitive secrets without assessing the real threat model.

## 23. Java 17 HttpServer Localhost: Choosing Compression per `Accept-Encoding`

Let us build a small server bound solely to `127.0.0.1:8104` with two endpoints:

| Endpoint | Demo Contract |
|---|---|
| `GET /data?size=32768&kind=repeat` | Generates repeated text body, 128–65,536 bytes; eligible for gzip |
| `GET /data?size=32768&kind=random` | Generates fixed pseudo-random bytes; typically hard to compress |
| `POST /ingest` | Accepts `text/plain` identity or gzip, counts decoded bytes with caps |
| Response `Accept-Encoding` | Minimal support for explicit `gzip`, `identity`, and wildcard q |
| Request `Content-Encoding` | Accepts `gzip` or `identity`; other codings return `415` |
| Encoded upload cap | 32 KiB |
| Decoded upload cap | 64 KiB |
| Response | Capped at 64 KiB raw before compression |

**All numbers are for learning only.** The server has no authentication, persistence, proxy, TLS, or production workload. It is not a production HTTP compression middleware.

### Code `CompressionSizeServerDemo.java`

```java
import com.sun.net.httpserver.HttpExchange;
import com.sun.net.httpserver.HttpServer;
import java.io.ByteArrayOutputStream;
import java.io.FilterInputStream;
import java.io.IOException;
import java.io.InputStream;
import java.net.InetSocketAddress;
import java.nio.charset.StandardCharsets;
import java.util.Locale;
import java.util.Random;
import java.util.concurrent.Executors;
import java.util.zip.GZIPInputStream;
import java.util.zip.GZIPOutputStream;
import java.util.zip.ZipException;

public final class CompressionSizeServerDemo {
    private static final int MAX_RESPONSE_RAW = 65_536;
    private static final int MAX_REQUEST_ENCODED = 32_768;
    private static final int MAX_REQUEST_DECODED = 65_536;

    static byte[] gzip(byte[] raw) throws IOException {
        ByteArrayOutputStream buffer = new ByteArrayOutputStream();

        try (GZIPOutputStream gzip = new GZIPOutputStream(buffer)) {
            gzip.write(raw);
        }

        return buffer.toByteArray();
    }

    // Minimal quality parser for learning. Not a full
    // production HTTP header parser.
    // Returns -1 if the token is not listed.
    static double explicitQuality(
        String header, String coding
    ) {
        if (header == null) return -1.0;

        for (String item : header.split(",")) {
            String[] pieces = item.trim().split(";");
            if (!pieces[0].trim().equalsIgnoreCase(coding)) {
                continue;
            }

            double q = 1.0;
            for (int i = 1; i < pieces.length; i++) {
                String[] pair = pieces[i].trim().split("=", 2);
                if (pair.length == 2
                    && pair[0].trim().equalsIgnoreCase("q")) {
                    try {
                        q = Double.parseDouble(pair[1].trim());
                    } catch (NumberFormatException e) {
                        return 0.0;
                    }
                }
            }

            return Double.isFinite(q) && q >= 0 && q <= 1
                ? q : 0.0;
        }
        return -1.0;
    }

    static int queryInt(
        String raw, String name, int fallback
    ) {
        if (raw == null) return fallback;

        for (String pair : raw.split("&")) {
            String[] kv = pair.split("=", 2);
            if (kv.length == 2 && kv[0].equals(name)) {
                return Integer.parseInt(kv[1]);
            }
        }
        return fallback;
    }

    static String queryString(
        String raw, String name, String fallback
    ) {
        if (raw == null) return fallback;

        for (String pair : raw.split("&")) {
            String[] kv = pair.split("=", 2);
            if (kv.length == 2 && kv[0].equals(name)) {
                return kv[1];
            }
        }
        return fallback;
    }

    static void respond(
        HttpExchange exchange,
        int status,
        String type,
        byte[] body
    ) throws IOException {
        exchange.getResponseHeaders().set(
            "Content-Type", type
        );
        exchange.getResponseHeaders().set(
            "Cache-Control", "no-store"
        );

        // In this demo, all responses have body > 0 bytes.
        exchange.sendResponseHeaders(status, body.length);

        try (var out = exchange.getResponseBody()) {
            out.write(body);
        }
    }

    static void error(
        HttpExchange exchange, int status, String message
    ) throws IOException {
        respond(
            exchange, status, "text/plain; charset=utf-8",
            message.getBytes(StandardCharsets.UTF_8)
        );
    }

    static void handleData(HttpExchange exchange)
        throws IOException {
        if (!exchange.getRequestMethod().equals("GET")) {
            exchange.getResponseHeaders().set("Allow", "GET");
            error(exchange, 405, "GET required");
            return;
        }

        final int size;
        final String kind;

        try {
            String query = exchange.getRequestURI().getRawQuery();
            size = queryInt(query, "size", 32_768);
            kind = queryString(query, "kind", "repeat");
        } catch (NumberFormatException badQuery) {
            error(exchange, 400, "Invalid size number");
            return;
        }

        if (size < 128 || size > MAX_RESPONSE_RAW
            || (!kind.equals("repeat") && !kind.equals("random"))) {
            error(exchange, 400, "Outside demo limits");
            return;
        }

        byte[] raw = new byte[size];
        String type;

        if (kind.equals("repeat")) {
            byte[] pattern =
                "HTTP size demo: repeated text line 001\n"
                .getBytes(StandardCharsets.US_ASCII);

            for (int i = 0; i < raw.length; i++) {
                raw[i] = pattern[i % pattern.length];
            }
            type = "text/plain; charset=utf-8";
        } else {
            new Random(42).nextBytes(raw);
            type = "application/octet-stream";
        }

        String acceptEncoding = exchange.getRequestHeaders()
            .getFirst("Accept-Encoding");

        double gzipQ = explicitQuality(
            acceptEncoding, "gzip"
        );
        double identityQ = explicitQuality(
            acceptEncoding, "identity"
        );
        double wildcardQ = explicitQuality(
            acceptEncoding, "*"
        );

        // If client omits gzip, use wildcard only when it
        // explicitly specifies q>0. Do not gzip when header is absent.
        double effectiveGzipQ = gzipQ >= 0 ? gzipQ
            : Math.max(0.0, wildcardQ);
        double effectiveIdentityQ = identityQ >= 0
            ? identityQ : (wildcardQ == 0 ? 0 : 1);

        boolean gzipAllowed = effectiveGzipQ > 0;
        boolean identityAllowed = effectiveIdentityQ > 0;

        exchange.getResponseHeaders().set(
            "Vary", "Accept-Encoding"
        );

        if (!gzipAllowed && !identityAllowed) {
            error(exchange, 406, "No supported coding acceptable");
            return;
        }

        byte[] encoded = raw;
        boolean compressed = false;

        if (gzipAllowed) {
            byte[] zipped = gzip(raw);

            if (!identityAllowed
                || (size >= 1024
                    && zipped.length + 64 < raw.length)) {
                encoded = zipped;
                compressed = true;
            }
        }

        if (compressed) {
            exchange.getResponseHeaders().set(
                "Content-Encoding", "gzip"
            );
        }

        // X-Demo-* headers are for localhost observation only:
        // NOT standard headers or proof of safe body size.
        exchange.getResponseHeaders().set(
            "X-Demo-Raw-Bytes", Integer.toString(raw.length)
        );
        exchange.getResponseHeaders().set(
            "X-Demo-Encoded-Bytes",
            Integer.toString(encoded.length)
        );

        respond(exchange, 200, type, encoded);
    }

    static final class LimitExceeded extends IOException {
        LimitExceeded() {
            super("Encoded byte limit exceeded");
        }
    }

    static final class CappedInput extends FilterInputStream {
        private final long max;
        private long count;

        CappedInput(InputStream input, long maximum) {
            super(input);
            this.max = maximum;
        }

        @Override
        public int read() throws IOException {
            int value = in.read();
            if (value != -1 && ++count > max) {
                throw new LimitExceeded();
            }
            return value;
        }

        @Override
        public int read(byte[] bytes, int off, int len)
            throws IOException {
            int n = in.read(bytes, off, len);
            if (n > 0 && (count += n) > max) {
                throw new LimitExceeded();
            }
            return n;
        }
    }

    static void handleIngest(HttpExchange exchange)
        throws IOException {
        if (!exchange.getRequestMethod().equals("POST")) {
            exchange.getResponseHeaders().set("Allow", "POST");
            error(exchange, 405, "POST required");
            return;
        }

        String contentType = exchange.getRequestHeaders()
            .getFirst("Content-Type");
        if (contentType == null
            || !contentType.toLowerCase(Locale.ROOT)
                .startsWith("text/plain")) {
            error(exchange, 415, "text/plain required");
            return;
        }

        String contentEncoding = exchange.getRequestHeaders()
            .getFirst("Content-Encoding");

        boolean gzip = contentEncoding != null
            && contentEncoding.trim().equalsIgnoreCase("gzip");

        boolean identity = contentEncoding == null
            || contentEncoding.trim().equalsIgnoreCase("identity");

        if (!gzip && !identity) {
            exchange.getResponseHeaders().set(
                "Accept-Encoding", "gzip"
            );
            error(exchange, 415, "Unsupported request coding");
            return;
        }

        long decodedCount = 0;

        try (InputStream requestBody = exchange.getRequestBody();
             CappedInput encoded = new CappedInput(
                 requestBody, MAX_REQUEST_ENCODED);
             InputStream decoded = gzip
                 ? new GZIPInputStream(encoded)
                 : encoded) {

            byte[] chunk = new byte[4096];

            while (true) {
                int n = decoded.read(chunk);
                if (n < 0) break;

                decodedCount += n;
                if (decodedCount > MAX_REQUEST_DECODED) {
                    error(exchange, 413,
                        "Decoded content too large");
                    return;
                }
            }

        } catch (LimitExceeded tooLarge) {
            error(exchange, 413, "Encoded content too large");
            return;
        } catch (ZipException invalidGzip) {
            error(exchange, 400, "Invalid gzip body");
            return;
        } catch (IOException truncatedOrInvalidBody) {
            // Example: missing gzip trailer or truncated upload.
            // If peer already disconnected, writing 400 may also fail.
            error(exchange, 400, "Incomplete or invalid body");
            return;
        }

        String response = "{\"decodedBytes\":"
            + decodedCount + ",\"encoding\":\""
            + (gzip ? "gzip" : "identity") + "\"}";

        respond(exchange, 200, "application/json",
            response.getBytes(StandardCharsets.UTF_8));
    }

    public static void main(String[] args)
        throws Exception {
        HttpServer server = HttpServer.create(
            new InetSocketAddress("127.0.0.1", 8104), 0
        );

        server.createContext("/data", x -> {
            try {
                handleData(x);
            } finally {
                x.close();
            }
        });

        server.createContext("/ingest", x -> {
            try {
                handleIngest(x);
            } finally {
                x.close();
            }
        });

        server.setExecutor(
            Executors.newFixedThreadPool(8)
        );
        server.start();

        System.out.println(
            "Demo at http://127.0.0.1:8104/data"
        );
        // Stop with Ctrl+C after testing.
    }
}
```

### Design Choices in the Demo Server

- **Only gzip when accepted by the client**, and when identity is also allowed, gzip only if the body is large enough and compression saves meaningful bytes.
- **`gzip;q=0` is not treated as gzip support**. The q-value parser is intentionally minimal and not sufficient for complex production header grammars or duplicated headers.
- **`Vary: Accept-Encoding`** is emitted so caches choose variants correctly; the demo adds `Cache-Control: no-store` to avoid caching skewing measurements.
- **`Content-Length`** is set by JDK HttpServer from `encoded.length` via `sendResponseHeaders`, not raw byte size.
- **`/data` generates at most 64 KiB raw** with just two predictable text/random modes for learning.
- **`/ingest` separately bounds encoded 32 KiB and decoded 64 KiB**, rather than relying solely on `Content-Length`.
- **`X-Demo-Raw-Bytes` and `X-Demo-Encoded-Bytes`** are test headers that untrusted servers could forge; clients must never trust them over self-enforced quotas.
- **`FilterInputStream` cap** bounds bytes read in Java; the demo skips nuances such as aborts/deadlines, concatenated gzip member checksums, proxy buffering, and slow clients. Production requires battle-tested frameworks/middleware.
- **`HttpServer` serves plain HTTP/1.1 on loopback**, with no TLS, Brotli, Zstd, or HTTP/2/3.
- **Never run on Internet/public interfaces**, as the server lacks auth, full anti-DoS quotas, and graceful shutdown.

### Boundary Tests to Try

| Request | Expected Outcome |
|---|---|
| `GET /data?size=32768&kind=repeat` + `gzip` | Usually gzipped; `Content-Encoding: gzip` |
| `GET /data?size=32768&kind=random` + `gzip` | Usually identity since random resists compression |
| `GET /data?size=128&kind=repeat` + `gzip` | Usually identity due to threshold/overhead |
| `GET /data?size=32768&kind=repeat` + `gzip;q=0` | Not gzipped |
| `GET /data?...` + `identity;q=0, gzip;q=1` | Must gzip if server can fulfill |
| `GET /data?...` + `identity;q=0, gzip;q=0` | `406 Not Acceptable` |
| `GET /data?size=999999` | `400 Bad Request` per demo bounds |
| `POST /ingest` + unknown Content-Encoding | `415 Unsupported Media Type` |
| Gzip POST decoded over 64 KiB | `413 Content Too Large` per demo policy |

### An Important Distinction

The server returns `400` for `size=999999` because that limit bounds **a query parameter specifying generated response size**, not the server receiving a 999,999-byte **request body**. Those are two distinct limits.

## 24. Java 17 HttpClient: Measuring Raw Bytes, Encoded Bytes, and Gzip Decoding

Remember: **automatic decompression behavior varies across HTTP client libraries and versions**. In this example, we explicitly send `Accept-Encoding: gzip`, read the response as raw bytes, inspect `Content-Encoding`, and **decompress gzip explicitly** so sizes are clearly visible.

### Code `CompressionSizeClientDemo.java`

```java
import java.io.ByteArrayInputStream;
import java.io.ByteArrayOutputStream;
import java.io.IOException;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;
import java.time.Duration;
import java.util.Arrays;
import java.util.Locale;
import java.util.zip.GZIPInputStream;
import java.util.zip.GZIPOutputStream;

public final class CompressionSizeClientDemo {
    private static final URI REPEAT = URI.create(
        "http://127.0.0.1:8104/data?size=32768&kind=repeat"
    );
    private static final URI RANDOM = URI.create(
        "http://127.0.0.1:8104/data?size=32768&kind=random"
    );
    private static final URI INGEST = URI.create(
        "http://127.0.0.1:8104/ingest"
    );

    private static final int MAX_DECODED = 65_536;

    private static final HttpClient CLIENT =
        HttpClient.newBuilder()
            .connectTimeout(Duration.ofSeconds(2))
            .followRedirects(HttpClient.Redirect.NEVER)
            .version(HttpClient.Version.HTTP_1_1)
            .build();

    static byte[] decodeGzipBounded(
        byte[] encoded, int maxDecoded
    ) throws IOException {
        try (GZIPInputStream gzip = new GZIPInputStream(
                new ByteArrayInputStream(encoded));
             ByteArrayOutputStream output =
                 new ByteArrayOutputStream()) {

            byte[] chunk = new byte[4096];
            int total = 0;

            while (true) {
                int n = gzip.read(chunk);
                if (n < 0) break;

                total += n;
                if (total > maxDecoded) {
                    throw new IOException(
                        "Decoded body exceeds limit"
                    );
                }
                output.write(chunk, 0, n);
            }
            return output.toByteArray();
        }
    }

    static byte[] gzipBytes(byte[] raw) throws IOException {
        ByteArrayOutputStream output =
            new ByteArrayOutputStream();

        try (GZIPOutputStream gzip =
                 new GZIPOutputStream(output)) {
            gzip.write(raw);
        }
        return output.toByteArray();
    }

    record Sample(
        String label,
        int status,
        String coding,
        int encodedBytes,
        int decodedBytes,
        double elapsedMs,
        byte[] decoded
    ) {}

    static Sample get(
        URI uri, String acceptedCoding, String label
    ) throws Exception {
        HttpRequest request = HttpRequest.newBuilder()
            .uri(uri)
            .header("Accept-Encoding", acceptedCoding)
            .timeout(Duration.ofSeconds(3))
            .GET()
            .build();

        long started = System.nanoTime();

        HttpResponse<byte[]> response = CLIENT.send(
            request,
            HttpResponse.BodyHandlers.ofByteArray()
        );

        double elapsed =
            (System.nanoTime() - started) / 1_000_000.0;

        if (response.statusCode() != 200) {
            throw new IllegalStateException(
                "Expected 200, got " + response.statusCode()
            );
        }

        byte[] received = response.body();
        String coding = response.headers()
            .firstValue("Content-Encoding")
            .orElse("identity");

        byte[] decoded;

        if (coding.equalsIgnoreCase("gzip")) {
            decoded = decodeGzipBounded(
                received, MAX_DECODED
            );
        } else if (coding.equalsIgnoreCase("identity")) {
            if (received.length > MAX_DECODED) {
                throw new IOException(
                    "Identity body too large"
                );
            }
            decoded = received;
        } else {
            throw new IOException(
                "Unsupported response encoding: " + coding
            );
        }

        return new Sample(
            label, response.statusCode(), coding,
            received.length, decoded.length, elapsed, decoded
        );
    }

    static void print(Sample item) {
        System.out.printf(
            Locale.ROOT,
            "%-14s status=%d coding=%-8s "
                + "encoded=%6d decoded=%6d elapsed=%.2fms%n",
            item.label(), item.status(), item.coding(),
            item.encodedBytes(), item.decodedBytes(),
            item.elapsedMs()
        );
    }

    static void post(
        byte[] body, String coding, String label
    ) throws Exception {
        HttpRequest request = HttpRequest.newBuilder()
            .uri(INGEST)
            .header("Content-Type",
                    "text/plain; charset=utf-8")
            .header("Content-Encoding", coding)
            .timeout(Duration.ofSeconds(3))
            .POST(HttpRequest.BodyPublishers.ofByteArray(body))
            .build();

        HttpResponse<String> response = CLIENT.send(
            request,
            HttpResponse.BodyHandlers.ofString(
                StandardCharsets.UTF_8
            )
        );

        System.out.printf(
            Locale.ROOT,
            "%-12s status=%d sent=%d body=%s%n",
            label, response.statusCode(), body.length,
            response.body()
        );
    }

    public static void main(String[] args)
        throws Exception {
        Sample normal = get(
            REPEAT, "identity", "repeat/plain"
        );
        Sample compressed = get(
            REPEAT, "gzip", "repeat/gzip"
        );
        Sample random = get(
            RANDOM, "gzip", "random/gzip?"
        );
        Sample tiny = get(
            URI.create(
                "http://127.0.0.1:8104/data?size=128&kind=repeat"
            ),
            "gzip", "tiny/gzip?"
        );

        print(normal);
        print(compressed);
        print(random);
        print(tiny);

        System.out.println(
            "repeat plain == decoded gzip: "
            + Arrays.equals(
                normal.decoded(), compressed.decoded()
            )
        );

        byte[] rawUpload =
            "Xin chao, HTTP upload! Repeated line 42.\n"
            .repeat(200)
            .getBytes(StandardCharsets.UTF_8);

        byte[] encodedUpload = gzipBytes(rawUpload);

        System.out.println(
            "Upload raw=" + rawUpload.length
            + " encoded=" + encodedUpload.length
        );

        post(rawUpload, "identity", "upload/plain");
        post(encodedUpload, "gzip", "upload/gzip");
    }
}
```

### Running Both Demos

Terminal A:

```bash
java --add-modules jdk.httpserver CompressionSizeServerDemo.java
```

Terminal B:

```bash
java CompressionSizeClientDemo.java
```

**Do not treat timing from one localhost run as a production benchmark.** Bodies are small and RTT is near zero, so gzip can raise or lower elapsed time depending on JIT, scheduling, CPU, and GC.

### How to Interpret Results

- `repeat/plain` returns 32,768 bytes as identity.
- `repeat/gzip` typically returns a much smaller gzip body; after decoding, it must **match the identity body byte-for-byte**.
- `random/gzip?` typically stays **uncompressed** even though the client accepted gzip, because pseudo-random data resists compression.
- `tiny/gzip?` typically stays identity due to the minimum body size policy.
- Both `POST /ingest` calls carry equivalent content, while the gzipped upload sends fewer bytes. The server returns identical `decodedBytes` if decoded properly.
- `elapsedMs` spans from before `CLIENT.send` until `BodyHandlers.ofByteArray()` returns, **excluding** `decodeGzipBounded` and later parsing; measure end-to-end usability by including decompression and parsing.
- Reusing one `HttpClient` cuts noise from opening fresh connections each time, though the very first request may still pay setup cost.

### Safety Limits of the Client Demo

- `BodyHandlers.ofByteArray()` **buffers the entire encoded response before code checks decoded size**. This is acceptable here only because the localhost endpoint caps raw payloads at 64 KiB. Against untrusted external endpoints, use a streaming body handler, **encoded byte caps before buffering**, decoded caps during decompression, and an overall deadline.
- `decodeGzipBounded` bounds **decoded memory**, yet does not by itself bound CPU/time or encoded bytes; untrusted inputs need extra guards.
- The demo handles `gzip` and `identity`, **without Brotli/Zstd** because standard JDK classes shown lack those decoders.
- Some HTTP client libraries automatically decompress gzip and alter headers before application code sees the body; **never decompress twice** if the library already did it.
- Demo `POST` only counts bytes without persistence; real endpoints need idempotency, authorization, integrity, and schema validation.
- `HttpRequest.timeout` does not replace an overall operation deadline across external retries, parsing, or streaming.

## 25. `curl` Practice: Inspecting Gzip on the Wire vs. Decoded Body

Keep `CompressionSizeServerDemo.java` running in terminal A, and run commands from terminal B targeting `127.0.0.1:8104` only.

### A. Without Requesting Compression

```bash
curl --http1.1 --silent --show-error \
  --header 'Accept-Encoding: identity' \
  --output /dev/null \
  --write-out 'http=%{http_code} body_received=%{size_download} total=%{time_total}s\n' \
  'http://127.0.0.1:8104/data?size=32768&kind=repeat'
```

Against the demo server, the identity response has a **32,768-byte** body. `--output /dev/null` discards output from the terminal while curl still downloads the transfer and measures timing.

### B. Requesting Gzip and Letting curl Decompress Automatically

```bash
curl --http1.1 --silent --show-error \
  --compressed \
  --dump-header - \
  --output /dev/null \
  --write-out '\nhttp=%{http_code} bytes_reported=%{size_download} total=%{time_total}s\n' \
  'http://127.0.0.1:8104/data?size=32768&kind=repeat'
```

`--compressed` advertises content codings curl supports and **automatically decodes** compressed representations. The response typically contains:

```http
Content-Encoding: gzip
Vary: Accept-Encoding
Content-Length: ...
X-Demo-Raw-Bytes: 32768
X-Demo-Encoded-Bytes: ...
```

**Never assume `size_download` across every tool/version means the same raw, encoded, or decoded byte count.** Check the manpage/metric definition and compare `Content-Length` directly against encoded bytes sent by the server. `--compressed` causes output files to contain the **decoded body**, so the saved file size can exceed `Content-Length`.

### C. Keeping Raw Gzip Bytes Instead of Auto-Decoding

To observe the demo's encoded payload:

```bash
curl --http1.1 --silent --show-error \
  --header 'Accept-Encoding: gzip' \
  --raw \
  --output response.gzip \
  --dump-header headers.txt \
  'http://127.0.0.1:8104/data?size=32768&kind=repeat'
```

This creates `response.gzip` and `headers.txt` **in your terminal directory**; run only in authorized local workspaces. `--raw` disables curl's internal HTTP content/transfer decoding so you preserve raw wire bytes for inspection; if the server chose identity, the file is not gzip. Always inspect **`Content-Encoding`** before attempting to decode.

To view the decoded body via curl, use `--compressed` and `--output response.txt` to save decoded output, then compare the sizes of **response.gzip** and **response.txt**. Neither measurement includes IP/TCP/TLS framing overhead.

### D. Specifying `gzip;q=0` Must Not Be Gzipped

```bash
curl --http1.1 --silent --show-error \
  --header 'Accept-Encoding: gzip;q=0, identity;q=1' \
  --dump-header - \
  --output /dev/null \
  'http://127.0.0.1:8104/data?size=32768&kind=repeat'
```

Per the demo contract, the server must skip gzip. A naive check like `Accept-Encoding.contains("gzip")` would get this wrong.

### E. Small or Hard-to-Compress Bodies

```bash
curl --http1.1 --silent --show-error \
  --header 'Accept-Encoding: gzip' \
  --dump-header - \
  --output /dev/null \
  'http://127.0.0.1:8104/data?size=128&kind=repeat'

curl --http1.1 --silent --show-error \
  --header 'Accept-Encoding: gzip' \
  --dump-header - \
  --output /dev/null \
  'http://127.0.0.1:8104/data?size=32768&kind=random'
```

The server can choose identity because compression **yields insufficient savings**, even though the client accepts gzip. That is a **valid policy choice** when identity is acceptable.

### F. Verifying `415` and `413` Under the Upload Contract

Unsupported request content coding:

```bash
curl --http1.1 --silent --show-error --include \
  --request POST \
  --header 'Content-Type: text/plain; charset=utf-8' \
  --header 'Content-Encoding: br' \
  --data-binary 'hello' \
  'http://127.0.0.1:8104/ingest'
```

The demo server returns `415`. For valid gzip uploads, the Java client in Section 24 demonstrates sending properly compressed bytes.

On POSIX systems with the `gzip` CLI, you can test a small gzip upload:

```bash
printf 'hello repeated repeated repeated\n' | gzip -c | \
curl --http1.1 --silent --show-error --include \
  --request POST \
  --header 'Content-Type: text/plain; charset=utf-8' \
  --header 'Content-Encoding: gzip' \
  --data-binary @- \
  'http://127.0.0.1:8104/ingest'
```

`--data-binary @-` reads stdin bytes **without altering text/newlines**. Never use `-d` when sending binary gzip data if it might strip newlines or corrupt encoding.

**Windows PowerShell:** typically invoke `curl.exe` instead of the `curl` alias, use `--output NUL` instead of `/dev/null`, and run the Java demo client instead of a POSIX `gzip` pipe if `gzip` is not installed.

### G. Curl Exit Code Differs from HTTP Status

| Result | Interpretation |
|---|---|
| `http=200 exit=0` | HTTP 200 and curl considers the transfer complete |
| `http=415 exit=0` | Real HTTP 415; curl does not fail on 4xx by default |
| `http=413 exit=0` | Real HTTP 413 per size policy |
| `http=000 exit=28` | Local timeout before receiving an appropriate status |
| `http=200 exit=18` | Status 200 arrived, yet body was truncated relative to framing |
| `http=502 exit=0` | Gateway actually returned 502, distinct from client DNS/TLS errors |

`--fail-with-body` makes curl return nonzero on HTTP 4xx/5xx in supported versions; it does not turn a local timeout into an HTTP response.

## 26. Browser Fetch and Resource Timing: Encoded vs. Decoded

In modern browsers, the network stack typically **negotiates and decodes content codings automatically** before JavaScript reads the response. With Fetch:

```javascript
const response = await fetch(
  "/data?size=32768&kind=repeat",
  { cache: "no-store" }
);
const decoded = await response.arrayBuffer();
console.log(decoded.byteLength);
```

On a same-origin demo page, `decoded.byteLength` will typically be **32,768**, even though the wire response was gzipped much smaller.

**Browser JavaScript cannot arbitrarily set `Accept-Encoding`**: it is a forbidden request header name in the Fetch security model; the browser controls coding negotiation. Never write `fetch(url, {headers: {"Accept-Encoding": "gzip"}})` expecting it to take effect across browsers.

### Same-Origin Resource Timing Example

Open `http://127.0.0.1:8104/data?size=128&kind=repeat` in a browser, then run in DevTools Console:

```javascript
async function inspectBodySizes() {
  const url = new URL(
    "/data?size=32768&kind=repeat",
    location.origin
  );

  if (url.origin !== location.origin) {
    throw new Error("Demo requires same origin");
  }

  const started = performance.now();
  const response = await fetch(url.href, {
    method: "GET",
    cache: "no-store"
  });

  if (!response.ok) {
    throw new Error("HTTP " + response.status);
  }

  // Browser usually returns body after decoding content coding.
  const decodedBytes =
    (await response.arrayBuffer()).byteLength;

  const elapsedMs = performance.now() - started;
  const entries = performance.getEntriesByName(
    url.href, "resource"
  );
  const timing = entries.at(-1) ?? null;

  const result = {
    status: response.status,
    contentEncoding: response.headers.get(
      "Content-Encoding"
    ),
    contentLength: response.headers.get(
      "Content-Length"
    ),
    decodedArrayBufferBytes: decodedBytes,
    resourceEncodedBodySize:
      timing?.encodedBodySize ?? null,
    resourceDecodedBodySize:
      timing?.decodedBodySize ?? null,
    resourceTransferSize:
      timing?.transferSize ?? null,
    resourceDurationMs:
      timing?.duration ?? null,
    appElapsedMs: elapsedMs
  };

  console.table(result);
  return result;
}

await inspectBodySizes();
```

### Resource Timing Fields

| Field | Meaning |
|---|---|
| `encodedBodySize` | Payload body bytes before removing content codings per Resource Timing |
| `decodedBodySize` | Payload body bytes after removing content codings |
| `transferSize` | Resource transfer size per API, including headers and encoded body for applicable network transfers |
| `duration` | Elapsed time from `startTime` to `responseEnd` for the resource |
| `responseStart`/`responseEnd` | First-byte and last-byte milestones per Resource Timing |
| `nextHopProtocol` | Reported protocol such as `http/1.1`/`h2`/`h3` if exposed |

**Never assume `transferSize = encodedBodySize`.** Transfer size can include HTTP response headers and is affected by caching, service workers, and privacy policies.

### Conditions Where Fields Do Not Directly Reflect Wire Traffic

- Browser HTTP cache can serve the body without re-fetching; size fields may differ or report 0 depending on case.
- Cross-origin Resource Timing is restricted unless `Timing-Allow-Origin` permits it.
- Service workers, CDNs, and forward proxies can alter the actual fetch path.
- Browsers may pick HTTP/2/3, connection reuse, and different timing granularities.
- `Content-Length` may be absent (streaming/chunked) or describe encoded bytes.
- The browser decodes content coding before JS reads the body; never pass an already-decoded body through `DecompressionStream("gzip")` a second time.

**If your goal is measuring the full user interaction**, also include `JSON.parse`, validation, UI rendering, and application state updates after Fetch resolves.

## 27. CDNs, Proxies, and Multi-Tier Compression Configuration

A common architecture:

```text
Browser
  ⇄ HTTPS + gzip/br
CDN
  ⇄ HTTPS/HTTP, possibly identity or gzip
Reverse proxy
  ⇄ HTTP + upstream body variant
Application
```

A CDN may compress an identity response from the origin and send gzip/br to the browser. Another proxy might decompress to inspect content or log requests. Therefore:

- Body sizes at the **origin** and **edge** can differ.
- Cache keys / `Vary` must stay consistent with transformations.
- `Content-Length` must match the encoded content at the **actual hop response**.
- `ETag`/conditional requests must keep validators consistent across representation variants.
- Compressed request uploads may be rejected or decompressed by a gateway per policy before reaching the backend.
- Accidental double-compression wastes CPU/bytes and breaks decoders if metadata disagrees.

### Illustrative NGINX Gzip Configuration

**Never copy verbatim into production**; tune thresholds and types based on measurements and security policy.

```nginx
server {
    listen 8080;

    location /api/ {
        proxy_pass http://127.0.0.1:8104;

        # Limits request body NGINX accepts on this hop.
        client_max_body_size 1m;
    }

    gzip on;
    gzip_min_length 1024;
    gzip_comp_level 3;
    gzip_vary on;
    gzip_types
        application/json
        text/css
        application/javascript
        application/xml;
}
```

Notes:

- `gzip_min_length` is an NGINX module condition, not a universal RFC timeout or body limit.
- `gzip_types` lists compressible MIME types beyond built-in defaults; keep the list tailored to your app. **Never gzip arbitrary binaries/media.**
- Higher `gzip_comp_level` burns more CPU; benchmark ratio vs. performance.
- `gzip_vary on` emits `Vary: Accept-Encoding` per module behavior; caches still need proper variant-selection rules.
- `client_max_body_size` caps request body size at the proxy per module semantics, **not replacing the application's decoded-body cap**.
- NGINX may skip compressing responses that already carry `Content-Encoding` or ineligible statuses/content types; read module docs and inspect actual headers.

### `Cache-Control: no-transform`

In certain cases, an origin can send:

```http
Cache-Control: no-transform
```

to restrict intermediaries from transforming representations under HTTP caching semantics. This helps preserve integrity, format, or byte-range semantics, yet **does not replace TLS validation, content coding checks, or size caps at the client**.

### Uploads Through a CDN or Gateway

If the CDN returns `413` before forwarding, the application may **have zero logs of the request**. If the application returns `415` for an unsupported `Content-Encoding`, gateway logs show `415` while the decision occurred in the decoder. Correlate request IDs/traces and **status source** to identify which tier rejected the request.

## 28. Metrics Suite to Prove Compression Helps

A measurement plan should capture **both bytes and CPU/latency cost**:

| Conceptual Metric | Scope |
|---|---|
| `http_request_encoded_bytes` | Request bytes received from the network at that hop |
| `http_request_decoded_bytes` | Bytes after removing content coding |
| `http_response_raw_bytes` | Representation prior to compression |
| `http_response_encoded_bytes` | Representation after content coding |
| `http_compression_ratio` | Must **document** whether encoded/raw or raw/encoded |
| `http_compression_cpu_seconds` | Encoder CPU time |
| `http_decompression_cpu_seconds` | Decoder CPU time |
| `http_compression_skipped_total` | Skipped due to small size, low savings, or unaccepted |
| `http_request_413_total` | Requests rejected for exceeding size limits |
| `http_request_415_total` | Requests with unsupported coding/type |
| `http_decoder_failures_total` | Corrupt, truncated, or unknown gzip format |
| `http_client_body_incomplete_total` | Headers arrived without complete body |
| `http_request_duration_seconds` | Total latency per endpoint |
| `http_ttfb_seconds` | Headers/first-byte latency |
| `http_body_download_seconds` | Time receiving body |
| `http_successful_requests_per_second` | Successful throughput |
| `cpu_utilization`/`gc_pause_seconds` | CPU/GC pressure after enabling compression |
| `cdn_cache_hit_ratio` | Edge vs. origin body serving |
| `http_response_content_coding` | gzip/br/zstd/identity variant |

These names **are instrumentation suggestions**, not guaranteed built-in names in Prometheus, OpenTelemetry, or JDK. Define exact **byte boundaries**: before/after content coding, before/after TLS, buffered in memory, or parsed.

### Hop-by-Hop Tracing

```text
operation_id=catalog-874
method=GET
route=/catalog
status=200
request.accept_encoding="gzip, br"
response.content_encoding=gzip
raw_body_bytes=1048576
encoded_body_bytes=192512
encoded_over_raw=0.184
compression_cpu_ms=2.1
ttfb_ms=35
body_transfer_ms=50
client_parse_ms=12
response_body_complete=true
cache_result=MISS
```

This record is **illustrative**; do not cite numbers as real benchmarks. `raw_body_bytes` and `encoded_body_bytes` must come from instrumentation at the right layer, not guessed from another hop's `Content-Length`.

### Avoid High-Cardinality Labels and Sensitive Data

Never put raw URLs containing user IDs/tokens, HTTP authorization headers, cookies, or full payloads into metric labels. Use route templates, normalized content types, content codings, status classes, regions, and payload size buckets. Body size itself can reveal user behavior in certain contexts; restrict access to logs and traces.

## 29. Five Different Performance Scenarios

### Scenario A — Large JSON Over a Slow Network

```text
Raw JSON         = 1.5 MiB
Gzip JSON        = 230 KiB
Network          = 5 Mbit/s effective
Extra codec CPU  = 7ms across both ends (illustrative)
```

Estimated payload transfer portion:

- Identity: `1.5 × 1,048,576 × 8 / 5,000,000 ≈ 2.52 s`;
- Gzip: `230 × 1,024 × 8 / 5,000,000 ≈ 0.38 s`.

Gzip can improve end-to-end latency substantially; still measure DNS/TLS/TTFB, serialization, and decoding/parsing. Model results are not production guarantees.

### Scenario B — Tiny JSON Over a Fast LAN

```text
Raw JSON:      180 bytes
Gzip JSON:     200 bytes
Server CPU:    +0.1ms
Network:       fast LAN
```

Gzip **inflates size** and spends CPU; choosing identity makes more sense. Not every request or response benefits from compression.

### Scenario C — 100 MiB Pre-Compressed Video

```text
MP4 media file:      100 MiB
Outer gzip:          ~100 MiB or larger
HTTP Range:          needed for resume/seek
```

Adding gzip likely gives zero network gain, burns CPU, and complicates range semantics and seeking. Keep proper `Content-Type`, byte ranges, and validators, and use CDNs with adaptive media delivery instead.

### Scenario D — Tiny Gzip Request Expanding Huge

```text
Encoded request:       50 KiB
Decoded JSON:          500 MiB
Gateway encoded limit: 1 MiB
App decoded limit:     16 MiB
```

The gateway passes it because 50 KiB `< 1 MiB`, so the application **must abort decompression once it exceeds 16 MiB** and return a contract error (typically `413` if a response can still be sent). Never allocate a 500 MiB decoded object in RAM before checking.

### Scenario E — Compression CPU Becomes the Bottleneck

```text
Before gzip:
  success RPS = 1000
  network utilization = 95%
  CPU utilization = 40%

After overly high gzip level:
  success RPS = 850
  network utilization = 45%
  CPU utilization = 99%
  p99 rises
```

These are **hypothetical numbers**: compression cut network bytes yet lowered successful throughput because CPU saturated. Test a lower compression level, precompress static assets, enforce size/type thresholds, or scale resources based on measurements.

## 30. HTTP Size and Compression Test Matrix

Run these cases **strictly on localhost or authorized staging**, with clear byte limits and deadlines. Never launch massive compression bombs or disruptive loads against production.

| Case | Scenario | What to Verify |
|---|---|---|
| **A. Identity text** | GET 32 KiB text, `Accept-Encoding: identity` | Raw body bytes equal encoded bytes |
| **B. Gzip text** | GET 32 KiB text, `Accept-Encoding: gzip` | Proper Content-Encoding, smaller encoded bytes, matching decoded bytes |
| **C. `gzip;q=0`** | Client rejects gzip | Server does not gzip |
| **D. Identity rejected** | `identity;q=0, gzip;q=1` | Picks gzip when supported |
| **E. No acceptable coding** | `identity;q=0, gzip;q=0` | `406` per demo contract |
| **F. Tiny content** | GET 128-byte text | Identity is usually preferable |
| **G. Random data** | GET 32 KiB pseudo-random | Skip gzip to avoid size inflation |
| **H. Large JSON** | Gzip representative JSON in staging | Measure ratio, CPU, total latency, p95/p99 |
| **I. Already compressed** | Images/ZIP/MP4 | Do not blindly assume gzip helps |
| **J. Vary** | One URL, gzip and identity clients | CDN/cache never returns wrong variant |
| **K. Strong ETag** | Identity vs. gzip variants | Never reuse strong validator across byte-different representations |
| **L. Conditional GET** | `If-None-Match` and `304` | Never parse a new body on 304 |
| **M. HEAD** | HEAD with `Accept-Encoding` | No body, metadata matches equivalent GET if provided |
| **N. Range** | `Range` + identity | `206`, consistent `Content-Range`/length |
| **O. Encoded Range** | Range on coded representation | Never apply raw offsets to gzip bytes |
| **P. HTTP/1.1 chunked** | Content-Encoding gzip + chunk framing | Strip chunk framing before gzip decode |
| **Q. HTTP/2/3** | Content-Encoding and header compression | Separate body coding from HPACK/QPACK |
| **R. Valid gzip POST** | Client compresses request body | Server decodes, decoded count/semantics match |
| **S. Unsupported POST coding** | `Content-Encoding: br` to gzip-only server | `415`; never parse wrong bytes |
| **T. Oversized encoded upload** | Exceeds encoded cap | Reject early / during streaming, typically `413` |
| **U. Oversized decoded upload** | Small gzip expanding past cap | Abort decompression and reject without OOM |
| **V. Truncated gzip / bad trailer** | Incomplete gzip bytes | Report decode error, never mark success |
| **W. Response truncation** | `200` + `Content-Length` missing bytes | Never parse/commit based on headers alone |
| **X. Compression stream flush** | JSON stream + proxy buffering | TTFB/last-byte and memory match expectations |
| **Y. Browser Fetch** | `arrayBuffer()` and Resource Timing | Decoded body differs from encoded body when gzipped |
| **Z. Curl auto decoding** | `--compressed` vs. `--raw` | Never confuse decoded output with wire encoding |
| **AA. Proxy transformation** | CDN gzips identity origin | `Content-Length`, `Vary`/ETag, and Content-Encoding stay consistent |
| **AB. Redirects** | 301/302 to different origin | Count all HTTP exchanges and size budgets |
| **AC. Cache hit** | Fresh cached variant | Origin RPS/bytes differ from edge RPS/bytes |
| **AD. Timeout** | Deadline shorter than compression/transfer time | Separate local timeouts from real HTTP statuses |
| **AE. Secret reflection** | Secret + attacker-controlled text | Evaluate threat model before compressing |
| **AF. High CPU** | Raise compression level in staging | Must not cut successful RPS or spike tail unchecked |
| **AG. Low bandwidth** | Authorized slow-network simulation | Measure wire-byte savings at the right boundary |
| **AH. Content-Type** | Gzipped JSON vs. octet-stream response | Decode content coding first, parse per media type |
| **AI. Huge decoded parser tree** | Deep/dense JSON elements | Apply schema/depth/item caps post-decompression |
| **AJ. Duplicate headers** | Conflicting `Content-Length` or anomalous coding headers | Parser/proxy fails safe without request smuggling |

### Four Independent Verification Layers

A passing compression test is more than "response has a gzip header". Verify:

1. **Wire/encoded representation** is valid and sized accurately.
2. **Decoded representation** matches raw/expected content with valid trailers and checksums.
3. **HTTP semantics** hold: method, status, `Content-Type`, `Content-Encoding`, `Vary`, `Content-Length`, caching/ETag/range.
4. **Performance and safety:** latency, successful throughput, CPU/memory, encoded/decoded caps, timeouts, and concurrency.

## 31. Process for Choosing a Compression Strategy per Endpoint

### Step 1 — Characterize Real Payloads

Collect representative payload samples (stripped of sensitive data) categorized by:

- Route and HTTP method;
- `Content-Type`, charset, response status;
- Size buckets: hundreds of bytes, 1–16 KiB, 16–256 KiB, over 256 KiB;
- Content nature: repetitive text, JSON, media, binary files;
- Clients: browsers, mobile apps, internal Java services, CLIs;
- Edge/origin/cache hit vs. miss;
- Real-world regional network bandwidth and RTT.

Never benchmark a single hyper-repetitive JSON payload and apply that ratio to every endpoint.

### Step 2 — Measure the Identity Baseline

Record:

```text
route=/catalog
coding=identity
mean_raw_body_bytes=...
p95_client_full_body_ms=...
p99_client_full_body_ms=...
successful_rps=...
server_cpu=...
gateway_bytes_out_per_second=...
cache_hit_ratio=...
```

These fields are an illustrative schema. Specify sample count and time window, and **include errors and timeouts** in the evaluation.

### Step 3 — Test Bounded Encodings and Levels

Compare gzip/br/zstd where client and server genuinely support them. A selection guide:

| Option | When Worth Considering |
|---|---|
| Identity | Tiny bodies, precompressed assets, security-sensitive routes, CPU already saturated |
| Moderate-level gzip | Dynamic JSON/text, broad compatibility |
| Brotli for static assets | Precompressed CSS/JS/HTML cached long-term |
| Brotli/Zstd for dynamic | When measurements prove favorable ratio/CPU/latency on your specific runtime |
| No compression with secrets + user input | When the threat model includes length side channels |
| Request compression for bulk uploads | When server explicitly supports it with encoded/decoded quotas |

Do not force one setting across every request/response; tailor by `Content-Type`, status, size threshold, and security policy.

### Step 4 — Measure Both CPU and Tail Latency

Enabling compression can shrink body bytes while increasing:

- TTFB if buffering the entire response to compress before sending;
- Server CPU and GC;
- Client CPU for decoding and parsing;
- Concurrent buffers and memory;
- Timeouts under rising load;
- Cache variants and cache storage.

A change succeeds under your criteria only if **user-perceived latency, successful throughput, reliability, and resource costs** improve on the target workload.

### Step 5 — Enforce Limits and Monitor Post-Deploy

- Enforce **request encoded/decoded size limits** per route/tenant;
- Enforce **response encoded/decoded caps** on HTTP clients calling downstreams;
- Ensure `Vary`, ETag, and content codings stay consistent through CDNs;
- Apply overall deadlines, cancellation, and cleanup for streaming;
- Monitor 413/415/406 and decoder failure counts;
- Track compression ratio distributions and CPU post-rollout;
- Keep rollback ready if p95/p99 or successful throughput degrades.

## 32. Common Mistakes

| Mistake | Consequence | Right Approach |
|---|---|---|
| "Content-Length is the decompressed JSON size" | Wrong byte counts and caps | With content coding, length describes encoded content |
| "`Content-Encoding` is the MIME type" | Broken data parsing | `Content-Type` is media type; content coding is separate |
| "gzip = chunked" | Confuses transfer framing with compression | Separate `Transfer-Encoding` and `Content-Encoding` |
| "HTTP/2 automatically gzips JSON" | Misjudges performance | HPACK compresses headers only; bodies need content coding |
| "QPACK compresses HTTP/3 response bodies" | Protocol confusion | QPACK applies only to header field sections |
| "`gzip;q=0` contains 'gzip' so compress anyway" | Violates negotiation | Parse q-values properly |
| "Server must compress whenever client sends gzip" | Wastes CPU/bytes on tiny/random payloads | Choose identity when acceptable |
| "Compression always shrinks the body" | Negative savings | Measure encoded/raw ratio |
| "Highest Brotli level is always optimal" | CPU, TTFB, and p99 climb | Benchmark per workload |
| "Always gzip JPEG/ZIP just in case" | Zero savings or bloat | Avoid redundant compression |
| "Browser JS can set Accept-Encoding freely" | Forbidden header in Fetch | Let the browser negotiate |
| "Any server accepts gzipped POSTs" | 415 or broken parsing | Request compression needs an explicit contract |
| "`Vary: Accept-Encoding` is unneeded with CDNs" | Cache serves wrong variant | Configure variant selection properly |
| "One strong ETag fits all coded bytes" | Breaks byte-level equivalence | Issue strong validators per representation |
| "304 means an empty-JSON-body error" | False parse failure | 304 carries no new content body |
| "HEAD returning Content-Length means a body came back" | Wrong byte accounting | HEAD transmits no body |
| "Apply decoded offsets in Range on gzipped bytes" | Corrupt resumes/files | Range operates on the selected encoded representation |
| "Checking Content-Length alone is safe" | Chunked/decoded bombs bypass it | Count streaming encoded and decoded bytes |
| "Ratio cap replaces absolute decoded byte cap" | Large low-ratio payloads still OOM | Enforce both absolute caps and optional ratio guards |
| "200 arrived before gzip finished means success" | Misses bad trailers/checksums/truncation | Validate body completion and decoder state |
| "Small compressed body means tiny RAM use" | Huge parsed object graphs | Cap decoded bytes, schema depth, and item counts |
| "Low TTFB means fast download" | Body can drag on | Measure full body and parsing |
| "Resource Timing transferSize equals decoded bytes" | Misreads bytes and caching | Read encoded/decoded/transfer fields accurately |
| "curl --compressed saves raw gzip bytes" | Output is already decoded | Use `--raw` when inspecting encoded bytes |
| "curl exit 28 is HTTP 504" | Wrong error attribution | Local tool errors differ from HTTP statuses |
| "Gateway and origin always see equal body sizes" | Proxies/CDNs may transform | Measure per hop |
| "Compressing secrets with attacker input is harmless" | Length side channels | Assess BREACH/CRIME threat models and isolate |
| "Disable TLS cert verification to offset codec overhead" | Unrelated and insecure | Keep TLS validation enabled |
| "Gzipping every request fixes network bottlenecks" | Upload support differs from responses | Enforce contracts on both client and server |
| "Grow pool size when compression CPU saturates" | More tasks fight for CPU, queues grow | Cut compression CPU and bound concurrency |
| "Success p95 dropped so rollout is healthy" | Timeouts/errors may have jumped | Read successful RPS, errors, and p95/p99 together |
| "Test huge compression bombs in production" | Outage risk | Use small fixtures, mocks, and capped staging |

## 33. Self-Check Exercises

**Question 1.** Raw JSON response is 1,000,000 bytes, and gzip shrinks it to 250,000 bytes. What is the size reduction percentage?

**Answer:** `(1 − 250000/1000000) × 100% = 75%`.

**Question 2.** How do `encodedBodySize` and `decodedBodySize` differ?

**Answer:** Encoded is the body before stripping content codings; decoded is the body after decoding content codings. They can be equal for identity.

**Question 3.** Why can gzipping a JPEG file make it larger than the original?

**Answer:** JPEG is already compressed with high entropy; gzip adds container/metadata overhead while finding few repeated patterns to save space.

**Question 4.** `Content-Type: application/json` and `Content-Encoding: gzip` tell you to parse the body in what order?

**Answer:** Decode gzip content coding first, then parse JSON per the media type and charset contract.

**Question 5.** Does `Content-Length: 18000` on a gzipped response mean the decoded JSON is only 18,000 bytes?

**Answer:** No. When the header is valid, that is the encoded content length of the HTTP message; decoded JSON can be far larger.

**Question 6.** Does HTTP/2 HPACK automatically compress JSON response bodies?

**Answer:** No. HPACK compresses header field sections; body compression uses content codings like gzip/br.

**Question 7.** Is HTTP/3 QPACK the same as `Content-Encoding: zstd`?

**Answer:** No. QPACK compresses headers, while zstd is a content coding for representation bytes.

**Question 8.** Is `Transfer-Encoding: chunked` in HTTP/1.1 a mechanism to shrink body size?

**Answer:** No. It is transfer framing, which adds slight framing overhead rather than compressing bytes.

**Question 9.** Does `Accept-Encoding: gzip;q=0` permit the server to pick gzip?

**Answer:** No, `q=0` forbids gzip. The server must choose another acceptable coding/identity or reply according to negotiation failure semantics.

**Question 10.** Does `gzip;q=0.8` mean the server must compress 80% of the body?

**Answer:** No. `q` is a preference weight in negotiation, not a ratio or partial-compression instruction.

**Question 11.** Why does `Vary: Accept-Encoding` matter for a shared CDN cache?

**Answer:** So cached responses are selected/reused only when the request header matches, preventing a gzipped body from being served to a client that does not support it.

**Question 12.** Do identity and gzip variants have identical bytes? Should they share the same strong ETag asserting byte equivalence?

**Answer:** Their bytes differ, so never reuse the same strong validator across byte-different selected representations.

**Question 13.** Does `304 Not Modified` carry a new JSON body needing gzip decompression?

**Answer:** No. 304 carries no new representation body; the client/cache uses its matching stored representation.

**Question 14.** For a `HEAD` request, if the browser receives `Content-Length: 12000`, did it download 12,000 body bytes?

**Answer:** No. HEAD carries no body; the header describes what an equivalent GET would have.

**Question 15.** Can you take raw file byte offset 1000, send `Range: bytes=1000-1999` on a gzip-encoded representation, and expect raw decoded bytes 1000–1999?

**Answer:** No. Range requests on a coded representation operate over the bytes of that selected encoded representation, not raw decoded offsets.

**Question 16.** Can browser Fetch freely set `Accept-Encoding: gzip` as an arbitrary custom header?

**Answer:** No, not in normal browser Fetch; the browser controls this forbidden header and content decoding.

**Question 17.** Does `fetch(...).arrayBuffer()` on a gzipped response normally return the encoded or decoded body?

**Answer:** Browsers normally decode content codings automatically, so the JS arrayBuffer holds the decoded body.

**Question 18.** Does running curl with `--compressed` and `--output body.txt` save raw gzip bytes in `body.txt`?

**Answer:** No. `--compressed` requests and automatically decodes content codings; to keep raw encoded bytes, use `--raw` and inspect headers.

**Question 19.** A server compresses only bodies `≥1 KiB`. Is that a mandatory HTTP RFC rule?

**Answer:** No. Minimum size thresholds are operational tuning policies; calibrate against real workloads.

**Question 20.** A 10 KiB gzip request expands to 100 MiB, while the proxy caps encoded bodies at 1 MiB. Does the proxy prevent decompression exhaustion?

**Answer:** No. Encoded size is well under 1 MiB, so the application needs decoded-body caps and CPU/time guards.

**Question 21.** Should you enforce only an expansion ratio cap and omit a decoded-byte cap?

**Answer:** No. A large encoded payload with a modest ratio can still produce a massive decoded body; enforce an absolute size cap too.

**Question 22.** A request carries `Content-Encoding: br` to a server supporting only gzip. Which status typically fits unsupported content coding?

**Answer:** `415 Unsupported Media Type` when the request uses an unsupported content coding under the contract and RFC semantics.

**Question 23.** A client sends an encoded body exceeding the upload limit; which HTTP status usually applies?

**Answer:** `413 Content Too Large` when the server can still return a response.

**Question 24.** Why do `400` and `413` differ when handling gzipped POSTs?

**Answer:** `400` can indicate a corrupt gzip stream or invalid JSON syntax; `413` indicates content exceeding size limits per contract.

**Question 25.** HTTP status 200 reaches the client, yet the gzip trailer checksum fails. Should the operation count as successful?

**Answer:** No. The decoder failed integrity validation; the application did not receive a complete, valid representation.

**Question 26.** Why can compressing the entire body before sending increase TTFB?

**Answer:** The client waits until the server finishes serializing and compressing everything before receiving the first response byte; streaming can reduce that wait with trade-offs.

**Question 27.** Compressing JSON from 300 KiB down to 60 KiB costs an extra 20 ms CPU on a fast LAN. Will latency definitely improve?

**Answer:** No. Transfer savings can be smaller than CPU, scheduling, and memory overhead; measure directly.

**Question 28.** A CDN gzips a response while the origin sent identity. Will encoded response sizes logged at the origin equal what the browser sees?

**Answer:** No. The CDN can transform the representation at its hop; measure edge and origin separately.

**Question 29.** Can compression create a side channel even over TLS encryption?

**Answer:** Yes. Ciphertext/encoded response lengths can leak data when secrets and attacker-controlled inputs are compressed together under an applicable threat model.

**Question 30.** Does `Cache-Control: no-transform` replace response body validation?

**Answer:** No. It is a directive constraining intermediary transformations under HTTP semantics; the receiver still needs integrity, content-coding, and decoded-size checks.

**Question 31.** To evaluate a gzip optimization properly, what metrics besides encoded bytes should you collect?

**Answer:** Compression/decompression CPU, memory, client full-body latency, p95/p99, TTFB, successful RPS, errors/timeouts, cache hit/miss rates, and payload size distributions.

**Question 32.** With a 2 MiB raw payload over an effective 4 Mbit/s link, roughly what is the ideal body transfer time?

**Answer:** `2 × 1,048,576 × 8 / 4,000,000 ≈ 4.19 seconds`, excluding overhead, RTT, and CPU.

**Question 33.** Why shouldn't Java code use `String.length()` to set HTTP `Content-Length` for UTF-8 Vietnamese text?

**Answer:** Java's `String.length()` counts UTF-16 code units, whereas `Content-Length` must count **bytes** of the encoded representation.

**Question 34.** A body declares `Content-Length` 1000, yet the socket closes after 800 bytes. Can it be treated as valid if the prefix parses partially?

**Answer:** No. Message framing is incomplete; treat it as an error and never confirm a complete representation.

**Question 35.** Why should a server enforce response size caps on its own outbound HTTP clients too?

**Answer:** Clients also consume potentially untrusted data; a tiny compressed response can expand massively and trigger OOM or CPU exhaustion.

## 34. Key Takeaways and References

### Key Takeaways

- **HTTP size is never one single number:** URLs, headers, encoded/decoded bodies, framing, TLS/QUIC packets, and parsed objects in memory all differ.
- **`Content-Type` describes media type; `Content-Encoding` describes content coding; `Transfer-Encoding` is HTTP/1.1 transfer framing.** Never mix up gzip, chunked, HPACK, and QPACK.
- **`Content-Length` with content coding measures encoded representation bytes**, not decoded JSON or RAM object size.
- **`Accept-Encoding` + q-values** guide server coding selection. `gzip;q=0` forbids gzip, and the server may return identity when acceptable.
- **gzip/br/zstd shrink compressible payloads** at the cost of CPU, memory, buffering, TTFB, and decoding; tiny or already-compressed bodies rarely benefit.
- **`Vary: Accept-Encoding` is vital for cache variants.** Strong ETags, `304`, `HEAD`, and `Range` must align consistently with the selected representation.
- **Request compression is an explicit contract:** clients can send `Content-Encoding`, yet endpoints must support and validate it. Unsupported codings can return `415`.
- **Enforce both encoded and decoded byte caps on requests and responses.** Relying on `Content-Length` alone fails against gzip bombs, chunked uploads, and malformed streams.
- **`413 Content Too Large`** fits bodies exceeding size limits; `400` fits malformed inputs; `406` fits unfulfillable negotiation; `415` fits unsupported request codings/types.
- **HTTP `200` does not guarantee a complete body.** Gzip checksums/trailers, `Content-Length`, and framing must validate cleanly, especially after mid-body timeouts or resets.
- **Browser Fetch normally decodes content codings automatically**, while Java and curl depend on libraries and flags. Never double-decode; read Resource Timing's `encodedBodySize`, `decodedBodySize`, and `transferSize` accurately.
- **Compression does not replace caching, pagination, or lean representation design.** Even 20 MiB of JSON shrunk to 1 MiB of gzip still burns huge parser RAM and CPU.
- **Consider length-leakage security** whenever secrets and attacker-controlled inputs are compressed together—do not optimize bytes blindly.
- **Measure performance per hop and workload**, covering raw/encoded bytes, codec CPU, full-body latency, p95/p99, successful throughput, errors, and resource caps.

### References

- [RFC 9110 — HTTP Semantics: Content-Encoding, Accept-Encoding, Content-Length, 413/415/406, 206/304, Range](https://www.rfc-editor.org/rfc/rfc9110.html)
- [RFC 9111 — HTTP Caching: Vary, validators, Cache-Control, 304](https://www.rfc-editor.org/rfc/rfc9111.html)
- [RFC 9112 — HTTP/1.1: message framing, Content-Length, Transfer-Encoding](https://www.rfc-editor.org/rfc/rfc9112.html)
- [RFC 9113 — HTTP/2: streams and HPACK header compression](https://www.rfc-editor.org/rfc/rfc9113.html)
- [RFC 9114 — HTTP/3: framing and QPACK header compression](https://www.rfc-editor.org/rfc/rfc9114.html)
- [RFC 9204 — QPACK: Field Compression for HTTP/3](https://www.rfc-editor.org/rfc/rfc9204.html)
- [RFC 7541 — HPACK: Header Compression for HTTP/2](https://www.rfc-editor.org/rfc/rfc7541.html)
- [RFC 7932 — Brotli Compressed Data Format](https://www.rfc-editor.org/rfc/rfc7932.html)
- [RFC 8878 — Zstandard Compression and the application/zstd Media Type](https://www.rfc-editor.org/rfc/rfc8878.html)
- [RFC 8470 — HTTP Early Data (425 Too Early), separate from body content coding](https://www.rfc-editor.org/rfc/rfc8470.html)
- [RFC 7694 — Hypertext Transfer Protocol (HTTP) Client-Initiated Content-Encoding](https://www.rfc-editor.org/rfc/rfc7694.html)
- [MDN — Accept-Encoding](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Accept-Encoding)
- [MDN — Content-Encoding](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Content-Encoding)
- [MDN — Content-Length](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Content-Length)
- [MDN — HTTP Compression](https://developer.mozilla.org/en-US/docs/Web/HTTP/Guides/Compression)
- [MDN — Vary](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Vary)
- [MDN — Range requests](https://developer.mozilla.org/en-US/docs/Web/HTTP/Guides/Range_requests)
- [MDN — Resource Timing API](https://developer.mozilla.org/en-US/docs/Web/API/PerformanceResourceTiming)
- [MDN — Fetch API](https://developer.mozilla.org/en-US/docs/Web/API/Fetch_API)
- [Java SE 17 — HttpClient](https://docs.oracle.com/en/java/javase/17/docs/api/java.net.http/java/net/http/HttpClient.html)
- [Java SE 17 — HttpServer](https://docs.oracle.com/en/java/javase/17/docs/api/jdk.httpserver/com/sun/net/httpserver/HttpServer.html)
- [Java SE 17 — GZIPInputStream](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/zip/GZIPInputStream.html)
- [Java SE 17 — GZIPOutputStream](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/zip/GZIPOutputStream.html)
- [curl — manpage: --compressed, --raw, --write-out, --data-binary](https://curl.se/docs/manpage.html)
- [NGINX — gzip module](https://nginx.org/en/docs/http/ngx_http_gzip_module.html)
- [NGINX — client_max_body_size](https://nginx.org/en/docs/http/ngx_http_core_module.html#client_max_body_size)
- [OWASP — Denial of Service Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Denial_of_Service_Cheat_Sheet.html)
- [OWASP — Input Validation Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Input_Validation_Cheat_Sheet.html)
- [OpenTelemetry — Metrics](https://opentelemetry.io/docs/concepts/signals/metrics/)
- [OpenTelemetry — Distributed traces](https://opentelemetry.io/docs/concepts/signals/traces/)
