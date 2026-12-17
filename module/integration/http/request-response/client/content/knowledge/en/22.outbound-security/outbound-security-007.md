# Bounding Body Size, Read Time, and Post-Decompression Data

An HTTP client calling an external partner can receive HTTP 200 with header `Content-Length: 800`, yet the actual response arrives chunked and drags on forever. Another response carries a gzip body of just a few kilobytes that expands to hundreds of megabytes after decompression. A small JSON response can hold huge strings or deeply nested structures that exhaust parser memory and CPU. If you set only `connectTimeout=2s` or inspect only `Content-Length`, the system can still suffer **heap exhaustion, thread starvation, connection-pool depletion, CPU spikes, and service outages**.

This lesson belongs to the **Outbound Security** chapter of the `INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT` module, which focuses on designing reliable HTTP clients from URIs, headers, methods, and responses to authentication, timeouts, retries, connection management, and abnormal network testing. The focus here is protecting the **calling application** from untrusted responses: capping body size **before and after decompression**, wait times and full-body read durations, buffered bytes, and parsed data complexity, while distinguishing legitimate streaming from responses that hold connections open indefinitely.

> **Safety Invariant:** Every outbound operation needs a resource budget defined **before the request**: maximum incoming representation size, post-decoding/decompression size, parser memory/complexity, time to first byte, full-read time, and total deadline. Never trust headers declared by the upstream in place of counting actual bytes.

Numbers and API names in this lesson illustrate policy design and are **not mandatory limits for every system**. Examples use Java 17+, JDK `HttpClient`, and Spring `WebClient`/Reactor Netty; verify your exact connector and codec versions to know which layer performs decompression.

## 1. Why Are Outbound HTTP Client Responses Untrusted Data?

Even a TLS-authenticated partner using OAuth can suffer application bugs, proxy misconfigurations, or compromise. Responses can come from:

- External vendors or APIs capable of changing schemas and transfer rates.
- CDNs, reverse proxies, API gateways, load balancers, or service meshes.
- Broken backends, botched deployments, or services returning unexpectedly massive payloads.
- Attackers exploiting search, upload, or export parameters to make an API return abnormal data.
- Proxy HTML error pages replacing JSON, unterminated chunked streams, corrupted gzip, or archive bombs.

**TLS provides authentication and channel confidentiality/integrity, not a byte cap on what the peer may send.** Status `200 OK` does not guarantee a payload is small, parseable, or finishes in reasonable time. Status `500` does not guarantee a small error body either.

A system calling a product-listing API may accept 500 KiB of JSON; a `200` response expanding to 300 MiB after gzip is a **resource-contract violation** that must be rejected early without loading the entire body onto the heap.

### Protection Boundaries

```mermaid
flowchart TD
    A["Outbound GET /v1/products"] --> B["DNS / TCP / TLS / proxy"]
    B --> C["Receive response headers"]
    C --> D{"Validate status, type, declared length/coding"}
    D -->|Invalid| E["Cancel/close response per lifecycle"]
    D -->|Valid| F["Read representation bytes counting against quota"]
    F --> G["Decompress content coding if present"]
    G --> H["Count decoded bytes, rate, deadline"]
    H --> I["Parse JSON/XML or bounded stream"]
    I --> J["Schema and business response validation"]
    F -->|Exceeds raw cap| E
    H -->|Exceeds decoded cap / timeout| E
    I -->|Exceeds parser budget| E
```

This diagram is a **logical model**. In real clients, decompression may occur **beneath** the `WebClient`/`RestClient` API, so a hook inspecting `DataBuffer` may already see **post-decompression** bytes. Place quotas at each layer based on the bytes that layer actually observes.

## 2. Five Limit Types to Distinguish

| Limit | Unit | What Risk It Stops | What It Does Not Protect Against |
| --- | --- | --- | --- |
| **Encoded/representation byte cap** | Bytes before content decompression | Oversized wire body transfer | Tiny encoded gzip bomb |
| **Decoded byte cap** | Bytes after `Content-Encoding` decoding | Explosion after gzip/br/deflate | Parser allocating far more RAM/CPU than raw byte count |
| **Buffer/memory cap** | In-memory bytes at one point | `byte[]`, `String`, aggregated buffers exceeding heap | Unbounded CPU or processing duration |
| **Parser complexity cap** | Depth, token/string/number length, object count | Deeply nested JSON/XML and allocations | Slow networks and compression bombs |
| **Time & throughput budget** | Milliseconds, bytes/second | Slow TTFB, drip-feed, infinite read blocks | Small malformed bodies or abusive parser inputs |

In practice you may also need **total response bytes across a logical operation with retries**, **concurrent download limits**, **disk spool quotas**, **decompression ratio checks**, and **per-tenant/provider quotas**.

### Illustrative Budgets by Endpoint

| Response Type | Encoded Cap | Decoded Cap | Buffer / Parse | Total Deadline |
| --- | ---: | ---: | --- | ---: |
| Health/metadata JSON | 128 KiB | 256 KiB | 256 KiB; JSON depth ≤32 | 3 s |
| Product detail JSON | 512 KiB | 2 MiB | 2 MiB; JSON depth ≤64 | 5 s |
| Paginated list page | 2 MiB | 8 MiB | Avoid buffering entire list if streamable | 10 s |
| Partner error body | 32 KiB | 64 KiB | Redacted log ≤2 KiB | Within request deadline |
| Approved CSV export | Per contract, e.g., 64 MiB | Per contract, e.g., 256 MiB | Stream to file with disk quota | SLA-dependent |
| SSE/long-lived event stream | Per-event cap | Per-event cap | Finite queue/buffer | Dedicated lifetime/idle policy |

`KiB = 1024 bytes; MiB = 1024 KiB.` These values illustrate policy design; never copy them into code without sizing throughput, response schemas, streaming needs, and real capacity.

**Never set one global `MAX_RESPONSE_BYTES` across every endpoint.** A valid 8 MiB image needs a different policy from a 32 KiB error JSON; an SSE stream cannot share a 5-second completion deadline with REST JSON. Every exception must be approved per route/operation, never taken from an upstream-supplied header.

## 3. Do Not Confuse `Content-Length`, `Transfer-Encoding`, and `Content-Encoding`

HTTP layers multiple encodings:

```text
Original JSON (decoded):         20 MiB
     |
     | Content-Encoding: gzip
     v
Gzip representation bytes:       80 KiB
     |
     | HTTP/1.1 Transfer-Encoding: chunked (if used)
     v
HTTP message chunks + framing:   80 KiB + overhead
     |
     | TLS records, TCP/IP
     v
Actual bytes on the wire:        payload plus protocol overhead
```

- **`Content-Length`** describes the octets of the representation/message content under HTTP framing; when gzip content coding is used, the length is normally the **compressed size**, not decoded JSON.
- **`Transfer-Encoding: chunked`** is HTTP/1.1 framing; clients typically strip chunk headers/trailers before handing the content stream to the application. Never estimate decoded size from chunk count.
- **`Content-Encoding: gzip`** is metadata describing representation content coding. After decoding, byte count can grow dramatically.
- **`Accept-Encoding`** is a request header negotiating preferred content coding; it is **not** a safety boundary because servers/proxies can send unexpected codings.
- In **HTTP/2**, framing uses `DATA` frames without HTTP/1.1 chunked transfer coding. You still must count body bytes and bound decoded payloads.

### Why Is `Content-Length` Only an Early Check?

You can fail fast when a valid `Content-Length` header exceeds the encoded cap, yet:

1. The header may be absent, such as in chunked streams or HTTP/2 responses omitting length.
2. Bodies may come from non-compliant upstreams/gateways; never trust headers as the sole quota.
3. With gzip, `Content-Length = 80 KiB` can still expand to 20 MiB.
4. When a proxy decompresses before the client, the header may be removed or rewritten; quotas must measure the bytes actually observed.
5. Invalid, duplicate, or conflicting headers must be rejected/normalized by the HTTP stack per RFC; **never hand-parse risky framing** in business code.

Beyond checking the header, the client must **always count actual received bytes** and abort immediately on overflow. Unknown-length streams must be stopped without reading until EOF.

### Content Codings Are Also Untrusted Input

Responses you may encounter:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Content-Encoding: gzip
Content-Length: 81920
```

```http
HTTP/1.1 200 OK
Content-Type: application/json
Content-Encoding: br
```

If a client supports only gzip and the server sends `br`, never ignore the header and parse compressed bytes as JSON. Reject unsupported content codings per contract or configure decoders with matching limits/policies. Stacked content codings must be decoded in **exact reverse order**, never assuming every app meets only one layer. Under strict policies, **reject stacked codings** if the API does not need them.

For APIs needing only small JSON, sending `Accept-Encoding: identity` reduces auto-decompression risk, yet you must still count bytes because upstreams can ignore negotiation. Never remove protections just because the request sent `identity`.

## 4. High Compression Ratios and Decompression Bombs

A `gzip bomb` can consist of highly repetitive data. To transmit 1 MiB decoded, a server needs only a tiny encoded ratio; with ultra-compressible data, the expansion factor can be extreme.

```text
Compressed body:        12 KiB
Decoded body:           48 MiB
Expansion ratio:      4096 : 1

If checking only Content-Length <= 1 MiB:    PASS (protection fails expectation)
If counting decoded bytes with 4 MiB limit:  BLOCK early
```

**A decoded byte cap is the primary defense** guarding decoder output. An **expansion-ratio cap** can add supplementary alerting/blocking, yet never replaces a decoded cap:

- Small payloads can legitimately achieve high compression ratios.
- The `decoded/encoded` ratio near zero encoded bytes is unstable.
- A very large encoded body with a low ratio can still exhaust memory/disk.
- Nested archives/compression require multi-layer quotas plus entry-count and depth limits.
- Decoders can burn substantial CPU before emitting much output; enforce **deadline/CPU/concurrency budgets** too.

As an extra rule, you can evaluate expansion ratios only after reading at least 4 KiB encoded and gathering sufficient statistics, rejecting when decoded bytes cross an **absolute threshold** or an abnormally high ratio for that endpoint policy. 4 KiB is illustrative to avoid false positives on tiny responses; test behavior against real valid payloads.

### Nested Compression and Archive Formats

`Content-Encoding: gzip` (HTTP content coding) **differs** from a `.zip` or `.tar.gz` file sent as `application/zip` or `application/octet-stream`.

For archive import/export:
- Cap **compressed file bytes**.
- Cap **total decompressed size across all entries**, not just per-entry size.
- Cap **entry count, nesting depth, and extraction time**.
- Guard against path traversal (`../`), unwanted symlinks, and file overwrites during extraction.
- Stream extraction rather than unpacking everything into RAM or an unquotaed directory.

Downloading a 2 MiB ZIP can unpack to >1 GiB across entries; protecting the HTTP gzip layer does not automatically protect subsequent archive extraction. Separate the two stages so you never inadvertently widen decoded HTTP quotas just because files are validly compressed.

## 5. Operation-Bound Policy Model Rather Than Response-Driven Limits

A sound design defines safe configuration per outbound route:

```java
import java.time.Duration;
import java.util.Set;

record ResponseBudget(
        long maxEncodedBytes,
        long maxDecodedBytes,
        int maxBufferBytes,
        int maxJsonDepth,
        Duration maxTimeToFirstByte,
        Duration maxIdleBetweenReads,
        Duration totalDeadline,
        Set<String> allowedContentCodings) {
    ResponseBudget {
        if (maxEncodedBytes <= 0 || maxDecodedBytes <= 0
                || maxBufferBytes <= 0 || maxJsonDepth <= 0
                || maxTimeToFirstByte.isNegative()
                || maxTimeToFirstByte.isZero()
                || maxIdleBetweenReads.isNegative()
                || maxIdleBetweenReads.isZero()
                || totalDeadline.isNegative()
                || totalDeadline.isZero()) {
            throw new IllegalArgumentException("Invalid response budget");
        }
        allowedContentCodings = Set.copyOf(allowedContentCodings);
    }
}
```

`ResponseBudget` is a **policy model**, not a timeout/byte-counting implementation itself. Putting limits inside a record does not mean the HTTP stack enforces them. Wire them at the **right layers** (transport, decompressor, codec, parser) and prove enforcement with tests.

Per-endpoint configuration example:

```yaml
outbound:
  partners:
    inventory:
      max-encoded-bytes: 1048576
      max-decoded-bytes: 4194304
      max-buffer-bytes: 2097152
      max-json-depth: 64
      time-to-first-byte: 3s
      idle-read-timeout: 2s
      total-deadline: 6s
      allowed-content-codings: [identity, gzip]
```

Limits are selected **before calling** based on provider/operation identity; never let an upstream return `X-Allow-Max-Bytes` or an error message to raise thresholds dynamically. Limits must hold across retries, and total data received across **all HTTP attempts** may warrant its own budget.

### Separate Error Categories in the Domain Layer

- `UPSTREAM_BODY_TOO_LARGE`: actual received bytes exceeded cap.
- `UPSTREAM_DECODED_BODY_TOO_LARGE`: post-decompression data exceeded cap.
- `UPSTREAM_UNSUPPORTED_CONTENT_CODING`: unsupported/disallowed `Content-Encoding`.
- `UPSTREAM_READ_TIMEOUT`: wait or read timeout exceeded.
- `UPSTREAM_MALFORMED_BODY`: corrupt gzip, unparseable JSON/XML, or contract violation.
- `UPSTREAM_RESOURCE_EXHAUSTED`: parser/CPU/memory/concurrency budget tripped.

Never automatically map these failures to HTTP `413 Payload Too Large` for the caller: 413 tells the caller **their request** was too large. In a gateway, map to `502`/`504` or a contract domain error, distinguishing invalid upstream responses from upstream timeouts and **never forwarding unbounded error bodies** to callers.

## 6. Reading Bodies with JDK `HttpClient` Without Unbounded Buffering

The following pattern suits **small JSON APIs**. It reads HTTP responses via `BodyHandlers.ofInputStream()`, rejects unsupported content codings, counts bytes at both **gzip input** and **post-decompression output**, and only then materializes a `byte[]`. `read()` aborts immediately on quota overflow instead of calling unbounded `BodyHandlers.ofByteArray()` or `InputStream.readAllBytes()`.

### Bounded Byte-Counting Wrapper

```java
import java.io.FilterInputStream;
import java.io.IOException;
import java.io.InputStream;
import java.util.Objects;

final class ResponseLimitExceededException extends IOException {
    ResponseLimitExceededException(String stage, long maximum) {
        super(stage + " exceeded " + maximum + " bytes");
    }
}

final class LimitedInputStream extends FilterInputStream {
    private final long limit;
    private final String stage;
    private long seen;

    LimitedInputStream(InputStream input, long limit, String stage) {
        super(Objects.requireNonNull(input));
        if (limit <= 0 || limit == Long.MAX_VALUE) {
            throw new IllegalArgumentException("Invalid byte limit");
        }
        this.limit = limit;
        this.stage = stage;
    }

    @Override
    public int read() throws IOException {
        byte[] single = new byte[1];
        int n = read(single, 0, 1);
        return n == -1 ? -1 : (single[0] & 0xff);
    }

    @Override
    public int read(byte[] destination, int offset, int length)
            throws IOException {
        Objects.checkFromIndexSize(offset, length, destination.length);
        if (length == 0) {
            return 0;
        }

        // Read at most remaining + 1 bytes to detect overflow right at cap.
        // Avoids over-reading a large buffer near the limit.
        long remaining = limit - seen;
        int requested = (int) Math.min((long) length, remaining + 1L);
        int n = in.read(destination, offset, requested);

        if (n > remaining) {
            throw new ResponseLimitExceededException(stage, limit);
        }
        if (n > 0) {
            seen += n;
        }
        return n;
    }

    long bytesSeen() {
        return seen;
    }
}
```

Right at the boundary, the wrapper attempts to read **one more byte** to distinguish valid EOF from overflow. If an extra byte arrives, it throws immediately; the connection/stream must be closed/canceled. This wrapper counts application-observed stream bytes—**not** TLS record/TCP overhead, HTTP/1.1 chunk framing, or proxy hops outside the HTTP client.

Other callers might use `skip()` or `transferTo()` on streams; if building a shared wrapper, override and test all read/skip paths so quotas cannot be bypassed. The flow below uses `read()`/`read(byte[])` directly.

### Bounding Encoded and Decoded Bodies

```java
import java.io.ByteArrayOutputStream;
import java.io.IOException;
import java.io.InputStream;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;
import java.util.Locale;
import java.util.zip.GZIPInputStream;

final class BoundedJdkJsonFetcher {
    static final long RAW_CAP = 1L * 1024 * 1024;
    static final long DECODED_CAP = 4L * 1024 * 1024;

    // Reuse client/connection pool; never create HttpClient per request.
    private static final HttpClient HTTP = HttpClient.newBuilder()
                .connectTimeout(Duration.ofSeconds(2))
                .followRedirects(HttpClient.Redirect.NEVER)
                .build();

    static byte[] fetch(URI fixedApprovedUri) throws Exception {
        HttpRequest request = HttpRequest.newBuilder(fixedApprovedUri)
                .header("Accept", "application/json")
                .header("Accept-Encoding", "gzip")
                .timeout(Duration.ofSeconds(5))
                .GET()
                .build();

        HttpResponse<InputStream> response = HTTP.send(
                request, HttpResponse.BodyHandlers.ofInputStream());

        try (InputStream networkBody = response.body()) {
            if (response.statusCode() < 200 || response.statusCode() >= 300) {
                // Error responses need separate policy/caps; see Section 10.
                throw new IOException("Unexpected upstream HTTP status: "
                        + response.statusCode());
            }
            long announced = response.headers()
                    .firstValueAsLong("Content-Length").orElse(-1L);
            if (announced > RAW_CAP) {
                throw new ResponseLimitExceededException(
                        "encoded(Content-Length)", RAW_CAP);
            }

            var codings = response.headers().allValues("Content-Encoding");
            if (codings.size() > 1) {
                throw new IOException("Multiple content codings are not allowed");
            }
            String coding = (codings.isEmpty() ? "identity" : codings.get(0))
                    .trim().toLowerCase(Locale.ROOT);
            if (!coding.equals("identity") && !coding.equals("gzip")) {
                throw new IOException("Unsupported content coding");
            }

            LimitedInputStream encoded = new LimitedInputStream(
                    networkBody, RAW_CAP, "encoded");

            InputStream decoded = coding.equals("gzip")
                    ? new GZIPInputStream(encoded, 8192)
                    : encoded;

            // Small response already permitted to BUFFER.
            // Decoded cap comes from policy, never from the server.
            try (InputStream bounded = new LimitedInputStream(
                    decoded, DECODED_CAP, "decoded")) {

                ByteArrayOutputStream output =
                        new ByteArrayOutputStream(8192);
                byte[] chunk = new byte[8192];
                int n;
                while ((n = bounded.read(chunk)) != -1) {
                    output.write(chunk, 0, n);
                }
                return output.toByteArray();
            }
        }
    }
}
```

**Actual guarantees and scope:**

- When JDK HTTP client hands raw `Content-Encoding: gzip` bytes to `ofInputStream()`, `encoded` counts the compressed representation, `GZIPInputStream` decompresses, and `bounded` counts the output. **Test against the exact transport/version** you run: an interceptor, proxy, or another HTTP implementation might decompress before your layer sees the bytes.
- `Content-Length` enables **failing fast** when declared size is already too big; the two `LimitedInputStream` wrappers enforce byte caps on actual data.
- This snippet **buffers the whole decoded body** in `ByteArrayOutputStream`, making it suitable only for small responses under budget. `toByteArray()` can create another heap copy. For large files, stream to disk under a disk quota or use a streaming parser instead of returning a large `byte[]`.
- HTTP stacks may already strip chunk framing; "encoded cap" here does not count raw NIC bytes.
- `HttpRequest.timeout(...)` with `BodyHandlers.ofInputStream()` **must not be assumed to guarantee an absolute deadline across the application's full body read**. Add transport read timeouts, cancellable orchestration, and an overall deadline.
- Never pass arbitrary user URLs to `fixedApprovedUri`; enforce HTTPS scheme, host/port allowlists, redirect/SSRF controls, and TLS before sending.

### Why Not Call `readAllBytes()` and Check Afterward?

```java
// Anti-pattern: byte[] is already allocated before checking.
// An infinite or huge decompressed stream can exhaust heap before the if.
byte[] all = response.body().readAllBytes();
if (all.length > MAX_ALLOWED) {
    throw new IllegalStateException("Too large");
}
```

**Checking after allocation is too late.** Even if `Content-Length` claims 1 KiB, a non-compliant chunked or gzip stream can deliver far more data. Always enforce **bounded reads/parsers** prior to materialization.

## 7. Stopping Slow Bodies: Connect Timeout, TTFB, Idle-Read, and Total Deadline

Byte limits alone cannot stop an upstream sending **one byte every 10 seconds**. It can pin a connection, event loop, or thread until the application collapses from resource exhaustion without ever tripping the byte cap.

An HTTP operation spans several phases:

```text
Start
  |-- DNS lookup ---------------------------------|
  |-- acquire connection/pool wait --------------|
  |-- TCP connect + proxy CONNECT ---------------|
  |-- TLS handshake ------------------------------|
  |-- send headers/body --------------------------|
  |-- wait for response headers / first byte ----|
  |-- read body (may trickle slowly) -------------|----|
  |-- decompress, decode JSON -------------------------|
Finish
<---------------- TOTAL DEADLINE --------------------->
```

In practice, phases overlap and are implementation-specific; not every timeout API maps cleanly to one box. Design at least:

| Timer | What It Measures | Common Confusion |
| --- | --- | --- |
| Connection acquire timeout | Waiting for a pooled connection | Not TCP connect time |
| Connect timeout | Opening TCP (and proxy depending on transport) | Not guaranteed to cover DNS/TLS |
| TLS handshake timeout | Completing TLS before HTTP | Not a body timeout |
| Response/headers/TTFB timeout | Waiting for first response or progress per transport definition | Does not necessarily cover full decoded body |
| Read/idle timeout | Period with zero read progress | If 1 byte arrives every second, idle timer may never fire |
| Absolute total deadline | Entire logical operation including attempts and backoff | Cannot be replaced by a `readTimeout` |
| Decode/parse CPU budget | CPU and allocations after receiving bytes | Network timeouts do not bound parser work |

### Design at Least Three Stopping Conditions

1. **Time-to-first-byte/headers bound** to keep servers from stalling before sending a response.
2. **Idle/read-progress bound** to stop servers that stall mid-body.
3. **Absolute deadline** from operation start until body/parse completion, stopping "drip-feed forever without ever idling out."

For stronger defense against slow drip-feeds, enforce a **minimum sustained throughput** over a sufficient window, accounting for a grace period and small payloads: a 32-byte response need not achieve 1 MiB/s. Choose thresholds from SLAs, network conditions, and payload profiles so legitimate slow clients/exports are not falsely killed.

### Watch Out for JDK `HttpClient` Blocking Streams

JDK `HttpClient.send(..., BodyHandlers.ofInputStream())` can return the response object once headers arrive while the body is still being read from `InputStream`. Therefore `HttpRequest.timeout(Duration.ofSeconds(5))` **does not prove** `InputStream.read()` will stop within 5 seconds.

Operational code must enforce an **orchestration-layer deadline**: place send + read + parse inside a cancellable task, cancel on deadline, **close the body stream** to release the connection (verify blocking-read interruption behavior on your JDK/socket), and stop retries. Never assume `Thread.interrupt()` alone immediately unblocks every blocking socket. On servlet/thread-per-request stacks, combine transport I/O timeouts with bounded thread pools; on reactive stacks, use publisher cancellation and concurrency-bounded connection providers.

### Reactor Netty Exposes Multiple Independent Timeouts

With `WebClient` on Reactor Netty:

- `ConnectionProvider.pendingAcquireTimeout(...)`: waiting for a connection slot.
- `HttpClient.option(ChannelOption.CONNECT_TIMEOUT_MILLIS, ...)`: TCP connect.
- `HttpClient.secure(...handshakeTimeout...)`: TLS handshake on HTTPS.
- `HttpClient.responseTimeout(...)`: response/read timeout per Reactor Netty semantics, **not an absolute deadline for the whole operation**.
- `.timeout(Duration...)` wrapping the Reactor HTTP read/parse publisher: bounds that publisher's elapsed wall time, including body reads when completion awaits body consumption.
- Account for DNS and all retries/backoff within a holistic deadline rather than letting an inner layer reset the clock.

## 8. Spring `WebClient`: Codec Buffer Caps and Streaming Quotas

Spring `WebClient` provides `ExchangeStrategies` to configure `maxInMemorySize` on buffering codecs. That caps certain response bodies during `bodyToMono(String.class)` or object deserialization, yet is **not** the sole network/decoded byte cap across all `WebClient` usage patterns.

```java
import org.springframework.web.reactive.function.client.ExchangeStrategies;
import org.springframework.web.reactive.function.client.WebClient;

int maxBuffer = 2 * 1024 * 1024;

ExchangeStrategies strategies = ExchangeStrategies.builder()
        .codecs(configurer -> configurer.defaultCodecs()
                .maxInMemorySize(maxBuffer))
        .build();

WebClient client = WebClient.builder()
        .baseUrl("https://api.inventory.example")
        .exchangeStrategies(strategies)
        .build();
```

**What this protects:** buffering codecs enforce `maxInMemorySize` when aggregating data per codec semantics, typically throwing `DataBufferLimitException` on overflow.

**What you must not infer:** that every publisher or streaming response reads at most 2 MiB. For instance, `bodyToFlux(DataBuffer.class)` can stream gigabytes as small buffers **without tripping a per-buffer memory ceiling**; downstream code must count total bytes. When decoding JSON into a stream of objects, also bound total items/resources per operation rather than only per object.

### Joining Small Responses with a Downstream Quota

For endpoints with small responses, use `DataBufferUtils.join(Publisher<DataBuffer>, maxByteCount)` to bound total bytes while joining:

```java
import java.time.Duration;

import org.springframework.core.io.buffer.DataBuffer;
import org.springframework.core.io.buffer.DataBufferUtils;
import org.springframework.web.reactive.function.client.ClientResponse;
import org.springframework.web.reactive.function.client.WebClient;

import reactor.core.publisher.Mono;

final class BoundedWebClientReader {
    private static final int MAX_DECODED = 4 * 1024 * 1024;

    static Mono<byte[]> fetch(WebClient client) {
        return client.get()
                .uri("/v1/products?page=1")
                .exchangeToMono(response -> {
                    if (!response.statusCode().is2xxSuccessful()) {
                        return Mono.error(new IllegalStateException(
                                "Upstream returned status "
                                + response.statusCode().value()));
                    }

                    return DataBufferUtils.join(
                            response.bodyToFlux(DataBuffer.class),
                            MAX_DECODED)
                            .map(joined -> {
                                try {
                                    byte[] bytes =
                                            new byte[joined.readableByteCount()];
                                    joined.read(bytes);
                                    return bytes;
                                } finally {
                                    DataBufferUtils.release(joined);
                                }
                            })
                            .doOnDiscard(
                                    DataBuffer.class, DataBufferUtils::release);
                })
                .timeout(Duration.ofSeconds(6));
    }
}
```

Here `join(..., MAX_DECODED)` bounds **bytes in the `DataBuffer` stream surfaced by `WebClient`**. When Reactor Netty has already decompressed gzip below this layer, it bounds **decoded bytes**. If auto-decompression is off or the connector emits encoded bytes, it counts only encoded bytes: **never label it a "decoded cap" without checking where decompression actually runs**.

`DataBufferUtils.join` releases accumulated `DataBuffer`s on error/cancel per Spring's contract; the `finally release(joined)` frees the joined buffer after copying out bytes. In reactive code, test cancellation and leak detection against your exact Spring/Reactor versions, and never retain pooled `DataBuffer`s past downstream release.

Note on non-2xx statuses: the sample errors out without reading the body; with `exchangeToMono`, WebClient handles releasing unconsumed response bodies on completion per contract. If you need to **read error bodies with a cap**, handle that explicitly rather than using unbounded `bodyToMono(String.class)` on error paths.

### Configuring Reactor Netty Alongside a Total Deadline

```java
import java.time.Duration;
import io.netty.channel.ChannelOption;
import org.springframework.http.client.reactive.ReactorClientHttpConnector;
import org.springframework.web.reactive.function.client.WebClient;
import reactor.netty.http.client.HttpClient;
import reactor.netty.resources.ConnectionProvider;

ConnectionProvider pool = ConnectionProvider.builder("inventory-outbound")
        .maxConnections(40)
        .pendingAcquireTimeout(Duration.ofSeconds(1))
        .build();

HttpClient transport = HttpClient.create(pool)
        .option(ChannelOption.CONNECT_TIMEOUT_MILLIS, 2000)
        .responseTimeout(Duration.ofSeconds(3));

WebClient webClient = WebClient.builder()
        .baseUrl("https://api.inventory.example")
        .clientConnector(new ReactorClientHttpConnector(transport))
        .exchangeStrategies(strategies)
        .build();
```

This configuration is illustrative (`strategies` from above). The 3-second transport timeout **does not replace** `Mono.timeout(6s)` across the full pipeline. If TLS handshakes need a tighter bound, configure `secure(...)`; if retries exist, wrap the **entire retry pipeline** in the overall deadline rather than resetting per attempt.

## 9. Why Decompression Limits Must Sit at the Right Layer

Many HTTP libraries perform transparent gzip decompression:

- Transport may automatically send `Accept-Encoding: gzip`.
- Transport may decompress and strip/rewrite `Content-Encoding` and `Content-Length` before handing the body to app code.
- An HTTP proxy might decompress or recompress in transit, making client-observed bytes differ from origin bytes.
- A custom response interceptor/filter might decompress **a second time** if unaware the transport already did, corrupting data.

Ask yourself:

| Observation Layer | Which Bytes Does It See? | Which Limit Can It Enforce? |
| --- | --- | --- |
| TCP/TLS socket | TLS records or raw decrypted HTTP bytes, depending on instrumentation | Network traffic/throughput; not directly decoded body |
| HTTP framing decoder | Representation bytes after stripping HTTP framing | Encoded representation cap before content decoding |
| Gzip/deflate/br decoder | Encoded input and decoded output | Both caps, if instrumented on both sides |
| Spring `DataBuffer` after transparent decoder | Usually already decoded, connector-dependent | Post-decompression cap, not necessarily encoded cap |
| Jackson/JSON/XML parser | Tokens/objects from decoded bytes | Parser depth, value lengths, allocations |
| Business layer | Mapped objects | Schema, row counts, business constraints |

A wrapper placed **after** Netty transparent decompression cannot go back and count compressed wire bytes. If both caps are mandatory (e.g., for bandwidth control or metrics-backed gzip-bomb detection), place **one counter before the decoder and one counter after the decoder**, or run the transport in a mode where application code handles decompression like the JDK example.

Never claim "zip bombs are blocked" merely because `maxInMemorySize=2MiB` is set: a codec's buffer limit and total decoded response bounds are not always equivalent across every pipeline.

## 10. Error Bodies Need Caps Too: 4xx/5xx Can Be More Dangerous Than 2xx

A failing upstream can return a multi-megabyte HTML error page, a stack trace leaking sensitive details, or corrupted gzip. Many code paths cap **success bodies** yet on status 500 call `response.bodyToMono(String.class)` or `getResponseBodyAsString()` and write it straight to logs. That is both a resource hazard and a token/PII leakage vector.

Separate limits between **success** and **error**:

| Response | Handling |
| --- | --- |
| `200/201` with valid JSON | Endpoint's decoded cap and schema |
| `204/304` or `HEAD` | No response body expected per HTTP semantics; handle framing properly, never read forever |
| `400/422` validation error | Read only a tiny bounded error body; never log sensitive payloads |
| `401/403` | Classify auth/permission; never print `Authorization` or raw error responses |
| `429/503` | Inspect `Retry-After` header; error-body parser must be bounded |
| `502/504` from proxy | May be HTML, text, or JSON; never assume provider schema |
| `200` with wrong `Content-Type` | Reject/validate per contract and policy; never feed arbitrary data to parsers |

### WebClient Example: Reading Error Bodies with a Dedicated Cap

For an endpoint returning a success object while keeping error bodies small, use `exchangeToMono` with distinct status branches:

```java
import java.time.Duration;

import org.springframework.core.io.buffer.DataBuffer;
import org.springframework.core.io.buffer.DataBufferUtils;
import org.springframework.web.reactive.function.client.WebClient;
import reactor.core.publisher.Mono;

final class SafeErrorReader {
    private static final int MAX_ERROR_BYTES = 64 * 1024;
    private static final int MAX_SUCCESS_BYTES = 2 * 1024 * 1024;

    static Mono<byte[]> call(WebClient client) {
        return client.get()
                .uri("/v1/stock/SKU-42")
                .exchangeToMono(response -> {
                    if (!response.statusCode().is2xxSuccessful()) {
                        int status = response.statusCode().value();
                        // Read up to 64 KiB, release body, then throw error.
                        // If body is empty, still emit the HTTP status error.
                        return DataBufferUtils.join(
                                response.bodyToFlux(DataBuffer.class),
                                MAX_ERROR_BYTES)
                                .doOnNext(DataBufferUtils::release)
                                .then(Mono.<byte[]>error(
                                        new UpstreamHttpStatusException(status)));
                    }

                    return DataBufferUtils.join(
                            response.bodyToFlux(DataBuffer.class),
                            MAX_SUCCESS_BYTES)
                            .map(buffer -> {
                                try {
                                    byte[] content =
                                            new byte[buffer.readableByteCount()];
                                    buffer.read(content);
                                    return content;
                                } finally {
                                    DataBufferUtils.release(buffer);
                                }
                            })
                            .defaultIfEmpty(new byte[0])
                            .doOnDiscard(
                                    DataBuffer.class, DataBufferUtils::release);
                })
                .timeout(Duration.ofSeconds(5));
    }

    static final class UpstreamHttpStatusException
            extends RuntimeException {
        UpstreamHttpStatusException(int status) {
            super("Upstream HTTP status: " + status);
        }
    }
}
```

This enforces **per-branch ceilings** and returns only success bytes. If an error body exceeds 64 KiB, reading fails fast when `DataBufferUtils.join` trips the cap; map that to a contract error like "upstream error body too large" instead of reading further to "get a detailed message." If you need an error code, parse the **already-bounded** copy in a dedicated decoder without logging raw external bodies or messages.

Note: `DataBufferUtils.join` does not tell the application the encoded byte count if the connector already decompressed. Where content codings may be abused, verify encoded/decompressed bounds at earlier layers as in Section 9. `Mono.timeout` spans the body-reading publisher in this sample, yet does not bound long-running synchronous CPU work on the event loop; avoid heavy parsing on event-loop threads.

### Avoid Logging Raw Upstream Exceptions Verbatim

HTTP exceptions can embed request URIs, headers, bodies, or connection details. Safe logs should redact:

- Bearer tokens, API keys, cookies, client secrets, and signed query params.
- PII inside error JSON, HTML, or URL paths.
- Full upstream-returned stack traces; if needed for forensics, store with strict limits and access controls.
- Internal/metadata addresses from proxy errors if sensitive.

Safe failure metadata can include `dependency=inventory`, `operation=getStock`, `status=503`, `failureClass=UPSTREAM_BODY_TOO_LARGE`, `rawBytesObserved`, and `decodedBytesObserved`; never put raw error messages into metric labels.

## 11. JSON/XML Parsers: Even Small Bodies Can Exhaust Memory or CPU

Capping decoded bytes **does not automatically cap object counts, nesting depth, or heap representation size**. A 1 MiB JSON payload can use deep nesting, tiny elements, or strings whose parsed objects/DTOs allocate many times the byte size.

### JSON: Enforce Constraints at the Parser Layer

With Jackson **2.x supporting `StreamReadConstraints`**, configure a dedicated parser for untrusted upstream data:

```java
import com.fasterxml.jackson.core.JsonFactory;
import com.fasterxml.jackson.core.StreamReadConstraints;
import com.fasterxml.jackson.databind.ObjectMapper;

JsonFactory factory = JsonFactory.builder()
        .streamReadConstraints(StreamReadConstraints.builder()
                .maxNestingDepth(64)
                .maxStringLength(100_000)
                .maxNumberLength(256)
                .build())
        .build();

ObjectMapper upstreamMapper = new ObjectMapper(factory);
```

This bounds **depth**, **string length**, and **number length**. Verify APIs/package names against your project's actual Jackson version (newer Spring Boot lines may shift library versions). Never assume a custom `ObjectMapper` in an example is automatically wired into Spring `WebClient`: register it on the **actual codec/decoder** or parse explicitly from a bounded stream. Also bound array element/record counts and DTO depth per business contract.

Never let a partner send arbitrary JSON that causes the app to allocate millions of DTOs to "inspect later." For large record sets, stream item by item with **total items, total bytes, and deadline** caps into a bounded-backpressure pipeline.

### XML and Entity Expansion

XML adds **XXE**, external resource access, and entity expansion risks. When an API requires XML:

- Forbid the parser from fetching DTDs/external entities from arbitrary URLs or files.
- Block excessive entity expansion, document depth, and total bytes.
- Avoid DOM for large responses; prefer StAX/SAX with explicit constraints.
- Never let the parser fetch remote schemas/XSLT over uncontrolled networks.
- Enforce a decoded size cap **before** the XML parser and an overarching deadline.

With JAXP, set `XMLConstants.ACCESS_EXTERNAL_DTD` and `ACCESS_EXTERNAL_SCHEMA` to empty strings alongside secure processing features. **Do not** merely flip `FEATURE_SECURE_PROCESSING` and assume every XML parser implementation blocks all XXE; test with your actual runtime parser.

### Charsets and Text Data Need Policy Too

If a body declares an invalid `charset` or decodes into an abnormally high character count, enforce decoded **byte** limits before converting to `String`. Unicode decoding may replace malformed sequences or throw depending on decoder config; reject schema/charset violations per API contract. Never run `String.format` or complex regexes over unbounded error bodies.

## 12. Response Streaming: Avoid Unbounded Accumulation and Preserve Backpressure

Not every response belongs in a `byte[]`, `String`, or single all-in-memory object. Some APIs stream:

- Large CSV exports or artifact downloads.
- NDJSON (one JSON object per line).
- Server-Sent Events (SSE) or open-ended event streams.
- File downloads using `206 Partial Content` and byte-range requests.
- Compressed archive downloads or media assets.

For legitimately large responses, streaming keeps **in-memory buffers small**, yet you still must bound **total bytes, time, record/event counts, disk quotas, and concurrent connections**.

### Two Streaming Quota Layers

```text
DataBuffer Flux
    |
    +-- total bytes counter (per operation)
    |
    +-- per-chunk/per-item bound
    |
    +-- backpressure + bounded queue
    |
    +-- sink: streaming parser or file with disk quota
    |
    +-- cancellation/cleanup if cap/deadline exceeded
```

When streaming to a file:

1. Write only into an approved target directory, blocking path traversal and symlink attacks.
2. Use a **temporary file** and enforce a disk quota; never mark the file complete before checksum/length/schema validation passes.
3. Cap total received bytes and post-decompression bytes before writing.
4. Cancel subscription/close connection on overflow, delete temp files, and release buffers.
5. Atomically rename after validation where the filesystem supports it; never overwrite a valid artifact on failure.
6. On retried/range downloads, check `ETag`/`If-Range` and total size to prevent splicing bytes from different resource versions.

### Counting `DataBuffer`s in a Downstream-Released Pipeline

```java
import java.util.concurrent.atomic.AtomicLong;

import org.springframework.core.io.buffer.DataBuffer;
import org.springframework.core.io.buffer.DataBufferUtils;
import reactor.core.publisher.Flux;

static Flux<DataBuffer> capStream(
        Flux<DataBuffer> source, long maxDecodedBytes) {

    if (maxDecodedBytes <= 0) {
        throw new IllegalArgumentException("Invalid streaming limit");
    }
    // Invoked per subscription, creating an isolated counter.
    return Flux.defer(() -> {
        AtomicLong seen = new AtomicLong();

        return source.<DataBuffer>handle((buffer, sink) -> {
            int bytes = buffer.readableByteCount();
            long current = seen.get();

            if (bytes > maxDecodedBytes - current) {
                DataBufferUtils.release(buffer);
                sink.error(new IllegalStateException(
                        "Upstream stream byte limit exceeded"));
                return;
            }

            seen.addAndGet(bytes);
            sink.next(buffer);
        }).doOnDiscard(
                DataBuffer.class, DataBufferUtils::release);
    });
}
```

This helper **only caps bytes across incoming `DataBuffer`s**; it does not write files or parse yet. **Downstream consumers own releasing each `DataBuffer`** after use; if passing to `DataBufferUtils.write(...)`, read that overload's contract to know whether it releases automatically. If a consumer retains buffers without bound, the counter will not save the heap. Never nest `.subscribe()` inside to bypass backpressure controls.

To avoid concurrency bugs, the example creates `AtomicLong` **inside `Flux.defer`** so every subscription gets an independent quota rather than sharing one counter across requests. To cap total bytes **across retries**, maintain an intentional operation-level budget rather than sharing state accidentally across subscriptions.

### SSE and Long-Lived Streams Require Dedicated Rules

An SSE stream may be designed **never to complete**. Applying a 5-second total `timeout(Duration.ofSeconds(5))` breaks that contract. Instead:

- Bound **per-event size** and events processed per window.
- Bound queues/backpressure if consumers lag.
- Use idle heartbeat timeouts plus a **maximum session lifetime** when periodic reconnects are needed.
- Bound concurrent connections per tenant/provider.
- On reconnect, use cursor/event IDs, deduplication, and sequence checks per contract; never treat reconnects as side-effecting POST retries.
- Measure average byte/event rates and session totals; never let empty heartbeats keep a stalled business stream alive forever.

## 13. Aborting Over-Limit Responses: What Happens to the Connection Pool?

Once the client receives too many body bytes, two reactions appear:

- **Drain remaining bytes** to reuse the HTTP/1.1 connection: safe only with a tiny remaining-byte cap and short timeout. Against untrusted upstreams, unbounded draining **defeats the byte limit**.
- **Cancel/close the response body/stream**: the HTTP transport closes the connection or resets the HTTP/2 stream, evicting unusable connections from the pool.

For security caps, **prefer abort/cancel per transport contract** over consuming arbitrary remaining bytes to save a socket. Connections can be reopened; exhausted heap and pinned request threads are far worse than a new handshake.

| Action | Risk if Done Wrong |
| --- | --- |
| Failing to close JDK `HttpClient` `InputStream` | Pins body and connection, leaking resources |
| Canceling `Flux` while consumer retains `DataBuffer` | Netty pooled buffer leak |
| Misusing `WebClient.exchangeToMono` branch lifecycle | Unconsumed response body left un-released depending on API |
| Draining every oversized body | Infinite upstream keeps client pinned |
| Throwing inside parser without cleanup | Temp files, buffers, and connections left open |
| Retrying right after a decompression bomb | Re-processes the same malicious payload, multiplying CPU/RAM load |
| Keeping HTTP/2 connection after stream error | Understand how stream reset affects multiplexing without killing healthy sibling streams unnecessarily |

Test your **abort/cancel** policy: are pool slots freed, do subsequent healthy requests succeed, are active channels leak-free, and does cancellation actually abort blocked network reads? On HTTP/2, verify rejecting one bad stream does not inadvertently drop healthy concurrent streams on the same connection when the transport supports per-stream resets.

### Retries Do Not Fix Limit Violations

When a response exceeds a cap, retrying the exact same request usually fetches the same oversized payload again, wasting bandwidth and CPU. Classify `ResponseLimitExceededException`, `DataBufferLimitException`, unsupported content codings, invalid gzip, and JSON nesting overflows as **non-retryable** for that operation by default. Allow retries only if the API contract supports **modifying the request** (e.g., shrinking `pageSize` within an allowlist, paginating, or switching to a streaming endpoint) with recalculated budgets.

If an upstream resets mid-read, that may be transient; still check **method idempotency, request replayability, attempt budgets, and deadlines**. Separate **security-policy blocks** from random network faults so you never trigger retry storms.

## 14. Adversarial Testing: Small Gzip, Huge Output, Chunked, and Drip-Feed

Tests must exercise **real HTTP servers**, not mocked deserialized DTOs. Test HTTP/1.1 chunked transfer and HTTP/2 `DATA` frames/flow control matching your production transport. For gzip, test the compressed cap and **decoded cap independently**.

### JUnit + MockWebServer: Rejecting a Gzip Bomb

Illustrative test using MockWebServer 4.x and `BoundedJdkJsonFetcher` from Section 6. A repeating byte array compresses tightly; the gzip wire representation stays small while decoded output exceeds 4 MiB.

```java
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.io.ByteArrayOutputStream;
import java.util.Arrays;
import java.util.zip.GZIPOutputStream;

import okhttp3.mockwebserver.MockResponse;
import okhttp3.mockwebserver.MockWebServer;
import okio.Buffer;
import org.junit.jupiter.api.Test;

class CompressedBodyLimitTest {
    @Test
    void rejectsSmallGzipThatExpandsBeyondDecodedCap()
            throws Exception {
        byte[] expanded = new byte[5 * 1024 * 1024];
        Arrays.fill(expanded, (byte) 'A');

        ByteArrayOutputStream output = new ByteArrayOutputStream();
        try (GZIPOutputStream gzip = new GZIPOutputStream(output)) {
            gzip.write(expanded);
        }
        byte[] compressed = output.toByteArray();

        // Header/encoded size is tiny compared to decoded size.
        assertTrue(compressed.length
                < BoundedJdkJsonFetcher.RAW_CAP);

        try (MockWebServer server = new MockWebServer()) {
            server.enqueue(new MockResponse()
                    .setResponseCode(200)
                    .addHeader("Content-Encoding", "gzip")
                    .addHeader("Content-Type", "application/json")
                    .setBody(new Buffer().write(compressed)));
            server.start();

            assertThrows(ResponseLimitExceededException.class,
                    () -> BoundedJdkJsonFetcher.fetch(
                            server.url("/large").uri()));
        }
    }
}
```

The repeating array is not valid JSON, yet Section 6's reader stops on **decoded bytes before JSON parsing**, so asserting `ResponseLimitExceededException` suffices. To test schema/parser constraints, generate a matching oversized valid JSON payload and verify contract handling. Never allocate hundreds of megabytes in CI to test "near-limit" cases: keep payloads compact and verify thresholds via configurable low test caps.

### Testing Chunked Bodies Without `Content-Length`

MockWebServer lets you emit HTTP/1.1 chunked bodies:

```java
try (MockWebServer server = new MockWebServer()) {
    server.enqueue(new MockResponse()
            .setChunkedBody("abcdefghijklmnopqrstuvwxyz", 3));
    server.start();

    // Test config: encoded/decoded cap = 10 bytes,
    // expecting reader to stop right after observing the overflow byte,
    // even though the response omits Content-Length.
}
```

This is a scenario setup snippet, not a full test method. Assert using a bounded reader configured from a test policy (do not use a 1 MiB production cap for a 26-byte body). For HTTP/2, use an HTTP/2-capable test server rather than relying on `Transfer-Encoding: chunked`.

### Testing Slow Byte-by-Byte Upstreams

```java
import java.util.concurrent.TimeUnit;

MockResponse slow = new MockResponse()
        .setResponseCode(200)
        .setBody("this-response-arrives-extremely-slowly")
        .throttleBody(1, 1, TimeUnit.SECONDS);
```

A server emitting one byte per second never trips a small decoded cap and may never trip an idle-read timeout if steady enough. Tests must prove the **absolute total deadline** cancels the operation and frees the connection. Never test only `connectTimeout` and assume slow responses are covered.

### Mandatory Test Matrix

| Scenario | Expected |
| --- | --- |
| `Content-Length` exceeds raw cap in headers | Fail fast without buffering body |
| Missing `Content-Length`, body exceeds cap | Count actual bytes, abort |
| Small declared length yet more bytes arrive | HTTP parser/transport handles framing; policy never trusts header alone |
| HTTP/1.1 chunked with many tiny chunks | Total bytes/deadline still enforced |
| Gzip 8 KiB → decoded 5 MiB, decoded cap 4 MiB | Blocked post-decompression |
| Compressed body exceeds raw cap, decoded small | Blocked at encoded counter |
| `Content-Encoding: br` when decoder supports gzip only | Rejected; compressed bytes never parsed as JSON |
| Corrupt gzip or invalid CRC | Decode failure, no infinite retries |
| Out-of-contract stacked content codings | Fail closed or decode in order with per-layer quotas |
| JSON nesting >64 or string exceeding parser cap | Blocked before materializing huge DTO |
| XML external entity/DOCTYPE attack | Parser fetches no external resources and never expands unboundedly |
| 200 + slow drip-feed body | Stopped on deadline even if every byte beats idle interval |
| 503 + huge HTML/gzip error body | **Error** body capped, content never logged |
| Socket reset mid-JSON body | Never treated as valid decoded response |
| Mid-stream cancellation | Buffers, temp files, and connections released |
| 50 concurrent calls hitting near-cap bodies | Concurrency/buffer caps keep memory within budget |
| Two retries both returning huge bodies | Total resource usage stays within operation budget |
| Legitimate SSE stream | Per-event/per-session caps work without wrong JSON deadline |

**Test both failure and cancellation paths.** Throwing a gzip bomb and seeing an exception does not prove the pool did not leak, the subscription canceled, or temp files were deleted. After each fault test, issue a small healthy request on the same client (or inspect pool metrics) to confirm connections and buffers recovered cleanly.

## 15. Layered Defense: Resources, Concurrency, and Observability

A 4 MiB decoded response cap sounds modest; yet if 100 concurrent requests buffer right at that cap, the application can simultaneously retain **400 MiB for decoded bytes alone**, before counting gzip buffers, JSON object graphs, `ByteArrayOutputStream` copies, Spring `DataBuffer`s, and thread stacks.

### Simple Capacity Calculation

```text
Concurrent HTTP responses buffering:         40
Decoded cap per response:                    4 MiB
Estimated max total decoded bytes:           160 MiB

Additional heap:
  - ByteArrayOutputStream growth and toByteArray copy
  - DTO objects / Strings / lists from JSON parsing
  - Queues, pooled buffers, TLS buffers, caches
  - Concurrent retrying requests
```

This is **not** proof that peak heap is only 160 MiB; it is **one component** of the memory budget. Size caps around heap limits, GC behavior, concurrency, compression ratios, and object amplification.

Complementary limit layers:

- **HTTP connection pool:** cap active and pending connections per dependency.
- **Bulkhead or semaphore:** cap concurrent operations at the service layer.
- **Queue bounds:** avoid holding unbounded queued requests/buffers when upstreams slow down.
- **Per-response byte caps:** encoded/decoded/parser bounds per operation.
- **Per-tenant quotas:** keep one tenant from consuming all bandwidth/CPU.
- **Retry budgets:** prevent one logical operation from downloading huge bodies repeatedly without bound.
- **Circuit breakers:** shed calls during broad upstream failures, without replacing schema/byte validation.
- **Spool disk quotas:** when streaming to disk, bound filesystem usage and cleanup.

### Metrics to Collect

| Metric / Attribute | Purpose | Notes |
| --- | --- | --- |
| `http.client.response.encoded_bytes` | Detect bandwidth/representation growth | Emit only when genuinely measured pre-decoder |
| `http.client.response.decoded_bytes` | Detect post-decompression output growth | Label decoded only if counter sits at right layer |
| `http.client.body.limit_exceeded` | Requests blocked by limit category | Tag by dependency/operation, never raw URL |
| `http.client.response.read_duration` | Time from headers to EOF/cancel | Separate from overall request duration |
| `http.client.response.ttfb_duration` | Latency to first response | Separate from connect/TLS |
| `http.client.response.decompression_ratio` | Detect abnormal amplification | Guard against divide-by-near-zero encoded size |
| `http.client.response.decode_failure` | Gzip/JSON/XML failures | Normalized exception category |
| `http.client.response.cancelled` | Aborts from timeout/quota/caller cancel | Never log bodies |
| `http.client.pool.active/pending` | Gauge resource pressure | Per dependency |
| `http.client.retry.attempts` | Detect retry amplification | Per logical operation, low-cardinality labels |

Metric names illustrate internal conventions, **not automatic Micrometer/Reactor Netty metrics**. Tracing/logging must redact Bearer tokens, cookies, signed URLs, PII, and upstream bodies; emit route templates, provider aliases, and failure codes instead of raw URIs.

### Do Not Turn Large Bodies into an Observability Leak

A "response too large" alert often tempts operators to turn on wire logging. Yet wire-logging full responses **duplicates payloads** into disks/collectors and risks capturing PII. Instead:

- Log only status, content type/coding, announced length, encoded/decoded counters, and policy revision.
- If a payload sample is ever needed for debugging, require approval, redaction, a fixed cap on **decoded bytes**, and strict retention/access control.
- Never compute hashes/fingerprints over the entire body after the cap tripped (which would keep reading), unless a dedicated security use case has its own budget.
- Alert on rising overflow rates per endpoint, abnormal compression ratios, and climbing p99 read durations.

## 16. Practical Scenario: Inventory API Returns Abnormal Gzip

A service calls `GET https://inventory.example/v1/products?limit=100`. Normally the API returns 300 KiB of decompressed JSON in 200 ms. Developers configured:

```text
Connect timeout:           2 seconds
HTTP response timeout:     3 seconds
Max in-memory codec:       2 MiB
Accept-Encoding:           gzip
```

During a faulty deploy, the backend returns `200 OK`, `Content-Encoding: gzip`, `Content-Length: 24 KiB`. Decompressed data expands to **80 MiB** of repeated strings. Other requests emit chunked bodies lacking `Content-Length` at one byte per 800 ms. Logs print raw error responses on decode failures.

### Analysis

1. `Content-Length: 24 KiB` reflects only the compressed representation, proving nothing about a 24 KiB decoded size.
2. If transport performs transparent gzip, WebClient can receive **80 MiB** of decoded buffers. If the 2 MiB codec aggregation cap covers that path, `DataBufferLimitException` may trigger; streaming code paths lack a total decoded cap automatically.
3. If code uses `bodyToFlux(DataBuffer.class).collectList()`, total bytes can grow huge even when individual buffers stay small.
4. Against one byte every 800 ms, a 3-second idle read timeout may never fire; only an **overall deadline** guarantees termination.
5. On error paths, printing raw bodies creates disk/log exfiltration hazards.
6. Retrying 3 times after `DataBufferLimitException` forces the app to download and decompress the hazardous payload repeatedly without fixing the API contract.
7. Setting only a 2 MiB `maxInMemorySize` gives no guarantee that raw compressed caps, decoded caps, and parser constraints are all enforced together.

### Redesigned Policy

| Step | Illustrative Policy | Why |
| --- | --- | --- |
| Request selection | `GET products, pageSize≤100`, host/path allowlist | Prevents callers from forcing unbounded exports |
| Headers | Accept JSON; gzip/identity; fail fast if `Content-Length > 1 MiB` | Stops obviously oversized responses early |
| Encoded stream | Max 1 MiB pre-content-decoder, if transport exposes it | Caps oversized wire bodies |
| Decoded stream | Max 4 MiB post-content-decoder | Stops 80 MiB gzip amplification |
| Buffer | Max 2 MiB if aggregating DTO/JSON | Prevents heap bursts |
| JSON parser | Max nesting depth 64, schema-bounded string/number lengths | Stops object/CPU amplification |
| Timing | Connect 2 s; response-progress 3 s; **total deadline 6 s** | Stops drip-feeds |
| Error branch | Max 64 KiB error body, redacted metadata logging | Stops leaks and log flooding |
| Retries | Bounded retries for transient network errors; **never retry quota violations** | Avoids replaying hazardous payloads |
| Cleanup | Cancel/close response; release buffers; verify pool recovery | Prevents resource leaks |

If the API genuinely needs 100 MiB report exports, **never** raise the small list endpoint's limit to 100 MiB for everyone. Build a dedicated streaming/export endpoint with authentication, signed-download policy, quotas, file checksums, deadline/session lifetimes, and separate concurrency limits.

### Self-Check Questions

1. Why does `Content-Length=1000` not prove post-gzip JSON is only 1000 bytes?
2. How does an encoded body cap differ from a decoded body cap?
3. Why does a decoded byte cap not fully protect the JSON parser and heap?
4. Can sending `Accept-Encoding: identity` let you remove all byte limits?
5. When an HTTP body arrives chunked without `Content-Length`, what must be checked?
6. Does WebClient's `maxInMemorySize` automatically cap total bytes of `bodyToFlux(DataBuffer.class)`?
7. Why can `responseTimeout` or idle-read timeout fail to stop a server sending one byte steadily?
8. Once HTTP response headers arrive, does JDK `HttpRequest.timeout` automatically cover the application's full `InputStream` read?
9. For gzip bombs, where should byte caps sit to separate compressed and decoded sizes?
10. After exceeding a decoded quota, should you drain the rest of the response to reuse the HTTP connection?
11. Should a 10 MiB 503 HTML error body be written in full to logs?
12. When does streaming require a different policy from standard 1 MiB JSON?
13. When a response body exceeds its cap, does auto-retrying multiple times help?
14. Beyond total decoded bytes, what bounds do JSON/XML parsers require?
15. Why do 40 concurrent calls each buffering 4 MiB not guarantee peak heap is only 160 MiB?
16. Beyond the exception itself, what must gzip-bomb tests verify?
17. Can SSE share a 5-second completion deadline like REST JSON?
18. If a proxy decompresses gzip, does a WebClient `DataBuffer` counter still measure compressed bytes?

**Answer hints:** (1) `Content-Length` is usually the compressed representation. (2) Pre- vs. post-content decoding. (3) Object graph/depth/CPU amplification. (4) No. (5) Count actual bytes and enforce deadline. (6) No. (7) Idle timers reset on tiny progress. (8) Must not be assumed to cover full-body read deadline. (9) One counter before and one after the decoder. (10) Do not drain unboundedly; abort per transport. (11) No; bound and redact. (12) CSV/exports/SSE/files/range downloads. (13) No; quota failures are non-retryable by default. (14) Depth, string/number lengths, token/object counts, external entities for XML. (15) Copies, DTOs, queues, and TLS buffers add more. (16) Pool/buffer cleanup and healthy calls succeeding afterward. (17) No; use per-event/per-session budgets. (18) No, the counter likely observes decoded bytes.

## 17. Deployment Checklist and References

- [ ] Treat **every outbound response** (including 2xx, 4xx, 5xx, and proxy responses) as untrusted data.
- [ ] Select quotas per provider/endpoint/operation; never accept new quotas from response headers.
- [ ] Distinguish HTTP framing/transfer coding from `Content-Encoding` and post-decompression data.
- [ ] Use `Content-Length` to fail fast when present, and **always** count actual bytes received.
- [ ] Maintain separate **encoded representation caps** and **post-decompression decoded caps** at the right layers.
- [ ] Reject off-allowlist content codings, corrupt gzip, and unsupported stacked encodings.
- [ ] Never buffer `byte[]`/`String`/JSON trees before bounding bytes.
- [ ] Configure `maxInMemorySize` on Spring codecs without mistaking it for a global streaming quota.
- [ ] When using `Flux<DataBuffer>`, count total bytes and release/cancel buffers per lifecycle.
- [ ] Restrict JSON nesting/string/number lengths and object counts; block XML external entities/XXE.
- [ ] Separate connect/pool-acquire, headers/TTFB, idle-read, and **absolute total deadlines**.
- [ ] Never assume `HttpRequest.timeout` spans all `InputStream.read()` calls under `ofInputStream`.
- [ ] Set separate quotas for error bodies, logging/tracing, and debug data; never log raw upstream payloads.
- [ ] For files/exports/NDJSON/SSE: stream, enforce disk quotas, per-event/record caps, and bounded backpressure.
- [ ] On overflow, abort/close responses and cancel retries rather than draining indefinitely to save connections.
- [ ] Account for per-tenant quotas, concurrency/bulkheads, connection pools, and total retry budgets.
- [ ] Test gzip bombs, chunked/unknown length, corrupt codings, slow drip-feeds, early EOF, JSON/XML complexity, and HTTP/2 cancellation.
- [ ] After every fault test, verify connections/buffers/temp files are cleaned up and healthy calls still succeed.
- [ ] Measure encoded/decoded bytes at the **right layers** and standardize failure metrics without high-cardinality labels.
- [ ] Never widen small REST JSON limits to accommodate exports; create a separate streaming operation instead.

### References

- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110) — representation metadata, `Content-Encoding`, `Content-Length`, response semantics.
- [RFC 9112 — HTTP/1.1](https://www.rfc-editor.org/rfc/rfc9112) — message framing, `Content-Length`, and chunked transfer coding.
- [RFC 9113 — HTTP/2](https://www.rfc-editor.org/rfc/rfc9113) — streams, `DATA` frames, and flow control.
- [RFC 1952 — GZIP file format specification](https://www.rfc-editor.org/rfc/rfc1952) — gzip member structure and integrity checks.
- [RFC 7932 — Brotli Compressed Data Format](https://www.rfc-editor.org/rfc/rfc7932) — Brotli compressed format structure.
- [RFC 8878 — Zstandard Compression](https://www.rfc-editor.org/rfc/rfc8878) — Zstandard framing.
- [RFC 8259 — The JSON Data Interchange Format](https://www.rfc-editor.org/rfc/rfc8259) — JSON syntax and interoperability.
- [Java SE — HttpResponse.BodyHandlers](https://docs.oracle.com/en/java/javase/21/docs/api/java.net.http/java/net/http/HttpResponse.BodyHandlers.html) — `ofInputStream` vs. buffering body handlers.
- [Java SE — GZIPInputStream](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/zip/GZIPInputStream.html) — gzip decompression API.
- [Spring Framework — Codecs](https://docs.spring.io/spring-framework/reference/web/webflux/reactive-spring.html#webflux-codecs) — codec buffer limits and serialization.
- [Spring Framework — Data Buffers and Codecs](https://docs.spring.io/spring-framework/reference/core/databuffer-codec.html) — `DataBufferUtils`, `join`, and pooled-buffer lifecycle.
- [Spring Framework — WebClient](https://docs.spring.io/spring-framework/reference/web/webflux-webclient.html) — `ExchangeStrategies`, response/body streaming, cancellation.
- [Reactor Netty — HTTP Client](https://projectreactor.io/docs/netty/release/reference/http-client.html) — connect/response timeouts, pooling, and compression.
- [Jackson — StreamReadConstraints](https://javadoc.io/doc/com.fasterxml.jackson.core/jackson-core/latest/com/fasterxml/jackson/core/StreamReadConstraints.html) — parser depth/string/number bounds.
- [OWASP — Zip Bomb](https://owasp.org/www-community/attacks/Zip_bomb) — resource exhaustion via compressed files.
- [OWASP — XML External Entity Prevention](https://cheatsheetseries.owasp.org/cheatsheets/XML_External_Entity_Prevention_Cheat_Sheet.html) — configuring XML parsers against XXE.
