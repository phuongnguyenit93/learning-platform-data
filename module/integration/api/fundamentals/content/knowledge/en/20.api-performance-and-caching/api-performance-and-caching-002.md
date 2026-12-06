# Evaluating Payload Size and Data Serialization Cost

A retail app calls `GET /v1/products` to display 20 products on a phone. The API returns all 50,000 products in inventory, each containing long descriptions, image lists, supplier details, and many attributes unused by the screen. Even though the backend returns `200 OK`, the experience is sluggish: the server must read and convert tens of thousands of records into JSON; the gateway transmits a huge response; the phone must download, decode, and instantiate thousands of objects in memory.

The engineering team enables gzip and sees wire payload shrink significantly, yet p95 latency does not drop as expected. Why? **Wire transfer size is only part of the cost**. Data also must be fetched from its source, mapped into models, **serialized**, optionally compressed, transferred, decompressed, **parsed/deserialized**, and used to build the UI. Compression can shrink wire bytes while increasing CPU; dropping unused fields can reduce CPU, memory, and bandwidth all at once.

This lesson belongs to the **Performance, Caching, and Resource Utilization** chapter of `INTEGRATION_API_FUNDAMENTALS`. The module builds the foundation for designing APIs as **communication contracts between systems**, from request–response, data, and HTTP through errors, versioning, security, reliability, performance, and compatibility. Accordingly, the focus here is **measuring and optimizing API representations without breaking contract semantics**, rather than chasing "smaller JSON at all costs."

Endpoints, measurements, and limits in this lesson are **illustrative examples**, not measurements from a live production system. When optimizing production, always measure on your actual load, data, codecs, devices, and network profiles.

## 1. What "Sizes" Make Up Payload Size?

The word *payload* is often used loosely for the content exchanged via an API. In performance analysis, each quantity needs a specific name:

| Quantity | Unit | Meaning |
| --- | --- | --- |
| **Logical data size** | Records, fields, elements | Amount of **business information** the consumer actually needs |
| **Serialized bytes** | Bytes | Length after converting objects to JSON/CBOR/Protobuf in the chosen encoding, **before compression** |
| **Encoded representation bytes** | Bytes | Length after `Content-Encoding` such as gzip/br if applied |
| **HTTP message/frame overhead** | Bytes | Status line/headers or frames/framing, depending on HTTP version |
| **Network transfer bytes** | Bytes | Actual bytes sent over the connection, also affected by TLS, transport, and retransmissions |
| **In-memory footprint** | Bytes | Object graph, strings, buffers, parser/decoder, allocations, and runtime structures |
| **Storage footprint** | Bytes | Stored data, indexes, caches, artifacts; not necessarily equal to JSON bytes |

A JSON response that is 1 MiB after serialization does **not** mean the server's object graph occupies only 1 MiB, or that the client will transfer exactly 1 MiB over the network. These numbers must be **measured independently**.

### 1.1. MB and MiB Units

- **1 kB = 1,000 bytes**, **1 MB = 1,000,000 bytes** (decimal units).
- **1 KiB = 1,024 bytes**, **1 MiB = 1,048,576 bytes** (binary units).
- **Mb/s** normally means **megabits per second**, not MB/s.

For example, a **2 MiB** body contains:

\[
2 \times 1,048,576 = 2,097,152\ \text{bytes}
\]

Over an ideal **8 Mb/s** link, transmitting just the uncompressed body has an approximate lower bound:

\[
T_{\mathrm{body}} \approx
\frac{2,097,152 \times 8}{8,000,000}
\approx 2.10\ \text{seconds}
\]

This is only an **ideal throughput model**: it omits RTT, TLS/HTTP overhead, link sharing, packet loss, queueing, congestion, radio/mobile limits, and CPU work. Do not treat this result as an SLA saying "the response will finish in 2.10 seconds."

### 1.2. Do Not Measure Responses Alone

Request bodies for `POST /bulk-import` or `PATCH /products` also incur client serialization, network transfer, and server parse/validation costs. A request can be **small on the wire yet CPU-heavy to process** due to high item counts, deep nesting, very long numeric literals, or complex validation. Conversely, compressed image/video bodies can be large without needing to be parsed into thousands of JSON objects.

In an API contract, **request body limits** and **response size targets** are distinct requirements; do not apply a single arbitrary threshold to every endpoint without justification.

## 2. The Data Path: From DB to Consumer

```mermaid
flowchart LR
    DB[("Database / upstream")]
    M["Load + transform<br/>domain objects"]
    S["Serialize<br/>JSON / codec"]
    C["Compress<br/>if appropriate"]
    N["HTTP/TLS/network"]
    D["Decompress"]
    P["Parse / deserialize"]
    UI["Consumer processes<br/>state / render"]
    DB --> M --> S --> C --> N --> D --> P --> UI
```

Each step can add **time, memory, CPU, or object allocations**:

| Stage | Primary Cost | Common Signals |
| --- | --- | --- |
| Query/data retrieval | Database CPU, I/O, row count, joins, round trips | DB time, rows scanned/returned, pool wait |
| Mapping/model | Field reads, object creation, date/decimal/enum conversion | Allocation rate, CPU, GC pauses |
| Serialization | Object graph traversal, text/binary generation, escaping | Serialize duration, raw bytes |
| Compression | Codec CPU/memory, buffering/window | Compression duration, ratio, CPU |
| Network | Bandwidth, RTT, retransmissions, backpressure | Encoded bytes, TTFB, download duration |
| Decompression | Decompression CPU and memory | Decode duration, decoded size |
| Parsing | Object instantiation, type checking, number/string conversion | Parse duration, heap/GC, main-thread blocking |
| Consumer logic | State diffing, client sort/filter, rendering | Long tasks, frame drops, UI readiness |

**Do not jump to "the response is big so the network is slow."** If TTFB is high due to slow queries/serialization, gzip may not fix the bottleneck. If transferring the body takes long over a weak network, reducing wire bytes helps much more.

### 2.1. A Synchronous Request Across Time Milestones

```mermaid
sequenceDiagram
    autonumber
    participant C as API Consumer
    participant G as Gateway
    participant S as Product API
    participant D as Database
    C->>G: GET /v1/products?limit=20
    G->>S: Forward per contract
    S->>D: Query needed fields and rows
    D-->>S: 20 products
    Note over S: Mapping + serialize JSON
    Note over S: Encode gzip/br if selected
    S-->>G: HTTP response headers + body
    G-->>C: Transmit representation over network
    Note over C: Decompress + parse + render
```

**TTFB (time to first byte)** is not purely backend serialization time: it can include DNS/connect/TLS, queueing, gateway, server processing, and starting to emit the body. When measuring, separate server-side spans from client-side network timings; with streaming, TTFB can drop even if total download time stays the same.

### 2.2. Cost Often Scales with Element Count, Though Not Always Linearly

A simple serializer usually walks the output data and produces bytes, so total work generally grows with data size. Still, nonlinear factors exist:

- Sorting/filtering over large sets.
- Deeply nested object graphs, cyclic references, or custom serializers.
- Compressing data with varying redundancy across different algorithms/levels.
- GC/heap pressure when many large responses occur concurrently.
- N+1 queries when each product triggers an extra query.

To optimize accurately, **profile and benchmark stage by stage** instead of guessing from raw JSON length alone.

## 3. How Does JSON Representation Affect Size?

JSON is popular for readability and broad support, yet carries overhead: braces, commas, quotes, colons, and **repeated field names** in every object.

Example:

```json
{
  "items": [
    {
      "id": "prod_101",
      "name": "Áo khoác",
      "unitPrice": "299000.00",
      "currency": "VND",
      "warehouseId": "WH-HCM",
      "internalSupplierComment": "Internal read only"
    },
    {
      "id": "prod_102",
      "name": "Áo thun",
      "unitPrice": "99000.00",
      "currency": "VND",
      "warehouseId": "WH-HCM",
      "internalSupplierComment": "Internal read only"
    }
  ]
}
```

If the client only needs `id`, `name`, and `unitPrice`, the remaining fields add bytes, serialization/parsing work, and potential **data exposure risk**. **Often the best representation optimization is not returning unrequested or unauthorized data.**

### 3.1. Repeated Field Names

If a response contains 10,000 objects and one field name is 15 bytes longer than an alternative, field names **before compression** add roughly:

\[
10,000 \times 15 = 150,000\ \text{bytes}
\]

Yet renaming `externalOrderIdentifier` to `x` just to save 150 kB is usually **not the first step**:

- Field names are part of the **data contract**, affecting clarity and compatibility.
- Highly repetitive JSON compresses well, so **post-gzip** savings may be much smaller.
- Field projection, pagination, and removing unneeded data usually yield bigger gains.

Keep clear, meaningful field names; rename them only with evidence of benefit and a versioning plan.

### 3.2. Strings, Numbers, Nulls, and Default Values

| Representation | Size/Semantics to Consider |
| --- | --- |
| `"price":"299000.00"` | Adds quotes, yet preserves exact decimal representation per schema |
| `"price":299000` | Fewer characters in this example, yet JSON number has different semantics; watch consumer precision |
| `"inStock":true` | JSON boolean; do not use string `"true"` for convenience |
| `"description":null` | Differs from an omitted field if the contract distinguishes null from missing |
| `"items":[]` | An empty list carries meaning; do not replace with `null` arbitrarily |
| RFC 3339 timestamp | Longer than an epoch number in some cases, yet explicit about timezone/precision and interoperability |

**Never sacrifice data precision or meaning just to save a few bytes.** For monetary amounts, large integers, timestamps, and nullable fields, semantics often outweigh small byte savings.

### 3.3. JSON Escaping Adds Extra Bytes

Strings containing double quotes, backslashes, or control characters are escaped in JSON, making the representation longer than the raw text. The same Unicode content can also be represented as **direct UTF-8 characters** or `\uXXXX` escapes depending on the serializer, resulting in different lengths.

Example illustrating character length vs. byte length:

```javascript
const a = "A";
const b = "Á";
const c = "📦";

// In JavaScript, length counts UTF-16 code units:
console.log(a.length); // 1
console.log(b.length); // 1
console.log(c.length); // 2

// UTF-8 byte length of the text can differ:
console.log(new TextEncoder().encode(a).byteLength); // 1
console.log(new TextEncoder().encode(b).byteLength); // 2
console.log(new TextEncoder().encode(c).byteLength); // 4
```

For JSON, **measure after serializing**:

```javascript
const payload = { name: "Áo khoác", icon: "📦" };
const json = JSON.stringify(payload);
const bytes = new TextEncoder().encode(json).byteLength;
console.log({ bytes });
```

`json.length` counts JS string code units, **not** UTF-8 HTTP body bytes. On Node.js backends, you can use `Buffer.byteLength(json, "utf8")`.

### 3.4. Serialization Settings Change Both Bytes and Contract

- **Whitespace/pretty printing:** adds spaces and newlines; handy for debugging, usually unnecessary in production responses.
- **Default/null omission:** can shrink bytes yet alters semantics if consumers distinguish missing from null.
- **Date/decimal encoding:** affects types, precision, and comparison behavior.
- **Custom property mapping:** may trigger CPU-heavy logic or extra data queries.
- **Enum serialization:** clear names vs. numeric codes require compatibility agreement.
- **Field ordering:** should not carry semantic meaning in JSON objects, yet can affect raw hashes/fingerprints or codec repetition.

Do not change global serializer settings to optimize one endpoint without checking impacts on **API contracts, cache validators, and older clients**.

## 4. Measuring JSON Size Properly

### 4.1. Distinguish Four Measurements

Suppose `items` contains N products:

```text
logicalCount       = N
serializedUtf8     = size(JSON.stringify(payload) encoded UTF-8)
compressedBytes    = size(gzip/br(serialized bytes))
transportObserved  = actual bytes on network at a specific measurement point
```

Reliable measurements record the **collection point** and codec. Do not define one generic `response_size` metric that sometimes logs JSON bytes, sometimes gzip bytes, and sometimes total TLS traffic.

### 4.2. Node.js Example Measuring JSON/gzip/Brotli

```typescript
import { gzipSync, brotliCompressSync } from "node:zlib";
import { performance } from "node:perf_hooks";

type Product = {
  id: string;
  name: string;
  price: string;
};

function measurePayload(items: Product[]) {
  const payload = { items };

  const serializeStart = performance.now();
  const json = JSON.stringify(payload);
  const serializeMs = performance.now() - serializeStart;

  const utf8 = Buffer.from(json, "utf8");

  const gzipStart = performance.now();
  const gz = gzipSync(utf8);
  const gzipMs = performance.now() - gzipStart;

  const brStart = performance.now();
  const br = brotliCompressSync(utf8);
  const brotliMs = performance.now() - brStart;

  return {
    itemCount: items.length,
    utf8Bytes: utf8.byteLength,
    gzipBytes: gz.byteLength,
    brotliBytes: br.byteLength,
    serializeMs,
    gzipMs,
    brotliMs,
    gzipReductionPercent:
      100 * (1 - gz.byteLength / Math.max(utf8.byteLength, 1))
  };
}
```

**This is a small benchmark snippet, not a production pattern.** Synchronous `JSON.stringify` and `gzipSync` can block the Node.js event loop; `Buffer.from` allocates a buffer, and `gzipSync`/`brotliCompressSync` allocate additional buffers, so measuring itself **consumes memory** and is unsuitable inside high-traffic request handlers.

For trustworthy benchmarks:

1. Use a representative dataset: short/long objects, Vietnamese/Unicode, nulls, nested arrays, varying field counts and sizes.
2. Warm up the runtime and run multiple iterations; never draw conclusions from a **single run**.
3. Measure serialization, compression, parse/decompression, peak heap, and GC separately; hold codec settings fixed.
4. Run under production-like concurrency and CPU profiles; capture p50/p95/p99 instead of averages alone.
5. Measure actual responses through the gateway/CDN/browser to verify which codec is negotiated and bytes transferred.
6. Never log full payloads containing PII/secrets just to measure byte length.

### 4.3. Compression Ratios Must State the Denominator

Suppose JSON is **1,200,000 bytes** and gzip reduces it to **240,000 bytes**. Then:

\[
\text{compression ratio}=\frac{1,200,000}{240,000}=5
\]

\[
\text{size reduction}=1-\frac{240,000}{1,200,000}=80\%
\]

That means the compressed representation is **20%** of the original size, or "**5:1 compression**." Never write ambiguously "compressed 80%" without clarifying whether that refers to the remaining size or the savings.

### 4.4. Can an HTTP Client Measure Wire Bytes Directly?

HTTP libraries often decompress responses automatically. An object returned by `response.json()` or `res.data` is usually **already decompressed and parsed**, so `JSON.stringify(res.data)` does not accurately reflect wire bytes received.

Inspect the **`Content-Encoding` header**, transport-level transfer metrics, proxy logs, or network timing tools. `Content-Length` may be absent on streaming/chunked responses and does not necessarily reflect total network bytes.

## 5. HTTP Compression: Saves Wire Bytes, Not Free

In HTTP, clients can advertise supported content codings using `Accept-Encoding`. The server may choose an encoding and announce it via `Content-Encoding`.

### 5.1. Gzip Negotiation Example

```http
GET /v1/products?limit=100 HTTP/1.1
Host: api.catalog.example
Accept: application/json
Accept-Encoding: gzip, br
Authorization: Bearer <access-token>
```

Example response:

```http
HTTP/1.1 200 OK
Content-Type: application/json; charset=utf-8
Content-Encoding: gzip
Vary: Accept-Encoding
Cache-Control: private
ETag: "products-page-1-gzip-v7"

<gzip-compressed bytes; not literal JSON text>
```

`Content-Encoding: gzip` means the body **has been gzip-encoded**. The descriptive text in the example is not literal body content. The client decompresses it and then parses JSON according to the media type. `Vary: Accept-Encoding` tells caches that the representation can differ by that request header.

**`Content-Length`, if sent, describes the byte length of the content-encoded message content**, not the pre-compression JSON length. If the server streams without knowing total length upfront, this header may be omitted; HTTP/1.1 can use chunked transfer coding, while HTTP/2 and HTTP/3 have their own framing. Never set `Content-Length` to `json.length`.

### 5.2. Gzip and Brotli

| Coding | Typical Benefit | Trade-offs |
| --- | --- | --- |
| `gzip` | Very wide support, usually cuts JSON/text substantially | Uses compression/decompression CPU; effectiveness varies with content |
| `br` (Brotli) | Can achieve strong size savings on text in some setups | High compression levels can consume substantial CPU |
| `identity` | Uncompressed, avoids codec cost | Larger wire bytes for compressible data |

**Do not assume `br` is always better than `gzip`** or that "highest compression level is always optimal." Measure **encoded bytes, CPU time, memory, response latency, and concurrent capacity**. Small bodies of a few hundred bytes may not justify compression and can even grow due to format overhead.

### 5.3. JSON Differs from Already Compressed Data

JSON has repeating keywords and field names, so it typically benefits from compression. By contrast, JPEG, PNG, ZIP, or already compressed files usually **shrink very little** under extra gzip while wasting CPU. When an API serves images/video, do not apply JSON sizing logic to the media pipeline.

### 5.4. Compression Does Not Replace Removing Excess Data

If the client needs 20 products and the server returns 50,000, compression shrinks wire bytes, yet the server still has to **query, allocate, map, serialize, and compress** the entire list. The client still has to **decompress/parse** the huge payload and may hold the entire object graph.

A better priority order is usually:

1. Return **only the records and fields needed**.
2. Define pagination/filtering/sorting to avoid reloading everything.
3. Apply suitable content encoding to the remaining representation.
4. Cache/revalidate to avoid re-sending unchanged data.

### 5.5. Security Risks of Compression

Compression can introduce a **length side channel** if a response mixes secret data with attacker-controlled input and the attacker can observe compressed size variations. In at-risk scenarios, evaluate data reflection models, cookies/secrets, size observability, and whether compression should be used. Never assume "HTTPS prevents length side channels."

Conversely, small compressed payloads can **decompress into huge data**. APIs accepting compressed request bodies must bound **compressed bytes, decompressed bytes, nesting/element counts, and CPU time**—never rely solely on `Content-Length` before decompression.

## 6. Serialization and Deserialization Cost

### 6.1. What Actually Happens

When a server builds a JSON response, it may have to:

- Iterate through records or an object graph.
- Convert dates/times, decimals, enums, and identifiers.
- Apply schema/field projection and strip sensitive fields.
- Escape strings, encode Unicode, and handle nulls/defaults.
- Build a JSON string or UTF-8 buffer.
- Compress the representation and send it through the HTTP stack.

On the client, the reverse occurs: decode bytes, decompress (if encoded), parse JSON, instantiate objects, and validate data. Parsing can also create **vast numbers of tiny objects** and increase garbage collector pressure.

### 6.2. CPU Cost and Memory Are Two Different Angles

A 1 MiB response on the wire can involve:

```text
Domain objects (server heap)
  + JSON string (runtime representation)
  + UTF-8 output buffer
  + compression buffer/window
  + framework/request/response allocations
  + client compressed/decompressed buffers
  + parsed objects (client heap)
```

Do not add these layers into one fixed multiplier: many frameworks **stream**, reuse buffers, or minimize allocations; different runtimes have different string representations and overhead. To know **peak memory**, measure under concurrent requests rather than inferring from a saved JSON file.

### 6.3. Timing Individual Stages

Example server instrumentation:

```text
request_start
  -> db_query_start/end
  -> domain_mapping_start/end
  -> serialization_start/end
  -> compression_start/end
  -> first_byte_written
  -> response_stream_complete
request_end
```

With streaming, stages can **overlap**. Summing all span durations does not necessarily equal total request latency because parts run concurrently or overlap. On dashboards, separate **elapsed wall time, CPU time, and byte throughput**.

### 6.4. Serializers Can Trigger Unexpected I/O

An object mapper with lazy-loaded relations can trigger new queries while reading properties to serialize, creating **N+1** bugs:

```text
GET /products
  -> query 100 products
  -> serializer reads each product.supplier
  -> triggers 100 separate queries
```

The response may be only a few kilobytes while the server stays slow. Inspect query plans/lazy loading, push projections to the DB, batch-fetch relations, and review DTO mapping—do not optimize JSON bytes alone.

### 6.5. Schema-Driven Serialization Prevents Unwanted Output

Explicit DTO/representation design prevents:

- Accidentally serializing internal/secret fields.
- Cyclic references in object graphs.
- Loading deep relations unneeded by the endpoint.
- Computing expensive properties for every item.
- Sharing one giant domain object across all API versions.

This serves both **performance optimization** and **contractual data protection**. Never dump database entities/rows straight to JSON and rely on the client "not displaying" sensitive fields.

## 7. Cost Model: Bytes, Latency, CPU, Throughput

A conceptual model:

\[
T_{\mathrm{response}} \approx
T_{\mathrm{query}} + T_{\mathrm{map}} + T_{\mathrm{serialize}} +
T_{\mathrm{compress}} + T_{\mathrm{network}} +
T_{\mathrm{decompress}} + T_{\mathrm{parse}} + T_{\mathrm{consumer}}
\]

This is a **stage-chain model for identifying cost sources**, not an exact formula under streaming/parallelism; stages can overlap. Real latency also includes queueing, connection setup, and contention.

### 7.1. Rough Wire Time Calculation

With a post-compression body of `B` bytes and usable bandwidth `R` bits/second:

\[
T_{\mathrm{transfer}} \approx \frac{8B}{R}
\]

Illustrative examples:

| Encoded Body | Ideal Bandwidth | Approximate Minimum Body Time |
| ---: | ---: | ---: |
| 2,000,000 bytes | 8 Mb/s | 2.00 seconds |
| 300,000 bytes | 8 Mb/s | 0.30 seconds |
| 20,000 bytes | 8 Mb/s | 0.02 seconds |
| 4,000 bytes | 8 Mb/s | 0.004 seconds |

These numbers **exclude** RTT, TLS/framing, retries, network jitter, and CPU load. For small payloads, fixed latency and server processing usually outweigh wire transfer time.

### 7.2. CPU Cost Amplifies with Traffic

Suppose you measure **6 ms of CPU** to serialize+compress a large response on your target setup, and the service handles **300 responses/second** of that kind. Theoretical compute work:

\[
300 \times 0.006 = 1.8\ \text{CPU-seconds/second}
\]

This stage alone demands compute capacity equivalent to **at least roughly 1.8 continuously busy CPU cores** under simplified assumptions, before scheduling/GC/database/other requests. This is a **capacity estimate**, not a p95 latency prediction.

At the same traffic, if mapping/serialization drops to 2 ms CPU per response:

\[
300 \times 0.002 = 0.6\ \text{CPU-seconds/second}
\]

Saving CPU opens headroom for bursts, though you still must measure **stability, per-request distribution, and behavior under real concurrency**.

### 7.3. Peak Heap and Concurrency

Suppose each concurrent large request holds an extra **8 MiB of temporary live memory** (a **hypothetical number**, not inferred from JSON bytes). At 100 concurrent requests:

\[
100 \times 8\ \text{MiB} = 800\ \text{MiB}
\]

This excludes baseline heap, caches, GC headroom, database buffers, and other objects. Therefore **concurrency limits, streaming, and backpressure** can matter far more than shaving a few percent off byte counts. Never use a single isolated request's memory reading to commit to a service-wide memory budget.

### 7.4. Egress Cost and Energy

If each response saves 200 kB on average across 1 million responses:

\[
200,000 \times 1,000,000 = 200,000,000,000\ \text{bytes}
= 200\ \text{GB (decimal)}
\]

This is the byte volume avoidable **if the traffic mix stays unchanged**; actual monetary cost depends on infrastructure, CDN, regions, pricing, cache hits, and protocols. On mobile, fewer bytes can reduce radio-on time and power, though you should measure **time to usable UI** rather than assuming battery savings scale linearly with byte reductions.

## 8. Pagination, Filtering, and Field Projection: Optimizing at the Source

Instead of always returning all products:

```http
GET /v1/products?limit=20&sort=updatedAt:desc HTTP/1.1
Host: api.catalog.example
Accept: application/json
```

Response:

```json
{
  "items": [
    {
      "id": "prod_101",
      "name": "Áo khoác",
      "price": {"amount": "299000.00", "currency": "VND"}
    }
  ],
  "page": {
    "nextCursor": "cursor-from-server",
    "hasMore": true
  }
}
```

The example shows a single item to illustrate structure; `limit=20` is an **upper bound**, not a guarantee that the API always returns exactly 20 items.

### 8.1. Pagination Bounds Rows per Response

Pages of 20–100 rows reduce peak payloads and time to render the screen. However, pagination is **not free**:

- More pages → more requests/RTTs.
- Unindexed sorts/filters can slow DB queries.
- Deep offsets can be expensive and drift when the collection mutates.
- Cursor pagination requires defining **stable sort, filters, tenant scope, expiration**, and preventing data leaks inside cursors.

**Do not choose page size from per-item byte size alone.** Measure the full user journey: how many pages are fetched, scroll depth, latency, and cache behavior.

### 8.2. Field Projection Reduces Data Work Too

If the client only needs ID, name, and price, the API can publish a projection:

```http
GET /v1/products?limit=20&fields=id,name,price HTTP/1.1
Host: api.catalog.example
Accept: application/json
```

However, you must:

1. Enforce a **field allowlist** and stable semantics; reject unsupported fields per policy.
2. Apply **field-level authorization**, preventing clients from requesting `internalCost` if unauthorized.
3. Push projection down to queries/mapping where practical; loading full entities first only saves serialization and wire bytes.
4. Define required response fields under projection so SDKs do not confuse "omitted" with "null."
5. Account for cache keys/ETags across **URL/query/projection and permissions**, avoiding serving another user's fields.

### 8.3. Filtering/Sorting Carries Its Own Server Cost

A query returning few bytes can still **scan millions of rows**. Inspect `rows scanned`, query plans, indexes, sort memory, timeouts, filter allowlists, and complexity limits. **Small payloads do not prove a request is cheap.**

### 8.4. Batch vs. N Small Requests

Replacing 100 individual requests with one batch reduces RTT and header overhead, but overly large batches spike peak memory, serialization time, and timeout probability. A batch contract must specify:

- Max item count and max request body bytes.
- Per-item partial success/error rules.
- Idempotency when side effects exist.
- Per-item authorization, never treating batch IDs as authorization.
- Deadlines, chunked responses, or async jobs if processing exceeds synchronous bounds.

## 9. Streaming and Backpressure: Don't Force Everything into One Buffer

For large datasets, **streaming** lets the server produce and send chunks as data becomes available, cutting peak memory and often improving **time to first byte**. However, streaming does not automatically reduce total bytes or eliminate parsing costs.

### 9.1. Buffered vs. Streaming

```mermaid
flowchart TD
    A["Large dataset"]
    B["Buffered response"]
    C["Build all objects"]
    D["Serialize all + buffer"]
    E["Send body"]
    F["Streaming response"]
    G["Fetch per batch / row"]
    H["Serialize per item / chunk"]
    I["Send with backpressure"]
    A --> B --> C --> D --> E
    A --> F --> G --> H --> I
```

**Buffered** responses are simpler, make `Content-Length` easy to compute, and suit small bodies. **Streaming** bounds live memory and starts transmitting early, yet requires managing long-lived connections, mid-stream errors, client disconnects, flow control, rate limits, and concurrent load.

### 9.2. Streaming JSON Arrays and NDJSON

With a JSON array, the server might emit:

```text
{"items":[
  {"id":"prod_101"},
  {"id":"prod_102"}
]}
```

However, consumers calling `response.json()` typically **wait for the entire body** before parsing into an object. Streaming JSON parsers exist, provided the SDK supports them and the application accepts incremental processing.

With **NDJSON**, each line is an independent JSON value:

```text
{"id":"prod_101","name":"Áo khoác"}
{"id":"prod_102","name":"Áo thun"}
```

A common media type is `application/x-ndjson` by ecosystem convention. **NDJSON is not the same representation as a JSON array**: clients need a line-by-line parser, error/progress/record-boundary handling, and a way to detect truncated streams.

Never silently switch `application/json` to NDJSON on the same version/endpoint without considering compatibility.

### 9.3. Backpressure Prevents the Server from Producing Faster Than the Network Consumes

If the database yields a million rows/second while the client consumes only 100 kB/s, without backpressure process queues/buffers swell. Effective streaming must:

- Bound the number of buffered batches/rows.
- Respect `write()` / stream-readiness signals or equivalent flow control.
- Stop reading data when the client cancels or closes the connection.
- Enforce deadlines, minimum transfer rates, or slow-client limits per policy.
- Authorize and filter data **before emitting each row**.

HTTP/2/HTTP/3 flow control and HTTP/1.1 chunked transfer are **transport mechanisms**—they do not automatically ensure application code implements backpressure properly.

### 9.4. Mid-Stream Errors Cannot Change Initial Response Status

If the server has already sent `200 OK` and part of the JSON before a database error occurs, **it cannot simply send a `500` header on the same response**. The consumer may receive truncated/incomplete JSON.

Options:

- For data needing an **atomic snapshot**, prepare the result before streaming or use an async export with a status resource.
- For NDJSON/event streams, define an **envelope/trailer/terminal record** to signal completion along with partial-result semantics.
- Record request/stream outcomes in telemetry; do not mark success merely because `200` headers were sent.
- Clients must detect parse errors/EOF and **never treat incomplete content as a complete result**.

Streaming is a data-contract decision, not purely a transport optimization.

## 10. JSON, Protobuf, CBOR, and Binary Formats: No Universal "Fastest Format"

| Format | Strengths | Trade-offs |
| --- | --- | --- |
| **JSON** | Ubiquitous on the web, easy to inspect, debug, broad tooling | Repeated field names, escaping, parse/serialize and object overhead |
| **Protocol Buffers** | Explicit schema, compact wire format for many structures, codegen tooling | Needs schema/field numbering/versioning, not human-readable like JSON |
| **CBOR** | Binary representation supporting rich data types | Client/tooling compatibility varies by ecosystem |
| **MessagePack** | Compact binary for many data types | Schema/tooling/semantics must be agreed |
| **CSV** | Compact for flat tabular data/exports | Awkward for nested structures; typing and escaping need agreement |
| **NDJSON** | Records stream and parse independently | Different schema from a JSON array; needs mid-stream error protocol |

**Choose formats by benchmarking on real datasets and workloads.** A binary codec can produce fewer bytes than JSON yet incur higher codegen/runtime, validation, conversion, or debugging costs; JSON plus gzip is often small enough. Optimizing the contract also depends on client codec support and schema lifecycle.

### 10.1. Content Negotiation and Versioning

When supporting multiple representations, clients can use `Accept`:

```http
GET /v1/products?limit=20 HTTP/1.1
Host: api.catalog.example
Accept: application/json
Accept-Encoding: gzip, br
```

Providers must return only media types actually supported by the client and endpoint. Returning Protobuf requires an appropriate media type/schema profile and handling `406 Not Acceptable` when no acceptable representation exists per contract.

When representation varies by `Accept`, caches must handle `Vary: Accept`; when varying by `Accept-Encoding`, use `Vary: Accept-Encoding` properly. **`Vary` does not replace authorization**, and public caches should not store sensitive user data.

### 10.2. Binary Formats Do Not Automatically Solve Schema or Precision

Even with Protobuf/CBOR, you must define:

- Optional/default/unknown fields and compatibility rules.
- Decimals, timestamps, enums, and large integers.
- Maximum sizes, nesting depth, and untrusted inputs.
- Transport compression and integrity/security.
- How fields are added, removed, or field numbers evolved without breaking clients.

**Switching formats just for minor payload savings while locking out many clients** is a performance choice with high integration cost.

## 11. Caching and Revalidation: Avoid Resending the Same Payload

Sometimes the best way to save network bytes is **not re-transmitting the representation when it hasn't changed**.

### 11.1. ETag and `If-None-Match`

First request:

```http
GET /v1/products/prod_101 HTTP/1.1
Host: api.catalog.example
Accept: application/json
```

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: private, no-cache
ETag: "prod_101-v7"

{"id":"prod_101","name":"Áo khoác","price":"299000.00"}
```

A client holding the stored representation sends:

```http
GET /v1/products/prod_101 HTTP/1.1
Host: api.catalog.example
If-None-Match: "prod_101-v7"
Accept: application/json
```

If the representation is unchanged:

```http
HTTP/1.1 304 Not Modified
ETag: "prod_101-v7"
Cache-Control: private, no-cache
```

`304` **contains no response body representation**, saving retransmission of JSON. Yet the API may still need to check authorization, resolve the version, and process the request; `304` does not mean zero server cost.

### 11.2. Do Not Mix Compressed and Uncompressed Cache Variants

For the same resource, `gzip`, `br`, and `identity` produce **different encoded bytes**. A strong ETag must match the semantics of the validated representation; never arbitrarily reuse the same strong validator across **differing byte representations**. Use per-variant ETags or semantically valid weak validators together with `Vary: Accept-Encoding`.

Similarly, `fields=id,name` and `fields=id,name,price` are two **different representation projections**. Cache keys must account for query/projection and permissions; never serve tenant A's cached body to tenant B.

### 11.3. `Cache-Control: no-store` Differs from `no-cache`

- `no-store` forbids caches from **storing** the corresponding request/response per HTTP semantics.
- `no-cache` allows storage but **requires revalidation** before reusing the response.
- `private` targets private caches, not shared caches.

Do not set `no-store` and then build features relying on browsers keeping a cached representation to receive `304`. Pick policies based on data sensitivity, update requirements, and consumer permissions.

### 11.4. Caching Reduces Bytes but Has Freshness Limits

For an inventory API, data may change rapidly. Long caching of small responses does not make the system more accurate. Distinguish:

- **Cache freshness:** how long a representation may be reused.
- **Business freshness:** as of what timestamp inventory holds and how stale it may be.
- **Consistency:** whether callers expect to see their own just-written updates immediately.
- **Validation:** ETag/Last-Modified confirming whether a response remains valid.

An API should publish `asOf` or freshness metadata if consumers make business decisions on non-instantaneous data. **Performance must not come at the expense of misinterpreting data accuracy**.

## 12. Binary Data and Base64: Avoid Unnecessary Inflation

APIs sometimes embed images or files inside JSON:

```json
{
  "productId": "prod_101",
  "imageBase64": "<very-long-base64-data>"
}
```

Base64 turns every 3 bytes into 4 characters (aside from trailing padding), inflating raw size by roughly **33.3%** before JSON/metadata overhead. For `n` input bytes:

\[
L_{\mathrm{base64}} = 4 \left\lceil \frac{n}{3}\right\rceil
\]

This is the **ASCII Base64 character length**, before JSON and encoding overhead. If the image is already compressed, gzipping the JSON usually does not recover the extra inflation.

### 12.1. Usually Better Design

Return **metadata and a media resource URL**:

```json
{
  "productId": "prod_101",
  "image": {
    "href": "/v1/products/prod_101/image",
    "mediaType": "image/jpeg"
  }
}
```

Benefits:

- Clients download images only when needed and can lazy-load them.
- Media gets its own `Content-Type`, cache/ETag, range requests, and CDN policy where appropriate.
- Avoids parsing images as giant JSON strings.
- Allows separating permissions for images and metadata.

However, an extra image request incurs **RTT/connection overhead**. For tiny icons, inline embedding can occasionally make sense; measure total page load time and cache behavior.

### 12.2. Do Not Replace File URLs with Unbounded Bearer Capabilities

If an image/file URL contains a token or signature, it can be a sensitive credential. Do not write raw secret URLs to logs, analytics, or referrers; restrict validity/permissions, use HTTPS, and establish revocation rules. Payload optimization must never expose media beyond authorized bounds.

## 13. Large Request Bodies: Limit Before, During, and After Parsing

For `POST /v1/products/bulk-import`, cost is not only on responses. Consumers must serialize data; servers must receive, possibly decompress, parse, validate, and write it. Even an authenticated caller can send an oversized or overly complex request that exhausts worker CPU/memory.

### 13.1. Body Size Differs from Content Complexity

A 2 MiB JSON request can be:

- One long description string that is fairly cheap to parse.
- Tens of thousands of small objects driving up allocations.
- Deeply nested arrays forcing deep parser/validator traversal.
- Very long numeric strings making numeric parsing or schema validation expensive.
- Small compressed data that decompresses into hundreds of MiB.

Thus "max request body = 10 MiB" **does not replace** limits on item count, nesting depth, field length, data types, and processing time.

### 13.2. An Illustrative Input Profile

| Limit | Example Value | Enforcement Layer |
| --- | --- | --- |
| Max encoded request body | 5 MiB | Gateway/HTTP parser, accounting for content encoding |
| Max decompressed request body | 10 MiB | Decompression stream and parser |
| Max items | 2,000 products | Request schema/validation |
| Max nesting depth | 8 | JSON parser/validation policy |
| Max string length | Per field | Validation schema |
| Max processing deadline | Per import SLA | Ingress/worker |
| Max concurrent imports | Per tenant/workload | Scheduler/quota |

These are examples, not default security standards. Measure **bodies after transfer/content decoding**, avoiding reliance solely on `Content-Length` since clients can send chunked data or inaccurate/missing lengths.

### 13.3. HTTP Statuses for Limit Violations

| Scenario | Suitable Status | Behavior |
| --- | --- | --- |
| Request content exceeds server's accepted limit | `413 Content Too Large` | Reject per policy; may include `Retry-After` if the limit is temporary |
| Unsupported request content type | `415 Unsupported Media Type` | Consumer adjusts media type/coding per contract |
| Syntactically valid JSON exceeds business `maxItems` | `422 Unprocessable Content` or `413` per rules | Publish specific error code |
| No response representation matches `Accept` | `406 Not Acceptable` may fit | Consumer adjusts content negotiation |
| Rate/cost quota exceeded | `429 Too Many Requests` | Backoff and retry budget; do not artificially split to evade quota |
| Malformed JSON request | `400 Bad Request` | Do not retry verbatim |

**`413` applies to request content received by the server**, not as a mandatory status meaning "upstream response was too large." If an import proxy fetches an external file that is too large, define an appropriate business error.

### 13.4. Stream and Enforce Practical Limits

If you read the entire request into memory before checking `body.length`, the server may already over-allocate before rejecting. Better:

```text
HTTP ingress
  -> byte limit before parsing
  -> decompression with max decoded bytes + CPU/time budget
  -> parser with depth/item/string limits
  -> schema + permission checks
  -> bounded batches / async import when needed
```

For large endpoints, consider **separate file upload** via a managed resource followed by async job processing. Returning `202 Accepted` with job status does not mean request bodies can be unbounded: file ingestion still needs quotas, authorization, and abuse prevention.

## 14. Designing a Performance Budget per Endpoint

To turn "the API must be fast" into a testable requirement, use a **load-profile performance budget**:

```yaml
endpoint: "GET /v1/products"
profile: "mobile-product-list"
assumptions:
  maxPageItems: 50
  fields: [id, name, price, thumbnailUrl]
  clientNetwork: "mobile-shaped test profile"
budgets:
  maxUncompressedJsonBytesPerPage: 65536
  targetEncodedResponseBytesP95: 16384
  targetServerSerializeMsP95: 8
  targetServerLatencyMsP95: 180
  targetClientParseMsP95: 15
constraints:
  maxQueryComplexity: "documented policy"
  authenticatedFieldProjection: true
```

These numbers describe **a hypothetical budget**. This configuration is not a tool standard, nor should it be taken as reasonable thresholds for all projects. In production, set targets from real SLOs, devices, and network profiles.

### 14.1. Distinguish Hard Limits from Targets

| Type | Example | What the System Must Do |
| --- | --- | --- |
| **Hard limit** | Never return more than 100 items/page | Enforce via validation/server policy |
| **Hard request limit** | Max upload 5 MiB | Reject before excessive resource consumption |
| **Performance target** | p95 serialize under 8 ms on benchmark hardware | Measure against defined dataset/load, alert on drift |
| **Experience target** | Time to usable screen p95 under 2 seconds | Measure end-to-end by client/network |
| **Capacity budget** | X serialize CPU-seconds/sec at traffic Y | Load testing/monitoring and capacity planning |

Do not turn a p95 target into a **mandatory HTTP error status** on individual requests; latency targets are typically SLOs or sample-based test criteria, whereas hard byte limits are directly enforceable rules.

### 14.2. Measuring p95 Properly

If p95 of `serializedBytes` is 60 KiB, roughly 95% of observations do not exceed that threshold within the **defined measurement set**—it does not mean every response is under 60 KiB. Document:

- Measurement window/time.
- Endpoint, status, tenant, and client segment.
- Page size, data shape, and cache hit/miss.
- Concurrency level and load pattern.
- Whether timed-out, retried, or failed requests are included in statistics.

Measuring only `2xx` successes makes dashboards look rosy under overload because hard requests fail out. Inspect **error rate and saturation** alongside latency.

## 15. Worked Example: From 10,000 Products to One Useful Page

Suppose a web page only needs to show the **first 100 products**. The team compares two designs. All sizes are **illustrative hypothetical figures**, not real benchmark results.

### 15.1. Before Optimization

```text
Endpoint: GET /v1/products
Returns:  10,000 products
Per row:  avg 200 JSON bytes uncompressed
JSON:     approx 2,000,000 bytes (excluding envelope)
Gzip:     assume 300,000 bytes remaining
```

On a usable 8 Mb/s link, the **300,000-byte gzip body** has an ideal transfer time around:

\[
\frac{300,000 \times 8}{8,000,000}=0.30\ \text{seconds}
\]

Even though only 100 products are needed, the backend queries/maps/serializes **10,000 records**, and the client decompresses and parses the entire response. Beyond network time, if each row creates many nested objects, memory and CPU can exceed the gzip body size considerably.

### 15.2. After Optimization

```text
Endpoint: GET /v1/products?limit=100&fields=id,name,price
Returns:  up to 100 products
Per row:  avg 160 JSON bytes uncompressed
JSON:     approx 16,000 bytes (excluding envelope)
Gzip:     assume 4,000 bytes remaining
```

With 4,000 bytes at the same 8 Mb/s:

\[
\frac{4,000 \times 8}{8,000,000}=0.004\ \text{seconds}
\]

Comparison:

| Quantity | Before | After | Hypothetical Change |
| --- | ---: | ---: | --- |
| Rows returned | 10,000 | 100 | 99% reduction |
| Serialized JSON body (est.) | 2,000,000 B | 16,000 B | 99.2% reduction |
| Gzip encoded bytes (assumed) | 300,000 B | 4,000 B | ~98.7% reduction |
| Ideal body transfer time at 8 Mb/s | 0.300 s | 0.004 s | ~0.296 s reduction |
| DB/serialize/parse work | Processes 10,000 rows | Can process ~100 rows if projection pushed down | **Must measure**, do not extrapolate linearly by row count |

The right conclusion is **not** "the API is 75× faster." Only the **hypothetical body transfer time** dropped from 0.300 to 0.004 seconds (75×); total latency still includes fixed costs, queries, TLS, and client rendering. In return, consumers wanting all 10,000 products must traverse **multiple pages**, with different total RTT and caching behavior.

### 15.3. Optimizations Can Alter Semantics

Previously, consumers assumed `GET /products` returned **all data**. Switching the default to 100 items without documenting it in the contract can leave consumers **missing data** and wrongly concluding "only 100 products exist."

Solutions:

- Publish pagination and `nextCursor`/`hasMore` metadata.
- Version or announce deprecation if changing default behavior affects existing clients.
- Include `totalCount` only when needed, recognizing count queries can be costly.
- Test that clients genuinely paginate and do not treat a page as final when `hasMore=true`.

**Do not save bytes by silently truncating data promised to consumers.**

## 16. How to Benchmark Fairly and Reproducibly

### 16.1. Form a Hypothesis Before Testing

Example:

> By applying projection and page size 50 instead of returning the full collection, we expect to reduce raw JSON bytes and serialization CPU on `GET /products`, while improving mobile client parse time without raising errors or DB p95 beyond acceptable bounds.

Stating a **falsifiable** hypothesis prevents cherry-picking favorable metrics after measuring.

### 16.2. Benchmark Matrix

| Variable | Values to Explore |
| --- | --- |
| Item count | 1, 10, 50, 100, 1,000, 10,000 |
| Shape | Flat objects, nested objects, nullable fields, child lists |
| Text | ASCII, Vietnamese, emoji, long strings, strings requiring escaping |
| Codec | JSON identity, JSON gzip, JSON Brotli if supported |
| Compression level | CPU-balanced and size-focused settings |
| Client | Desktop browser, lower-end mobile device, backend SDK |
| Network | LAN, throttled bandwidth, high RTT, controlled packet loss |
| Cache | Cold cache, warm cache, `304` revalidation |
| Concurrency | 1, normal load, peak/burst load |
| Status | `2xx` success, `4xx` short errors, `5xx`/timeouts |

### 16.3. Practical Procedure

1. **Preserve functional equivalence.** Compare identical business data and projections when isolating codec effects. If both page size and compression change, record them as two variables.
2. **Generate a representative dataset** with realistic variation. 100,000 identical objects compress unrealistically well.
3. **Warm up** VM/JIT/caches, or measure cold-start explicitly if required.
4. Use high-resolution timers; collect many samples, p50/p95/p99, variance, and error counts.
5. Measure both server spans and client browser/network; separate `dbMs`, `serializeMs`, `compressMs`, `encodedBytes`, and `parseMs`.
6. Apply realistic concurrency; watch CPU/heap/GC, queueing, and saturation.
7. Verify correctness: no truncated data, no semantic drift on nulls/decimals/timestamps, no field leaks.
8. Re-run through deployed CDN/gateway layers since intermediaries can alter compression, headers, or buffering.

### 16.4. Benchmark Record Structure

```json
{
  "scenario": "product-list-50-gzip",
  "route": "GET /v1/products",
  "itemsReturned": 50,
  "jsonUtf8Bytes": 12500,
  "contentEncodedBytes": 3400,
  "serverSerializeMs": 3.8,
  "serverCompressMs": 1.1,
  "clientParseMs": 2.4,
  "sampleType": "illustrative-single-sample"
}
```

Numbers here illustrate the **measurement schema**, not an actual benchmark run. For formal reporting, also store timestamp, codec version, device class, network profile, concurrency, sample size, and histograms rather than a single record.

### 16.5. Distinguish CPU Time, Wall Time, and Event-Loop Blocking

If serialization takes 10 ms wall time, that does not automatically mean 10 ms CPU on one core, especially with I/O, async work, or multithreading. Conversely, synchronous `JSON.stringify` in Node.js occupies the event loop, slowing down **other concurrent requests**. Measure event-loop delay, GC, CPU utilization, and multi-request latency.

**A fast isolated microbenchmark does not prove good production p99** when heap pressure, contention, and network conditions differ.

## 17. Optimization Strategies by Actual Bottleneck

### 17.1. If Database Is Slower Than Serialization

Prioritize:

- Query/index tuning for permitted filters and sorts.
- Eliminating N+1 / lazy fetches during serialization.
- Limiting rows and columns returned from the database.
- Avoiding expensive `count(*)` queries when clients do not need exact totals.
- Caching eligible data per freshness and authorization policies.

Switching JSON to a binary codec here may trim only a tiny fraction of total latency.

### 17.2. If Serialization/Compression CPU Is the Bottleneck

Consider:

- Smaller, explicit DTOs/projections.
- Simplifying custom mappers and eliminating intermediate objects.
- Testing different serializers/codecs/compression levels **on real workloads**.
- Compressing at the right layer to avoid double compression.
- Using streaming or worker pools where framework-supported and tested.
- Bounding concurrency and prioritizing requests with deadlines.

Do not immediately switch all responses to binary formats when most clients only fetch 20 items.

### 17.3. If Network Is the Bottleneck

- Reduce rows/fields and avoid embedding large media inline.
- Enable suitable `Content-Encoding` on compressible text responses above threshold.
- Leverage caching/ETag/`304` within permission and freshness rules.
- Use pagination/cursors and UI-driven lazy loading.
- Cut unnecessary round trips; use bounded batching where benefits outweigh peak memory.

### 17.4. If Client Parse/Render Is the Bottleneck

- Keep schemas concise and avoid accumulating every page into one unbounded state array.
- Use pagination/virtualized lists instead of rendering tens of thousands of DOM nodes at once.
- Avoid parsing huge responses on the main thread when workers/streaming are viable.
- Avoid unnecessary multi-layer deep copies of objects.
- Measure **time to interactive/usable**, not just network speed.

### 17.5. If the Response Genuinely Needs the Full Dataset

For full reconciliation exports, do not try to make a synchronous collection API "fast" by **dropping records**. Consider:

- `POST /exports` returning `202 Accepted`.
- An operation status resource tracking progress and terminal state.
- Bounded CSV/NDJSON files streamed to storage with authorized downloads.
- Chunking/checkpoints/restart and checksums if the workflow requires them.

This is a **different architectural choice**, not merely adjusting `limit`.

## 18. HTTP Contract: Body Bytes, Headers, and Errors

### 18.1. Compressed Page Request

```http
GET /v1/products?limit=50&fields=id,name,price HTTP/1.1
Host: api.catalog.example
Accept: application/json
Accept-Encoding: gzip, br
Authorization: Bearer <access-token>
```

```http
HTTP/1.1 200 OK
Content-Type: application/json; charset=utf-8
Content-Encoding: gzip
Vary: Accept-Encoding
Cache-Control: private, no-cache
ETag: "products-projection-v2-gzip"

<gzip-compressed JSON bytes>
```

The body in the example is a **placeholder describing binary data**, not literal JSON. In live execution, HTTP clients decompress before parsing JSON. For APIs with user/tenant-specific access, shared caches must be blocked or explicitly partitioned—adding `Vary: Accept-Encoding` alone is not enough.

### 18.2. Headers Do Not Directly Report "Raw JSON Size"

- `Content-Type` states the **representation media type**, e.g., `application/json`.
- `Content-Encoding` states the **coding applied to the representation**, e.g., `gzip`.
- `Content-Length`, if present, is the **encoded message content byte count**, not JSON character count.
- `Transfer-Encoding` in HTTP/1.1 relates to transport framing; `chunked` is not a content encoding.
- `Vary` guides caches on request headers that affect representation selection.
- `ETag` is a validator for the selected representation and must remain consistent across encoding/projection variants.

**Do not estimate total network cost from `Content-Length` alone**, ignoring TLS, HTTP framing, retransmissions, or auxiliary calls—though it remains a useful signal for content-encoded body size when present.

### 18.3. Returning Structured Errors for Payload Limits

```http
HTTP/1.1 413 Content Too Large
Content-Type: application/problem+json
Cache-Control: no-store
X-Request-Id: req-7291

{
  "type": "https://api.catalog.example/problems/request-too-large",
  "title": "Request content exceeds limit",
  "status": 413,
  "code": "REQUEST_BODY_TOO_LARGE",
  "detail": "The request exceeds the input size limit for this endpoint."
}
```

The body uses **Problem Details (RFC 9457)** with `type`, `title`, `status`, and `detail`; `code` is an **example API extension**, not a required RFC field. Clients should branch on HTTP status and stable codes/types rather than parsing localized detail messages to decide whether to split or retry.

### 18.4. When Should Errors Not Be Retried?

`413`, `415`, and `422` caused by invalid input require the consumer to **modify the request or choose another workflow**, not retry verbatim. `429` may be retried boundedly, respecting `Retry-After` and quotas; `503` also requires checking idempotency/side effects. Large responses do not justify opening hundreds of parallel client requests to "download faster" when the server publishes rate/concurrency limits.

## 19. OpenAPI 3.1: Expressing Payload Budgets in the API Contract

Abbreviated collection example:

```yaml
openapi: 3.1.0
info:
  title: Catalog API
  version: "1.0"
components:
  schemas:
    ProductSummary:
      type: object
      required: [id, name, price]
      properties:
        id: {type: string}
        name: {type: string, maxLength: 200}
        price:
          type: object
          required: [amount, currency]
          properties:
            amount:
              type: string
              pattern: '^[0-9]+(\.[0-9]{1,2})?$'
            currency:
              type: string
              enum: [VND]
        thumbnailUrl: {type: string, format: uri-reference}
    ProductList:
      type: object
      required: [items, page]
      properties:
        items:
          type: array
          maxItems: 100
          items: {$ref: "#/components/schemas/ProductSummary"}
        page:
          type: object
          required: [hasMore]
          properties:
            hasMore: {type: boolean}
            nextCursor: {type: [string, "null"]}
paths:
  /v1/products:
    get:
      operationId: listProducts
      description: >
        Returns up to limit authorized items in one page.
        The fields id,name,price are always included; thumbnailUrl may be
        requested per allowlist if available. Cursor binds to the
        authenticated filter/sort and scope. JSON may be content-encoded
        with gzip/br per negotiation.
      parameters:
        - name: limit
          in: query
          schema: {type: integer, minimum: 1, maximum: 100, default: 20}
        - name: fields
          in: query
          description: >
            Allowlisted projection; always includes id,name,price.
            May add thumbnailUrl; does not grant extra permissions.
          schema: {type: string}
        - name: cursor
          in: query
          schema: {type: string}
      responses:
        "200":
          description: A page of viewable products
          headers:
            ETag:
              description: Representation validator
              schema: {type: string}
            Vary:
              description: Headers affecting representation/caching
              schema: {type: string}
          content:
            application/json:
              schema: {$ref: "#/components/schemas/ProductList"}
        "304":
          description: Stored representation remains valid for conditional request
        "400": {description: Invalid query parameter}
        "401": {description: Missing valid authentication}
        "403": {description: Insufficient permission to view collection/fields}
        "429": {description: Quota exceeded}
```

This is an **illustrative fragment**, omitting `securitySchemes`, Problem Details schemas, full filters/sorts, rate-limit headers, and projection variants. Nor does it automatically enforce a `maxResponseBytes` at HTTP level: **OpenAPI schemas and runtime performance budgets are two separate control layers**.

### 19.1. Do Not Let Schemas Mismatch Projections

In the fragment above, `ProductSummary` requires `id,name,price`. If the real API allowed `fields=id,name` and omitted `price`, the response would **no longer match this schema**. Three options exist:

1. Constrain projections so **required fields always remain**, as in this OpenAPI example.
2. Define separate schemas for each supported projection/profile.
3. Model optional fields with clear rules so code generators do not assume presence.

This lesson chooses **option 1** for the fragment; if a consumer needs `fields=id,name` to omit `price`, the API should **use another schema profile** or update the schema/contract first. **Never silently omit required fields just to save bytes.**

### 19.2. `maxItems` Does Not Equal Max Byte Length

`maxItems: 100` bounds **item count**, not per-string/per-field byte sizes. Long product names, new nested fields, or Unicode can push the body past expectations. To enforce hard byte limits, check in the serializer/output pipeline with clear error handling rather than discovering an overrun halfway through streaming.

### 19.3. Compatibility Rules

| Change | Potential Impact |
| --- | --- |
| Adding an optional response field | Increases bytes/CPU; older clients ignore it if tolerant of unknown fields |
| Removing a previously required field | Breaking change for consumers, not just an optimization |
| Changing decimal string to number | Alters precision, parsing, and schema |
| Enabling gzip/br | Requires proper content negotiation and proxy/client support |
| Switching JSON array to NDJSON | Changes media type, parser, and error handling |
| Lowering default page size | Older clients may miss records if unaware of pagination |
| Changing ETag/Cache-Control | Alters caching/freshness and conditional requests |
| Adding field projection | Needs allowlist, authz, schema, and cache variants |

**Performance is part of the contract, yet must never be optimized by breaking the data contract without version management.**

## 20. Common Mistakes and How to Fix Them

| Wrong Claim | Why It Is Wrong | Fix |
| --- | --- | --- |
| "`JSON.stringify(obj).length` equals HTTP bytes." | JavaScript `length` counts UTF-16 code units | Measure UTF-8 bytes after serialization and encoded bytes separately |
| "Gzip is 80% smaller so the whole API is 80% faster." | CPU, queries, parsing, RTT, and fixed costs remain | Measure total latency/capacity and codec costs |
| "Small JSON response means the DB must be fast." | Queries can scan/sort huge row counts | Measure rows scanned, query plans, and DB time |
| "`Content-Length` is always present and equals uncompressed JSON size." | Can be absent; under gzip it measures encoded content | Measure by actual content/transfer encoding |
| "Renaming all fields to one letter gives huge gains." | Breaks schemas/readability; gzip already compresses repeated keys | Prioritize projection and pagination |
| "Omitted JSON fields cost the server nothing to read." | Full entities may still be loaded before serialization | Push projection down to queries/mapping |
| "Enable Brotli at max level for every response." | CPU/latency/heap can degrade; tiny bodies can grow | Benchmark codecs and levels by payload size |
| "Streaming always cuts total bytes." | Streaming mainly changes buffering/latency profiles | Use streaming where appropriate; measure backpressure and EOF |
| "HTTP/2 fixes large object graphs automatically." | Framing/flow control does not shrink JSON | Bound records/fields and memory |
| "Base64 only adds a tiny bit." | Inflates raw size ~33.3% before overhead | Use separate media resources when sensible |
| "`304` means the backend does nothing." | Authz/version checks and HTTP overhead remain | Measure cache hit/revalidation cost |
| "`Cache-Control: no-store` yet expecting `304` from cached body." | `no-store` forbids storing responses for reuse per cache semantics | Use `private`/`no-cache` when revalidation is permitted |
| "Stripping `null` fields never breaks clients." | Missing and null can differ semantically | Respect schema/semantics and versioning |
| "A 1 MiB request uses 1 MiB of RAM." | Objects/strings/buffers/GC add overhead | Measure peak heap under concurrency |
| "Checking `Content-Length` prevents decompression bombs." | Encoded bytes can be vastly smaller than decoded bytes | Bound both compressed/decoded bytes and parser complexity |
| "Returning all 50,000 rows for client filtering is convenient." | Forces server/client to process unneeded data | Filter/paginate on the API with permissions and indexes |
| "Measure p95 on successful responses only." | Hard requests may have timed out/failed | Report latency alongside error rate and saturation |
| "Binary always saves resources." | Client/tooling/schema/codec CPU trade-offs apply | A/B benchmark on real workloads |

## 21. Performance and Correctness Test Matrix

Run tests using **controlled datasets**, observable codecs/proxies, simulated network profiles, and performance counters. Concrete numeric thresholds come from your real system's contract; the IDs below describe conditions to verify.

| ID | Test Condition | Expectation |
| --- | --- | --- |
| PERF-01 | Short ASCII JSON | Serialized UTF-8 byte length calculated accurately |
| PERF-02 | JSON with Vietnamese and emoji | JS `string.length` not mistaken for UTF-8 bytes |
| PERF-03 | Strings with newlines, quotes, backslashes | Bytes measured after JSON escaping, not raw input |
| PERF-04 | Pretty-printed vs. minified JSON | Identical semantics for compliant parsers; different byte lengths |
| PERF-05 | 1, 100, 10,000 items | Measure raw bytes/CPU/heap at real scale |
| PERF-06 | Dataset with many repeated field names | Measure gzip/br ratio without assuming a fixed ratio |
| PERF-07 | High-entropy dataset with low repetition | Compression ratio drops or inflates; policy avoids wasteful compression |
| PERF-08 | Tiny payload | Evaluate compression threshold; do not enable codec blindly |
| PERF-09 | Client sends `Accept-Encoding: gzip` | Return only negotiated coding |
| PERF-10 | `Content-Encoding: gzip` response | Body is valid gzip; client decompresses and parses cleanly |
| PERF-11 | Compressed response with `Content-Length` | Length matches actual content-encoded message bytes if present |
| PERF-12 | Streaming response of unknown upfront length | No bogus `Content-Length` or truncated body |
| PERF-13 | Cache variants gzip vs. identity on same URI | `Vary`/ETag/cache keys separate variants accurately |
| PERF-14 | Matching `If-None-Match` | `304` without body; authz and cache policy upheld |
| PERF-15 | `no-store` for sensitive data | Stored representation never reused |
| PERF-16 | `GET /products?limit=20` | Never exceeds page limit; pagination metadata consistent |
| PERF-17 | Cursor across multiple pages | No lost/duplicate items beyond documented semantics; no tenant bleed |
| PERF-18 | `fields=id,name,price` | Only permitted fields returned matching schema; no internal field leaks |
| PERF-19 | Caller requests forbidden field | Field-level authz blocks it, not merely hidden in UI |
| PERF-20 | Selective filter scanning many rows | DB scan/latency measured and budgeted |
| PERF-21 | Serializer touches lazy relations | Detect N+1 and bound query count |
| PERF-22 | 100 concurrent large requests | Peak heap/GC/CPU/concurrency limits stay within budget |
| PERF-23 | Mobile client parses large JSON | Measure parse/render latency and main-thread blocking |
| PERF-24 | Client parses Unicode/decimal JSON | No type corruption, precision loss, or encoding errors |
| PERF-25 | NDJSON stream | Parser reads line by line; media type documented |
| PERF-26 | Stream cut mid-item | Consumer detects incomplete result, never marks success |
| PERF-27 | Slow-reading client | Backpressure prevents unbounded buffer growth |
| PERF-28 | Client aborts stream | Server stops processing and frees resources per policy |
| PERF-29 | Streaming JSON array | Consumer never treats partial body as complete JSON |
| PERF-30 | Already compressed JPEG re-gzipped | Measure CPU/bytes, never assume improvement |
| PERF-31 | Binary media in Base64 | Byte overhead matches `4ceil(n/3)` |
| PERF-32 | Request body exceeds max encoded bytes | Rejected per contract before allocating huge buffers |
| PERF-33 | Small gzip request expanding hugely | Blocked by max decoded bytes / decompression budget |
| PERF-34 | Deeply nested JSON or excessive items | Parser/schema budgets enforced |
| PERF-35 | Unsupported request content type | `415` and stable error code |
| PERF-36 | Measure p95 with errors and timeouts | Dashboards do not cherry-pick `2xx` to hide saturation |
| PERF-37 | Changing compression level | Compare serialize CPU / encoded bytes / p95, not just ratio |
| PERF-38 | Cold cache vs. warm cache | Metrics isolated, never extrapolating from best-case state |
| PERF-39 | Strong ETag across encodings of same resource | Validator semantics intact, no mixing byte variants |
| PERF-40 | Response projection evolves across versions | Older consumers tested for compatibility |
| PERF-41 | Export too big for synchronous endpoint | Uses async/streaming per contract, never truncates silently |
| PERF-42 | Token in header, PII in body | Telemetry never logs raw payloads/tokens when measuring bytes |
| PERF-43 | Fixed-precision decimal price | Optimizations preserve price semantics |
| PERF-44 | Endpoint returns `429` over quota | Consumer backs off instead of opening parallel requests |
| PERF-45 | Traffic spike | Check p99/CPU/heap and load-shedding effectiveness |
| PERF-46 | HTTP cache with differing `Accept` headers | Never swaps JSON/Protobuf between clients |
| PERF-47 | Large Unicode / long strings in queries | Hard limits and budgets enforced in bytes and fields |
| PERF-48 | Unauthorized user knows cursor/report ID | Cannot read other tenant data via paging/cache |

### 21.1. Given–When–Then Acceptance Criteria

```text
AC-PERF-01: Page limit and schema
Given caller is authorized to read ProductSummary
And   endpoint publishes a maximum limit of 100
When  client calls GET /v1/products?limit=20
Then  response contains at most 20 items
And   includes page.hasMore/nextCursor per contract
And   does not include internalSupplierComment

AC-PERF-02: Compression and byte length
Given client sends Accept-Encoding: gzip
And   server selects gzip for the JSON response
When  client receives the message
Then  Content-Encoding is gzip
And   body bytes decompress to JSON matching the schema
And   Content-Length if present matches encoded content byte count
And   cache handling honors Vary: Accept-Encoding

AC-PERF-03: Payload limit
Given max decoded request body is configured
When  client sends a compressed body expanding past the limit
Then  ingress stops reading/decompressing per budget
And   does not parse/allocate the oversized body
And   response has a stable error code without logging sensitive payloads

AC-PERF-04: Streaming avoids false success
Given API is streaming multi-record NDJSON
When  upstream fails after sending part of the body
Then  consumer detects an incomplete stream per protocol
And   does not mark the dataset complete
And   telemetry records stream failure

AC-PERF-05: Capacity under load
Given fixed dataset, network profile, and concurrency
When  comparing baseline against projection/pagination
Then  raw and encoded byte metrics are measured independently
And   server serialization CPU, heap, and p95/p99 are recorded
And   data correctness and permissions remain unchanged
```

**Asserting only "JSON response is smaller" is insufficient**: verify **data accuracy and permissions**, zero truncation/precision loss, and end-to-end performance improvements against stated goals.

## 22. Case Scenarios and Solutions

### Scenario A — "JS Length Equals Content-Length"

A developer computes `Content-Length = JSON.stringify(payload).length` for a response containing Vietnamese text and emoji.

**Solution:** `string.length` counts UTF-16 code units. Measure UTF-8 bytes after serialization; if gzipped, use the **encoded content** length. When streaming with unknown upfront length, do not set `Content-Length` arbitrarily—let the HTTP stack handle framing.

### Scenario B — "Enabled Gzip, Yet API Still Slow"

Wire bytes drop 80%, yet p95 latency barely changes.

**Solution:** Measure query, mapping/serialization, compression CPU, TTFB, network transfer, and client parse. If query/serialization takes 500 ms while network savings are 40 ms, gzip alone yields little overall gain. Optimize returned data and DB queries first.

### Scenario C — "Rename All Fields to x, y, z"

A team wants to shrink JSON without benchmarking.

**Solution:** Field names are part of the contract; renaming can break clients. Repeated field names already compress well. Measure post-gzip benefit and prioritize field projection, pagination, and lazy media instead of sacrificing semantics.

### Scenario D — "Filtered Fields in JSON, Yet DB Still Slow"

Response only includes `id,name`, yet database query time and p95 stay high.

**Solution:** Projection is happening after loading full entities. Push column selection down to the query, inspect N+1/lazy mapping, review query plans and allocations, then re-benchmark.

### Scenario E — "API Caps Gzip Requests at 1 MB, So It's Safe"

A 1 MiB compressed request body decompresses into 800 MiB of JSON.

**Solution:** Enforce max **decompressed bytes, nesting depth, element count, time/CPU**, and stream limits. Compressed `Content-Length` does not reflect post-decompression weight. Reject before resource exhaustion.

### Scenario F — "GET Products Returns One Million Items"

A mobile app only shows 20 products per screen.

**Solution:** Use pagination/cursors, projection, and indexes; consider caching/ETag and lazy loading. Returning 20 items cuts both server and client work, not just gzip bytes; check compatibility if the old API promised a full list.

### Scenario G — "Base64-Encoding a 5 MB Image in JSON"

A JPEG embedded in JSON slows mobile parsing down.

**Solution:** Base64 inflates raw size by ~33.3%. Consider moving the image to a dedicated media resource with caching and permissions, lazy-loaded when needed; weigh the extra request against total page performance via benchmarks.

### Scenario H — "Truncated NDJSON Stream Still Shown as Complete"

The client processes 200 records before the connection closes without an end signal, yet the UI reports download complete.

**Solution:** Define an EOF/terminal marker protocol or record count/checksum where needed, detect truncated streams, and support resume/checkpoints. A `200` status sent upfront does not guarantee the tail of the body succeeded.

### Scenario I — "Unscoped Cache"

A gateway keys cache purely by URL and returns tenant A's response to tenant B because both sent `GET /products?limit=20`.

**Solution:** This is a severe security bug. Partition caches by principal/tenant when appropriate or disallow shared caching of sensitive data; still authorize each request. `Vary: Accept-Encoding` does not provide tenant isolation.

### Scenario J — "Great p95 Because Timeouts Were Dropped"

A dashboard computes latency only for `200`, excluding `504` responses.

**Solution:** Track latency alongside error rates, timeouts, traffic, and saturation; analyze both success/error cohorts and end-to-end behavior. Never claim performance gains from a distribution with hard requests stripped out.

### Scenario K — "Brotli Beat Gzip in a Microbenchmark"

Across 10,000 identical objects, `br` saves 15% more bytes yet raises CPU significantly. Production experiences heavy bursts.

**Solution:** Benchmark with real data, real concurrency, CPU/heap, p95/p99, and network profiles. Using gzip, lower Brotli levels, or edge compression may be preferable. The **best codec** depends on trade-offs.

### Scenario L — "Lowered Default Page Size Without Telling Clients"

A new release returns 100 rows instead of all rows; old clients think nothing exists past row 100.

**Solution:** This is a breaking change if the old contract promised the entire set. Publish pagination, versioning/migration, `hasMore`/cursors, and test older consumers. Never silently alter semantics just to improve performance metrics.

## 23. Payload and Serialization Review Checklist

1. **Intended use:** How many rows and fields does the consumer actually need for a screen/task?
2. **Measurement points:** Are logical items, UTF-8 JSON bytes, encoded bytes, and network transfer tracked separately?
3. **Units:** Are MB/MiB, Mb/s/MB/s, and bytes vs. characters documented consistently?
4. **Serialization:** Have CPU/wall time, allocations, heap/GC, and N+1 mappings been measured?
5. **Client cost:** Have decompress/parse/render times been measured on target devices?
6. **Dataset:** Does testing cover Vietnamese/Unicode, nulls, nested objects, long strings, and realistic repetition?
7. **Pagination:** Are limits/cursors/filters/sorts stable, indexed, and quota-checked?
8. **Projection:** Are field allowlists and field-level authorization applied before serialization without breaking schemas?
9. **Content encoding:** Are gzip/br/identity negotiated properly with benchmarks and size thresholds?
10. **HTTP semantics:** Are `Content-Encoding`, `Content-Length`, `Vary`, `ETag`, and framing accurate?
11. **Cache:** Are `no-store`/`no-cache`/`private` and revalidation aligned with data sensitivity and freshness?
12. **Media:** Should binary images/files be separated from JSON Base64 with lazy-loading, caching, and permissions?
13. **Streaming:** Are backpressure, resource cleanup, deadlines, and truncated-stream detection implemented?
14. **Request limits:** Are max encoded/decoded bytes, max items/nesting, and error contracts enforced?
15. **Capacity:** Have peak concurrency, CPU-seconds/second, heap/GC, and burst p95/p99 been evaluated?
16. **Budget:** Are hard limits separated from performance SLOs, with device/network/load profiles defined?
17. **Observability:** Are bytes, serialize/parse/compress durations, error rates, and cache hits logged without leaking PII?
18. **Compatibility:** Is there a migration plan when changing media types, codecs, fields, paging, or JSON types?
19. **Security:** Do responses/caches/ETags avoid leaking tenant info or reflecting secrets into logs?
20. **Testing:** Do tests cover correctness, limits, gzip/ETag variants, streaming failures, and load testing?

## Key Takeaway

**Payload size is neither merely `JSON.stringify(...).length` nor merely gzipped wire bytes.** Separate **business data volume, post-serialization UTF-8 bytes, post-encoding bytes, transport cost, and in-memory object graphs**. Serialization, compression, decompression, parsing, and rendering all consume CPU, heap, and time—often growing rapidly when returning excessive rows or fields.

High-performing API design starts with **the right data for the right consumer**: bounded and paginated collections, authorized field projections, on-demand media loading, appropriate content encoding and caching/revalidation, and streaming/backpressure for genuinely large datasets. Next, **measure each stage independently, repeatedly, under realistic load**, set budgets, and verify compatibility. Only when these choices are captured in data contracts, HTTP semantics, and contract tests can you improve latency, resource usage, and bandwidth **without compromising integration correctness or security**.
