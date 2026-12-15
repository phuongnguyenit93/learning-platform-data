# Body Reading Cost in HMAC HTTP Request Authentication

## 1. Context: Integrity Protection Has a Cost

In the `SECURITY_AUTHENTICATION_HMAC_REQUEST_AUTHENTICATION` module, clients sign HTTP requests using **HMAC with a shared secret**. The signing contract can include the method, canonical URI, signed headers, timestamp, nonce, and **digest of the request body**. The verifier must use the correct secret/key ID and verify the signature, credential status, timestamp, and anti-replay nonce before allowing business logic to run. Afterward, authorization still checks the principal, tenant, action, and resource.

To sign the body, both sides must agree on the **exact set of bytes** being hashed. If the client signs the SHA-256 of the raw body bytes, the server must compute the digest of those same bytes—not parse JSON and re-serialize it. On the HTTP path, reading the body before the controller creates costs beyond the SHA-256 calculation itself:

- **Network time:** waiting for the client to transmit the full body to complete the digest.
- **CPU:** copying bytes, SHA-256, canonical request HMAC, data conversions.
- **Memory:** HTTP buffers, heap `byte[]`, Netty direct/pooled buffers, replay copies, and DTOs.
- **Latency:** network wait, garbage collection, blocking I/O, secret manager, and nonce store.
- **Load capacity:** many unauthenticated requests simultaneously holding buffers and connections.

The **Body Reading Cost** lesson belongs to the **Performance** chapter and focuses on designing efficient reading strategies, accurately measuring costs on Spring MVC/Spring WebFlux, and preserving all security invariants.

**Principle:** reduce costs by bounding the body, reducing copies, and choosing an appropriate architecture; **do not** optimize by dropping the body digest, skipping anti-replay, or bypassing permission checks.

## 2. Where Is the Body Read in the Authentication Flow?

~~~mermaid
flowchart TD
    A["HTTP client signs HMAC"] --> B["CDN / API Gateway / Proxy"]
    B --> C["HTTP server / container / Netty"]
    C --> D["Security filter: receive raw body bytes"]
    D --> E["Bound bytes and retain/replay body"]
    E --> F["SHA-256 body digest"]
    F --> G["Canonical request + HMAC verifier"]
    G --> H{"Key state, MAC, timestamp, nonce valid?"}
    H -->|No| X["Reject request; no business execution"]
    H -->|Yes| I["Trusted principal"]
    I --> J{"Authorization tenant/action/resource?"}
    J -->|No| Y["403 or 404 per policy"]
    J -->|Yes| K["MVC/WebFlux handler reads verified body"]
    K --> L["Deserialize + business logic + HTTP response"]
~~~

Each layer may temporarily hold bytes. A gateway may already buffer the body before forwarding it to the backend; the Servlet container and Reactor Netty allocate buffers differently. Do not assume every request creates exactly two or three copies; measure on the actual implementation.

### Separating Three Cost Domains

| Domain | What to Measure | Correctness Requirements |
| --- | --- | --- |
| Ingress and body capture | Network wait, bytes, timeouts, buffer memory | Body size limit; do not blindly trust `Content-Length` |
| Digest and authentication | SHA-256 time, credential lookup, MAC verify, nonce claim | Sign exact canonical bytes; complete key/timestamp/nonce checks |
| Body replay and downstream | Copies, JSON decoding, authorization, business latency | Controller sees exact body; unauthorized requests do not process |

If p99 metrics degrade due to a slow Redis nonce store, optimizing SHA-256 is unlikely to make a difference. If p99 degrades due to slow uploads, an HMAC microbenchmark will not explain it either.

## 3. Cost Model: Bytes, Copies, and Concurrency

Let `B` be the body size (bytes), `C` the number of requests concurrently holding a body, and `k` the number of equivalent full-body copies live at a given instant.

The minimum memory for those copies is:

\[
M_{\mathrm{copies}}\approx B\times C\times k
\]

For example, with `B = 1 MiB`, `C = 2,000`, and `k = 2`, the raw body copies alone consume around **4,000 MiB**, roughly **3.91 GiB**. This is not yet peak RSS: container/gateway buffers, heap objects, Jackson DTOs, thread stacks, direct memory, and GC retention all add to it.

For SHA-256, digest computation scales roughly linearly with byte count:

\[
T_{\mathrm{hash}}(B)\approx \alpha B+\beta
\]

Here `α` depends on CPU, library, and hardware acceleration; `β` is initialization/call overhead. Yet real authentication latency has many other terms:

\[
T_{\mathrm{auth}}\approx
T_{\mathrm{receive}}+T_{\mathrm{copy}}+T_{\mathrm{hash}}+
T_{\mathrm{credential}}+T_{\mathrm{nonce}}+T_{\mathrm{other}}
\]

This formula is an approximate model for a partially sequential pipeline, not a strict additive rule for every async implementation. When steps overlap, measure actual wall-clock time instead of summing overlapping timers.

### Sizing Examples

| Body Limit | Concurrent Captures | One Raw Body Copy | Two Raw Body Copies |
| --- | ---: | ---: | ---: |
| 16 KiB | 1,000 | ~15.6 MiB | ~31.3 MiB |
| 256 KiB | 1,000 | ~250 MiB | ~500 MiB |
| 1 MiB | 2,000 | ~1.95 GiB | ~3.91 GiB |
| 1 MiB | 5,000 | ~4.88 GiB | ~9.77 GiB |

This table is a **fixed-body-size upper-bound estimate**. In real traffic, body sizes vary and copies are allocated and freed at different times. Even so, it suffices to refute the assumption that "1 MiB per request is small so we can buffer unlimited requests."

## 4. Body Bytes Are a Cryptographic Contract, Not a JSON Object

Consider two payloads:

~~~json
{"orderId":"o-401","amount":180000}
~~~

~~~json
{
  "orderId": "o-401",
  "amount": 180000
}
~~~

They represent identical business data yet have **different bytes** due to whitespace and newlines. Under a raw-byte signing contract, their SHA-256 digests must differ.

Variants that commonly cause mismatches and extra CPU if you attempt normalization:

- JSON property ordering, whitespace, number formatting.
- UTF-8/UTF-16, Unicode escapes, BOM.
- `LF` vs `CRLF` line endings.
- URL-encoded forms with percent-encoding or duplicate fields.
- Multipart boundaries, `Content-Disposition`, and file data.
- Gateway changing `Content-Encoding` or decompressing/recompressing bodies.
- Proxy rewriting URI/query/Host and signed headers.

**Do not** convert to `String`, call Jackson `readTree` then `writeValueAsBytes` to get a "canonical" body unless the protocol explicitly specifies a canonical JSON format with independent test vectors.

If the contract signs a digest sent by the client in a header, the verifier must still compute the digest over the **actually received body** and compare it against the signed header. Trusting `X-Content-SHA256` without inspecting the payload allows swapping the body while keeping the header signature intact.

## 5. Servlet / Spring MVC: A Single Read Can Deprive the Controller of the Body

In Spring MVC on Jakarta Servlet, `HttpServletRequest.getInputStream()` is a stream of the body; it is not rewindable by default. If an HMAC filter reads the entire body with:

~~~java
byte[] raw = request.getInputStream().readAllBytes();
String digest = sha256Hex(raw);
verifyHmac(request, digest);
chain.doFilter(request, response);
~~~

then a controller using `@RequestBody` may receive no body at all. `readAllBytes()` here is also **unbounded in size**, which is especially dangerous before knowing whether the client has a valid HMAC.

`ContentCachingRequestWrapper` is helpful for observing data already read, but:

1. Wrapping a request **does not automatically read** the body; `getContentAsByteArray()` may be empty before a consumer reads it.
2. Caching bytes that were read **does not mean** `getInputStream()` automatically rewinds for the controller.
3. A cache cap must not be mistaken for a safe limit on the entire body; never hash a truncated cache while downstream receives the full body.

For small JSON APIs, a practical approach is a **bounded replayable request wrapper**: capture within bounds, keep the body byte array under the request's own lifecycle control, hash once, and then serve a fresh stream from those same bytes to the MVC controller.

## 6. Java 17: Bounded, Low-Copy Replayable Wrapper

The following pattern is intended for **synchronous** Servlet processing, such as Spring Boot 3 + Spring Security 6:

~~~java
import jakarta.servlet.ReadListener;
import jakarta.servlet.ServletInputStream;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletRequestWrapper;

import java.io.BufferedReader;
import java.io.ByteArrayInputStream;
import java.io.IOException;
import java.io.InputStream;
import java.io.InputStreamReader;
import java.nio.charset.Charset;
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.util.HexFormat;

final class BoundedReplayableRequest
        extends HttpServletRequestWrapper {

    private final byte[] body;

    private BoundedReplayableRequest(
            HttpServletRequest request, byte[] captured) {
        super(request);
        // captured is created privately inside capture() and never
        // exposed externally; avoids an unnecessary clone.
        this.body = captured;
    }

    static BoundedReplayableRequest capture(
            HttpServletRequest request, int maxBytes)
            throws IOException {

        if (maxBytes <= 0 || maxBytes >= Integer.MAX_VALUE - 1) {
            throw new IllegalArgumentException("Invalid size limit");
        }

        // Read at most limit + 1 bytes to detect overflow.
        // Never call readAllBytes() on an untrusted request.
        InputStream input = request.getInputStream();
        byte[] data = input.readNBytes(maxBytes + 1);
        if (data.length > maxBytes) {
            throw new BodyTooLargeException();
        }
        return new BoundedReplayableRequest(request, data);
    }

    String sha256LowerHex() {
        try {
            return HexFormat.of().formatHex(
                MessageDigest.getInstance("SHA-256")
                    .digest(body));
        } catch (NoSuchAlgorithmException ex) {
            throw new IllegalStateException(
                "SHA-256 unavailable", ex);
        }
    }

    @Override
    public ServletInputStream getInputStream() {
        var input = new ByteArrayInputStream(body);
        return new ServletInputStream() {
            @Override
            public int read() {
                return input.read();
            }

            @Override
            public int read(byte[] b, int off, int len) {
                return input.read(b, off, len);
            }

            @Override
            public boolean isFinished() {
                return input.available() == 0;
            }

            @Override
            public boolean isReady() {
                // Synchronous Servlet path only.
                return true;
            }

            @Override
            public void setReadListener(ReadListener listener) {
                throw new UnsupportedOperationException(
                    "Non-blocking I/O needs a different adapter");
            }
        };
    }

    @Override
    public BufferedReader getReader() throws IOException {
        String name = getCharacterEncoding();
        Charset charset = name == null
            ? StandardCharsets.UTF_8
            : Charset.forName(name);
        return new BufferedReader(
            new InputStreamReader(getInputStream(), charset));
    }

    @Override
    public int getContentLength() {
        return body.length;
    }

    @Override
    public long getContentLengthLong() {
        return body.length;
    }

    static final class BodyTooLargeException
            extends IOException {}
}
~~~

### Cost Analysis of the Example

- `readNBytes(maxBytes + 1)` may allocate/copy while reading, yet **bounds the total bytes collected**; limits and timeouts at ingress/container are still necessary.
- `ByteArrayInputStream` creates a new stream object referencing `byte[]` **without copying the whole array**.
- The pattern intentionally omits `bodySnapshot()` because returning an array copy incurs a full-body copy; if a snapshot is truly needed, clone explicitly.
- The digest is computed from the **byte array stored on the request**, not from a `Reader`/`String`.
- The constructor accepts only the array allocated by `capture()` itself, never a mutable array still held by an external caller.
- Do not use this pattern directly for Servlet async/non-blocking I/O: `setReadListener` does not support that mode.
- `getParameter()` for URL-encoded forms or multipart resolvers can consume the body early; ensure proper adapter and filter ordering.

Only optimize away clones/copies when **ownership** is strictly proven. If multiple components can mutate the same array, prioritize integrity and make defensive copies.

## 7. Integrating into the HMAC Filter: Do Not Conflate Business Latency

A `OncePerRequestFilter` should capture, hash, and authenticate before letting the controller run:

~~~java
BoundedReplayableRequest wrapped;
try {
    wrapped = BoundedReplayableRequest.capture(
        request, MAX_BODY_BYTES);
} catch (BoundedReplayableRequest.BodyTooLargeException ex) {
    response.sendError(413);
    return;
}

String bodyDigest = wrapped.sha256LowerHex();

// evidenceParser extracts method, URI, signed headers, and digest
// from the actual request per the signing contract.
Authentication candidate =
    evidenceParser.parse(wrapped, bodyDigest);

Authentication verified =
    authenticationManager.authenticate(candidate);
// The provider must verify ACTIVE key, exact secret, MAC,
// timestamp, and atomic nonce claim; never fail open.

SecurityContext context = SecurityContextHolder.createEmptyContext();
context.setAuthentication(verified);
SecurityContextHolder.setContext(context);
try {
    chain.doFilter(wrapped, response);
} finally {
    SecurityContextHolder.clearContext();
}
~~~

This is an **illustrative code snippet**, not a complete filter: variables, parsers, and error handlers are omitted. `AuthenticationException` from authentication itself must go to the appropriate `AuthenticationEntryPoint`/failure handler; body-too-large errors must yield 413, and dependency errors must fail closed.

**Measure authentication latency up to the point the manager returns its decision**, not the entire duration of `chain.doFilter` labeled as HMAC latency. The downstream chain includes authorization, controller, DB, and response serialization. A valid HMAC followed by a controller 500 must still be distinguished in metrics.

Do not register the same filter twice (global Servlet filter + `SecurityFilterChain`), because doing so can read the body twice, increase overhead, and claim the nonce a second time as a false replay.

## 8. WebFlux: Backpressure Does Not Automatically Bound Bytes

In Spring WebFlux, the body is represented as `Flux<DataBuffer>`. Reactive Streams backpressure throttles the **number of requested elements**, not the total bytes a request may send.

Unsafe examples:

~~~java
Mono<DataBuffer> unlimited =
    DataBufferUtils.join(exchange.getRequest().getBody());

Mono<List<DataBuffer>> alsoUnlimited =
    exchange.getRequest().getBody().collectList();
~~~

Both can retain unbounded bodies in RAM. With Netty pooled/direct buffers, collecting them and failing to release on error/cancel also leaks off-heap memory.

### Bounded Capture and Release

~~~java
import org.reactivestreams.Publisher;
import org.springframework.core.io.buffer.DataBuffer;
import org.springframework.core.io.buffer.DataBufferUtils;
import reactor.core.publisher.Mono;

final class BoundedWebFluxBody {

    static Mono<byte[]> capture(
            Publisher<? extends DataBuffer> body,
            int maxBytes) {

        if (maxBytes <= 0) {
            return Mono.error(new IllegalArgumentException(
                "maxBytes must be positive"));
        }

        return DataBufferUtils.join(body, maxBytes)
            .map(joined -> {
                try {
                    byte[] copy =
                        new byte[joined.readableByteCount()];
                    joined.read(copy);
                    return copy;
                } finally {
                    DataBufferUtils.release(joined);
                }
            })
            .defaultIfEmpty(new byte[0]);
    }
}
~~~

`DataBufferUtils.join(body, maxBytes)` aggregates at most `maxBytes` per contract and emits `DataBufferLimitException` when exceeded. Once a joined buffer succeeds, the caller is responsible for releasing it. The operator cleans up accumulated buffers on cancel/error per contract; verify pooled-buffer lifecycle on your exact stack.

**Cost:** one or more Netty-managed `DataBuffer`s, the join step may use composite buffers, and `new byte[]` makes **one full-body copy** to retain the data for verification/replay. It is not completely zero-copy, yet is simple and appropriate for small bounded bodies.

### Downstream Replay

~~~java
import org.springframework.core.io.buffer.DataBuffer;
import org.springframework.core.io.buffer.DataBufferFactory;
import org.springframework.http.server.reactive.ServerHttpRequest;
import org.springframework.http.server.reactive.ServerHttpRequestDecorator;
import reactor.core.publisher.Flux;

final class ReplayableWebFluxRequest
        extends ServerHttpRequestDecorator {

    private final byte[] body;
    private final DataBufferFactory factory;

    ReplayableWebFluxRequest(
            ServerHttpRequest original,
            byte[] capturedBody,
            DataBufferFactory factory) {
        super(original);
        this.body = capturedBody.clone();
        this.factory = factory;
    }

    @Override
    public Flux<DataBuffer> getBody() {
        return Flux.defer(() ->
            Flux.just(factory.wrap(body.clone())));
    }
}
~~~

This pattern proactively clones into a request-immutable array, then creates an additional copy per subscription. It uses more memory than a single-subscriber version, but avoids replaying a **released pooled buffer** and is safer when the framework attaches additional subscribers. If you optimize away a copy, you must prove there is only one consumer and that data is never mutated or released prematurely.

**Do not** call `.cache()` on an unbounded pooled `Flux<DataBuffer>` just "so the controller can re-read." Never call `block()` or blocking Redis/Vault SDKs on the event loop; if a blocking API is unavoidable, isolate it on a bounded scheduler with concurrency/timeout caps, though reactive drivers are generally preferable.

## 9. Comparing Costs Between Spring MVC and Spring WebFlux

| Criterion | Spring MVC/Servlet | Spring WebFlux |
| --- | --- | --- |
| Body source | `ServletInputStream`, `Reader` | `Flux<DataBuffer>` |
| Waiting on I/O | Typically thread-bound per Servlet model | Reactive publisher/subscriber |
| Buffer/replay | `HttpServletRequestWrapper` | `ServerHttpRequestDecorator` |
| Typical memory | Heap `byte[]` + downstream DTO | Heap `byte[]` + pooled/direct buffers |
| Limit for custom HMAC | Read at most `limit + 1` bytes | `DataBufferUtils.join(body, limit)` |
| Risks | Long-held threads, heap/GC | Buffer leaks, cancel/release bugs, event-loop blocking |
| Re-reading raw body | Not re-readable by default | Source not re-subscribable by default |
| HMAC policy | Verify before business logic, preserve raw bytes | Same, through reactive chain |
| Security context | Servlet `SecurityContext` | Reactor Context / reactive security |

You cannot conclude one stack is always faster from its I/O model alone. Measure with **identical body sizes, signing contract, network, gateway, dependencies, and concurrency**. WebFlux does not eliminate hashing CPU or body retention cost; MVC does not necessarily have to copy the entire body to create a replay stream.

## 10. Streaming SHA-256: Saves Memory, Yet the Body Still Needs Storage

SHA-256 can be updated incrementally. Blocking `InputStream` example:

~~~java
import java.io.IOException;
import java.io.InputStream;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.util.HexFormat;

final class StreamingSha256 {

    static String hashHex(InputStream input, long maxBytes)
            throws IOException {
        if (maxBytes <= 0) {
            throw new IllegalArgumentException("Invalid limit");
        }
        try {
            MessageDigest sha =
                MessageDigest.getInstance("SHA-256");
            byte[] scratch = new byte[8192];
            long count = 0;
            int n;

            while ((n = input.read(scratch)) != -1) {
                count += n;
                if (count > maxBytes) {
                    throw new IOException("body_too_large");
                }
                sha.update(scratch, 0, n);
            }
            return HexFormat.of().formatHex(sha.digest());

        } catch (NoSuchAlgorithmException e) {
            throw new IllegalStateException(
                "SHA-256 unavailable", e);
        }
    }
}
~~~

This snippet's scratch memory is around 8 KiB regardless of body size. However, once the request is fully read, **the controller still needs the body**. Without storing it somewhere, bytes already streamed off the HTTP socket cannot be replayed.

Options:

| Strategy | Memory | Extra I/O | When Appropriate |
| --- | --- | --- | --- |
| Full bounded buffer in RAM | O(B), scaled by concurrency | Minimal when controller reads from RAM | Small JSON |
| Stream digest + write temp file, verify then replay | O(chunk) + metadata | Write and read temporary storage | Large uploads |
| Signed manifest / chunk-level signing protocol | Per authenticated chunk | Can reduce staging | True streaming, custom security contract |
| Digest on proxy-staged body | Backend can be lighter | Cost shifts to gateway | Edge with clear trust boundary and assertions |

If the HMAC signature covers the digest **of the entire body**, never allow a handler to produce side effects before seeing the final byte and completing signature verification. A chunk-signing protocol requires rules for ordering, offsets, total length, stream termination, and replay—**not** merely calling HMAC independently on each `DataBuffer`, as transport chunking can change.

Temporary storage needs quotas, encryption/access controls, timeouts, cleanup on error/cancel, and cross-tenant read isolation. "Not buffering on the heap" does not mean "zero cost."

## 11. CPU Cost: One Body Digest and One Canonical Request HMAC

An illustrative contract:

~~~text
HMAC-REQUEST-V1
POST
/api/orders?currency=VND
partner-a-k4
2026-11-28T04:00:00Z
b1d76e89-fb93-4de5-9c2d-6f5a836b5d14
<sha256-hex-of-raw-body>
~~~

The last line is a placeholder, not a real digest vector. Parties must agree on UTF-8, newlines, canonical query, signed headers, body encoding, key ID, and digest formatting.

Typical workflow:

1. Receive exact raw body bytes.
2. Compute `SHA-256(body)` **once**.
3. Insert the digest (hex/Base64 per contract) into the canonical request.
4. Run `HmacSHA256` on the canonical bytes with the **secret of the specified key ID**.
5. Compare signatures using a timing-safe operation; verify credential state, timestamp, and nonce.

If the canonical request is short, HMAC over the canonical string can be very cheap compared to hashing multi-MiB bodies. Do not optimize by parsing JSON to extract "important fields" and dropping integrity on the rest; that **changes the signing contract**.

### Avoiding Wasteful String Conversions

~~~java
// Avoid if the contract signs raw body bytes:
String text = new String(rawBody, StandardCharsets.UTF_8);
byte[] reconstructed = text.getBytes(StandardCharsets.UTF_8);
String bodyHash = sha256Hex(reconstructed);
~~~

Decoding/re-encoding adds allocations and may fail to preserve bytes on invalid input or differing charsets. Hash directly from the protocol-defined byte source.

A request-scoped `BodyEvidence` can hold the computed body length and digest so layers do not re-hash:

~~~java
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.util.HexFormat;

record BodyEvidence(long byteCount, String sha256Hex) {}

final class BodyEvidenceFactory {
    static BodyEvidence fromBytes(byte[] body) {
        try {
            byte[] digest =
                MessageDigest.getInstance("SHA-256")
                    .digest(body);
            return new BodyEvidence(
                body.length,
                HexFormat.of().formatHex(digest));
        } catch (NoSuchAlgorithmException e) {
            throw new IllegalStateException(
                "SHA-256 unavailable", e);
        }
    }
}
~~~

`BodyEvidence` **is not** an authentication result. A hash is not a secret and does not prove who owns the secret.

## 12. Content-Length, Transfer Encoding, and Body Limits

`Content-Length` can help reject oversized requests early, yet must not be trusted for **actual** payload size. The header may be missing, altered by a proxy, or omitted under chunked transfer encoding.

Wrong:

~~~java
if (request.getContentLengthLong() <= MAX_BYTES) {
    byte[] body = request.getInputStream().readAllBytes();
    // Can read past the intended limit.
}
~~~

Better practice:

- Reject early if a validated `Content-Length` exceeds the limit.
- Regardless of headers, enforce a **byte-count limit on the actual stream read**.
- Reject `Content-Length`/`Transfer-Encoding` ambiguities at ingress/proxy to mitigate request smuggling.
- Return 413 when oversized; **never hash a truncated body** and proceed.
- For decompressing gateways, cap both compressed and decompressed bytes to stop compression bombs.
- Configure body limits, read timeouts, connection caps, and rate limits at ingress **as well as** in HMAC capture.

In WebFlux, codec limits like `maxInMemorySize` help decoders but do not automatically bound a custom `WebFilter` joining raw bodies without a limit.

## 13. Slow Clients, Timeouts, and Pre-Authentication Cost

Suppose two clients each send an 8 KiB body:

~~~text
Client A: sends full body in 3 ms
Client B: sends full body in 45 seconds
~~~

SHA-256 processes nearly the same number of bytes, yet `T_receive` differs vastly. If the server waits for the full body before HMAC, client B can tie up sockets, threads, or reactive subscriptions **before the server knows whether the client is valid**.

Mitigations:

1. Cap connections, in-flight captures, and request read timeouts.
2. Set deadlines/idle timeouts suited to the endpoint rather than relying solely on byte limits.
3. Rate-limit pre-authenticated traffic so one IP or connection pool cannot exhaust resources.
4. Maintain separate budgets for hashing CPU, heap/direct memory, secret lookup, and replay store.
5. Track `time-to-first-byte`, `time-to-last-byte`, body read time, digest time, and manager decision time separately.
6. In WebFlux, clean up buffers/temporary storage on `cancel` as well as `error` and `complete`.

### Expect: 100-continue

HTTP/1.1 supports `Expect: 100-continue` so a client waits for a preliminary response before sending the body. The server/gateway can reject early based on headers, route, validated `Content-Length`, or policy. However, it **cannot verify an HMAC signature over the full-body digest before receiving the full body**. Thus `100-continue` is only a conditional protocol optimization, not authentication proof.

## 14. Concurrency and Admission Control

A small per-request body threshold is insufficient if concurrent requests are unbounded. Rough sizing formula:

~~~text
maxConcurrentCaptures
  × maxBodyBytes
  × estimatedSimultaneousCopyFactor
  ≤ memoryBudgetForHmacBodies
~~~

Leave headroom for memory excluded from the formula: Netty direct buffers, HTTP/2 flow-control queues, TLS buffers, GC, DTOs, heap allocations, and temporary disk.

**Admission control** can cap the number of in-flight HMAC body captures or total bytes retained. Under overload, reject per contract (typically 429 or 503), rather than letting the JVM run out of memory or dropping HMAC checks.

Signals to measure:

| Signal | Meaning |
| --- | --- |
| In-flight body captures | Number of requests mid-capture |
| Buffered bytes / estimated buffer memory | Heap/direct memory pressure from bodies |
| Request body size distribution | Real distribution, not only max limit |
| Allocation rate, GC pauses, heap occupancy | Cost of multiple body copies |
| Direct memory and pooled-buffer health | WebFlux/Netty pooling, leaks |
| Body read p50/p95/p99 | Network and capture cost |
| SHA-256 duration, bytes hashed/s | Crypto CPU cost |
| Nonce/secret lookup p95/p99 | Dependency latency unrelated to hashing |
| 413/429/503 | Resource limits or dependency failures |

A gateway may buffer the body before forwarding and shrink **backend read time**, but the cost does not disappear: it shifts to the gateway, which also needs memory/disk/timeouts. Measure end-to-end before concluding throughput improved.

## 15. Gateway/Proxy: Optimizations Can Alter Signed Bytes

| Gateway Behavior | Cost Impact | What Must Be Proven |
| --- | --- | --- |
| TLS termination | TLS CPU at edge, lighter backend | Backend must trust the exact gateway via mTLS/assertions |
| Request buffering | Backend receives body faster | Limits/temp cleanup at the gateway |
| Route rewrite | Simpler routing | Canonical external/internal target matches contract |
| JSON transform | May optimize payload | Does not cause raw-body digest to mismatch signature |
| Gzip decompress/recompress | Raises proxy CPU and memory | Were bytes signed before or after transformation? |
| Header normalization | Can reduce client errors | Duplicate/signed headers do not change meaning |
| Gateway HMAC verification | Reduces backend crypto | Principal assertion binds method/target/body and audience |
| Credential cache | Reduces secret lookups | Key rotation/revocation freshness is guaranteed |

Never trust external client-sent `X-Original-URI`, `X-Authenticated-Client`, or `X-Forwarded-Host` to "fix" canonical requests. A trusted gateway must strip incoming values, emit metadata per the trust contract, and the backend must verify provenance over an authenticated channel.

Also do not cache a "this signature is valid" decision and reuse it to allow the same request to run again. A resent request with the **same nonce/signature** must be treated as a replay even though the digest matches. Credential/secret caching is only safe when still checking the **exact key version and sufficiently fresh revoked/disabled state**.

## 16. Choosing a Strategy per Endpoint

| API | Preferred Strategy | Trade-off |
| --- | --- | --- |
| GET / empty body | Use empty-array digest if contract includes body hash | No body buffer needed |
| Small JSON POST (few KiB) | Bounded heap buffer, hash once, replay | Simple, predictable |
| Medium JSON POST (hundreds of KiB) | Buffer limit + concurrency budget | Watch GC/heap closely |
| Multipart/files (multi-GiB) | Stream digest to temp storage, verify before commit | Disk I/O, quotas, cleanup |
| Long-lived streaming | Purpose-built signed chunks/manifest | Complex protocol |
| Gateway-verified webhook | Verify at edge, internal assertion/mTLS to service | Gateway becomes security boundary |

**Do not** raise `maxBodyBytes` across all endpoints to match large uploads. Separate routes, policies, and backpressure/admission controls by workload so one request class cannot exhaust system resources.

## 17. SHA-256 Benchmarks and End-to-End Load Tests

### Microbenchmark

You can use JMH to measure SHA-256 across representative body sizes. Example:

~~~java
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.util.concurrent.TimeUnit;
import org.openjdk.jmh.annotations.*;

@State(Scope.Thread)
@BenchmarkMode(Mode.Throughput)
@OutputTimeUnit(TimeUnit.SECONDS)
@Warmup(iterations = 3)
@Measurement(iterations = 5)
@Fork(1)
public class Sha256BodyBenchmark {

    @Param({"0", "1024", "65536", "1048576"})
    int size;

    byte[] payload;

    @Setup(Level.Trial)
    public void prepare() {
        payload = new byte[size];
        new java.security.SecureRandom().nextBytes(payload);
    }

    @Benchmark
    public byte[] digest()
            throws NoSuchAlgorithmException {
        return MessageDigest.getInstance("SHA-256")
            .digest(payload);
    }
}
~~~

JMH requires benchmark libraries/plugins and is not built into Spring Boot. This test does not measure heap copies, HTTP upload, secret stores, Redis nonces, or controllers. Use JMH results to **compare digest cost**, not to extrapolate full-system capacity.

### End-to-End Load Test

Test across a matrix:

| Axis | Scenarios |
| --- | --- |
| Body | 0 B, 1 KiB, 16 KiB, 256 KiB, 1 MiB, limit+1 |
| Concurrent clients | 1, 10, 100, 1,000, and realistic levels |
| Network | LAN/WAN, slow upload, connection reset |
| HMAC | Valid, wrong signature, bad timestamp, replay |
| Credential | `ACTIVE`, `REVOKED`, `K3/K4` rotation |
| Dependencies | Fast/slow Redis/Vault, timeouts, failover |
| Proxy | Buffered, streamed, URI rewrite, gzip |
| Memory | Heap, direct memory, GC, pooled-buffer cleanup |
| Responses | 2xx, 401, 403, 413, 429, 503 |

Every valid request in a throughput test must carry a **unique timestamp and nonce**; if the load tool reuses a nonce, most requests are blocked as replays and measurements do not represent the valid path. A separate test group must intentionally replay requests to verify only one attempt passes the guard.

Report not only throughput, but also **p95/p99, body-read duration, digest duration, allocation rate, CPU, peak memory, 413 rate, and zero side effects on failed requests**.

## 18. Micrometer: Measuring Body Read, Digest, and Auth Outcomes Separately

Micrometer helper example with a fixed route group, without attaching caller IDs to labels:

~~~java
import io.micrometer.core.instrument.DistributionSummary;
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;
import java.util.Objects;
import java.util.concurrent.TimeUnit;

final class HmacBodyMetrics {
    private final Timer read;
    private final Timer hash;
    private final DistributionSummary bytes;

    HmacBodyMetrics(MeterRegistry registry) {
        Objects.requireNonNull(registry);
        read = Timer.builder("hmac.body.read.duration")
            .tag("route", "orders")
            .register(registry);
        hash = Timer.builder("hmac.body.hash.duration")
            .tag("route", "orders")
            .register(registry);
        bytes = DistributionSummary.builder("hmac.body.size")
            .baseUnit("bytes")
            .tag("route", "orders")
            .register(registry);
    }

    void captured(long startedNanos, long size) {
        read.record(
            System.nanoTime() - startedNanos,
            TimeUnit.NANOSECONDS);
        bytes.record(size);
    }

    void hashed(long startedNanos) {
        hash.record(
            System.nanoTime() - startedNanos,
            TimeUnit.NANOSECONDS);
    }
}
~~~

Usage in an adapter:

~~~java
long readStart = System.nanoTime();
BoundedReplayableRequest wrapped =
    BoundedReplayableRequest.capture(request, MAX_BYTES);
metrics.captured(
    readStart, wrapped.getContentLengthLong());

long hashStart = System.nanoTime();
String digest = wrapped.sha256LowerHex();
metrics.hashed(hashStart);

// Only after this: lookup credential, verify HMAC,
// check timestamp/nonce, and create principal.
~~~

The snippet records metrics on the **success path**; production code must handle 413, timeouts, cancellations, `IOException`, and dependency failures under the appropriate outcome branch. Do not mark a successful body capture as **HMAC valid**: record a valid auth result only after **key/HMAC/timestamp/nonce all succeed**.

Timers use monotonic `System.nanoTime()`; never use wall clock to measure duration. Conversely, checking `X-Timestamp` for HMAC requires reliable server UTC time and a defined window.

### Metrics That Should Not Be Merged

| Metric | Interpretation |
| --- | --- |
| Body read duration | Wait + body capture time |
| Body digest duration | SHA-256/body cost |
| Authentication duration | Credential + canonical HMAC + timestamp/nonce |
| Authorization duration | Principal/tenant/resource policy |
| HTTP server duration | Entire request, including business logic |
| Authentication outcome | Valid, invalid, not evaluated, unavailable, error |

Do not use `client_id`, `key_id`, `nonce`, `tenant_id`, raw URI, or body hash as Prometheus labels: they are high-cardinality or sensitive. Use only allowlisted route groups, results, reason enums, contract versions, and regions.

## 19. Dangerous Optimizations to Avoid

### A. Skipping Body Checks When Requests Are Large

If the body is part of the canonical contract, skipping the hash under overload removes integrity protection. **Return 413 or route to a separate upload flow**—never downgrade to header-only signing.

### B. Trusting Only a Client-Provided Digest Header

HMAC may sign the digest header, yet the server must still verify that header matches the actual received body; otherwise a swapped body after signing can slip through.

### C. Deserializing Then Serializing JSON to Compute the Digest

Increases CPU/allocations and alters bytes across formatting differences. Hash raw bytes or specify an explicit canonical JSON format in the protocol.

### D. Caching Authenticated Decisions by Signature

A repeat request with the same signature and nonce is a **replay** on subsequent attempts. Never use a cache hit as a reason to skip the nonce store.

### E. Recording the Nonce Before Confirming the Signature

An attacker without the secret can send predictable nonces to pre-occupy a legitimate client's nonces. Claim **after** HMAC passes, using an atomic operation.

### F. Relying Solely on `Content-Length`

The header is not completely trustworthy, especially across proxies or chunked encoding. Enforce limits on actual bytes read, timeouts, and concurrency budgets.

### G. Skipping Revocation Checks for a Fast Credential Cache

A `REVOKED` key can still produce a mathematically valid HMAC with its old secret. Caches must respect freshness and fail closed when state cannot be proven.

### H. Reusing a Pooled `DataBuffer` After Release

Zero-copy optimizations without a proven lifecycle can corrupt data or leak direct memory. Test success/error/cancel paths.

### I. Logging Raw Bodies to Debug Latency

Payloads may contain PII, payment data, or secrets. Log only size, route, duration, reason, and a managed correlation ID; never dump bodies or signatures.

### J. Running Business Logic Before Verifying the Full-Body Digest

When HMAC signs the digest of the entire body, the server cannot conclude the signature is valid before the final byte. Never emit events or write to the database prior to verification or a fully designed staging-commit protocol.

## 20. Correctness and Performance Test Matrix

| ID | Scenario | Expectation |
| --- | --- | --- |
| PERF-01 | Empty body | Hash of `byte[0]` matches contract |
| PERF-02 | Small JSON body | Valid HMAC; handler reads exact bytes |
| PERF-03 | Multi-chunk body | Digest independent of chunk boundaries |
| PERF-04 | Body at exact size limit | Proceeds when signature is valid |
| PERF-05 | Body 1 byte over limit | 413; no unbounded read/buffering |
| PERF-06 | Missing `Content-Length` | Byte limit still enforced |
| PERF-07 | Falsified `Content-Length` | Cannot bypass byte limit |
| PERF-08 | Whitespace/CRLF/Unicode altered after signing | HMAC mismatch on raw bytes |
| PERF-09 | JSON deserialize-serialize | Negative test catches altered bytes |
| PERF-10 | Invalid HMAC | No nonce claimed, no side effect |
| PERF-11 | Nonce replay across two gateways | At most one claim succeeds |
| PERF-12 | `REVOKED` key | No bypass via fast cache |
| PERF-13 | Valid HMAC but tenant B denied | 403/404 per policy, no access to B |
| PERF-14 | Slow upload below limit | Read timeout/admission limit triggers |
| PERF-15 | Many requests near size limit | Memory/GC/direct buffers within budget |
| PERF-16 | WebFlux mid-stream cancel | No `DataBuffer`/temp storage leak |
| PERF-17 | Oversized multipart/file | 413 or routed to staging path |
| PERF-18 | Gateway URI rewrite | Exact canonical target or signature fails |
| PERF-19 | Gzip/compression bomb | Cap both compressed and decompressed sizes |
| PERF-20 | Redis/secret store timeout | Fail closed, never 2xx |
| PERF-21 | Double filter registration | Does not claim nonce twice |
| PERF-22 | Retry after network timeout | New nonce + business idempotency |
| PERF-23 | Metrics exporter failure | Does not bypass authentication |
| PERF-24 | Timestamp at window boundary | Optimization does not widen acceptance window |
| PERF-25 | WebFlux re-subscribes to body | Does not reuse released pooled buffer |
| PERF-26 | Proxy returns 413 before backend | Ingress metrics record properly; backend sees nothing |
| PERF-27 | p99 spikes after enabling body signing | Isolate read/hash/key/nonce/downstream latencies |
| PERF-28 | Body limit 0 per route policy | Cleanly handles empty body or rejects without unbounded reads |

### MVC Unit Test for the Wrapper

~~~java
import static org.junit.jupiter.api.Assertions.*;
import java.nio.charset.StandardCharsets;
import org.junit.jupiter.api.Test;
import org.springframework.mock.web.MockHttpServletRequest;

class BoundedReplayableRequestTest {

    @Test
    void bodyCanBeReadTwiceWithoutChanges() throws Exception {
        byte[] content = "{\"id\":\"o-401\"}"
            .getBytes(StandardCharsets.UTF_8);

        MockHttpServletRequest request =
            new MockHttpServletRequest("POST", "/api/orders");
        request.setContent(content);

        BoundedReplayableRequest wrapped =
            BoundedReplayableRequest.capture(request, 1024);

        assertArrayEquals(
            content, wrapped.getInputStream().readAllBytes());
        assertArrayEquals(
            content, wrapped.getInputStream().readAllBytes());
    }

    @Test
    void rejectsPayloadOverLimit() {
        MockHttpServletRequest request =
            new MockHttpServletRequest("POST", "/api/orders");
        request.setContent(new byte[1025]);

        assertThrows(
            BoundedReplayableRequest.BodyTooLargeException.class,
            () -> BoundedReplayableRequest.capture(request, 1024));
    }
}
~~~

This tests the wrapper only and **does not verify full HMAC**. Test with an independent signer, credential registry/key rotation, timestamp/nonce store, `SecurityFilterChain`, and real controller. For WebFlux, use `StepVerifier`/`WebTestClient` and test pooled Netty buffers under cancellation. Load tests must capture resource budgets alongside security assertions.

## 21. Bottleneck Analysis Exercise

A Spring MVC system signs raw JSON bodies, yet the filter is implemented as follows:

~~~java
byte[] first = request.getInputStream().readAllBytes();
String json = new String(first, StandardCharsets.UTF_8);
byte[] reconstructed = objectMapper.writeValueAsBytes(
    objectMapper.readTree(json));
String digest = sha256Hex(reconstructed);
verifyHmac(digest);
chain.doFilter(request, response);
~~~

At peak traffic, there are 3,000 concurrent requests and p99 rises sharply. Ingress may gzip payloads, rewrite paths, and the Redis nonce store has high p99. The engineering team proposes increasing heap and dropping the body digest for requests over 100 KiB.

Answer:

1. Why can the current digest calculation violate a raw-bytes contract?
2. Which unnecessary allocations/copies exist?
3. Why might the controller receive an empty body?
4. If each request holds 1 MiB across 3,000 concurrent requests, how much memory can a single raw-body copy alone consume?
5. Why is optimizing SHA-256 unlikely to fix p99?
6. How should read, copy, SHA-256, secret lookup, and nonce claim stages be measured?
7. Can `ContentCachingRequestWrapper` be used to automatically rewind?
8. When the gateway decompresses gzip, at which point must signed bytes be defined?
9. When bodies are several GiB, which strategy allows verification before side effects without holding everything in RAM?
10. Which optimizations are forbidden because they break authentication or authorization boundaries?

**Guidance:** use a bounded replayable request; digest raw bytes per contract without JSON round-trips; bound concurrency and ingress; measure p99 by phase; improve the dependency causing the bottleneck. For oversized payloads, use verified temporary storage/streaming protocols. **Never** drop body hashing, atomic nonces, key revocation, or tenant authorization.

## 22. Production Checklist for Body Reading Cost

- Canonical request specifies exact byte definitions for method/URI/signed headers/body digest/key ID/timestamp/nonce.
- Digest is computed directly from raw body bytes without deserializing/re-serializing when the contract signs raw bytes.
- Body-size limits exist at ingress/container and HMAC capture; actual received bytes are enforced rather than trusting `Content-Length` alone.
- Spring MVC replays the body using a real wrapper; never assume `ContentCachingRequestWrapper` auto-rewinds.
- WebFlux bounds `DataBufferUtils.join` or enforces a streaming guard; release/cancel of pooled buffers is properly handled.
- Avoid unnecessary full-body copies while preserving immutable ownership of verified bytes.
- Timeouts/slow-client policies, concurrency admission, and a memory budget covering heap/direct memory/GC/temporary storage are in place.
- Hash the body once; do not re-hash in every filter when a trusted request-scoped digest can be shared.
- Credential key ID/version/`ACTIVE`/`REVOKED` are verified; secret caching never bypasses revocation.
- Nonce/timestamp are signed, claimed atomically **after valid HMAC**, and never skipped when the replay store errors.
- A valid HMAC principal still undergoes tenant/action/resource authorization.
- Gateway rewrites, Host/forwarded headers, and `Content-Encoding` are tested against the signing contract; never trust client-asserted metadata.
- Large-upload APIs use dedicated staging/chunk-signing protocols instead of buffering GiB inside an HMAC filter.
- SHA-256 microbenchmarks and full HTTP load tests are separated; never infer capacity from JMH alone.
- Dashboards track body bytes/read p95/p99, SHA-256 time, auth decision time, nonce latency, heap/direct memory, and rejection rates.
- Metric labels have bounded cardinality; never log sensitive bodies, HMAC signatures, shared secrets, or full canonical requests.
- Security and performance tests run together; invalid signatures, replays, or over-limit requests produce zero side effects.
- Tests cover slow clients, gzip, multipart, gateway rewrites, cancellations, key revocations, Redis timeouts/failover, and multi-instance concurrency.
- Under overload, the system rejects/throttles per policy rather than switching to a mode that skips body signing.
- Every optimization is compared before/after under an equivalent workload while re-verifying independent HMAC test vectors.

**Body reading cost for HMAC is the sum of data receipt time, hashing CPU, memory copies, downstream replayability, and concurrency pressure.** Effective optimization places limits at the right layers, cuts redundant copies, measures each phase, and uses streaming/staging for large payloads. Such optimizations succeed only when they still protect the HMAC canonical request, timestamp/nonce anti-replay, key rotation, and independent authorization.
