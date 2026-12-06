# Data Compression, Large Transfers, and Resource Trade-offs

## 1. Where Does Large Data Slow an API Down?

An integration system lets partners download a list of 800,000 orders. Each order has dozens of JSON fields, totaling roughly 160 MB uncompressed. A naive approach might be:

```http
GET /v1/orders?limit=800000 HTTP/1.1
Host: api.shop.example
Authorization: Bearer <access-token>
Accept: application/json
```

The server runs a giant `SELECT`, materializes the whole result into an array in RAM, serializes to JSON, compresses it, and only then responds. The client also buffers the full body before parsing. This design can simultaneously suffer:

- **High time to first byte** waiting on query/serialize/compress.
- **Large peak memory** holding DB rows, domain objects, and JSON strings concurrently.
- **High bandwidth** if uncompressed or over-broad.
- **Heavy CPU** from aggressive compression or concurrent decompression.
- **Timeouts** at the client, reverse proxy, API gateway, and upstream.
- **Poor recovery** when the network drops near the end of a file.
- **Security exposure** if one caller can trigger heavy responses that exhaust shared resources.

The fix is not always cranking compression up to max. Options span multiple layers:

1. **Avoid sending unneeded data**: filtering, sparse fields, pagination, delta sync.
2. **Compress content**: gzip, Brotli, Zstandard depending on client/server and environment.
3. **Stream data**: read, generate, send, and process incrementally with backpressure.
4. **Resumable partial transfers**: byte ranges, chunked uploads, or explicit resumable protocols.
5. **Leverage caches/CDN/object storage** where access control and freshness permit.
6. **Enforce resource budgets**: CPU, RAM, I/O, concurrency, bytes, and query depth/cost.

Within the **Performance, Caching, and Resource Utilization** chapter of `INTEGRATION_API_FUNDAMENTALS`, this lesson places those techniques inside the **communication contract between systems**: clients must know which representation is returned, which encoding applies, how partial outputs arrive, how disconnects behave, and how caching and HTTP errors work—while balancing security, reliability, performance, and compatibility.

## 2. Four Measurements That Must Not Be Conflated

A "faster" response can be faster in one dimension yet costlier in another.

| Metric | Question | Trade-off |
| --- | --- | --- |
| **Latency** | How long until the client gets the first byte and finishes? | Heavy compression cuts bytes yet can raise CPU and wait time. |
| **Throughput** | How many requests or MB/s can be served? | Concurrent compression and parsing can saturate CPU cores. |
| **Peak memory** | How much data do server/client hold simultaneously? | Buffering full bodies is simpler than streaming yet risks O(size). |
| **Network/IO cost** | How many bytes actually cross the network and storage? | Compression saves wire bytes yet can add CPU, cache variants, and temp files. |

Often you also measure **TTFB** (*time to first byte*), **time to complete**, p95/p99, open connections, CPU usage, garbage collection, outbound bandwidth, mobile battery drain, and mid-transfer abort rate.

### 2.1. Cost Model Estimation

A simple way to frame questions, not an exact predictive formula:

```text
Completion time ≈
  DB wait/query time
  + serialization time
  + compression time
  + network byte transfer time
  + decompression/parsing time
  + queue/backpressure wait time
```

Stages can **overlap** when streaming, so addition only decomposes cost sources. In a parallel pipeline, total time depends on the critical path, stage speeds, worker counts, and buffer sizes—not simply the sum of stage durations.

### 2.2. Conditional Quantitative Example

Suppose 20 MiB of JSON shrinks to 4 MiB after gzip, cutting transferred bytes by roughly 80% in that case. Yet on a very fast network with a CPU-saturated server, extra compression can **increase end-to-end latency**. Over a slow mobile link, saving bytes usually helps more, though decompression on weak devices still burns CPU and battery.

**Never assume a fixed compression ratio across all data.** Repetitive JSON compresses well; JPEG images, MP4 video, or already-compressed archives shrink very little further.

## 3. Three Often-Confused Layers: Representation, Content Coding, and Framing

HTTP separates **data format**, **content encoding**, and **message transport framing**.

| Layer | Example | What It Governs |
| --- | --- | --- |
| Media type / representation | `Content-Type: application/json` | How to interpret application content after decoding content codings. |
| Content coding | `Content-Encoding: gzip` | The encoding/compression applied to the representation content. |
| HTTP message framing / transport | `Transfer-Encoding: chunked` in HTTP/1.1; DATA frames in HTTP/2/3 | How message body boundaries are transmitted on the connection. |
| Application segmentation | NDJSON records, multipart upload parts, cursor pages | Application-level boundaries and semantics of parts. |

### 3.1. `Content-Encoding` Does Not Change JSON into Another Media Type

```http
HTTP/1.1 200 OK
Content-Type: application/json
Content-Encoding: gzip
Vary: Accept-Encoding

<gzip-compressed bytes representing JSON>
```

After decoding gzip, the client gets **JSON**. `Content-Type` does not become `application/gzip` merely because a JSON representation is compressed via HTTP content coding.

Conversely, if an endpoint serves **a `.gz` file as a resource itself**, the API returns that file's media type and need not attach `Content-Encoding: gzip`. The two cases carry distinct semantics for caching, decompression, and downloads.

### 3.2. `Transfer-Encoding: chunked` Is Not Gzip

In HTTP/1.1, `Transfer-Encoding: chunked` frames a body into chunks, e.g., when final length is unknown upfront. It **does not compress payload bytes**. HTTP/2 and HTTP/3 handle framing via protocol frames/streams and do not use HTTP/1.1 chunked transfer coding.

"Streaming chunks" only **delivers bytes progressively over the network**; chunk boundaries do not align with JSON objects, NDJSON lines, or business records. Clients must parse by **application grammar**, never TCP segments or HTTP DATA frame boundaries.

### 3.3. `Content-Length` and Compressed Data

When a response includes both `Content-Encoding: gzip` and `Content-Length`, the length indicates **octets of the content-encoded message content** per HTTP semantics, not the uncompressed JSON size. For streaming responses without known upfront size, omit `Content-Length`; HTTP framing determines message boundaries.

Never assign uncompressed JSON string length to `Content-Length` on a gzipped response—this causes truncation, parsing failures, or connection desynchronization.

## 4. Compression Negotiation via `Accept-Encoding`

Clients advertise acceptable content codings via `Accept-Encoding`:

```http
GET /v1/orders/ORD-1042 HTTP/1.1
Host: api.shop.example
Accept: application/json
Accept-Encoding: br, gzip;q=0.8, identity;q=0.5
```

`q` is a **quality value** (relative preference) between 0 and 1. This header prefers Brotli (`br`) over gzip (`q=0.8`), while permitting uncompressed (`identity`) at lower preference.

If supported and worthwhile, the server may reply:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Content-Encoding: br
Vary: Accept-Encoding
Cache-Control: private, no-store

<Brotli-encoded JSON bytes>
```

**`Accept-Encoding` does not force the server to compress.** Providers can choose `identity` when appropriate—e.g., tiny responses or already-compressed data—provided request acceptability and contract constraints are met.

### 4.1. `q=0` Means Not Acceptable

```http
Accept-Encoding: gzip;q=0, br;q=1
```

Here, **gzip must not be chosen** because the client explicitly rejected it. Substring checks like `header.includes("gzip")` without parsing quality values are an anti-pattern: they can serve a forbidden coding.

`identity` is generally considered acceptable unless explicitly excluded via `identity;q=0` or wildcard `*;q=0` per `Accept-Encoding` rules. If the server cannot produce any acceptable content coding, `406 Not Acceptable` may result per content negotiation semantics—never ignore stated preferences and send bytes the client cannot decode.

### 4.2. Missing `Accept-Encoding` Does Not Mean "Must Gzip"

In HTTP, a request without `Accept-Encoding` expresses no coding preference list. For compatibility, providers commonly choose **`identity`** when unsure whether the caller supports newer codings. Never assume every client decodes `br` or `zstd`.

### 4.3. Who Picks the Codec?

The origin server, reverse proxy, or CDN may handle negotiation/compression depending on deployment. What matters is that the client receives accurate **`Content-Encoding`, proper `Vary`, accurate `Content-Length` if present, and matching body bytes**. If a gateway compresses or decompresses, it must keep metadata, ETags, and cache behavior consistent—never send a gzip header with plain JSON bytes.

## 5. gzip, Brotli, Zstandard, and Already-Compressed Data

| Coding/Format | General Traits | When to Use in APIs | Trade-offs |
| --- | --- | --- | --- |
| **gzip** | Ubiquitous and broadly compatible across HTTP clients. | JSON, XML, CSV, text as needed. | Higher compression levels consume more CPU. |
| **Brotli (`br`)** | Often achieves strong compression on text, especially static assets. | JSON/text when both client and infra support it. | High encoder settings can cost substantial CPU/latency; benchmark first. |
| **Zstandard (`zstd`)** | Broad speed/ratio profiles, supported in some modern workloads. | Large transfers between controlled consumers; file/log pipelines per contract. | Must verify client/proxy/SDK content-coding support and dictionaries if used. |
| **identity** | No extra content coding applied. | Small data, already-compressed media, or when stable byte offsets matter. | Transfers more bytes for compressible text. |
| **Already-compressed formats** | JPEG, MP4, ZIP, PDF depending on internals. | Download/upload of those resources. | Extra gzip yields minimal savings and can burn CPU or bloat size. |

There is no universal "best compression level." High-level Brotli suits **precompressed static assets**, not dynamic responses targeting single-digit milliseconds. Zstandard shines in integrations controlling both ends, yet browser, proxy, API gateway, and SDK support must be verified empirically.

### 5.1. Choose by Data and SLO, Not Size Benchmarks Alone

An evaluation checklist should track:

```text
payloadSizeBefore / payloadSizeAfter
compressionWallTime / decompressionWallTime
CPU time and memory peak
TTFB / total response time / p95-p99
cache hit ratio / outgoing bytes
failure rate / client compatibility
```

If heavy compression shaves 2% more bytes while spiking CPU 80% and hurting p99, it likely hurts dynamic APIs. This is an illustrative trade-off, **not universal compression ratios or costs**.

### 5.2. Be Careful with Multi-Layer Compression

```http
Content-Encoding: gzip, br
```

Multiple content codings are listed **in the order applied during encoding**; clients decode in reverse order. Stacking layers adds complexity, CPU, and compatibility bugs—never chain gzip then br assuming "twice compressed is twice as good."

## 6. `Vary`, `ETag`, and Caching for Compressed Representations

One URI can have multiple **representation variants** depending on content coding:

```http
GET /v1/catalog HTTP/1.1
Accept-Encoding: gzip
```

```http
HTTP/1.1 200 OK
Content-Type: application/json
Content-Encoding: gzip
Vary: Accept-Encoding
ETag: "catalog-v17-gzip"
Cache-Control: public, max-age=120
```

Another client:

```http
GET /v1/catalog HTTP/1.1
Accept-Encoding: identity
```

```http
HTTP/1.1 200 OK
Content-Type: application/json
Vary: Accept-Encoding
ETag: "catalog-v17-identity"
Cache-Control: public, max-age=120
```

`Vary: Accept-Encoding` informs caches that representation selection depends on `Accept-Encoding`. Without `Vary`, shared caches risk serving gzip bodies to clients expecting identity, or vice versa.

### 6.1. Strong ETag and Encoded Bytes

Strong ETags assert strict equivalence of selected representations. Variants with different content codings have **different representation data**, so do not share the same **strong ETag** across gzip and identity when bytes differ. A weak validator `W/"catalog-v17"` may be shared across semantically equivalent variants if policy permits; however, **`If-Range` requires an appropriate strong validator**.

ETags are not cryptographic hashes; never substitute them for integrity/security signatures. Never rewrite ETags after gzipping without keeping origin and CDN validators aligned.

### 6.2. 304 and Revalidation

```http
GET /v1/catalog HTTP/1.1
Accept-Encoding: gzip
If-None-Match: "catalog-v17-gzip"
```

When conditions match per HTTP semantics, the server can return `304 Not Modified` so the client uses its cached representation. `304` **carries no new response content**; it does not mean a zero-byte gzip body. Keep cache metadata and variants consistent, especially when CDNs transcode encodings.

### 6.3. Private Data Must Not Be Shared-Cached Merely Because It Is Compressed

`Content-Encoding: gzip` does not make private data public. For per-user orders, statements, or reports, consider:

```http
Cache-Control: private, no-store
Vary: Accept-Encoding
```

`private` bars shared caches from storing per cache semantics; `no-store` bars caching altogether. Configure gateways/CDNs carefully so caches never key by URL while ignoring caller/tenant. `Vary` does not replace authorization.

## 7. Conditional Compression: Thresholds, Content Type, Dynamism, and Latency

Decision model:

```mermaid
flowchart TD
    A["Response generated"] --> B{"Payload large enough to compress?"}
    B -->|No| I["Identity"]
    B -->|Yes| C{"Content type & data compressible?"}
    C -->|No / already compressed| I
    C -->|Yes| D{"Client accepts suitable codec?"}
    D -->|No| I
    D -->|Yes| E{"Allowed by CPU, latency, privacy, streaming policy?"}
    E -->|Yes| F["Apply chosen content coding"]
    E -->|No| I
    F --> G["Set accurate Content-Encoding, Vary, validators"]
    I --> G
```

This is an **illustrative decision flow**, not a complete HTTP content negotiation algorithm. If a client forbids `identity` and all available codecs are rejected, handle negotiation failure rather than forcing `identity`.

### 7.1. Why Small Responses Rarely Justify Compression

A 180-byte JSON payload can grow due to stream framing/headers and stream setup cost; byte savings won't offset CPU. Over high-RTT links, network round trips outweigh a few dozen payload bytes. Thresholds should be benchmarked per **content type and workload**, not copied blindly.

### 7.2. Precompression vs. On-the-Fly Compression

- **Precompression:** fits static/versioned assets like CSS, JS, or published catalog files; pre-generate gzip/br variants and cache them.
- **On-the-fly compression:** fits dynamic JSON; spends CPU on every cache miss/request and requires a concurrency budget.
- **Edge compression:** saves outbound bytes from CDN to client; must keep headers/cache variants/ETags aligned and consider origin-to-edge transfer.

For personalized JSON, avoid blindly precompressing per-user variants due to storage, invalidation, and shared-cache leak risks.

### 7.3. Do Not Compress Blindly via Global Middleware

Global compression middleware can accidentally compress ZIPs, videos, SSE streams needing immediate flushes, or bodies mixing secrets with attacker-controlled inputs. Enforce policies by media type, size, TLS threat model, streaming mode, and infrastructure.

## 8. Compression Security: Zip Bombs, Secret Leaks, and Resource Exhaustion

Compression is not a security control; it adds distinct risks.

### 8.1. Decompression Bombs

A compressed request body might be 200 KiB on the wire yet decompress to hundreds of MiB or multiple GiB. Checking `Content-Length` on **compressed bytes** alone lets attackers exhaust parser RAM and CPU.

Defenses:

- Bound **both compressed bytes and decompressed bytes** plus CPU/time budgets.
- Cap expansion ratios, nesting depth, file entry counts, and uncompressed archive sizes for ZIP inputs.
- Stream decompression where possible, enforcing hard limits before building object/JSON trees.
- Enforce timeouts, queue/concurrency budgets, and abort immediately past thresholds.
- Never trust filenames/paths inside archives without traversal, zip-slip, symlink, and file-type validation.

### 8.2. Compression Side Channels

When a compressed response combines **secrets** with attacker-controlled input and lets an attacker observe repeated response sizes, compression ratios can leak secrets (attacks such as BREACH in applicable contexts). HTTPS/TLS **does not automatically eliminate** ciphertext-length side channels.

Depending on your threat model:

- Never reflect attacker-controlled input alongside secrets in the same compression context.
- Separate secret responses from public data and restrict cross-origin access.
- Disable compression on highly sensitive exploitable structures.
- Apply proper CSRF/XSS and session defenses plus anti-probing rate limits.
- Consider padding/secret rotation when warranted, without relying on padding alone.

Never put passwords, API keys, session tokens, or private keys in JSON responses just because compression/TLS is enabled.

### 8.3. Compressed Inputs Never Skip Authentication or Validation

Logical request pipeline:

```text
HTTP framing and input byte bounds
  -> validate supported Content-Encoding
  -> bounded/bomb-safe decompression
  -> parse media type and schema
  -> authentication/authorization
  -> business validation and transaction
```

In practice, authentication, quotas, and early rejection often run earlier to block untrusted traffic before burning decompression CPU. **The invariant is never skipping security checks at any boundary** and never feeding unbounded input to parsers.

## 9. Streaming: Process Incrementally Instead of Buffering All in RAM

To cut peak memory, servers can:

1. Read from the DB via bounded cursors or pages.
2. Serialize each record.
3. Pipe chunks through an optional compression stream.
4. Write to the network as downstream becomes ready.
5. Let the client decode/parse incrementally per contract.

```mermaid
flowchart LR
    DB["DB cursor/pages"] --> S["Per-record serializer"]
    S --> C["Optional compression stream"]
    C --> N["HTTP response stream"]
    N --> D["Client decompressor"]
    D --> P["Incremental parser"]
    P --> B["Business consumer"]
```

**Streaming does not reduce final data volume.** If a client still wants all 800,000 orders, total uncompressed bytes stay the same. Gains come from **TTFB, peak memory, and early processing**, traded against longer connections and mid-stream error handling.

### 9.1. Backpressure: Never Produce Faster Than Consumers Read

If the DB yields 100,000 rows/s while the network/client drains 1,000 rows/s, an unthrottled pipeline swells buffers unboundedly. Proper streaming lets downstream signal slowness so upstream **pauses reading or throttles**, keeping memory bounded.

Runtimes like Node streams, Java reactive streams, async iterators, or HTTP/2 flow control provide building blocks, yet **do not guarantee end-to-end backpressure** if intermediate code buffers everything into an array.

### 9.2. Buffer Sizes and Concurrency

Per-connection peak memory sums buffers across the DB driver, serializer, compression library, HTTP stack, and client parser. With 1,000 concurrent downloads each holding 4 MiB of buffers, buffering alone takes ~4 GiB RAM—an illustrative estimate excluding OS, app objects, and allocator overhead.

Enforce concurrency limits, chunk/buffer size caps, and cancellation policies rather than enabling streaming with unlimited parallel streams.

## 10. Choosing Data Formats for Streaming Responses

A large JSON array:

```json
[
  {"id":"ORD-1","status":"paid"},
  {"id":"ORD-2","status":"shipped"}
]
```

can stream byte by byte, yet **most standard JSON parsers wait for the complete JSON document** before returning objects. Incremental parsing needs a streaming JSON parser that tracks arrays, string escapes, and nesting.

### 10.1. NDJSON / JSON Lines

```text
{"id":"ORD-1","status":"paid"}
{"id":"ORD-2","status":"shipped"}
{"id":"ORD-3","status":"delivered"}
```

Each line is an independent JSON text, enabling per-record processing. `application/x-ndjson` is widely used by convention, yet **is not universally understood out-of-the-box by every client**. Contracts must state encoding (typically UTF-8), newline delimiters, blank-line handling, escaping, max line length, and terminal-record semantics.

### 10.2. Server-Sent Events (SSE)

```text
event: order.updated
id: evt-102
data: {"id":"ORD-2","status":"shipped"}

```

SSE uses `Content-Type: text/event-stream` with its own event framing, fitting **one-way push notifications**. It is not a general file-download replacement, lacks exactly-once delivery guarantees, and requires attention to reconnect/replay (`Last-Event-ID`), auth, proxy buffering, and CORS.

### 10.3. Paginated Data vs. Export Files

| Format | When Suitable | Limitations |
| --- | --- | --- |
| Paginated JSON | Client browses subsets, filters/sorts, typical UIs. | Needs cursors/consistency and multiple requests. |
| NDJSON stream | Backend consumers processing records sequentially. | Mid-stream errors; no automatic random access/resume. |
| SSE | Continuous progress/event notifications. | Long connections; replay/backpressure need policy. |
| CSV/Parquet export file | Large datasets, ETL/warehouse/reconciliation. | Async jobs, storage, URL expiry, schema/format/metadata. |
| Byte-range download | Existing static/snapshot files needing resume or slices. | Representation/version must remain immutable. |

**"Streamable" does not mean "free resumability."** Resuming requires an explicit **checkpoint, offset, operation version, or byte range** with defined semantics.

## 11. Server-Side Streaming with Backpressure: Node.js Example

A server can stream NDJSON from a DB cursor instead of allocating a giant array:

```javascript
import { Readable } from "node:stream";
import { pipeline } from "node:stream/promises";

async function streamOrders(req, res, db, auth) {
  // Prior middleware must authenticate and establish trusted auth.tenantId.
  // Query/cursor must enforce row-level authorization and timeout/cost budgets.
  const cursor = db.iterateAuthorizedOrders({
    tenantId: auth.tenantId,
    maxRows: 50000
  });

  async function* encodeRows() {
    for await (const row of cursor) {
      yield JSON.stringify({
        id: row.id,
        status: row.status,
        totalMinor: row.totalMinor
      }) + "\n";
    }
  }

  res.writeHead(200, {
    "Content-Type": "application/x-ndjson; charset=utf-8",
    "Cache-Control": "private, no-store"
  });

  try {
    // pipeline handles backpressure and passes chunks incrementally.
    await pipeline(Readable.from(encodeRows()), res);
  } catch (err) {
    // Headers/body may already be sent. Cannot switch to HTTP 500 now.
    // Log redacted audit/correlation info; clean up cursor/connection.
    logStreamingFailure(err, req);
  } finally {
    await cursor.close?.();
  }
}
```

This is a **conceptual pattern**: `db.iterateAuthorizedOrders`, `auth`, `logStreamingFailure`, and driver-specific APIs require real implementation. It does not handle deadlines, per-resource authorization, proxy buffering, compression negotiation, or aborting cursors on client disconnect by itself.

### 11.1. Why Use `pipeline`?

Calling `res.write()` inside a loop while **ignoring** `false` return values without waiting for `drain` bloats buffers rapidly. Node `pipeline` propagates backpressure, yet you must still verify the DB/cursor layer does not prefetch unboundedly.

### 11.2. Errors After Starting the Response

Once `200` headers and several lines are sent, an exception at record 1,000 **cannot rewrite the HTTP status code to 500**. The client observes a dropped connection, incomplete NDJSON, or partial records.

Handle this properly by:

- Defining a **partial result** policy: keep received records or discard?
- Including a footer/completion marker or checksum/EOF protocol when completion verification is required.
- Providing checkpoints/cursors to resume without duplicating business effects.
- Never equating "reader reached stream end" with business success unless framing, transport, and contract guarantee completeness.

### 11.3. Streaming Compression

You can place `createGzip()` or another compression stream between source and response, provided you negotiate `Accept-Encoding`, set `Content-Encoding: gzip` and `Vary: Accept-Encoding`, and measure buffer/flush behavior. Compression middleware/gateways may buffer blocks before flushing, hurting TTFB or per-line latency—particularly critical for SSE.

## 12. Client-Side Incremental Parsing: Do Not Use `response.json()` for NDJSON

In browsers or Fetch/Web Streams runtimes, read `ReadableStream` chunk by chunk:

```javascript
async function consumeNdjson(response, onRow, signal) {
  if (!response.ok) throw new Error("HTTP " + response.status);
  if (!response.body) throw new Error("Streaming body unavailable");

  const reader = response.body.getReader();
  const decoder = new TextDecoder("utf-8", { fatal: true });
  const maxBufferedChars = 1_000_000;
  let buffer = "";

  async function processLines() {
    for (;;) {
      const newline = buffer.indexOf("\n");
      if (newline < 0) break;
      let line = buffer.slice(0, newline);
      buffer = buffer.slice(newline + 1);
      if (line.endsWith("\r")) line = line.slice(0, -1);
      if (!line.trim()) continue; // Per illustrative contract: skip blank lines.
      if (line.length > maxBufferedChars) {
        throw new Error("NDJSON record too large");
      }
      await onRow(JSON.parse(line));
    }
    if (buffer.length > maxBufferedChars) {
      throw new Error("NDJSON buffer too large");
    }
  }

  try {
    for (;;) {
      if (signal?.aborted) throw new Error("cancelled by caller");
      const { value, done } = await reader.read();
      if (done) break;
      buffer += decoder.decode(value, { stream: true });
      await processLines();
    }
    buffer += decoder.decode(); // Flush UTF-8 decoder.
    await processLines();
    if (buffer.trim()) {
      if (buffer.length > maxBufferedChars) {
        throw new Error("Trailing record too large");
      }
      await onRow(JSON.parse(buffer)); // Allow final line without trailing LF.
    }
  } finally {
    await reader.cancel().catch(() => {});
    reader.releaseLock();
  }
}
```

### 12.1. Limitations of This Example

This sample catches oversized records/buffers after reading chunks; strict threat models should also cap **total bytes processed**, chunk sizes, timeouts, nesting depth, and concurrency. `onRow` may be slow; `await`ing it applies consumer-side backpressure, though proxies/DBs may still buffer upstream.

Fetch/browser runtimes typically **auto-decompress HTTP content codings** before exposing `response.body` to JavaScript. Never decompress gzip a second time just because network traces show `Content-Encoding`; verify your runtime's behavior.

### 12.2. Never Commit Partial Streams as Complete Datasets

For financial reconciliation, consumers must never record "100% loaded" if a stream cut off at 80%. Require a **manifest, checksum, record count, final marker, or snapshot ID**, plus a checkpointed resume path matching the same dataset. JSON Lines enables incremental parsing; it does not define a completeness protocol.

## 13. Large File Downloads: `Range` and `206 Partial Content`

When a file exists as a stable representation, clients can request **a byte range** instead of redownloading from the start:

```http
GET /v1/reports/REPORT-18/download HTTP/1.1
Authorization: Bearer <access-token>
Range: bytes=0-1048575
Accept-Encoding: identity
```

Assuming the selected representation is **identity** and the file is 10 MiB (10,485,760 bytes), the server may respond:

```http
HTTP/1.1 206 Partial Content
Content-Type: application/octet-stream
Accept-Ranges: bytes
Content-Range: bytes 0-1048575/10485760
Content-Length: 1048576
ETag: "report-18-v1-identity"
Cache-Control: private, no-store

<1048576 selected representation octets>
```

**`206 Partial Content`** indicates the server is returning the requested slice of the selected representation, not a mid-stream error. The range `0-1048575` spans 1,048,576 bytes because both bounds are **inclusive**.

### 13.1. Byte-Range Components

| Header/Status | Meaning |
| --- | --- |
| `Range: bytes=START-END` | Client requests a byte slice of the selected representation. |
| `206 Partial Content` | Server satisfies a partial range request. |
| `Content-Range: bytes START-END/TOTAL` | Byte interval and total selected representation size when known. |
| `Accept-Ranges: bytes` | Advertises byte-range support; absence does not strictly prove non-support. |
| `ETag` | Representation/version validator, enabling safe resumes. |
| `If-Range` | Honors Range only if validator matches; otherwise sends full representation. |
| `416 Range Not Satisfiable` | Requested range cannot be satisfied per semantics. |

An HTTP server may **ignore `Range`** and return `200 OK` with the full representation when permitted; clients must check status codes. Never assume `206` solely because `Range` was sent.

### 13.2. Resuming with `If-Range`

Suppose the client already holds the first 1 MiB with strong ETag `"report-18-v1-identity"`:

```http
GET /v1/reports/REPORT-18/download HTTP/1.1
Authorization: Bearer <access-token>
Range: bytes=1048576-
If-Range: "report-18-v1-identity"
Accept-Encoding: identity
```

If unchanged, the server returns the remainder via `206`. If the file/version changed, the server returns **`200` with the entire new representation** so the client never splices two versions together. Clients must verify status, `Content-Range`, `ETag`, and size before appending.

`If-Range` does not accept weak ETags for strong matching; byte-level resumes require a strong validator and consistent encoding/version.

### 13.3. Unsatisfiable Ranges

For a 10 MiB file, `Range: bytes=20000000-` past EOF may receive:

```http
HTTP/1.1 416 Range Not Satisfiable
Content-Range: bytes */10485760
```

Clients should recheck file size/version instead of retrying bad ranges endlessly. Servers must also defend against amplification from thousands of tiny or overlapping multipart ranges.

## 14. Ranges Combined with Compression: Byte Offsets of Which Representation?

This is one of the easiest places to get wrong. In HTTP, **Range applies to the selected representation**, meaning the representation selected including **content coding**. When `Content-Encoding: gzip` is selected, byte offsets of the encoded representation **differ** from offsets of the uncompressed JSON/file.

Never do this:

```text
Client: Range bytes=1000-1999 of identity file
Server: gzips first, then slices bytes=1000-1999 of gzip output
Client: appends directly onto existing identity file
→ File corrupted because two different byte coordinate spaces were mixed.
```

### 14.1. Sound Strategies

- **Serve byte ranges on the identity variant only**, with a strong ETag and stable offsets.
- **Precompress a variant into a stable artifact**, letting ranges operate on **that variant's encoded bytes** provided clients understand and maintain version consistency.
- Disallow Range on dynamically compressed streams; if a client sends Range, return full `200` per contract/HTTP.
- For logically chunked files, define explicit **chunk IDs / part offsets** instead of treating them as automatic HTTP byte ranges.

When CDNs convert gzip/br/identity, verify `Vary`, `ETag`, `Content-Range`, and `206` caching. Never splice slices fetched from different content codings or resource versions.

### 14.2. Multi-Range and `Content-Type`

A request can ask for multiple ranges; the server may reply `206` with `Content-Type: multipart/byteranges` per spec. This is a **multipart byte-range response format**, not `multipart/form-data` used for browser file uploads—do not confuse them just because both contain "multipart."

## 15. Safe Large File Downloads: Object Storage, CDN, and Access Control

For multi-GiB reports, the application API need not keep HTTP connections open and pump every byte through its own CPU. A common architecture:

```mermaid
sequenceDiagram
    participant C as Client
    participant A as API
    participant W as Export Worker
    participant S as Object Storage/CDN
    C->>A: POST /report-exports
    A-->>C: 202 + operation ID
    W->>S: Generate file and metadata
    W->>A: Commit operation succeeded + result ref
    C->>A: GET /operations/{id}
    A-->>C: succeeded + authorized download link
    C->>A: GET /reports/{id}/download
    A-->>C: 302 redirect or scoped URL/token per contract
    C->>S: GET file (Range if supported)
    S-->>C: 200 / 206 + bytes
```

### 15.1. Benefits

- The file is generated once and reusable across download retries.
- Object storage/CDNs handle byte ranges and large transfers efficiently.
- App APIs spend CPU/workers on business logic instead of copying bytes across hops.
- Clients get resume capabilities, version checks, and integrity verification.

### 15.2. Do Not Turn Signed URLs into Permanent Access

A pre-signed download URL or bearer download token **is a credential** that can leak via logs, browser history, referrers, or analytics. Require:

- Short TTL balanced for UX, scoped to one object/action, with clear authorization rules.
- TLS, log redaction, and never embedding URLs in public docs.
- Authorization check when issuing the URL; define behavior if user access is later revoked.
- Careful `Content-Disposition`, filename handling, and non-leaking cache policies for PII.
- Protections against path traversal, SSRF, and open redirects if URLs/keys originate from untrusted input.
- Never trust `Host` or client-supplied download URLs without origin validation.

### 15.3. Export Results Are Point-in-Time

A report file represents a snapshot at a published timestamp/consistency boundary. While clients resume with Range, **the underlying file version must not mutate under the same URI/version**. Regenerated files need new object versions/ETags so clients never splice two different files.

## 16. Large Uploads: Don't Funnel Entire Files Through Application RAM

In many systems, large uploads are riskier than downloads because inputs arrive from **untrusted callers**. A request:

```http
POST /v1/documents HTTP/1.1
Host: api.shop.example
Authorization: Bearer <access-token>
Content-Type: multipart/form-data; boundary=----example
Content-Length: 125829120

<multipart body with a 120 MiB document>
```

puts pressure on networks, request buffers, multipart parsers, temp disks, antivirus scanners, databases, and storage. Avoid "reading the whole body into a byte array before saving" when files are large or concurrency is high.

### 16.1. Two Common Patterns

| Pattern | Flow | Pros | Trade-offs |
| --- | --- | --- | --- |
| **Upload through application** | Client → API → storage. | API directly checks auth, metadata, scans, and transforms. | Server relays all bytes; internal egress and RAM/CPU grow if buffered. |
| **Direct-to-object-storage** | Client gets permission from API, then uploads directly to storage. | Removes byte relay from app; leverages storage multipart/resume. | Needs URL-signing policies, key hygiene, file validation, completion callbacks, cleanup. |

Direct upload does not mean skipping security checks. The API still controls **who may upload**, allowed types, size/quotas, object keys, expiry, and verifies **a valid object actually exists** before publishing it to other consumers.

### 16.2. Illustrative Direct Upload Flow

```mermaid
sequenceDiagram
    participant C as Client
    participant A as API
    participant S as Object Storage
    participant W as Scanner/Worker
    C->>A: POST /upload-sessions (metadata, size)
    A-->>C: Upload session + scoped authorization
    C->>S: Upload bytes/parts per policy
    S-->>C: ETag/part receipts
    C->>A: POST /upload-sessions/{id}/complete
    A->>S: Verify object size, identity, integrity
    A->>W: Scan/validate format
    W-->>A: Approved or rejected
    A-->>C: Result status per contract
```

Never publish an object publicly merely because storage returned 2xx on upload. Files may require true MIME sniffing, malware scanning, archive inspection, tenant authorization, metadata checks, and post-decompression size limits. When scanning asynchronously, use states like `uploaded`, `scanning`, `ready`, `rejected` instead of assuming "upload finished = ready to use."

### 16.3. `multipart/form-data` Differs from Object-Storage Multipart Upload

`multipart/form-data` is an **HTTP request media type** carrying form fields and file parts. Object-storage "multipart upload" is a **session protocol splitting a file into independent parts** with part IDs, receipts, and complete/abort calls. Both involve multiple parts yet **share neither semantics nor limits**.

## 17. Resumable Uploads: Sessions, Offsets, Checksums, and Final Commit

If an 8 GiB upload over mobile drops at 95%, retrying from byte 0 is wasteful. **Resumable upload** continues from what the server durably committed.

An illustrative application protocol (custom-defined, **claiming no compliance with tus or any specific upload standard**):

### 17.1. Creating an Upload Session

```http
POST /v1/uploads HTTP/1.1
Authorization: Bearer <access-token>
Idempotency-Key: upload-invoice-batch-20261127
Content-Type: application/json

{
  "filename": "invoices-2026-11.csv",
  "mediaType": "text/csv",
  "totalBytes": 16777216
}
```

```http
HTTP/1.1 201 Created
Location: /v1/uploads/UP-77
Content-Type: application/json

{
  "id": "UP-77",
  "status": "receiving",
  "committedOffset": 0,
  "maxPartBytes": 4194304,
  "expiresAt": "2026-11-28T09:00:00Z"
}
```

`201` confirms **the upload session resource** was created, not that the final file exists. `committedOffset` reports bytes durably persisted per contract; never treat bytes the client **sent** as guaranteed received by the server.

### 17.2. Sending a Part by Offset

Example contract accepting raw binary via `PATCH` at a known offset:

```http
PATCH /v1/uploads/UP-77 HTTP/1.1
Authorization: Bearer <access-token>
Content-Type: application/offset+octet-stream
Upload-Offset: 0
Content-Length: 4194304

<4 MiB binary bytes>
```

```http
HTTP/1.1 204 No Content
Upload-Offset: 4194304
```

**`Upload-Offset`, media type `application/offset+octet-stream`, and behavior here are choices of this illustrative protocol**; real APIs must publish complete rules. Though conceptually similar to resumable protocols like tus, **this does not claim tus compatibility** (tus includes version negotiation and other rules).

The server must verify:

1. Caller has permission on `UP-77` and the session has not expired or completed.
2. Offset equals current **committed offset**; disallow overlaps or byte gaps unless explicitly supported.
3. Part size stays within bounds, and total bytes stay within `totalBytes` and quota.
4. Chunks include checksums/receipts per contract when integrity checks are required.
5. Offset commits atomically only after bytes are durably persisted.
6. Retries of the same part after timeouts are handled **idempotently or return the expected offset clearly**, never duplicating bytes.

### 17.3. Querying State After Connection Loss

```http
GET /v1/uploads/UP-77 HTTP/1.1
Authorization: Bearer <access-token>
Accept: application/json
```

```json
{
  "id": "UP-77",
  "status": "receiving",
  "committedOffset": 4194304,
  "totalBytes": 16777216
}
```

After a timeout, the client should **ask the server how far it committed**, then resume from the confirmed offset—never rely solely on what the client thinks it sent. If multiple upload workers write to one session, serialize writes or use a parallel-part protocol with part IDs/ETags.

### 17.4. Finalizing the Upload Is a Separate Transition

```http
POST /v1/uploads/UP-77/completion HTTP/1.1
Authorization: Bearer <access-token>
Idempotency-Key: complete-UP-77
```

Only once the server verifies all parts, byte counts, integrity, and security checks does it mark `completed` or enter `scanning`/`processing`. Slow scans can return `202 Accepted` with an operation monitor. Calling completion twice must not create duplicate resources or duplicate releases.

### 17.5. Do Not Treat GET's `Content-Range` as an Upload Protocol

`Range`/`Content-Range` in HTTP primarily govern **partial retrieval**. Slapping `Content-Range` onto `PUT` and hoping servers "just know" to append parts **is not a standard HTTP resumable upload protocol**. Choose an explicit partial upload protocol (e.g., a specific PATCH API, compliant tus, object-storage multipart APIs, or part resources) and document offsets, checksums, finalization, retries, and concurrency.

## 18. Integrity Checks: Checksums, Digests, and Signatures

Matching file size does not prove content is intact. Files can suffer disk corruption, wrong uploads, missing parts, or misordered assembly.

| Tool | What It Can Guarantee | What It Does Not Guarantee |
| --- | --- | --- |
| **Byte checksum/digest (SHA-256, ...)** | Detects data alteration against a trusted expected value. | Whether caller is authorized, source is honest, or payload is benign. |
| **Per-part checksum** | Detects a corrupted part to retry that slice. | Part ordering/completeness or whole-file integrity without a manifest. |
| **Whole-object digest** | Verifies final assembled file. | Business validity of the file's contents. |
| **TLS** | Protects the transport channel per trust configuration. | Prevents malicious content sent by an authenticated caller. |
| **Digital signature / HMAC** | Authenticates origin/integrity per keys and protocol. | That the file is safe to parse or permitted to publish. |
| **ETag** | HTTP validator of the selected representation. | Not necessarily SHA-256 or a file digest. |

**RFC 9530 — Digest Fields** defines HTTP fields for content/representation digests. When used, strictly follow field semantics and content-coding order (which bytes are hashed), instead of inventing `X-SHA256` and calling it standard.

### 18.1. Digests Must Specify Scope and Byte Definition

An upload may be gzipped before transmission. A digest over **compressed bytes** differs from a digest over the **decompressed file**. The contract must specify whether digests cover content-coded bytes or post-decoding business bytes; otherwise client and server can both run SHA-256 correctly yet compare different byte streams.

### 18.2. Never Treat Client Checksums as Proof of Honesty

An attacker can upload a malicious file **with its exact matching SHA-256 checksum**. Checksums detect transmission errors; authentication, authorization, malware scanning, parser hardening, and file-type policies must still run independently.

## 19. Compressed Requests: `Content-Encoding` on Uploads and Post-Decompression Bounds

Compression does not apply solely to responses. Clients can upload gzipped JSON request bodies if supported:

```http
POST /v1/imports HTTP/1.1
Host: api.shop.example
Authorization: Bearer <access-token>
Content-Type: application/json
Content-Encoding: gzip
Content-Length: 250000

<250000 gzip-coded bytes representing JSON>
```

The server decodes `Content-Encoding` and then parses JSON per `Content-Type`. **Never accept arbitrary request codings automatically** merely because a decompression library exists; providers may restrict to gzip/identity, ban stacked codings, and enforce separate quotas.

### 19.1. Errors When Request Content Coding Is Unsupported

If a client sends an unsupported coding, `415 Unsupported Media Type` fits; HTTP semantics permit the response to list accepted request content codings via `Accept-Encoding` in relevant contexts. Do not confuse this with `406 Not Acceptable`, which applies to **response** representation negotiation.

### 19.2. Compressed Size and Decompressed Size

Enforce **at least two bounds**:

```text
maxEncodedBytes       = e.g., 8 MiB
maxDecodedBytes       = e.g., 32 MiB
maxExpansionRatio     = value chosen by threat model
maxDecompressionTime  = deadline/cost budget
```

These values are illustrative, **not universal standards**. If a 4 MiB compressed body expands to 500 MiB, abort before the parser allocates huge memory. If syntactically valid JSON holds an enormous array, enforce **schema/semantic bounds**: record count, nesting depth, field count, string length, and work cost.

### 19.3. `Content-Length` Is Not Always Present

In HTTP/1.1, streaming requests may use `Transfer-Encoding: chunked`; HTTP/2/3 use protocol framing. Checking `Content-Length` alone **cannot stop oversized requests**. Servers must count actual bytes during receipt, decompression, and parsing.

Reject conflicting proxy framing headers (such as mismatched `Content-Length` and `Transfer-Encoding`) to prevent **request smuggling**. Gateways and origins must parse consistently and reject ambiguous messages.

## 20. `100 Continue`, `413`, and Early Upload Rejection

When planning to send a large body, a client can use HTTP/1.1 `Expect: 100-continue`:

```http
POST /v1/imports HTTP/1.1
Host: api.shop.example
Authorization: Bearer <access-token>
Content-Type: application/octet-stream
Content-Length: 104857600
Expect: 100-continue
```

The server may send an **interim** response:

```http
HTTP/1.1 100 Continue
```

after which the client sends the body. Alternatively, the server can send a final rejection **before receiving the body** if size, quota, or auth already fails:

```http
HTTP/1.1 413 Content Too Large
Content-Type: application/problem+json

{
  "type": "https://api.shop.example/problems/content-too-large",
  "title": "Request content exceeds limit",
  "status": 413,
  "code": "REQUEST_BODY_TOO_LARGE"
}
```

`100 Continue` **does not guarantee the subsequent body will succeed**; the server can still reject invalid actual content. Proxies, gateways, and HTTP clients vary in how they handle the handshake; test on your real stack.

### 20.1. `413` Is Not `429`

| Error | Appropriate Client Adjustment |
| --- | --- |
| `413 Content Too Large` (fixed limit) | Shrink payload, split file, or use a supported upload protocol; verbatim retries usually fail. |
| `429 Too Many Requests` | Slow request rate / wait per `Retry-After` and retry budget. |
| `503 Service Unavailable` | Temporary overload/maintenance; use backoff and reconcile upload/operation state. |
| `415 Unsupported Media Type` | Switch to a media type / content coding the server accepts. |
| `422 Unprocessable Content` per API | Fix business validation after parsing. |

Do not automatically attach `Retry-After` to `413` for a hard 2 MiB limit when a 100 MiB file will **never become valid** a few seconds later. RFC 9110 notes `Retry-After` on `413` for temporary constraints; document policy accurately.

### 20.2. Failures After Receiving Part of a Body

If a streaming upload aborts for exceeding `maxDecodedBytes`, the server may have written part of a temp file. Run cleanup, quota accounting, and rollback/finalization policies; **never mark the upload session completed** or expose unscanned files. Clients must rely on **durably committed** state, not merely bytes sent.

## 21. Resource Limits: Stop One Request from Exhausting the System

Heavy-load systems need layered protections:

```mermaid
flowchart TD
    C["Caller"] --> G["Gateway: auth/size/rate limits"]
    G --> A["App admission: tenant quota/concurrency"]
    A --> P["Parser: decoded bytes, records, depth"]
    P --> W["Worker: CPU/memory/time budget"]
    W --> DB["DB: row/cost/timeout bounds"]
    W --> S["Storage: upload/download bandwidth"]
    G -->|Reject| E1["413/429/431 or policy error"]
    A -->|No capacity| E2["429/503"]
    P -->|Over limit| E3["413/400/422 by cause"]
```

| Resource | Useful Limits | What to Measure |
| --- | --- | --- |
| **Request body bytes** | Encoded/decoded limits, upload session caps. | Received/decoded bytes, 413s, CPU. |
| **Response bytes** | Pagination `limit`, field allowlists, export jobs. | Bytes per response, egress, CDN hits. |
| **Record count/cost** | Max rows/page, query depth, export quotas. | DB reads, p95/p99 queries, timeouts. |
| **Compression/decompression CPU** | Codec levels, size thresholds, concurrency semaphores. | CPU seconds/MiB, request queues. |
| **RAM** | Stream buffers, max line/file sizes, concurrent streams. | RSS, heap, GC, OOMs. |
| **Disk/temp storage** | Temp-file quotas, TTL cleanup, part caps. | Orphaned uploads, disk pressure. |
| **Network** | Per-tenant bandwidth/calls, rate shaping. | Egress/inbound bytes, retries. |
| **Connection time** | Read/write/idle deadlines and backpressure. | Active streams, slow consumers. |
| **External systems** | Object-store calls, DB pools, worker concurrency. | Retries, saturation, 503s. |

### 21.1. Distinguish Fairness from Overload

If tenant A exceeds its personal budget, `429` fits. If the entire system is temporarily overloaded while a caller is within quota, `503` reflects reality better. Never conflate the two causes and misdirect clients' retry or quota-increase actions.

### 21.2. Slow Readers / Slow Senders

A client reading responses very slowly holds connections, file descriptors, and buffers open. A client trickling upload bytes ties up resources too. Enforce **minimum read rates or idle timeouts appropriate to infrastructure**, connection concurrency budgets, and cancellation when consumers vanish. Avoid overly aggressive timeouts that unfairly drop legitimate slow-network users; benchmark with fairness in mind.

### 21.3. Adaptive Protection

When compression CPU queues build up, an API can lower compression levels on eligible responses, temporarily bypass compression on some media types, cap concurrent streams, or shed load with `503` to protect SLAs. However, never unexpectedly emit a content coding the client forbade or mutate bytes inside an active byte-range resume stream.

## 22. When Is Pagination Better Than Streaming, and Vice Versa?

Streaming is a tool, not an excuse to expose an unbounded collection.

### 22.1. UI Lists

```http
GET /v1/orders?limit=50&cursor=<opaque-cursor> HTTP/1.1
Accept: application/json
Accept-Encoding: gzip
```

Pagination/cursors usually win here:

- Users only need immediate items.
- Connections stay short and single pages retry cleanly.
- Non-sensitive pages can be cached per policy.
- Clients avoid downloading the whole dataset just to show 50 records.

### 22.2. ETL Scanning Many Records

NDJSON streaming or file exports work better when clients truly need the full set. Yet define:

- **Snapshot consistency**: data as of one instant or live-mutating?
- **Dedup/checkpoints**: if the stream breaks at record 5 million, where to resume?
- **Ordering**: is record order deterministic?
- **Authorization**: does every row/field obey tenant and scope?
- **Completion**: how does the consumer verify all records arrived?

When most clients sync incrementally, a **delta API with cursors/checkpoints** outperforms repeated full-snapshot exports. Sending less data beats maximizing compression on unneeded bulk.

## 23. Large Data Transfers and Async Operations

An export file can take minutes to build. Instead of holding a long-lived `GET` open, the API can use:

```http
POST /v1/exports HTTP/1.1
Authorization: Bearer <access-token>
Content-Type: application/json
Idempotency-Key: export-orders-20261127

{"resource":"orders","format":"ndjson","snapshot":"2026-11-27"}
```

```http
HTTP/1.1 202 Accepted
Location: /v1/operations/OP-58
Content-Type: application/json

{"id":"OP-58","status":"queued"}
```

Clients poll the operation monitor or receive an authenticated webhook; once `succeeded`, they download via an authenticated endpoint/object store supporting Range/ETag. A pipeline might run:

```text
POST export -> queued -> running
    -> snapshot + streaming write to object storage
    -> verify integrity/size/manifest
    -> succeeded + versioned download URL
GET download with Range/If-Range
```

**`202` only commits to accepting the job, not that the file exists.** Clients timing out on POST must reuse the same idempotency key/scope to avoid duplicate exports. If an export fails, the operation monitor reports failed state/error; `HTTP 200` on GETting a `failed` status does not mean the export succeeded.

### 23.1. Do Not Stuff Files into Webhooks

A webhook should deliver operation ID, type, status, `statusVersion`, and an authorized URI for fetching results. Pushing a 2 GiB file inside a webhook explodes retries/callbacks and forces receivers to verify signatures, buffer, and handle huge bodies needlessly.

### 23.2. Retention Is Part of the Contract

When download URLs expire or files purge past TTL, clients need to know how long downloads remain available; an export's `succeeded` status does not flip to `failed` simply because the file expired days later. Operation monitors, idempotency records, and result files may have separate TTLs—document all of them.

## 24. Protecting Connections and Data on Mid-Stream Disconnects

With large responses, network failures happen **after the server already sent `200`/`206` and many MB**. HTTP status cannot change retroactively.

### 24.1. A Dropped Connection Does Not Prove the Business Operation Failed

| Case | What the Client Knows | Recovery Path |
| --- | --- | --- |
| `200` file download cut | Partial bytes arrived; file incomplete. | `Range` + `If-Range` with same variant/version if supported. |
| `206` file download cut | Partial slice of requested range arrived. | Check byte count/checksum; request remaining offset. |
| NDJSON stream cut | Some complete records may already be parsed. | Reconcile checkpoints/dedup; never assume full success. |
| Upload `PATCH` lost response | Committed offset uncertain. | Query upload session `GET`/`HEAD` per contract, then continue. |
| Export `POST` lost response | Creation of operation uncertain. | Retry with same idempotency key or look up operation. |
| Webhook callback timeout | Provider unsure if receiver processed it. | Retry with stable event ID; receiver deduplicates. |

### 24.2. Verifying Completeness

Strategies depending on purpose:

- File manifest containing object version, size, and SHA-256 (trusted expected value).
- Checking `Content-Range` and total byte counts on ranged downloads.
- NDJSON end markers, record counts, or defined checkpoint tokens.
- Per-batch page cursors, sequence numbers, and dedup keys.
- Marking the operation `succeeded` only after file/manifest commit.
- Audits/reconciliation catching missing or extra records after network faults.

**Byte counts alone are insufficient for financial transactions** if contents could be wrong or drawn from mixed snapshots. Match integrity and business checks to risk.

### 24.3. Cancellation and Cleanup

When a client cancels a download, the server must close DB cursors/object streams and release workers/connections. When an upload aborts, clean up temp parts, locks, and held quotas. For async export jobs, stopping the file download **does not cancel** the generation job; job cancellation needs its own endpoint and state.

## 25. Client Example: Chunked Upload and Recovery After Timeout

Clients should trust the **committed offset published by the server**, not just bytes sent locally. Illustrative JavaScript example using Fetch and `Blob.slice` for the **custom protocol described in Section 17**:

```javascript
async function getUploadState(sessionUrl, token, signal) {
  const response = await fetch(sessionUrl, {
    method: "GET",
    headers: {
      Authorization: "Bearer " + token,
      Accept: "application/json"
    },
    cache: "no-store",
    redirect: "error",
    signal
  });
  if (!response.ok) {
    throw new Error("Cannot query upload: HTTP " + response.status);
  }
  return response.json();
}

async function uploadParts(file, sessionUrl, token, signal) {
  let retryCount = 0;
  const maxRetryCount = 6;

  for (;;) {
    if (signal?.aborted) throw new Error("Upload stopped by caller");

    // Fetch authoritative committed state each loop iteration.
    const state = await getUploadState(sessionUrl, token, signal);
    if (state.status !== "receiving") {
      throw new Error("Upload session is not receiving");
    }
    const offset = state.committedOffset;
    const total = state.totalBytes;
    const maxPart = state.maxPartBytes;
    if (!Number.isSafeInteger(offset) ||
        !Number.isSafeInteger(total) ||
        !Number.isSafeInteger(maxPart) ||
        offset < 0 || total !== file.size ||
        maxPart <= 0 || offset > total) {
      throw new Error("Invalid upload session state");
    }
    if (offset === total) return state; // Bytes uploaded, completion still needed.

    const end = Math.min(offset + maxPart, total);
    const bytes = file.slice(offset, end);

    try {
      const response = await fetch(sessionUrl, {
        method: "PATCH",
        headers: {
          Authorization: "Bearer " + token,
          "Content-Type": "application/offset+octet-stream",
          "Upload-Offset": String(offset)
        },
        body: bytes,
        redirect: "error",
        signal
      });

      if (response.status === 204) {
        const nextHeader = response.headers.get("Upload-Offset");
        const next = nextHeader === null ? NaN : Number(nextHeader);
        if (!Number.isSafeInteger(next) || next !== end) {
          const error = new Error("Unexpected committed offset in response");
          error.nonRetryable = true;
          throw error;
        }
        retryCount = 0;
        continue;
      }

      if (response.status === 409) {
        // Server may have committed part previously; re-query state.
        retryCount++;
      } else if (response.status === 429 || response.status === 503) {
        retryCount++;
        // Production: parse Retry-After, backoff with jitter, and retry budget.
      } else {
        const error = new Error("Upload rejected: HTTP " + response.status);
        error.nonRetryable = true;
        throw error;
      }
    } catch (err) {
      if (signal?.aborted || err?.nonRetryable) throw err;
      retryCount++;
      // Timeout/network errors can occur AFTER the part committed.
      // Never blindly advance offset or loop forever with stale offset.
    }

    if (retryCount > maxRetryCount) {
      throw new Error("Upload retry budget exhausted");
    }
    const jitterDelay = Math.floor(Math.random() * 1000);
    await new Promise((resolve) => setTimeout(resolve, 500 + jitterDelay));
  }
}
```

### 25.1. Important Limitations of This Example

- `sessionUrl` must come from a **trusted API origin**; never send access tokens to untrusted URLs or cross-origin redirects.
- The snippet lacks **overall deadlines, per-attempt timeouts, and a `Retry-After` parser**, which must be added before production.
- Browsers manage headers like `Content-Length` automatically; do not force forbidden headers in browser Fetch.
- `Blob.slice(start,end)` returns the half-open interval **[start,end)**, so part size is `end - start`, unlike inclusive HTTP `Range` bounds.
- `committedOffset===totalBytes` only means **all bytes arrived**; completion, scanning, checksums, and policies still run.
- For parallel part uploads, a single `committedOffset` is insufficient; use part IDs/receipts/manifests and merge rules.
- Avoid holding sensitive data in browser memory longer than necessary; clean up state and store upload session metadata per policy.

### 25.2. Re-Uploading a Committed Part Must Not Double Bytes

Inside the server transaction, verify expected offset with locks or conditional updates. When receiving an old offset from a client retry, return conflict with the current position or recognize a replay via part digest/ID. **Never blindly append twice** just because a second PATCH arrived.

## 26. OpenAPI 3.1: Documenting Streaming, Upload Sessions, and Byte Ranges

OpenAPI describes the **request/response contract**, while compression negotiation, streaming/backpressure, and resumable semantics require narrative documentation and runtime tests. Abbreviated example:

```yaml
openapi: 3.1.0
info:
  title: Large Data Integration API
  version: 1.0.0
servers:
  - url: https://api.shop.example/v1
components:
  securitySchemes:
    bearerAuth:
      type: http
      scheme: bearer
  schemas:
    UploadInit:
      type: object
      additionalProperties: false
      required: [filename, mediaType, totalBytes]
      properties:
        filename:
          type: string
          maxLength: 255
        mediaType:
          type: string
        totalBytes:
          type: integer
          minimum: 1
          maximum: 10737418240
    UploadSession:
      type: object
      required: [id, status, committedOffset, totalBytes, maxPartBytes]
      properties:
        id:
          type: string
        status:
          type: string
          enum: [receiving, scanning, ready, rejected, expired]
        committedOffset:
          type: integer
          minimum: 0
        totalBytes:
          type: integer
          minimum: 1
        maxPartBytes:
          type: integer
          minimum: 1
        expiresAt:
          type: string
          format: date-time
    Problem:
      type: object
      properties:
        type:
          type: string
          format: uri-reference
        title:
          type: string
        status:
          type: integer
        detail:
          type: string
        code:
          type: string
paths:
  /orders/stream:
    get:
      summary: Stream authorized orders as NDJSON
      description: >
        application/x-ndjson is a convention in this API.
        Each line holds one JSON object separated by LF.
        gzip may be applied when accepted via Accept-Encoding.
        Responses may terminate mid-stream; consumers need checkpoints,
        max line/byte bounds, and explicit completeness rules.
      security:
        - bearerAuth: []
      responses:
        "200":
          description: >
            NDJSON stream; bytes may arrive incrementally.
            Content-Encoding (if used) and Vary follow HTTP
            content negotiation policy.
          content:
            application/x-ndjson:
              example: '{"id":"ORD-1","status":"paid"}'
        "429":
          description: Rate limit exceeded
        "503":
          description: Service temporarily unavailable
  /uploads:
    post:
      summary: Create a resumable upload session
      security:
        - bearerAuth: []
      parameters:
        - name: Idempotency-Key
          in: header
          required: true
          schema:
            type: string
      requestBody:
        required: true
        content:
          application/json:
            schema:
              $ref: "#/components/schemas/UploadInit"
      responses:
        "201":
          description: Session created, full file not yet received
          headers:
            Location:
              schema:
                type: string
          content:
            application/json:
              schema:
                $ref: "#/components/schemas/UploadSession"
        "409":
          description: Idempotency-Key reused with different payload
  /uploads/{uploadId}:
    parameters:
      - name: uploadId
        in: path
        required: true
        schema:
          type: string
    get:
      summary: Read committed offset/status of upload session
      security:
        - bearerAuth: []
      responses:
        "200":
          description: Authoritative session state
          content:
            application/json:
              schema:
                $ref: "#/components/schemas/UploadSession"
        "404":
          description: Session not found or outside permission scope
    patch:
      summary: Write a byte chunk at current offset
      description: >
        Custom API protocol, not claiming tus compliance.
        Upload-Offset must match current committedOffset.
        Part writes are atomic and must not duplicate on retry.
        Content-Length is the byte size of the uploaded part.
      security:
        - bearerAuth: []
      parameters:
        - name: Upload-Offset
          in: header
          required: true
          schema:
            type: integer
            minimum: 0
      requestBody:
        required: true
        content:
          application/offset+octet-stream:
            schema:
              type: string
              format: binary
      responses:
        "204":
          description: Part committed; returns next offset
          headers:
            Upload-Offset:
              schema:
                type: integer
                minimum: 0
        "409":
          description: Offset mismatch or conflicting session state
        "413":
          description: Part or total bytes exceed limits
        "415":
          description: Unsupported Content-Type or coding
  /uploads/{uploadId}/completion:
    post:
      summary: Finalize and validate uploaded file
      security:
        - bearerAuth: []
      parameters:
        - name: uploadId
          in: path
          required: true
          schema:
            type: string
      responses:
        "202":
          description: Async verification/scan accepted
        "409":
          description: Missing parts, bad checksum, or invalid state
  /reports/{reportId}/download:
    get:
      summary: Download authorized report file
      description: >
        Supports HTTP byte ranges on a stable identity representation.
        Clients use If-Range with a strong ETag to resume and never splice
        bytes across differing versions or content codings.
      security:
        - bearerAuth: []
      parameters:
        - name: reportId
          in: path
          required: true
          schema:
            type: string
        - name: Range
          in: header
          schema:
            type: string
          description: Example bytes=0-1048575
        - name: If-Range
          in: header
          schema:
            type: string
          description: Strong ETag of the identity representation
      responses:
        "200":
          description: Full representation, including when Range is ignored
          headers:
            ETag:
              schema:
                type: string
            Accept-Ranges:
              schema:
                type: string
          content:
            application/octet-stream:
              schema:
                type: string
                format: binary
        "206":
          description: Byte range of the selected representation
          headers:
            Content-Range:
              schema:
                type: string
            ETag:
              schema:
                type: string
          content:
            application/octet-stream:
              schema:
                type: string
                format: binary
        "416":
          description: Range not satisfiable
        "404":
          description: Not found or not disclosed
```

### 26.1. What OpenAPI Does Not Enforce by Itself

OpenAPI does not ensure `Content-Encoding: gzip` matches real wire bytes, implement streaming backpressure, stop archive bombs, check strong ETags on resume, persist upload offsets atomically, run virus/tenant checks, or make `PATCH` "automatically resumable." These guarantees must be **implemented in runtime/storage**, detailed in the contract, and tested through real gateways/CDNs.

### 26.2. What Operational Docs Must Specify

- Supported media types and content codings (both response and request) per endpoint.
- Size caps for encoded/decoded payloads, parts, and full uploads.
- `Range`/`If-Range` semantics, strong validators, and `200` fallback when Range is ignored.
- How clients detect stream completion, partial failure, and resume checkpoints.
- Quotas/concurrency, timeouts, status/error codes, and `Retry-After` where applicable.
- Snapshot consistency, sensitive data handling, caching, retention, and checksums.
- Whether numeric bounds are strict contractual guarantees or tunable defaults.

## 27. Measuring Performance and Cost with Controlled Experiments

Never evaluate compression by **compressed size ratio alone**. Build a test suite reflecting real workloads.

### 27.1. A Benchmark Matrix

| Dataset | Size / Characteristics | Comparisons |
| --- | --- | --- |
| Small JSON | 0.5–2 KiB, frequent responses | identity vs. gzip; latency/CPU overhead. |
| Medium JSON | 20–200 KiB, many repeated fields | gzip/br/zstd at sensible levels. |
| Large JSON | 5–50 MiB, compressible text | buffered vs. streaming; RAM/TTFB. |
| NDJSON | Many records, slow network | stream + identity/gzip; flushing and throughput. |
| CSV export | 100 MiB–several GiB | precompressed file, object storage, resumable download. |
| JPEG/ZIP/MP4 | Already-compressed files | identity vs. redundant double compression. |
| Gzip request | Small payloads and high-expansion payloads | Decode CPU, 413 limits, and bomb protection. |
| Range download | Identity file with ETag | Resume cost, 206, bytes downloaded, integrity. |

### 27.2. Measure Across Networks and Client Profiles

A benchmark between two localhost processes does not represent mobile networks with high RTT, packet loss, and low bandwidth. Simulate or measure across:

- Low / medium / high bandwidth.
- High RTT and connection drops.
- CPU-constrained or battery-limited mobile clients.
- High concurrent requests/connections.
- With and without CDN cache hits.
- Origin vs. edge compression, warm vs. cold caches.

### 27.3. Metrics to Collect

```text
bytes_before_encoding
bytes_transmitted
compression_ratio
compression_cpu_ms / decompression_cpu_ms
peak_rss_mb / stream_buffer_bytes
ttfb_ms / completion_ms / p95_ms / p99_ms
requests_per_second / active_streams
cache_hit_ratio / 206_ratio / resumed_bytes_saved
413_count / 429_count / 503_count
upload_resume_count / checksum_failures
download_abort_rate / partial_result_rate
```

Tag metrics by **media type, endpoint group, codec, size bucket, and policy**, avoiding unbounded labels like raw user IDs, tokens, emails, or filenames.

### 27.4. An End-to-End Optimization Example

Team A compresses a 200 MiB JSON file down to 40 MiB, cutting bandwidth substantially. Team B notices users only need 2% of the fields and only daily changes; using projection + delta sync, each sync fetches only 3 MiB of uncompressed JSON—and compresses it afterward.

**Cutting the amount of data needing transfer usually delivers far greater gains** than squeezing maximum compression ratios out of unnecessary bloat. Never let compression distract from pagination, caching, query design, and delta sync.

## 28. Test Matrix for Compression, Large Transfers, and Resource Protection

| Area | Case | Expectation |
| --- | --- | --- |
| Compression negotiation | `Accept-Encoding: gzip` | Server picks only accepted coding and emits accurate `Content-Encoding`. |
| Quality values | `gzip;q=0, br;q=1` | Forbidden gzip never sent; parser does not rely on naive substring search. |
| Identity negotiation | Client rejects identity and all available codecs | Server follows HTTP negotiation rather than emitting unreadable coding. |
| Already compressed | JPEG/ZIP/MP4 | Avoids wasteful recompression or bloat. |
| `Content-Length` | Gzip body with `Content-Length` | Matches actual encoded bytes. |
| Streaming compression | NDJSON + gzip | Flushes/proxies do not violate SLOs or break framing. |
| Cache variation | gzip vs. identity on same URI | `Vary: Accept-Encoding`, never serves mismatched variant. |
| Strong ETag | Two encoded variants with different bytes | Never share an invalid strong validator. |
| Conditional request | `If-None-Match` matching variant | `304` semantics intact, zero cross-permission leaks. |
| Private cache | Profile GET with `Authorization` | Never shared-cached across users/tenants. |
| NDJSON parsing | Multi-byte UTF-8 split across chunks | Incremental decoder handles split bytes without corruption. |
| Max line | Huge single NDJSON record | Parser aborts at limit without OOM. |
| Backpressure | Very slow-reading client | Buffers stay bounded; FDs/DB cursors freed on disconnect. |
| Stream interruption | Mid-file/mid-record disconnect | Client never flags incomplete transfer as full success. |
| Byte range | `Range: bytes=0-1048575` | Accurate `206` + `Content-Range`/`Content-Length` on identity representation. |
| Range ignored | Server returns full response | Client handles `200`, never appends onto partial file. |
| Unsatisfiable range | Offset past EOF | `416` and metadata, no infinite retries. |
| `If-Range` mismatch | ETag changed | Server sends full new representation per contract; client avoids splicing versions. |
| Range + coding | gzip/identity variants | Consistent byte coordinate space, no file corruption. |
| Multi-range abuse | Thousands of tiny ranges | Bounded work and policy rejection. |
| Upload happy path | Sequential parts up to `totalBytes` | `committedOffset` advances accurately; completion/scan verifies file. |
| Upload retry | `PATCH` part committed, response lost | No double append; `GET` offset returns authoritative state. |
| Upload concurrency | Two clients/threads write same session | No overlapping offsets; CAS/locks/part IDs hold. |
| Upload expiry | Session TTL expires, orphaned parts | Safely rejected, cleaned up, quota freed. |
| Upload checksum | Corrupted or mis-assembled part/file | Rejected cleanly with structured error, never published. |
| Request compression | `Content-Encoding: gzip` | Decompressed properly before parse; unsupported codings rejected. |
| Decompression bomb | Small encoded, huge decoded body | Stopped by decoded byte/CPU caps with safe error. |
| `100 Continue` | Large upload with `Expect` | Server/intermediaries handle interim and final responses cleanly. |
| Size error | 100 MiB file on 2 MiB endpoint | `413`, never auto-retried verbatim. |
| Proxy framing | Ambiguous `Content-Length`/`Transfer-Encoding` | Rejected to block request smuggling/desync. |
| Rate/overload | Tenant over quota or service saturated | Accurate `429`/`503`, client backs off. |
| Auth & privacy | Tenant B guesses tenant A's file ID | Zero bytes/metadata leaked, including on `206`/`304`. |
| Signed URL | Expired TTL or wrong scope | Unauthorized download/upload blocked. |
| Compression side channel | Secret + attacker-controlled reflection | Protected per policy; secrets not inferable via response size. |
| Content scanner | Upload done but scan pending | Never exposed as `ready` before policy checks finish. |
| Browser/runtime | Fetch auto-decodes gzip | No double decompression; client reads expected media type. |

### 28.1. Testing Over Real Network Paths

Middleware and proxies can buffer, recompress, alter `Content-Length`, strip `Vary`, or disable `Range`. Unit-testing a serializer function is insufficient; test across TLS termination, API gateways, CDNs, and actual client runtimes. For uploads/resumes, explicitly test **dropping the network right after server commit but before the ACK**—that is where duplicate-byte bugs hide.

### 28.2. Controlled Stress Testing

Never blast unthrottled decompression bombs or real tenant accounts in production. Use synthetic data, traffic budgets, time bounds, and kill switches; monitor RAM/disk/CPU and isolate other users.

## 29. Case Study: Large Export Timing Out, Double-Compressing, and Corrupting Resumes

### 29.1. Context

A B2B partner exports 2 GiB of orders nightly. Current API:

```http
GET /v1/orders/export?all=true HTTP/1.1
Authorization: Bearer <access-token>
Accept-Encoding: gzip
```

The server loads all rows into RAM, serializes JSON, and gzips it. The gateway also enables compression; on large responses, memory spikes and transfers crawl. Clients time out at minute 8 and restart from scratch. A quick patch turns on `Range`, yet the server slices ranges on **identity JSON** and then compresses the slice while the client thinks it is stitching bytes of a **gzip representation**.

### 29.2. Design Flaws

1. **No data minimization:** exporting every field when consumers need only a few columns.
2. **Buffering the whole dataset:** O(size) RAM risks OOM.
3. **No snapshot model:** data mutates between retries, producing inconsistent files.
4. **Conflicting multi-layer compression:** gateway and origin clash over encodings/headers, risking double compression or mismatched metadata.
5. **Broken resume contract:** Range mixes coordinate spaces and lacks a consistent selected representation and strong ETag.
6. **Missing operation ID:** timeouts leave clients unsure whether the export started.
7. **No quotas/retention:** each retry spawns another heavy export, piling up files.
8. **Privacy/caching:** tenant-scoped responses pass through a CDN whose cache key ignores caller scope.

### 29.3. Redesign

**Step 1 — Trim data.** Keep only needed fields and records; offer delta sync or cursors if full snapshots aren't truly required.

**Step 2 — Decouple file generation.** `POST /exports` with an idempotency key returns `202` and an operation ID after durable admission. Workers stream via bounded DB cursors with backpressure.

**Step 3 — Persist a durable artifact.** Write the file to object storage with snapshot metadata, content type, size, and digest/strong validator matching the representation. Mark `succeeded` only once ready per contract.

**Step 4 — Pick encoding deliberately.** Store an identity CSV/NDJSON artifact for straightforward byte-range resumes, or store **one versioned compressed file** so clients resume encoded bytes of that exact artifact. Never swap codings mid-resume.

**Step 5 — Secure downloads.** Issue authorized/TTL-bounded URIs; use `GET` with `Range`/`If-Range` handling `206`/`200`/`416`. Block shared caching of private data unless properly partitioned.

**Step 6 — Recovery and observability.** Clients persist operation IDs, file versions, byte offsets, and checksums. On disconnect, query authoritative state or resume with strong ETags instead of creating new jobs. Measure CPU, bytes, RAM, TTFB, completion, retries, and checksum failures.

### 29.4. Two Artifact Options

| Strategy | Benefits | Risks/Costs |
| --- | --- | --- |
| **Identity file + Range** | Simple byte offsets, easy checks; flexible content coding when not resuming. | More wire bytes if uncompressed. |
| **Versioned compressed file + Range on encoded bytes** | Fewer wire and storage bytes; resumable compressed artifact. | Client must understand it is appending **encoded bytes** and decompress afterward; metadata/ETag/caching trickier. |

Neither fits every integration. Nightly transfers over slow links often favor versioned compressed files; random record access or coding-limited clients favor identity or indexed formats.

### 29.5. What Proves the Redesign Is Better?

Not just "75% fewer bytes." Measure on identical datasets/clients/networks: completion p95/p99, peak memory, CPU cost, egress, wasted retry bytes, duplicate export counts, successful resume rate, and checksum mismatch rate—while verifying zero cross-tenant leaks and backward compatibility for older SDKs.

## 30. Practice Exercises

**Ex 1 — Content coding.** A response carries `Content-Type: application/json` and `Content-Encoding: gzip`. After decompression, what format does the parser see? Which bytes does `Content-Length` (if present) measure?

**Ex 2 — Compression negotiation.** Client sends `Accept-Encoding: gzip;q=0, br;q=1`. Server supports both gzip and br. May it return gzip? Why?

**Ex 3 — Small vs. large.** Both a 150-byte JSON response and a 200 MiB CSV get compressed at max gzip level. What might be suboptimal?

**Ex 4 — JSON vs. JPEG.** Why can compressing JPEG/MP4 burn CPU with almost no bandwidth savings?

**Ex 5 — `Vary`/cache.** Two clients GET the same catalog: one accepts gzip, the other identity. A shared cache keys only by URL without `Accept-Encoding`. What can go wrong?

**Ex 6 — Variant ETags.** A server returns the same strong ETag for identity and gzip bytes that differ. Does that fit strong validator semantics?

**Ex 7 — `Transfer-Encoding`.** Does `Transfer-Encoding: chunked` in HTTP/1.1 compress data? Does HTTP/2 use the same chunked framing?

**Ex 8 — Backpressure.** The DB yields 50,000 records/s while the client consumes 100 records/s, and the server appends to an array. What is the risk and what should change?

**Ex 9 — NDJSON.** A client calls `response.json()` on a stream of newline-delimited JSON objects. Will it work reliably? What parser is needed?

**Ex 10 — Truncated stream.** Server sent HTTP `200` and 90% of an NDJSON stream before the connection dropped. Can the client treat the export as complete? What mechanism is needed?

**Ex 11 — Byte range.** On a 10,485,760-byte file, how many bytes does `Range: bytes=0-1048575` request? What status and `Content-Range` does the server return?

**Ex 12 — `If-Range`.** A client downloaded 1 MiB of v1, and the server replaced the file with v2. Why is splicing v2 bytes onto v1 dangerous? How does `If-Range` help?

**Ex 13 — Range + gzip.** A client saved the first 1 MiB of an identity file, then requests a Range on the gzip variant. Can the two parts be concatenated directly?

**Ex 14 — `416`.** A client requests bytes starting at offset 20 million of a 10 MiB file. How should the server reply and how should the client handle it?

**Ex 15 — Upload timeout.** Client PATCHes a 4 MiB part; the server commits it, yet the response drops. Should the client advance the offset itself, blindly resend the same offset, or query committed offset?

**Ex 16 — Resumable upload.** Why doesn't `Content-Range` inside a `PUT` automatically turn an endpoint into a resumable upload protocol? What else must be defined?

**Ex 17 — Decompression bomb.** A 100 KiB compressed upload expands to 3 GiB. Is `Content-Length <= 1 MiB` enough protection?

**Ex 18 — Digest.** A client uploads malware along with its exact SHA-256 digest. Does the digest prove the file is safe or the caller trustworthy?

**Ex 19 — `Expect`.** How does `Expect: 100-continue` help large uploads? Can the server still return `413` after sending `100 Continue`?

**Ex 20 — `202` vs. download.** An API accepts an export job with `202`. Why shouldn't the client hold that HTTP connection open waiting for the CSV when the contract is async?

**Ex 21 — Signed URL.** A signed object-storage URL expiring in 10 minutes gets logged in public access logs. What are the risks?

**Ex 22 — Choosing the right fix.** The UI displays only the first 30 orders, yet the backend streams 1 million orders. What is a better design?

<details>
<summary>Answer Hints</summary>

1. After decompression, the parser reads JSON. `Content-Length` (if present) measures transmitted content-encoded bytes, not uncompressed JSON length.
2. No. `q=0` rejects gzip; `br` is accepted. Server must honor negotiation or handle having no acceptable representation.
3. Tiny JSON suffers overhead where compression hurts; huge CSV at max compression level wastes CPU/TTFB. Use thresholds, streaming, and benchmarks.
4. Those formats already use specialized compression; recompressing yields minimal savings and can even expand bytes while wasting CPU.
5. The cache can serve gzip bytes to an identity client or vice versa. Use `Vary: Accept-Encoding` and proper cache keys/variants.
6. Usually improper. Strong validators must distinguish differing byte representations; weak validators apply only where semantics allow.
7. No. Chunked is HTTP/1.1 framing, not compression. HTTP/2 and HTTP/3 use different frame/stream mechanisms.
8. Buffers grow at the speed mismatch rate, causing OOM and GC pressure. Use cursors, streaming with backpressure, bounded buffers, and concurrency limits.
9. No. NDJSON is multiple JSON texts, not one JSON document. Use a streaming TextDecoder and line-by-line parser with size bounds.
10. No. Require completeness markers, counts, checksums, checkpoints, or snapshot-matched resumes; an initial HTTP 200 does not prove full completion.
11. 1,048,576 bytes; `206 Partial Content` and `Content-Range: bytes 0-1048575/10485760` for that identity file.
12. Splicing two versions corrupts the file. `If-Range` with a strong ETag returns the range only if variant/version matches, otherwise returning the full representation.
13. No. Range offsets apply to **selected representation encoded bytes**; gzip offsets differ from identity. Keep variant and validator aligned.
14. `416 Range Not Satisfiable`, optionally with `Content-Range: bytes */10485760`; client rechecks size/version and fixes the offset.
15. Query authoritative committed offset, then resume per protocol; never guess ACK success or blindly append again.
16. Range retrieval and partial uploads differ semantically. Define methods, offset/part IDs, sessions, checksums, concurrency, completion, and retries instead of ad-hoc `PUT` + `Content-Range`.
17. Not enough. Enforce max decoded bytes, ratio/time/CPU caps, parser limits, and streaming cleanup.
18. No. Digests verify integrity against an expected value; they neither authenticate the sender, scan malware, nor prove business validity.
19. Gives the server a chance to accept/reject before the client transmits huge bodies. `100` is interim and does not guarantee later content validity; `413` can still happen.
20. `202` accepts a background job; clients should poll the operation monitor or await webhooks, then download the artifact via its separate endpoint once ready.
21. The URL acts as a credential; anyone reading logs can download within TTL/scope, leaking data. Use short TTLs/least privilege, avoid logging URLs, secure logs, and enforce access checks on issuance.
22. Pagination/cursors with `limit=30` and sparse fields plus valid caching drastically cut bytes and DB cost compared to streaming everything.

</details>

## 31. Checklist for Compression and Large Data Transfers

1. **Purpose:** Does the consumer truly need all data, or just a projection/page/delta?
2. **Media type:** Are JSON/NDJSON/CSV/binary schemas and delimiters/framing clear?
3. **Content coding:** Are gzip/br/zstd/identity, quality values, and fallbacks handled properly?
4. **Headers:** Do `Content-Type`, `Content-Encoding`, `Content-Length`, and `Vary` accurately reflect transmitted bytes?
5. **Cache:** Are variant ETags, `304`, shared caching, privacy, and CDN transforms accounted for?
6. **Threshold:** Are tiny payloads and already-compressed formats protected from blind compression?
7. **CPU/latency:** Are compression levels, TTFB/p95/p99, client decode cost, and bandwidth benchmarked?
8. **Streaming:** Does DB cursor → serializer → compression → network → parser enforce end-to-end backpressure?
9. **Memory:** Are peak buffers, concurrency, max records/chunks, and client-abort cleanup bounded?
10. **Completeness:** Do truncated streams have checkpoints/manifests/checksums so partial data never looks like success?
11. **Range:** Are `206`/`416`/`Content-Range`/`Accept-Ranges` and `200` fallback semantics clear?
12. **Resume:** Does `If-Range` use strong ETags, immutable variants/versions, and consistent byte offsets?
13. **Uploads:** Are direct-storage or streaming upload sessions, parts/offsets, expiry, and completion contracts clear?
14. **Integrity:** Are per-part and whole-object digests, byte scopes, and malware/format checks covered?
15. **Limits:** Are encoded/decompressed bytes, ratios, parser depth, request cost, disk, and timeouts enforced?
16. **Framing:** Is HTTP/1.1 chunking kept distinct from compression, and HTTP/2/3, gateways, and smuggling tested?
17. **Early rejection:** Are `Expect: 100-continue` (when supported) and `413`/`415`/`429`/`503` accurate?
18. **Security:** Are compression side channels, SSRF, path traversal, zip bombs, tokens, and PII mitigated?
19. **Authorization:** Do files, streams, caches, signed URLs, upload sessions, and byte ranges all enforce permissions?
20. **Async:** Do slow exports use `202`, operation IDs, idempotency, status/result retention, and webhooks properly?
21. **Client recovery:** Do lost responses, timeouts, or retries avoid duplicating export/upload effects?
22. **Testing:** Are codec variants, gzip auto-decoding, ranges, partial streams, upload races, CDN transforms, and faults tested?
23. **Observability:** Are CPU/memory, compression ratios, egress, abort/resume/checksum failures, and per-tenant cost tracked?
24. **Compatibility:** Is there a plan for clients/proxies lacking new codecs, `Range`, or streaming media types?

## 32. References and Key Takeaways

- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110): `Accept-Encoding`, `Content-Encoding`, `Vary`, `Content-Length`, `Range`, `If-Range`, `206`, `413`, `415`, `416`, `100 Continue`, and validators.
- [RFC 9111 — HTTP Caching](https://www.rfc-editor.org/rfc/rfc9111): `Cache-Control`, `Vary`, freshness, and revalidation.
- [RFC 9112 — HTTP/1.1](https://www.rfc-editor.org/rfc/rfc9112): message framing and chunked transfer coding.
- [RFC 9113 — HTTP/2](https://www.rfc-editor.org/rfc/rfc9113): HTTP/2 frames/streams and flow control.
- [RFC 9114 — HTTP/3](https://www.rfc-editor.org/rfc/rfc9114): how HTTP/3 operates over QUIC streams.
- [RFC 7932 — Brotli Compressed Data Format](https://www.rfc-editor.org/rfc/rfc7932): Brotli format.
- [RFC 8878 — Zstandard Compression and the application/zstd Media Type](https://www.rfc-editor.org/rfc/rfc8878): Zstandard format and media type; **does not mean every HTTP client supports `Content-Encoding: zstd`**.
- [RFC 9530 — Digest Fields](https://www.rfc-editor.org/rfc/rfc9530): `Content-Digest` and `Repr-Digest` for content/representation integrity per standard semantics.
- [RFC 9457 — Problem Details for HTTP APIs](https://www.rfc-editor.org/rfc/rfc9457): structured error payloads, e.g., `413`/`409` per contract.
- [RFC 5789 — PATCH Method for HTTP](https://www.rfc-editor.org/rfc/rfc5789): PATCH semantics and partial updates; does not define resumable upload on its own.
- [OpenAPI Specification 3.1](https://spec.openapis.org/oas/v3.1.0.html): request/response specs, media types, and binary content.
- [tus Resumable Upload Protocol](https://tus.io/protocols/resumable-upload): reference protocol with explicit session/offset/version rules; using `Upload-Offset` alone does not make an API tus-compliant.
- [OWASP API Security Top 10 (2023) — API4 Unrestricted Resource Consumption](https://owasp.org/API-Security/editions/2023/en/0xa4-unrestricted-resource-consumption/): bounding resources and expensive operations.
- [OWASP File Upload Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/File_Upload_Cheat_Sheet.html): MIME/extension checks, file types, paths, malware, and secure storage.
- [OWASP REST Security Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/REST_Security_Cheat_Sheet.html): HTTPS, auth, bounds, and API input/output protection.

**Key takeaway:** **Compression** cuts wire bytes for compressible content at the cost of CPU/memory and potential side channels; **streaming** lowers buffering/TTFB without shrinking total volume or guaranteeing resume; **byte-range downloads** enable partial transfers when selected representations, ETags, and offsets stay aligned; **resumable uploads** require an explicit application protocol for sessions, offsets, integrity, and finalization; **caches/CDNs** help only when representation variants and access permissions are cleanly separated. Good API design does not blindly compress everything: it **sends only the data needed, picks codecs/formats fitting clients, enforces resource budgets, recovers cleanly from disconnects, and measures real end-to-end impact** from backend to consumer.
