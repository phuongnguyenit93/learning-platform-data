# Reactive Body Caching

## 1. The Problem: Request Body in WebFlux Is a Stream, Not an Arbitrarily Readable String

In **Spring WebFlux**, the HTTP request body is represented as `Flux<DataBuffer>` rather than a synchronous Servlet-style `InputStream`. A custom HMAC authentication filter that needs to compute a signature over the **exact body bytes** typically has to read the body before the controller deserializes JSON. If the filter subscribes to `request.getBody()` and fails to replay the content properly, the controller may receive an **empty body**, encounter an error, or process bytes **different** from those verified by HMAC.

In the `SECURITY_AUTHENTICATION_HMAC_REQUEST_AUTHENTICATION` module, requests are signed with a shared-secret HMAC and **canonical method/URI/headers/body**. Learners must also apply signed timestamps/nonces against replay, manage key rotation, handle reverse proxies/gateways, and separate **authentication** from **authorization**. Consequently, **Reactive Body Caching** in the **Spring WebFlux integration** chapter is a **security boundary**, not just a trick for "reading a Flux twice."

Example:

```http
POST /v1/payments?currency=VND HTTP/1.1
Host: api.example.test
Content-Type: application/json
X-Client-Id: merchant-42
X-Key-Id: key-2026-b
X-Timestamp: 1790000050
X-Nonce: QEFCQ0RFRkdISUpLTE1OTw
X-Idempotency-Key: pay-041
X-Signature: fU9sZUSEz8Cr_d8S-ZZgII_Fy_7BG33mZ0Scbj9FDGM

{"paymentId":"pay-041","amount":125000,"currency":"VND"}
```

Suppose the signature covers `SHA-256(exactBodyBytes)`. The filter must enforce this sequence of events:

```text
Client HTTP request
   |
   v
Trusted ingress (reject ambiguous method/URI/headers/body framing)
   |
   v
WebFlux Security WebFilter
   |---- subscribe to request.getBody() exactly once
   |---- aggregate with a byte limit
   |---- snapshot exact bytes; release owned DataBuffer
   |---- verify HMAC + key status + signed timestamp + atomic nonce
   |---- if failed: DO NOT call downstream
   |
   v
ServerHttpRequestDecorator.getBody()
   |---- replay verified bytes using a fresh DataBuffer
   v
Controller / HttpMessageReader / business authorization
   |---- deserialize the exact signed body
   v
Transaction / idempotency / resource authorization
```

If the body had `amount=125000` during HMAC verification, yet middleware mutated the payload so the controller processed `amount=999999`, HTTP HMAC integrity is **broken at the trust boundary** even though the cryptographic primitives are completely sound.

**Lesson objective:** you will understand why a Flux body should generally be consumed only once at the network boundary, how to buffer and replay safely with `DataBufferUtils` and `ServerHttpRequestDecorator`, how to manage pooled buffers, memory/backpressure/cancellation, how to connect to reactive authentication, and how to test using `StepVerifier`/`WebTestClient`.

### 1.1. What Must Be Proven

- A **byte-level signing contract** exists: exact body snapshot, method, URI, header selectors, timestamp, and nonce.
- The body is **size-bounded** before aggregation; never call unbounded `collectList()`.
- Each `DataBuffer` has proper ownership handling: release after copying, never reuse a released pooled buffer, and never release twice.
- The body is replayed downstream **only after HMAC/freshness/nonce pass**, never re-fetching a different body from the source.
- Never turn WebFlux's non-blocking pipeline into `block()`, blocking JDBC/KMS calls on the event loop, or a mutable `ThreadLocal` principal.
- Oversized body, bad HMAC, nonce replay, or credential-store unavailability **never invoke the business handler**.
- Tests verify golden HMAC vectors, split chunks, empty bodies, over-limit errors, cancellation, concurrent requests, and gateway/body mutations.

## 2. `Flux<DataBuffer>` and Memory Lifecycle

### 2.1. `DataBuffer` Is Not Simply a `byte[]`

`ServerHttpRequest.getBody()` returns `Flux<DataBuffer>`. An HTTP body may arrive as:

```text
Chunk 1: {"paymentId":"pay-
Chunk 2: 041","amount":125000,
Chunk 3: "currency":"VND"}
```

Chunk boundaries depend on networking, buffering, runtime, and backpressure; they are **not** part of the HMAC contract. Receiving the exact same body bytes twice may split them into different numbers of chunks.

Nor may every `DataBuffer` be retained indefinitely. On Reactor Netty, a buffer can wrap a **reference-counted** `ByteBuf`; keeping a reference after the owner releases it can cause `IllegalReferenceCountException`, corrupt reads, or memory leaks. With heap-backed `DefaultDataBuffer`, release behavior can differ. **Code must adhere to Spring's `DataBufferUtils` contract rather than assuming the runtime always uses heap buffers.**

### 2.2. Pooled Buffers: Retain/Release and Ownership

| Action | Meaning |
| --- | --- |
| `DataBuffer.read(byte[])` | Copies readable bytes into an application snapshot; advances read position |
| `DataBufferUtils.join(body, limit)` | Bounded aggregation, may return a zero-copy composite or merged buffer |
| `DataBufferUtils.release(joined)` | Returns the owned buffer after copying/processing completes |
| `DataBufferUtils.retain(buffer)` | Increments reference count when holding a pooled buffer is required; **needs a matching release plan** |
| `DataBufferUtils.releaseConsumer()` | Utility to release `DataBuffer`s that are discarded/consumed |
| `DataBufferFactory.wrap(byte[])` | Creates a `DataBuffer` from bytes; ownership of emitted buffers passes downstream |

**Rule:** When using `DataBufferUtils.join`, input buffers folded into the aggregate are **released according to the lifecycle of the joined result**, so **do not release each input buffer separately and then release the joined buffer again**. Copying to a `byte[]` inside a `try/finally` block and releasing the joined result exactly once is the easiest approach to prove for small bounded bodies.

When the source `Flux` errors or cancels during `join`, Spring manages releasing accumulated buffers. When writing custom `reduce`, `collectList`, `cache`, or `publish` operators, the application must design its own ownership/discard/cancellation handling; missing a step can leak pooled memory. Never copy patterns that "store a `DataBuffer` in an instance field and replay it forever."

### 2.3. Why Is Subscribing to the Body Twice Risky?

`request.getBody()` is a publisher tied to receiving the HTTP request. It makes **no guarantee** that you can re-subscribe and read the exact same byte stream a second time. A one-shot source may emit nothing the second time, emit an error, or already be consumed.

Antipattern:

```java
Mono<byte[]> digestInput = readAll(request.getBody());
// First subscription to compute MAC.

return digestInput.flatMap(bytes -> {
    verifyHmac(bytes);
    return chain.filter(exchange); // Controller still reads original getBody().
});
```

After the filter subscribes to the original body, the controller may no longer be able to read it. The right approach: **aggregate once**, snapshot exact bytes, and **decorate the request** so downstream reads the verified body from the snapshot.

### 2.4. Do Not Use `body.toString()` for Signing

The following values can differ **byte-for-byte** despite having identical JSON semantics:

```json
{"amount":125000,"currency":"VND"}
```

```json
{ "currency": "VND", "amount": 125000 }
```

If the contract signs **raw body bytes**, these two JSON payloads hash differently. Do not parse into an object → re-serialize → sign; do not `trim()`, change line endings, alter Unicode normalization, or append newlines. If the API wants to sign canonical JSON semantics, design a **dedicated canonical JSON contract**, rather than doing so implicitly in the HMAC `WebFilter`.

## 3. Reactive Body-Handling Strategies and Choosing Appropriately

### 3.1. Four Strategies

| Strategy | When Appropriate | Risks / Limitations |
| --- | --- | --- |
| **Bounded aggregate → immutable `byte[]` → replay** | Small JSON/API bodies where HMAC must verify before controller | O(body size) RAM/request, concurrency limits |
| **Bounded aggregate → retain pooled `DataBuffer` → replay** | Reducing copies in tightly controlled pipelines | Complex ref-counts, race/use-after-release, cancellation leaks |
| **Streaming HMAC digest** | Large payloads/uploads | Must not allow business side effects before full tag verification; hard replay/stream ownership |
| **Verify at trusted gateway** | Gateway can hash body before backend | Internal assertion must bind request/body over a protected channel; prevent backend bypass |

This lesson picks **bounded copy-to-heap snapshot** because it makes verifying **signed bytes == bytes received by controller** and releasing pooled buffers straightforward. It is a **bounded lab pattern**, not an optimal solution for multi-GiB file uploads.

### 3.2. Why Enforce a Limit Directly Inside `join`?

Unsafe code:

```java
// WRONG for public endpoints: unbounded body.
return DataBufferUtils.join(request.getBody())
    .map(buffer -> /* copy everything */);
```

Attackers can send huge or slow bodies, or many concurrent requests, inflating memory, holding connections open longer, and exhausting event-loop/service resources.

Use the bounded overload:

```java
DataBufferUtils.join(request.getBody(), 64 * 1024)
```

When `maxByteCount` is exceeded, Spring emits `DataBufferLimitException`; the filter must return **413 Payload Too Large**, never letting the request proceed or synthesizing an empty body. Add **ingress max request size, timeouts/rate limits, concurrency controls**, and decompression limits if content codings are supported. `Content-Length` can be absent or forged; never rely solely on that header to enforce policy.

Note on `DataBufferUtils.join`: the result can be a **zero-copy composite buffer**. Copy exactly `readableByteCount()` into a `byte[]` and release the joined result rather than holding the composite across the request lifecycle.

### 3.3. Concurrency-Aware Memory Budget

For example, if each request is allowed to buffer 64 KiB:

```text
64 KiB/request × 2,000 simultaneous buffered requests
≈ 125 MiB just for one snapshot byte[] copy.

Plus DataBuffer aggregates, decoder objects, JSON models,
connection state, KMS/Redis operations, allocator overhead...
```

The figure above is **only the snapshot memory estimate**, not total heap/direct memory. Spring reactive uses I/O resources efficiently, yet **does not remove physical RAM limits**. The `maxBytes` policy must be paired with global/per-client concurrency caps, read timeouts, request rates, max headers, and backpressure.

### 3.4. Cancellation and Errors Differ from a Completed Body

A body stream can terminate in three ways:

- **Complete:** all bytes received, snapshot created; only after verification passes is downstream decorated.
- **Error:** client disconnect, decoder/proxy error, or limit exceeded → no authenticated principal and no business execution.
- **Cancel:** subscription cancelled; the source must release/discard received pooled buffers, and no snapshot may enter a global cache.

In particular, **never** replace `DataBufferLimitException` with `Mono.empty()` or `onErrorResume(e -> Mono.just(new byte[0]))`. HMAC over an empty body is a **different message** and can lead to fail-open or flow confusion if credentials are assigned prematurely.

## 4. Security Boundaries: HMAC, Nonce, Key Rotation, and Authorization

### 4.1. What Does HMAC Protect?

An illustrative contract `HTTP-HMAC-WEBFLUX-BODY-V1` signs:

- HTTP method `POST`.
- Raw path `/v1/payments`.
- Raw query `currency=VND`.
- Trusted external authority `api.example.test`.
- Singleton `Content-Type: application/json`.
- Singleton `X-Client-Id`, `X-Key-Id`, `X-Timestamp`, `X-Nonce`, `X-Idempotency-Key`.
- `SHA-256(exactBodyBytes)` on the last line.
- Domain prefix `HTTP-HMAC-WEBFLUX-BODY-V1` to prevent cross-protocol signature reuse.

`X-Signature` carries the HMAC tag and **is not part of the canonical input**. A request with a 56-byte body and identical metadata must produce **the same canonical bytes regardless of whether Reactor Netty splits the body into 1 or 8 chunks**.

**All fields are untrusted input** before MAC verification; `clientId/keyId` are only selectors. The verifier must look up **exactly one** credential for `(trusted environment, claimed client, claimed key)` and check owner/status/algorithm/not-before/expiry, never trying other keys when the MAC fails.

### 4.2. Authentication Ordering

```mermaid
flowchart TD
    A["Public request"] --> B["Trusted ingress: framing, duplicates, limits"]
    B --> C["Parse signed headers and canonical URI metadata"]
    C --> D["DataBufferUtils.join(body, maxBytes)"]
    D --> E{"Aggregation complete within size limit?"}
    E -- "No" --> X["413/error; no business invocation"]
    E -- "Yes" --> F["Copy exact byte[]; release joined DataBuffer"]
    F --> G["Lookup exact credential / verify HMAC"]
    G --> H{"MAC and key status valid?"}
    H -- "No" --> Y["401; no downstream"]
    H -- "Yes" --> I["Signed timestamp freshness + atomic nonce claim"]
    I --> J{"Nonce claimed once?"}
    J -- "No" --> Y
    J -- "Yes" --> K["VerifiedPrincipal in Reactor Context"]
    K --> L["Request decorator re-emits snapshot"]
    L --> M["Spring Security authorization and controller"]
    M --> N["Resource authorization + idempotency transaction"]
```

**Never call** `chain.filter(exchange)` before all HMAC and replay checks complete. A controller could commit a payment side effect while the body is still streaming; if the final signature fails, there is no way to "uncommit" the transaction.

### 4.3. Timestamp and Nonce

In the fixture:

```text
signedTimestamp = 1790000050
trustedServerNow = 1790000040
pastTolerance = 300 seconds
futureTolerance = 30 seconds
nonce = 16 raw bytes, Base64url without padding
```

Example policy:

```text
now - 300 <= signedTimestamp <= now + 30
nonceExpiry = signedTimestamp + 300 + 60
replayKey = (environment, verifiedClientId, rawNonceBytes)
```

Nonce claiming must be **atomic on shared storage** (e.g., Redis `SET NX` with atomic TTL) and **only after MAC+time pass**. When a client rotates key A→B, the replay namespace omits `keyId` so the same client cannot reuse nonce N under two key versions. If Redis/KMS outcome is unknown, **fail closed**—never skip the guard.

### 4.4. Body Caching Does Not Solve Authorization

A valid HMAC proves the caller signed **these bytes**, not that the caller is permitted to transfer money from the account named in the body. The controller/business layer must verify the verified principal, permissions/scopes, resource ownership, and tenant within the same transaction boundary, plus idempotency by `(verified client, operation, idempotency key)`.

A business retry after a network timeout must use a **fresh nonce/timestamp/HMAC** while preserving the **same idempotency key and business intent fingerprint**; body caching protects only exact bytes and does not prevent double charging on its own.

## 5. Byte Rules for WebFlux Bodies and Gateways

### 5.1. `Transfer-Encoding`, `Content-Encoding`, and Source Body

HTTP chunking and HTTP/2 frames are transport framing, not application HMAC body bytes under this contract. WebFlux `Flux<DataBuffer>` typically sees application payload bytes **after transport framing has been stripped**. However, `Content-Encoding: gzip` can create discrepancies between **compressed bytes** and **decompressed bytes** depending on gateways/filters. If the signer hashes compressed body bytes while the verifier hashes decompressed bytes, HMAC mismatches; if a gateway verifies one representation while the backend consumes another, the integrity boundary is broken.

**V1 of this lesson accepts only `identity` content coding**, `Content-Type: application/json`, and exact UTF-8 JSON bytes as received at the verified boundary. Reject any `Content-Encoding` other than `identity` in lab policy; production wanting gzip support must specify whether bytes are signed **before or after decompression**, defend against decompression bombs, and keep gateway and backend aligned.

### 5.2. URI and Authority Behind a Reverse Proxy

`request.getURI().getRawPath()`/`getRawQuery()` reflect the representation WebFlux receives, **not guaranteed to be the raw wire bytes before the gateway**. A proxy can percent-decode, normalize slashes, reorder query params, or change `Host`. If the signer signs the public URL while the verifier signs an internal URL, HMAC fails; if the gateway authenticates the public URL while the backend executes a non-equivalent rewritten route, a security gap opens.

Rules:

- Pick **a single trusted ingress verification point** or an authenticated original-request representation.
- Define method/raw path/query/signed authority and normalize or reject ambiguous encoding at the boundary.
- Never use `X-Forwarded-Host`/`X-Original-URI` supplied by Internet callers as an authentication source.
- Reject duplicate signed headers **before coalescing**; WebFlux `HttpHeaders.getFirst` does not prove a wire header appeared only once if a proxy already merged fields.

### 5.3. Header Semantics and Signature Output

Field names are case-insensitive per HTTP; `X-Key-Id` and `x-key-id` refer to the same field. **Values** for client ID, key ID, nonce, and the Base64url tag preserve exact casing per contract. Do not `trim()`/`toLowerCase()` entire values to "fix" requests.

The `X-Signature` header is the output tag and never signs itself. The versioned canonical request in `HTTP-HMAC-WEBFLUX-BODY-V1` protects **client ID, key ID, timestamp, and nonce**; missing/invalid/duplicate fields must be rejected before selecting a secret.

## 6. Independent Golden HMAC-SHA256 Vectors for Body Snapshot

### 6.1. Exact Bytes

JSON body, **no trailing newline**:

```json
{"paymentId":"pay-041","amount":125000,"currency":"VND"}
```

- **Body length:** 56 UTF-8 bytes.
- **SHA-256 body lowercase hex:** `ac3c72a34cf5ecd49e3dd94ce69e6a993cd641baf5cb559f625cabcb410e7c79`.
- Nonce raw bytes hex `404142434445464748494a4b4c4d4e4f` (16 bytes) → unpadded Base64url `QEFCQ0RFRkdISUpLTE1OTw`.
- `X-Timestamp: 1790000050` and trusted test clock `1790000040`.
- **Canonical request:** 12 lines, 302 UTF-8 bytes, LF-separated (`0x0A`), **no trailing LF**.

Canonical request with key B:

```text
HTTP-HMAC-WEBFLUX-BODY-V1
POST
/v1/payments
currency=VND
authority:api.example.test
content-type:application/json
x-client-id:merchant-42
x-key-id:key-2026-b
x-timestamp:1790000050
x-nonce:QEFCQ0RFRkdISUpLTE1OTw
x-idempotency-key:pay-041
ac3c72a34cf5ecd49e3dd94ce69e6a993cd641baf5cb559f625cabcb410e7c79
```

Canonical input A changes only the line `x-key-id:key-2026-b` to `x-key-id:key-2026-a`. HMAC uses the respective secret; never overwrite secret A under the same key ID.

### 6.2. Raw Keys and Tag Outputs

Two **public lab-only test secrets**, never for production:

```text
Key A ID: key-2026-a
A raw secret hex (bytes 00..1f):
000102030405060708090a0b0c0d0e0f101112131415161718191a1b1c1d1e1f

Key B ID: key-2026-b
B raw secret hex (bytes 20..3f):
202122232425262728292a2b2c2d2e2f303132333435363738393a3b3c3d3e3f
```

| Vector | Canonical Bytes | HMAC-SHA256 Raw Hex | Unpadded Base64url Tag (43 chars) |
| --- | --- | --- | --- |
| A, `key-2026-a` | 302 | `1e83f79ff11539c79ce68d29def8505fb89bfa0117a26df9e471b2392c8e7ae4` | `HoP3n_EVOcec5o0p3vhQX7ib-gEXom355HGyOSyOeuQ` |
| B, `key-2026-b` | 302 | `7d4f6c654484cfc0abfddf12f99660208fc5cbfec11b7de667449c6e3f450c63` | `fU9sZUSEz8Cr_d8S-ZZgII_Fy_7BG33mZ0Scbj9FDGM` |

These vectors were computed **independently** from the exact body and canonical bytes to avoid "both signer and verifier sharing the same bug" in round-trip-only tests. A body snapshot split across 1, 3, or 20 `DataBuffer`s must produce **the exact same SHA-256/HMAC** as long as byte order and contents remain unchanged.

### 6.3. Test Mutations

| Mutation | Body Length | Expected HMAC Behavior |
| --- | --- | --- |
| Same 56 bytes, split into different chunks | 56 | **Tag unchanged** |
| Append one `0x0A` byte to end of body | 57 | Different body digest, different tag |
| Change `125000` to `125001` | 56 | Different body digest, different tag |
| Reorder JSON fields | May differ | Different body digest, different tag per raw-byte contract |
| Change `X-Key-Id` while keeping tag B | 56 | Verifier rejects |
| Body exceeds configured max bytes | `>max` | `413` before authentication and business logic |
| Body contains an invalid UTF-8 byte | Varies | HMAC still computed over bytes; JSON decoder may reject after authn |

**Note:** Invalid JSON/UTF-8 is not necessarily an HMAC failure: the MAC verifies exact bytes; JSON schema/encoding errors are a subsequent step. A V1 endpoint expecting valid JSON must handle decoder/schema errors **without side effects**. Never re-serialize the body to "fix" errors to match a signature.

### 6.4. Vectors Are Not Live Credentials

Fixture timestamps/nonces are strictly for deterministic tests. Production generates secrets with a CSPRNG/protected provisioning and a fresh nonce on every attempt. If you submit vector A with nonce N and then submit vector B under the same verified client against a **shared replay store**, B must be rejected as a replay even though both MACs are mathematically valid. Test **purely cryptographic** goldens prior to nonce claiming or isolate test environments intentionally.

## 7. Java 17: Bounded Body Snapshot + Request Decorator

### 7.1. Contract of `ReactiveBodySnapshotV1`

In WebFlux, the clearest and easiest-to-verify pattern for small JSON bodies is:

1. `DataBufferUtils.join(sourceFlux, maxBytes)` → a bounded aggregate.
2. Read `readableByteCount()` and **copy** into a dedicated `byte[]`; always call `DataBufferUtils.release(joined)` in `finally`.
3. When the source emits no `DataBuffer` at all, return snapshot `new byte[0]` (avoid dropping the downstream flow or turning `Mono.empty()` into an authenticated request).
4. After HMAC/freshness/replay succeed, construct a `ServerHttpRequestDecorator` whose `getBody()` returns `Flux.defer`.
5. **On every downstream subscribe**, create a fresh `DataBuffer` wrapping a **cloned `byte[]`**, preventing multiple subscribers from sharing buffer positions or mutating the same memory.
6. When downstream cancels/truncates, attach `doOnDiscard` to release discarded buffers; bodies consumed by decoders are the decoder's ownership responsibility.

This lesson intentionally **does not retain pooled `DataBuffer`s for replay**, reducing reference-counting complexity. The snapshot is a bounded, request-scoped heap `byte[]`; never store it in a singleton or static cache.

### 7.2. Class `ReactiveBodySnapshotV1.java`

```java
import java.util.Objects;
import org.springframework.core.io.buffer.DataBuffer;
import org.springframework.core.io.buffer.DataBufferFactory;
import org.springframework.core.io.buffer.DataBufferUtils;
import org.springframework.http.server.reactive.ServerHttpRequest;
import org.springframework.http.server.reactive.ServerHttpRequestDecorator;
import org.springframework.web.server.ServerWebExchange;
import reactor.core.publisher.Flux;
import reactor.core.publisher.Mono;

public final class ReactiveBodySnapshotV1 {
    public static final int MAX_BODY_BYTES = 64 * 1024;

    private ReactiveBodySnapshotV1() {}

    /**
     * One subscription to the ORIGINAL request body per call.
     * A complete aggregation yields exactly one independent byte[].
     * Overflow and upstream failures propagate as errors.
     */
    public static Mono<byte[]> captureOnce(
            ServerHttpRequest original) {
        Objects.requireNonNull(original, "original");

        return DataBufferUtils.join(
                original.getBody(), MAX_BODY_BYTES)
            .map(joined -> {
                try {
                    // Retain exact readable bytes; do not use
                    // joined.toString(), decode JSON, or normalize.
                    int n = joined.readableByteCount();
                    byte[] copy = new byte[n];
                    joined.read(copy);
                    return copy;
                } finally {
                    // The JOINED result owns aggregated buffers.
                    // Do NOT separately release the source chunks.
                    DataBufferUtils.release(joined);
                }
            })
            // Body publisher can complete with ZERO buffers.
            // It must produce an empty BYTE SNAPSHOT, not
            // terminate the whole authn pipeline silently.
            .defaultIfEmpty(new byte[0]);
    }

    /**
     * Original body has already been consumed once by captureOnce.
     * getBody now re-emits only the authenticated snapshot.
     *
     * No DataBuffer instance is reused between subscriptions.
     */
    public static ServerHttpRequest decorate(
            ServerWebExchange exchange,
            byte[] verifiedSnapshot) {
        Objects.requireNonNull(exchange, "exchange");
        Objects.requireNonNull(verifiedSnapshot, "body");

        final byte[] frozen = verifiedSnapshot.clone();
        final DataBufferFactory factory =
            exchange.getResponse().bufferFactory();

        return new ServerHttpRequestDecorator(
                exchange.getRequest()) {
            @Override
            public Flux<DataBuffer> getBody() {
                return Flux.defer(() -> {
                    if (frozen.length == 0) {
                        return Flux.<DataBuffer>empty();
                    }
                    // Fresh bytes + fresh DataBuffer per subscribe.
                    // Downstream may mutate read positions.
                    DataBuffer next =
                        factory.wrap(frozen.clone());

                    return Flux.just(next)
                        .doOnDiscard(
                            DataBuffer.class,
                            DataBufferUtils::release);
                });
            }
        };
    }
}
```

### 7.3. Why Copy Before Releasing?

If `join` returns a composite Netty pooled buffer and the filter stores it directly:

```java
// WRONG: holding a pooled DataBuffer after releasing it,
// or replaying one instance with a mutable readPosition.
DataBuffer cached = joined;
DataBufferUtils.release(joined);
return Flux.just(cached);
```

downstream may read an already-released object. Skipping release to avoid that error risks a **direct-memory leak** across requests and cancellations. Copying to `byte[]` decouples the body's lifetime from the pooled buffer; the decorator allocates a fresh buffer per subscription.

### 7.4. Why Is `Flux.defer` Important?

Suboptimal code:

```java
DataBuffer once = factory.wrap(snapshot);
@Override
public Flux<DataBuffer> getBody() {
    return Flux.just(once);
}
```

The first subscription may advance the read position or the decoder may release `once`. A second subscription receives the already-consumed/released object. Conversely:

```java
@Override
public Flux<DataBuffer> getBody() {
    return Flux.defer(() ->
        Flux.just(factory.wrap(snapshot.clone())));
}
```

Each subscription gets a fresh buffer. The full example also handles empty bodies and discard/cancellation. **Do not** infer that multi-subscription is always business-safe: allowing bytes to be re-read does not permit executing the same payment twice; idempotency and authorization remain independent.

### 7.5. `DataBufferLimitException` Must Remain an Error

`DataBufferUtils.join(body, maxBytes)` emits `DataBufferLimitException` when total bytes exceed the limit; never write:

```java
// WRONG: oversized body silently turns into an empty body and may proceed.
.onErrorResume(DataBufferLimitException.class,
    ex -> Mono.just(new byte[0]))
```

Correctly **map it to 413** at the filter/HTTP boundary and **do not subscribe to `chain.filter`**. If a body **exactly equals** the limit, the contract may allow it (still requiring adequate memory/CPU); if larger by even one byte, reject. You can inspect `Content-Length` to fail fast, yet you must still bound **actual bytes received** since headers can be missing, forged, or chunked.

### 7.6. Cancellation After Releasing the Aggregate

Once `captureOnce` finishes receiving the body, it has copied the bytes and released the aggregate. If the client disconnects **before** verification completes or before downstream consumes the body, the `byte[]` snapshot is garbage-collected as soon as the reactive pipeline drops its references (since it is not stored in any static cache). If cancellation occurs **during** aggregation, `DataBufferUtils.join` releases the accumulated buffers. Downstream Netty buffers created by the decorator also have their own lifecycle and must be handled by consumers and discard hooks.

To uncover real leaks, enable Netty leak detection and write tests cancelling subscriptions at multiple points. A unit test that does not throw an exception **does not prove** native memory is leak-free.

## 8. Java 17: Reading Signed Headers and Metadata Before Receiving the Body

### 8.1. Why Validate Headers Before `join`?

If a request lacks `X-Client-Id`, `X-Key-Id`, or `X-Signature`, the filter should reject early **without buffering 64 KiB of caller body**. Similarly, overly long metadata, malformed methods/URIs, or disallowed `Content-Encoding` should be blocked at the earliest possible ingress/filter layer.

Good ordering:

```text
Validate trusted HTTP framing + duplicate signed headers
Validate method/path/query, selected header grammar and size
Capture bounded body ONCE
Validate credential/HMAC/time/replay
Decorate authenticated snapshot and continue
```

This reduces memory/CPU DoS, yet **does not** replace bounded join and concurrency limits: an attacker can still send syntactically valid headers to force the filter to buffer the body.

### 8.2. Class `HmacWebFluxClaimsV1.java`

```java
import java.util.List;
import java.util.regex.Pattern;
import org.springframework.http.HttpHeaders;
import org.springframework.http.HttpMethod;
import org.springframework.http.server.reactive.ServerHttpRequest;
import org.springframework.security.authentication.BadCredentialsException;
import org.springframework.web.server.ServerWebExchange;

public final class HmacWebFluxClaimsV1 {
    private static final Pattern IDENTIFIER =
        Pattern.compile("[A-Za-z0-9._-]{1,64}");
    private static final Pattern TIMESTAMP =
        Pattern.compile("[1-9][0-9]{0,18}");
    private static final Pattern NONCE =
        Pattern.compile("[A-Za-z0-9_-]{22}");
    private static final Pattern TAG =
        Pattern.compile("[A-Za-z0-9_-]{43}");

    public record Claims(
        String method,
        String rawPath,
        String rawQuery,
        String trustedAuthority,
        String contentType,
        String clientId,
        String keyId,
        String signedTimestamp,
        String nonceB64url,
        String idempotencyKey,
        String signatureB64url
    ) {}

    private HmacWebFluxClaimsV1() {}

    private static String exactlyOne(
            HttpHeaders headers, String fieldName) {
        List<String> values = headers.get(fieldName);
        if (values == null || values.size() != 1
                || values.get(0) == null) {
            throw new BadCredentialsException(
                "Invalid HMAC request headers");
        }
        // Does not reconstruct raw duplicated HTTP fields that
        // were already coalesced/dropped by a proxy.
        return values.get(0);
    }

    private static void requireMatch(
            Pattern pattern, String value) {
        if (!pattern.matcher(value).matches()) {
            throw new BadCredentialsException(
                "Invalid HMAC request headers");
        }
    }

    public static Claims parse(ServerWebExchange exchange) {
        ServerHttpRequest request = exchange.getRequest();
        HttpHeaders headers = request.getHeaders();

        String rawPath = request.getURI().getRawPath();
        String rawQuery = request.getURI().getRawQuery();
        if (request.getMethod() != HttpMethod.POST
                || !"/v1/payments".equals(rawPath)
                || !"currency=VND".equals(rawQuery)) {
            throw new BadCredentialsException(
                "Unsupported signed request target");
        }

        // This LAB rejects compressed request bodies.
        List<String> codings =
            headers.get(HttpHeaders.CONTENT_ENCODING);
        if (codings != null && !codings.isEmpty()) {
            if (codings.size() != 1
                    || !"identity".equalsIgnoreCase(
                        codings.get(0))) {
                throw new BadCredentialsException(
                    "Unsupported content encoding");
            }
        }

        String contentType =
            exactlyOne(headers, HttpHeaders.CONTENT_TYPE);
        if (!"application/json".equals(contentType)) {
            throw new BadCredentialsException(
                "Invalid signed content type");
        }

        String clientId =
            exactlyOne(headers, "X-Client-Id");
        String keyId =
            exactlyOne(headers, "X-Key-Id");
        String ts =
            exactlyOne(headers, "X-Timestamp");
        String nonce =
            exactlyOne(headers, "X-Nonce");
        String idem =
            exactlyOne(headers, "X-Idempotency-Key");
        String tag =
            exactlyOne(headers, "X-Signature");

        requireMatch(IDENTIFIER, clientId);
        requireMatch(IDENTIFIER, keyId);
        requireMatch(IDENTIFIER, idem);
        requireMatch(TIMESTAMP, ts);
        requireMatch(NONCE, nonce);
        requireMatch(TAG, tag);

        try {
            Long.parseLong(ts);
        } catch (NumberFormatException overflow) {
            throw new BadCredentialsException(
                "Invalid timestamp", overflow);
        }

        // A trusted ingress has already established the
        // externally visible authority, not an untrusted
        // X-Forwarded-Host from the public request.
        return new Claims(
            "POST", rawPath, rawQuery,
            "api.example.test", contentType,
            clientId, keyId, ts, nonce, idem, tag
        );
    }
}
```

### 8.3. Limitations of `HttpHeaders`

`HttpHeaders.get("X-Key-Id")` can return multiple values, so checking `size()==1` is necessary. However, if a reverse proxy already **coalesced** them into one string like `"A, B"`, the code only sees **a single value containing a comma**, which strict regex rejects. If a gateway **drops an occurrence** before Servlet/Netty, WebFlux cannot detect the missing value. A raw-wire ingress duplicate guard remains mandatory.

When a real API supports `Authorization: HMAC ...` instead of `X-...` fields, parse `Authorization` with its own versioned grammar, reject duplicate schemes/parameters, and sign the parsed values into the canonical request. **Never put the raw header containing the signature output into the HMAC input.**

### 8.4. Which Information Is Trusted?

In the lab code, `"api.example.test"` is a fixed configured trusted authority. In production with proxy/TLS termination, ingress must validate the received host/authority and pass the canonical public host **per contract**, rather than hardcoding one value across multiple virtual hosts. Similarly, the environment `prod`/`test` comes from trusted deployment/routing policy, **not** from an arbitrary caller-sent header.

### 8.5. Why Are `clientId/keyId` Only Selectors?

A client can send:

```http
X-Client-Id: merchant-73
X-Key-Id: key-2026-b
```

without knowing `merchant-73`'s secret. Successful regex parsing does not turn them into `merchant-73`. The verifier must look up the trusted credential owner for that exact tuple, compute the MAC with the selected secret, verify timestamp/nonce, and only then construct the reactive security principal. **Never set the Reactor security context during parsing.**

## 9. Java 17: Reactive HMAC Verifier Using Exact Body Bytes

### 9.1. I/O and Cryptographic Pipeline

Once the body is snapshotted, the verifier computes `SHA-256(exactBody)`, constructs canonical bytes, looks up a single credential `(trusted environment, clientId, keyId)`, checks owner/status/algorithm/validity, compares the raw HMAC-SHA-256 tag, checks signed timestamp freshness, and then **atomically claims the nonce**. Only when all steps pass does it emit `Mono<VerifiedPrincipal>`. Never return a principal merely because headers parsed cleanly.

```text
Captured exact bytes (request-scoped)
  -> SHA-256 + canonical method/path/query/headers/body digest
  -> ReactiveCredentialStore.find(env,clientId,keyId)
  -> HMAC-SHA256 with exactly selected trusted secret
  -> MessageDigest.isEqual(expectedRawTag, suppliedRawTag)
  -> signed timestamp freshness
  -> ReactiveReplayStore.claim(env,verifiedClient,rawNonce,expiry)
  -> VerifiedPrincipal (then Reactor Security Context)
```

DB/Redis/KMS require **true reactive I/O**; `Mono.just(blockingSdkCall())` still executes the blocking call on the event loop. If forced to call a blocking SDK, isolate it with `Mono.fromCallable(...).subscribeOn(Schedulers.boundedElastic())` with bounded concurrency and timeouts. `Mac` is mutable, so instantiate a new one per computation; never share a singleton `Mac` across requests.

### 9.2. Class `ReactiveHmacVerifierV1.java`

```java
import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.security.MessageDigest;
import java.time.Clock;
import java.util.Base64;
import java.util.HexFormat;
import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;
import org.springframework.security.authentication.AuthenticationServiceException;
import org.springframework.security.authentication.BadCredentialsException;
import reactor.core.publisher.Mono;

public final class ReactiveHmacVerifierV1 {
    private static final String ALG = "HmacSHA256";
    private static final long PAST = 300L;
    private static final long FUTURE = 30L;
    private static final long MARGIN = 60L;

    public enum KeyState {
        PREPARED, ACTIVE, VERIFY_ONLY, REVOKED
    }

    public record Credential(
        String ownerClientId, String keyId, KeyState state,
        String algorithm, long notBefore, long expiresAt,
        byte[] secret) {
        public Credential {
            if (secret == null) {
                throw new IllegalArgumentException("Missing secret");
            }
            secret = secret.clone();
        }

        @Override public byte[] secret() {
            return secret.clone();
        }

        @Override public String toString() {
            return "Credential[secret=REDACTED]";
        }
    }

    public record VerifiedPrincipal(
        String environment, String clientId, String keyId) {}

    public interface ReactiveCredentialStore {
        Mono<Credential> find(
            String trustedEnvironment, String clientId,
            String keyId);
    }

    public interface ReactiveReplayStore {
        // Atomic insert-if-absent, shared across replicas,
        // with expiry. false=duplicate; empty/error=fail closed.
        Mono<Boolean> claim(
            String environment, String verifiedClientId,
            byte[] rawNonce, long expiresAtEpochSeconds);
    }

    private ReactiveHmacVerifierV1() {}

    public static byte[] strictBase64url(
            String encoded, int chars, int rawLength) {
        if (encoded == null || encoded.length() != chars
                || !encoded.matches("[A-Za-z0-9_-]+")) {
            throw new BadCredentialsException("Invalid HMAC data");
        }
        final byte[] raw;
        try {
            raw = Base64.getUrlDecoder().decode(encoded);
        } catch (IllegalArgumentException bad) {
            throw new BadCredentialsException("Invalid HMAC data", bad);
        }
        String recoded = Base64.getUrlEncoder().withoutPadding()
            .encodeToString(raw);
        if (raw.length != rawLength
                || !recoded.equals(encoded)) {
            throw new BadCredentialsException("Invalid HMAC data");
        }
        return raw;
    }

    public static byte[] canonicalBytes(
            HmacWebFluxClaimsV1.Claims h, byte[] exactBody)
            throws GeneralSecurityException {
        if (h == null || exactBody == null
                || exactBody.length
                    > ReactiveBodySnapshotV1.MAX_BODY_BYTES) {
            throw new BadCredentialsException("Invalid HMAC body");
        }
        String digest = HexFormat.of().formatHex(
            MessageDigest.getInstance("SHA-256")
                .digest(exactBody));
        String text = String.join("\n",
            "HTTP-HMAC-WEBFLUX-BODY-V1",
            h.method(),
            h.rawPath(),
            h.rawQuery(),
            "authority:" + h.trustedAuthority(),
            "content-type:" + h.contentType(),
            "x-client-id:" + h.clientId(),
            "x-key-id:" + h.keyId(),
            "x-timestamp:" + h.signedTimestamp(),
            "x-nonce:" + h.nonceB64url(),
            "x-idempotency-key:" + h.idempotencyKey(),
            digest);
        return text.getBytes(StandardCharsets.UTF_8);
    }

    private static byte[] mac(byte[] secret, byte[] canonical)
            throws GeneralSecurityException {
        if (secret == null || secret.length < 32) {
            throw new IllegalStateException("Invalid HMAC key material");
        }
        Mac m = Mac.getInstance(ALG);
        m.init(new SecretKeySpec(secret, ALG));
        return m.doFinal(canonical);
    }

    // Lab-only: a client must provision secret safely and
    // generate fresh timestamp/nonce on every real attempt.
    public static String signForTest(
            HmacWebFluxClaimsV1.Claims h,
            byte[] body, byte[] secret)
            throws GeneralSecurityException {
        byte[] tag = mac(secret, canonicalBytes(h, body));
        return Base64.getUrlEncoder().withoutPadding()
            .encodeToString(tag);
    }

    public static Mono<VerifiedPrincipal> verify(
            HmacWebFluxClaimsV1.Claims h,
            byte[] exactBody,
            String trustedEnvironment,
            Clock clock,
            ReactiveCredentialStore credentials,
            ReactiveReplayStore replay) {

        return Mono.defer(() -> {
            final byte[] supplied;
            final byte[] rawNonce;
            final byte[] canonical;
            final long signedTs;
            try {
                supplied = strictBase64url(
                    h.signatureB64url(), 43, 32);
                rawNonce = strictBase64url(
                    h.nonceB64url(), 22, 16);
                signedTs = Long.parseLong(h.signedTimestamp());
                canonical = canonicalBytes(h, exactBody);
            } catch (GeneralSecurityException crypto) {
                return Mono.error(
                    new AuthenticationServiceException(
                        "SHA-256 unavailable", crypto));
            } catch (IllegalArgumentException bad) {
                return Mono.error(
                    new BadCredentialsException(
                        "Invalid signed request", bad));
            }

            long now = clock.instant().getEpochSecond();

            return credentials.find(
                    trustedEnvironment,
                    h.clientId(), h.keyId())
                .switchIfEmpty(Mono.error(
                    new BadCredentialsException(
                        "Invalid HMAC credentials")))
                .flatMap(record -> {
                    boolean acceptedState =
                        record.state() == KeyState.ACTIVE
                        || record.state() == KeyState.VERIFY_ONLY;
                    if (!acceptedState
                            || !h.clientId().equals(
                                record.ownerClientId())
                            || !h.keyId().equals(record.keyId())
                            || !ALG.equals(record.algorithm())
                            || now < record.notBefore()
                            || now >= record.expiresAt()) {
                        return Mono.error(
                            new BadCredentialsException(
                                "Invalid HMAC credentials"));
                    }

                    final byte[] expected;
                    try {
                        expected = mac(record.secret(), canonical);
                    } catch (GeneralSecurityException crypto) {
                        return Mono.error(
                            new AuthenticationServiceException(
                                "HMAC unavailable", crypto));
                    }

                    if (!MessageDigest.isEqual(
                            expected, supplied)) {
                        return Mono.error(
                            new BadCredentialsException(
                                "Invalid HMAC credentials"));
                    }

                    final long earliest, latest, nonceExpiry;
                    try {
                        earliest = Math.subtractExact(now, PAST);
                        latest = Math.addExact(now, FUTURE);
                        nonceExpiry = Math.addExact(
                            signedTs, PAST + MARGIN);
                    } catch (ArithmeticException overflow) {
                        return Mono.error(
                            new AuthenticationServiceException(
                                "Unsafe server time", overflow));
                    }

                    if (signedTs < earliest || signedTs > latest) {
                        return Mono.error(
                            new BadCredentialsException(
                                "Invalid HMAC credentials"));
                    }

                    // No key ID in replay namespace:
                    // key rotation must not reset used nonces.
                    return replay.claim(
                            trustedEnvironment,
                            record.ownerClientId(),
                            rawNonce, nonceExpiry)
                        .switchIfEmpty(Mono.error(
                            new AuthenticationServiceException(
                                "Missing replay claim result")))
                        .flatMap(claimed -> {
                            if (!Boolean.TRUE.equals(claimed)) {
                                return Mono.error(
                                    new BadCredentialsException(
                                        "Invalid HMAC credentials"));
                            }
                            return Mono.just(
                                new VerifiedPrincipal(
                                    trustedEnvironment,
                                    record.ownerClientId(),
                                    record.keyId()));
                        });
                });
        });
    }
}
```

### 9.3. Why Does `Mono.empty()` Differ from an Error?

- Credential lookup `Mono.empty()`: no credential → **401**.
- Nonce claim `Mono.just(false)`: nonce already used → **401**.
- Nonce claim `Mono.empty()`: unknown whether claimed → **503/fail closed**, never treat as success.
- Reactive network/KMS/Redis error → never default to `onErrorResume(... -> Mono.just(VerifiedPrincipal))`.
- Invalid MAC or stale timestamp → **do not claim nonce**, do not reach controller.
- `REVOKED`/`PREPARED` must not verify even if HMAC is mathematically valid; `VERIFY_ONLY` only within an approved overlap with a deadline.

### 9.4. Byte-Level Correctness, Key Rotation, and Owner Binding

The canonical text has **12 LF-separated lines**, lowercase hex body digest, and no trailing LF. The verifier uses **one secret** from the exact `(environment, clientId, keyId)`, never trying all keys or a default secret when the tag fails. `clientId`/`keyId` in the canonical string prevent **wire tampering**, yet if two owners are provisioned with identical raw secrets, MAC binding cannot fix broken key isolation; generate independent secrets.

`MessageDigest.isEqual` compares raw MAC bytes rather than Base64 text, though it does not make the **entire** authn pipeline constant-time; maintain rate limits, generic error messages, and defenses against timing/lookup enumeration. A fresh mutable `Mac` instance is created for each verification.

### 9.5. Why Passing HMAC Is Not Enough to Execute a Payment?

The verified principal proves the caller holds a valid credential for the owner under current policy. The payment must still be **authorized per account/resource/action**, and idempotency must be scoped by `(verifiedClient, operation, idempotencyKey)`—not key ID or nonce—so a legitimate retry across key rotation does not cause double side effects.

**Never set the Reactor security context before the nonce claim succeeds**, or the controller might execute while replay protection is unconfirmed.

## 10. Java 17: `WebFilter` That Verifies Before Replaying the Body

### 10.1. Why Is `chain.filter()` Ordering Especially Critical?

WebFlux uses publishers to represent work; constructing `chain.filter(exchange)` early does not execute it yet, but **subscribing to the chain publisher before HMAC completion** is wrong:

```java
// WRONG: controller may cause side effects before HMAC is verified.
return chain.filter(exchange)
    .then(verifyHmacAfterBusiness());
```

Aggregate within bounds, check HMAC, freshness, and **atomic nonce claim** first, and only then construct the decorated exchange and subscribe downstream. Likewise, **errors must never become an empty Mono with a default HTTP 200**. Distinguish:

- `413` when actual received body exceeds the limit.
- `401` when headers are missing/malformed, credential is unknown/revoked, HMAC fails, timestamp is invalid, or nonce is replayed.
- `503` when credential/KMS/replay store is untrusted or returns no result.
- `403/404` after valid authentication when business authorization denies access to the resource.
- `409` if a business idempotency key is reused with a different intent, after authn/authz.

### 10.2. Class `ReactiveHmacBodyWebFilterV1.java`

```java
import java.time.Clock;
import java.util.List;
import org.springframework.core.io.buffer.DataBufferLimitException;
import org.springframework.http.HttpHeaders;
import org.springframework.http.HttpStatus;
import org.springframework.http.server.reactive.ServerHttpRequest;
import org.springframework.security.authentication.AuthenticationServiceException;
import org.springframework.security.authentication.BadCredentialsException;
import org.springframework.security.authentication.UsernamePasswordAuthenticationToken;
import org.springframework.security.core.Authentication;
import org.springframework.security.core.context.ReactiveSecurityContextHolder;
import org.springframework.web.server.ServerWebExchange;
import org.springframework.web.server.WebFilter;
import org.springframework.web.server.WebFilterChain;
import reactor.core.publisher.Mono;

public final class ReactiveHmacBodyWebFilterV1
        implements WebFilter {

    private record AuthenticatedSnapshot(
        byte[] exactBody,
        ReactiveHmacVerifierV1.VerifiedPrincipal principal
    ) {}

    private final ReactiveHmacVerifierV1.ReactiveCredentialStore
        credentials;
    private final ReactiveHmacVerifierV1.ReactiveReplayStore
        replay;
    private final Clock trustedClock;
    private final String environment;

    public ReactiveHmacBodyWebFilterV1(
            ReactiveHmacVerifierV1.ReactiveCredentialStore credentials,
            ReactiveHmacVerifierV1.ReactiveReplayStore replay,
            Clock trustedClock,
            String environment) {
        this.credentials = credentials;
        this.replay = replay;
        this.trustedClock = trustedClock;
        this.environment = environment;
    }

    private Mono<Void> reject(
            ServerWebExchange exchange, HttpStatus status) {
        var response = exchange.getResponse();
        response.setStatusCode(status);
        response.getHeaders().setCacheControl("no-store");
        if (status == HttpStatus.UNAUTHORIZED) {
            response.getHeaders().set(
                HttpHeaders.WWW_AUTHENTICATE,
                "HMAC realm=\"payments\"");
        }
        // No raw Authorization/signature, secret, or body.
        return response.setComplete();
    }

    @Override
    public Mono<Void> filter(
            ServerWebExchange exchange, WebFilterChain chain) {

        final HmacWebFluxClaimsV1.Claims claims;
        try {
            // Cheap header/route validation before body buffering.
            claims = HmacWebFluxClaimsV1.parse(exchange);
        } catch (BadCredentialsException invalid) {
            return reject(exchange, HttpStatus.UNAUTHORIZED);
        }

        // Map errors ONLY in the authentication publisher.
        // Downstream business exceptions must be handled by
        // their own error/authorization boundary.
        Mono<AuthenticatedSnapshot> validated =
            ReactiveBodySnapshotV1.captureOnce(
                    exchange.getRequest())
                .flatMap(body ->
                    ReactiveHmacVerifierV1.verify(
                            claims, body, environment,
                            trustedClock, credentials, replay)
                        .map(principal ->
                            new AuthenticatedSnapshot(
                                body, principal)))
                .switchIfEmpty(Mono.error(
                    new AuthenticationServiceException(
                        "Authn produced no result")))
                .onErrorResume(
                    DataBufferLimitException.class,
                    tooLarge -> reject(
                        exchange, HttpStatus.PAYLOAD_TOO_LARGE)
                        .then(Mono.<AuthenticatedSnapshot>empty()))
                .onErrorResume(
                    BadCredentialsException.class,
                    invalid -> reject(
                        exchange, HttpStatus.UNAUTHORIZED)
                        .then(Mono.<AuthenticatedSnapshot>empty()))
                .onErrorResume(
                    AuthenticationServiceException.class,
                    unavailable -> reject(
                        exchange, HttpStatus.SERVICE_UNAVAILABLE)
                        .then(Mono.<AuthenticatedSnapshot>empty()));

        return validated.flatMap(authenticated -> {
            // Never reaches here on bad MAC, bad timestamp,
            // duplicate nonce, oversized body, or store outage.
            ServerHttpRequest replayable =
                ReactiveBodySnapshotV1.decorate(
                    exchange, authenticated.exactBody());

            ServerWebExchange mutated =
                exchange.mutate().request(replayable).build();

            Authentication auth =
                UsernamePasswordAuthenticationToken.authenticated(
                    authenticated.principal(), null, List.of());

            // Reactor Context, not Servlet SecurityContextHolder.
            return chain.filter(mutated)
                .contextWrite(
                    ReactiveSecurityContextHolder
                        .withAuthentication(auth));
        });
    }
}
```

### 10.3. Why Do Error Handlers Sit Before `flatMap(chain.filter)`?

If you write:

```java
return authnPublisher
    .flatMap(p -> chain.filter(exchange))
    .onErrorResume(BadCredentialsException.class, ex -> send401());
```

and **the controller also throws a `BadCredentialsException`** in downstream logic, a business error could be mislabeled "HMAC invalid." This lesson places `onErrorResume` directly on the **snapshot + verify** publisher, and only then uses `flatMap` to call downstream. Business service errors flow into standard WebFlux/Spring Security error handling.

Beyond the three mapped error groups, other exceptions from I/O/crypto will **not invoke downstream** and enter the controlled server error path (typically 5xx). Production needs adapters that classify infrastructure errors as `AuthenticationServiceException` for `503` responses and monitoring, **never** catching all exceptions to fail open.

### 10.4. Why Is `switchIfEmpty` Needed?

If credential lookup finds no key or the replay store returns `Mono.empty()`, a `flatMap` chain can **complete normally without calling the chain**, inadvertently producing a default response or obscuring a failure. This lesson turns unknown credentials into `BadCredentialsException`, empty replay results into `AuthenticationServiceException`, and guards the filter with `switchIfEmpty` in case an adapter unexpectedly returns empty.

When the filter sends `401/413/503` and then returns `Mono.empty()`, that is an **intentional status assignment and `setComplete`**—completely different from a pipeline completing empty **with no response**.

### 10.5. Reactor Context, Not `ThreadLocal`

`ReactiveSecurityContextHolder.withAuthentication(auth)` writes authentication into the downstream **Reactor Context** of the publisher, so it continues working when schedulers/threads switch. Never use Servlet/thread-local `SecurityContextHolder.getContext()` as the identity source in reactive requests; never call `block()` or create a separate `subscribe()` to "run before the filter."

`List.of()` represents empty authorities: parsing/HMAC does not grant roles. If the API needs scope `payments:create`, load trusted authorization policy and check it against the verified principal/resource, never trusting a caller-declared `X-Role`.

### 10.6. Body Snapshots Are Request-Scoped

The filter is a singleton instance yet **holds no `byte[] currentBody` field**. `AuthenticatedSnapshot` is local to the publisher/request and snaps each request independently; the controller reads only the decorated body for that specific exchange. A global `Mono.cache()` or `static byte[] lastBody` causes cross-request leakage under concurrent client load.

## 11. Spring Security WebFlux: Wiring the Filter into the Right Chain

### 11.1. `SecurityWebFilterChain` Instead of Servlet `SecurityFilterChain`

WebFlux uses `ServerHttpSecurity` and `SecurityWebFilterChain`; Spring MVC/Servlet uses `HttpSecurity` and `SecurityFilterChain`. They are not interchangeable.

In WebFlux, `ServerHttpSecurity.addFilterAt(customWebFilter, SecurityWebFiltersOrder.AUTHENTICATION)` places the `WebFilter` at the authentication stage inside the **reactive Security chain**. The filter must run before authorization decisions; do not merely declare a global `@Component WebFilter` and expect Spring Security to treat it as its authentication mechanism.

### 11.2. Class `ReactiveHmacSecurityConfigV1.java`

```java
import java.time.Clock;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.annotation.Order;
import org.springframework.security.config.web.server.SecurityWebFiltersOrder;
import org.springframework.security.config.web.server.ServerHttpSecurity;
import org.springframework.security.web.server.SecurityWebFilterChain;
import org.springframework.security.web.server.context.NoOpServerSecurityContextRepository;
import org.springframework.security.web.server.util.matcher.PathPatternParserServerWebExchangeMatcher;

@Configuration
public class ReactiveHmacSecurityConfigV1 {

    @Bean
    @Order(1)
    SecurityWebFilterChain paymentHmacChain(
            ServerHttpSecurity http,
            ReactiveHmacVerifierV1.ReactiveCredentialStore credentials,
            ReactiveHmacVerifierV1.ReactiveReplayStore replay) {

        // Create filter ONLY within the Security chain.
        // Do not also register this instance as a global
        // @Component WebFilter.
        var hmacFilter = new ReactiveHmacBodyWebFilterV1(
            credentials, replay, Clock.systemUTC(), "prod");

        return http
            .securityMatcher(
                new PathPatternParserServerWebExchangeMatcher(
                    "/v1/payments"))
            .csrf(ServerHttpSecurity.CsrfSpec::disable)
            .httpBasic(ServerHttpSecurity.HttpBasicSpec::disable)
            .formLogin(ServerHttpSecurity.FormLoginSpec::disable)
            .securityContextRepository(
                NoOpServerSecurityContextRepository.getInstance())
            .authorizeExchange(auth ->
                auth.anyExchange().authenticated())
            .addFilterAt(
                hmacFilter, SecurityWebFiltersOrder.AUTHENTICATION)
            .build();
    }
}
```

**Important configuration notes:**

- The example instantiates the filter **without `@Component`**, avoiding global auto-registration on top of the Spring Security chain.
- `PathPatternParserServerWebExchangeMatcher("/v1/payments")` matches the path, while `POST` method and query are checked by `HmacWebFluxClaimsV1.parse`. Production can add method matching and additional chains per policy.
- `@Order(1)` implies there must also be a **fallback chain** for other routes. Never leave an unintended public security gap on unmatched routes.
- Disabling HTTP Basic/Form Login in the HMAC-only chain prevents those mechanisms from acting as fallbacks when HMAC is missing/invalid. If OAuth2/Bearer is used on other routes, create separate chains/matchers and verify ordering.
- Stateless `NoOpServerSecurityContextRepository` avoids persisting the principal into a session; Reactor Context supplies identity within the request.
- `csrf(...disable)` assumes a **stateless API without cookie credentials** in the lab; never disable CSRF in another application that uses browser sessions.
- Browser CORS preflight requests may lack HMAC. If serving browsers, define explicit CORS policies and `OPTIONS` matchers at ingress/security chain; never blanket-bypass protected payment methods.
- `ReactiveCredentialStore`/`ReactiveReplayStore` are interfaces requiring real implementations. This snippet is **illustrative wiring**, not a drop-in deployment without Redis/DB/KMS, gateway rules, and business authorization.
- Do not use `SecurityWebFilterChain` to unconditionally assign `ROLE_ADMIN` to verified HMAC principals. Path/method/object resource authorization is a separate step.

### 11.3. Test Actual Ordering Rather Than Guessing

A conceptual pipeline:

```text
Trusted HTTP ingress / request-size guard
  -> Spring Security WebFilterChainProxy
      -> Reactor security context setup
      -> HMAC Body WebFilter at AUTHENTICATION
          -> bounded body snapshot
          -> MAC/time/nonce verify
          -> decorated request + Reactor Context principal
      -> authorization
  -> controller / JSON decoding / business authorization
```

Exact ordering depends on all configured `WebFilter`s, CORS, and security chains; verify it via `WebTestClient` integration tests. If the authn filter runs after authorization, the principal may be missing when policies evaluate. If the filter runs twice, it can double-claim the nonce and reject valid requests. Avoid registering `@Component WebFilter` alongside `addFilterAt` unintentionally.

### 11.4. When a Gateway Already Verifies HMAC Before WebFlux

There are two models:

1. **WebFlux verifies HMAC itself** from trusted raw representations, claims, exact body, and a shared replay store.
2. **Gateway verifies**, then issues an **authenticated internal identity assertion** over a trusted mTLS/service channel, which the backend verifies while still authorizing the resource.

Never have both the gateway claim a nonce and WebFlux claim the exact same nonce again as a new request. Never trust an external `X-Verified-Client` sent by public callers; the gateway must strip outside forwarded identity headers and bind its assertion to request/audience/time/purpose. Direct backend access must be blocked or enforce equivalent verification.

### 11.5. Reactive Error Handling and Response Semantics

An oversized body is `413`, bad HMAC/replay is `401`, store unavailable is `503`, and an authenticated caller lacking resource permission is `403` or `404` per policy. The filter should not collapse all of these into `200` with a JSON `{"error":true}` payload; responses must reflect security boundaries accurately so SDKs/clients do not mis-retry.

Errors can happen when the response is already committed by another component writing early; therefore **never write responses or business output prior to authentication**. Keeping authn before the downstream chain avoids this in the lab model.

## 12. Testing Reactive Body Caching and HMAC with `StepVerifier`

### 12.1. Separating Three Things to Prove

A "valid HMAC" test does not prove the WebFlux pipeline is sound. Three verification layers are needed:

1. **Byte stream:** aggregation preserves exact body bytes regardless of chunking; over-limit errors; empty/early-cancel behavior; joined buffers released; decorator emits a **fresh** `DataBuffer` per subscription.
2. **Authentication:** canonical SHA-256/HMAC matches independent goldens; credential matches owner; timestamp/nonce are atomic; revoked keys and body tampering fail; nonce is not claimed on bad MAC.
3. **Integration:** `WebFilter` calls downstream only after verification; downstream receives the **exact signed bytes**, Reactor Context holds the verified principal, `401/413/503` behave properly, and no double side effects occur when controller/idempotency runs.

The test code below uses Spring `spring-test`, `reactor-test`, `MockServerHttpRequest`/`MockServerWebExchange`, and `StepVerifier`. Dependencies must be in **test scope**; this lesson does not add dependency/build files directly since the worker only writes the assigned documentation files.

### 12.2. Class `ReactiveBodyHmacChecksV1.java`

```java
import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;
import java.util.Arrays;
import java.util.Base64;
import java.util.HexFormat;
import java.util.Set;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.atomic.AtomicInteger;
import org.springframework.core.io.buffer.DataBuffer;
import org.springframework.core.io.buffer.DataBufferLimitException;
import org.springframework.core.io.buffer.DataBufferUtils;
import org.springframework.core.io.buffer.DefaultDataBufferFactory;
import org.springframework.http.server.reactive.ServerHttpRequest;
import org.springframework.mock.http.server.reactive.MockServerHttpRequest;
import org.springframework.mock.web.server.MockServerWebExchange;
import org.springframework.security.authentication.BadCredentialsException;
import reactor.core.publisher.Flux;
import reactor.core.publisher.Mono;
import reactor.core.scheduler.Schedulers;
import reactor.test.StepVerifier;

public final class ReactiveBodyHmacChecksV1 {
    private static final Clock FIXED_CLOCK = Clock.fixed(
        Instant.ofEpochSecond(1790000040L), ZoneOffset.UTC);

    private static final String JSON =
        "{\"paymentId\":\"pay-041\",\"amount\":125000,"
      + "\"currency\":\"VND\"}";
    private static final String NONCE =
        "QEFCQ0RFRkdISUpLTE1OTw";
    private static final String TAG_A =
        "HoP3n_EVOcec5o0p3vhQX7ib-gEXom355HGyOSyOeuQ";
    private static final String TAG_B =
        "fU9sZUSEz8Cr_d8S-ZZgII_Fy_7BG33mZ0Scbj9FDGM";

    private record ReplayKey(
        String environment, String verifiedClient, String nonce) {}

    private static byte[] bodyBytes() {
        return JSON.getBytes(StandardCharsets.UTF_8);
    }

    private static byte[] keyA() {
        return HexFormat.of().parseHex(
            "000102030405060708090a0b0c0d0e0f"
          + "101112131415161718191a1b1c1d1e1f");
    }

    private static byte[] keyB() {
        return HexFormat.of().parseHex(
            "202122232425262728292a2b2c2d2e2f"
          + "303132333435363738393a3b3c3d3e3f");
    }

    private static HmacWebFluxClaimsV1.Claims claims(
            String keyId, String signature) {
        return new HmacWebFluxClaimsV1.Claims(
            "POST", "/v1/payments", "currency=VND",
            "api.example.test", "application/json",
            "merchant-42", keyId, "1790000050",
            NONCE, "pay-041", signature);
    }

    private static ReactiveHmacVerifierV1.Credential
            credential(String keyId, byte[] secret,
                ReactiveHmacVerifierV1.KeyState state) {
        return new ReactiveHmacVerifierV1.Credential(
            "merchant-42", keyId, state,
            "HmacSHA256",
            1789990000L, 1790100000L, secret);
    }

    private static ReactiveHmacVerifierV1.ReactiveCredentialStore
            store(ReactiveHmacVerifierV1.KeyState oldState) {
        return (env, client, keyId) -> {
            if (!"test".equals(env)
                    || !"merchant-42".equals(client)) {
                return Mono.empty();
            }
            return switch (keyId) {
                case "key-2026-a" -> Mono.just(
                    credential(keyId, keyA(), oldState));
                case "key-2026-b" -> Mono.just(
                    credential(keyId, keyB(),
                        ReactiveHmacVerifierV1.KeyState.ACTIVE));
                default -> Mono.empty();
            };
        };
    }

    private static ReactiveHmacVerifierV1.ReactiveReplayStore
            newReplayStore() {
        Set<ReplayKey> claimed =
            ConcurrentHashMap.newKeySet();
        return (env, client, nonce, expiry) ->
            Mono.fromSupplier(() -> {
                long now =
                    FIXED_CLOCK.instant().getEpochSecond();
                if (expiry <= now) {
                    throw new IllegalStateException("Bad TTL");
                }
                String n = Base64.getUrlEncoder()
                    .withoutPadding().encodeToString(nonce);
                return claimed.add(new ReplayKey(env, client, n));
            });
    }

    private static byte[] copyAndRelease(DataBuffer buffer) {
        try {
            byte[] copy = new byte[buffer.readableByteCount()];
            buffer.read(copy);
            return copy;
        } finally {
            DataBufferUtils.release(buffer);
        }
    }

    private static void check(boolean condition, String message) {
        if (!condition) throw new AssertionError(message);
    }

    public static void main(String[] args) throws Exception {
        byte[] expected = bodyBytes();
        check(expected.length == 56, "Unexpected body bytes");

        // Fragmented body: 3 DataBuffers, same 56 raw bytes.
        var factory = DefaultDataBufferFactory.sharedInstance;
        byte[] a = Arrays.copyOfRange(expected, 0, 8);
        byte[] b = Arrays.copyOfRange(expected, 8, 32);
        byte[] c = Arrays.copyOfRange(expected, 32, 56);

        MockServerHttpRequest request = MockServerHttpRequest
            .post("https://api.example.test/v1/payments?currency=VND")
            .body(Flux.just(
                factory.wrap(a),
                factory.wrap(b),
                factory.wrap(c)));

        MockServerWebExchange exchange =
            MockServerWebExchange.from(request);

        StepVerifier.create(
                ReactiveBodySnapshotV1.captureOnce(request)
                    .flatMapMany(snapshot -> {
                        check(Arrays.equals(expected, snapshot),
                            "Aggregation changed bytes");
                        ServerHttpRequest decorated =
                            ReactiveBodySnapshotV1.decorate(
                                exchange, snapshot);

                        // Two independent subscriptions see same
                        // exact bytes but new DataBuffer instances.
                        return Flux.concat(
                            DataBufferUtils.join(
                                decorated.getBody())
                                .map(ReactiveBodyHmacChecksV1
                                    ::copyAndRelease),
                            DataBufferUtils.join(
                                decorated.getBody())
                                .map(ReactiveBodyHmacChecksV1
                                    ::copyAndRelease));
                    }))
            .expectNextMatches(bytes ->
                Arrays.equals(expected, bytes))
            .expectNextMatches(bytes ->
                Arrays.equals(expected, bytes))
            .verifyComplete();

        // Empty body is a byte[0] snapshot, not Mono.empty().
        var empty = MockServerHttpRequest
            .post("/v1/payments")
            .body(Flux.<DataBuffer>empty());
        StepVerifier.create(
                ReactiveBodySnapshotV1.captureOnce(empty))
            .expectNextMatches(x -> x.length == 0)
            .verifyComplete();

        // 64 KiB + 1 byte must raise DataBufferLimitException;
        // do not silently substitute an empty body.
        byte[] oversized = new byte[
            ReactiveBodySnapshotV1.MAX_BODY_BYTES + 1];
        var tooLarge = MockServerHttpRequest
            .post("/v1/payments")
            .body(Flux.just(factory.wrap(oversized)));
        StepVerifier.create(
                ReactiveBodySnapshotV1.captureOnce(tooLarge))
            .expectError(DataBufferLimitException.class)
            .verify();

        var claimsA = claims("key-2026-a", TAG_A);
        var claimsB = claims("key-2026-b", TAG_B);

        // INDEPENDENT golden HMAC vectors, not just self-roundtrip.
        check(
            ReactiveHmacVerifierV1.canonicalBytes(
                claimsA, expected).length == 302,
            "Canonical length A");
        check(
            ReactiveHmacVerifierV1.canonicalBytes(
                claimsB, expected).length == 302,
            "Canonical length B");
        check(TAG_A.equals(
            ReactiveHmacVerifierV1.signForTest(
                claimsA, expected, keyA())),
            "Golden A mismatch");
        check(TAG_B.equals(
            ReactiveHmacVerifierV1.signForTest(
                claimsB, expected, keyB())),
            "Golden B mismatch");

        var duringRotation = store(
            ReactiveHmacVerifierV1.KeyState.VERIFY_ONLY);

        // Isolated stores only for testing each valid key's MAC.
        StepVerifier.create(ReactiveHmacVerifierV1.verify(
                claimsA, expected, "test", FIXED_CLOCK,
                duringRotation, newReplayStore()))
            .expectNextMatches(p ->
                "merchant-42".equals(p.clientId()))
            .verifyComplete();
        StepVerifier.create(ReactiveHmacVerifierV1.verify(
                claimsB, expected, "test", FIXED_CLOCK,
                duringRotation, newReplayStore()))
            .expectNextCount(1).verifyComplete();

        // One shared replay store for same verified client:
        // A then B with same NONCE -> second request is replay.
        var shared = newReplayStore();
        StepVerifier.create(ReactiveHmacVerifierV1.verify(
                claimsA, expected, "test", FIXED_CLOCK,
                duringRotation, shared))
            .expectNextCount(1).verifyComplete();
        StepVerifier.create(ReactiveHmacVerifierV1.verify(
                claimsB, expected, "test", FIXED_CLOCK,
                duringRotation, shared))
            .expectError(BadCredentialsException.class).verify();

        // Revocation policy dominates mathematical HMAC validity.
        var revoked = store(
            ReactiveHmacVerifierV1.KeyState.REVOKED);
        StepVerifier.create(ReactiveHmacVerifierV1.verify(
                claimsA, expected, "test", FIXED_CLOCK,
                revoked, newReplayStore()))
            .expectError(BadCredentialsException.class).verify();
        StepVerifier.create(ReactiveHmacVerifierV1.verify(
                claimsB, expected, "test", FIXED_CLOCK,
                revoked, newReplayStore()))
            .expectNextCount(1).verifyComplete();

        // Tampering one body byte fails HMAC, not "best effort".
        byte[] tampered = expected.clone();
        tampered[18] ^= 0x01;
        AtomicInteger claimCalls = new AtomicInteger();
        ReactiveHmacVerifierV1.ReactiveReplayStore spy =
            (env, client, nonce, expiry) ->
                Mono.fromSupplier(() -> {
                    claimCalls.incrementAndGet();
                    return true;
                });

        StepVerifier.create(ReactiveHmacVerifierV1.verify(
                claimsB, tampered, "test", FIXED_CLOCK,
                revoked, spy))
            .expectError(BadCredentialsException.class).verify();
        check(claimCalls.get() == 0,
            "Invalid MAC must not claim nonce");

        // Concurrent attempts with same verified client/nonce:
        // exactly one atomic winner in THIS IN-JVM test store.
        var concurrentStore = newReplayStore();
        StepVerifier.create(
                Flux.range(0, 32)
                    .flatMap(i ->
                        ReactiveHmacVerifierV1.verify(
                                claimsB, expected, "test",
                                FIXED_CLOCK, revoked,
                                concurrentStore)
                            .map(p -> 1)
                            .onErrorResume(
                                BadCredentialsException.class,
                                error -> Mono.just(0))
                            .subscribeOn(Schedulers.parallel()),
                        32)
                    .reduce(0, Integer::sum))
            .expectNext(1).verifyComplete();

        System.out.println(
            "Reactive body snapshot, golden HMAC, replay OK");
    }
}
```

### 12.3. What the Test Harness Proves and Does Not Prove

| Evidence | Proven | Not Yet Proven |
| --- | --- | --- |
| 3 `DataBuffer`s → 56-byte snapshot | Aggregation preserves order/bytes | Netty native pooled buffers do not leak under real load |
| Decorated body subscribed twice | Each subscription sees identical byte content | Every middleware can safely multi-subscribe without side effects |
| Over 64 KiB throws exception | `join` is bounded, no silent-empty | Overall ingress/RAM budget holds |
| Golden tags A/B match | Canonical bytes/secret HMAC match fixture | Production KMS credential provisioning |
| Key A VERIFY_ONLY and REVOKED | Key state policy enforced in test | Cache invalidation across all regions |
| Same nonce across keys rejected | Replay namespace omits KeyId | Shared distributed Redis consistency |
| Body tamper fails, claim count=0 | MAC checked before nonce claim | HTTP/gateway body rewrite semantics |
| 32 requests yield 1 winner | In-JVM store uses atomic set | Distributed replay across failover/regions |

A `ConcurrentHashMap` test double has no expiry cleanup or persistence, so **never use it as a production replay store**. Production needs atomic insert-if-absent with TTL and explicit consistency/failover choices, such as Redis `SET key value NX PX ttlMillis` (not separate `GET` then `SET`). Nonces here are keyed by verified principal, not key ID.

### 12.4. What Else Should `WebTestClient` Verify?

`StepVerifier` tests individual publishers; `WebTestClient` can run requests through the **real WebFlux handler and SecurityWebFilterChain** in integration tests. Minimum cases:

```text
1. POST valid HMAC + 56-byte JSON:
   -> controller sees EXACT same SHA-256 as signer,
      reactive principal merchant-42, one business invocation.

2. POST with body + 1 newline, old signature:
   -> 401; controller count=0; no nonce claim.

3. POST exceeding 64 KiB:
   -> 413; controller count=0.

4. POST bad HMAC:
   -> 401; no downstream and no nonce claim.

5. POST valid HMAC, replayed nonce:
   -> second 401, no second business effect.

6. Credential or nonce store timeout:
   -> 503, no authenticated principal/business invocation.

7. Valid HMAC but unauthorized account:
   -> 403/404 by policy, no business effect.

8. 32 concurrent identical requests:
   -> at most one nonce claim across shared store;
      idempotency/transaction determines business once.
```

Observe and assert **`downstream invocation count = 0`** for every request rejected at the authentication boundary. The controller in tests should record the body digest read **after decoration** and compare it against the oracle SHA-256; simply asserting "HTTP 200" will not catch a bug where the controller receives different JSON from the verified body.

### 12.5. Testing Pooled Netty, Cancellation, and Memory Leaks

Default mock WebFlux setups use buffers that are not necessarily pooled Netty `ByteBuf`s. Add integration/performance tests using the **real Reactor Netty runtime**, leak detection, and cancellation at:

- Before the source emits the first chunk.
- After 1/3 of chunks during `join`.
- After `join` produces a composite but before copying finishes.
- After HMAC passes but before downstream subscribes.
- When the controller cancels/ignores the body or the client disconnects.
- When the body exceeds the limit by 1 byte across many concurrent requests.

Inspect allocator/native-memory metrics across many iterations, not just Java heap; ensure `DataBufferUtils.release(joined)` runs in `finally` on the success path and that `join` frees accumulated buffers on error/cancel. Make sure to test that `ServerHttpRequestDecorator` emits a fresh buffer on every new subscription rather than referencing an already-released pooled buffer.

### 12.6. Is `StepVerifier.withVirtualTime` Suitable for Timestamps?

Reactor virtual time is helpful for testing publisher timeouts/backoff, **not for replacing `Clock` in an HMAC verifier**. For signed timestamp policies, use `Clock.fixed` or an injected `Clock` and test boundaries `now−300`, `now+30`, and expiry; never rely on `Thread.sleep` to "wait for a timestamp to expire."

When testing Redis TTL, use Testcontainers/storage clocks or predictable TTL integration fixtures and actually test failover/eviction policies rather than claiming the virtual scheduler controls the Redis server clock.

## 13. Reactive Body Caching Mistakes That Cause Memory Leaks or HMAC Bypasses

### 13.1. Summary of Antipatterns and Fixes

| Antipattern | Why It Is Wrong | Fix |
| --- | --- | --- |
| Unbounded `DataBufferUtils.join(body)` | RAM/direct memory can grow unboundedly with request size | `join(body, maxBytes)` + ingress/timeouts/concurrency |
| `collectList()` holding all DataBuffers | Pooled buffers retained, hard to release, lacks limit | Bounded join/copy/release |
| Global `Flux.cache()` on body source | Retains DataBuffers past request lifecycle; leaks/cross-request | Request-scoped immutable snapshot bytes |
| Replaying same `DataBuffer` after release | Use-after-release / ref-count errors | Fresh `factory.wrap(snapshot.clone())` per subscribe |
| Failing to release `joined` after copying | Netty direct-memory leak | `try/finally DataBufferUtils.release(joined)` |
| Releasing each input chunk and releasing `joined` | Double release composite / ref-count mismatch | Delegate source chunk ownership to `join` |
| Indiscriminate `DataBufferUtils.retain()` | Ref count increments with no matching release | Retain only with clear ownership and cleanup |
| `Mono.empty()` on limit exceeded | Can silently skip authn/error status | `413` fail-closed |
| `block()` on Netty event loop | Deadlocks / throughput collapse / latency spikes | Reactive I/O, or bounded scheduler if unavoidable |
| Manual `subscribe()` in `WebFilter` | Detached authn/context/error/backpressure | Return composed reactive chain |
| `doOnNext()` triggering business effects before MAC | Side effects occur before authn completes | Call `chain.filter` only after verification |
| Hashing body after JSON parsing | Alters whitespace/field order/encoding | Hash exact bytes; parse after authn |
| Storing A's body snapshot in a singleton field | Concurrency cross-request data leak | Snapshot local to Mono/request |
| Using `ByteBuffer.asReadOnlyBuffer()` while holding pooled backing memory | Backing `ByteBuf` may already be released | Copy bounded snapshot or retain/release properly |
| Setting `ThreadLocal` `SecurityContextHolder` | Reactive chain switches threads | `ReactiveSecurityContextHolder` |
| Gateway verifies original body, backend hashes rewritten body | Two security boundaries with different semantics | Verify in one place; bind trusted original request |
| Both gateway and backend claim the same nonce | Valid requests rejected as replays on second hop | Define one replay-claim owner |
| Idempotency keyed by `signature`/`keyId` | Retries/key rotation cause duplicate payments | Scope by verified principal + business intent |
| Logging pooled buffers/JSON/canonical secrets | Sensitive data leak + retention outside request | Sanitize/categorize errors; no full bodies |
| Catching `Exception` and calling `chain.filter` | Infrastructure failure turns into bypass | Fail closed, controlled 5xx, no business execution |

### 13.2. Memory: Heap vs. Direct Differs

Copying `DataBuffer` to `byte[]` consumes heap memory (snapshot), while `join` can temporarily consume direct pooled memory. After `release(joined)`, direct memory is returned per the allocator contract, whereas the heap snapshot **lives until downstream finishes processing**.

Approximate peak memory model:

```text
In-flight network body buffers
  + join/composite overhead
  + immutable byte[] snapshots
  + clone per downstream subscription
  + decoder/JSON objects
  + connection state + reactive operators
```

Do not assume a formula like "64 KiB × request count" suffices for capacity planning; also account for GC latency, Netty pooled allocators, KMS/Redis latency, timeouts, cancellation, and concurrency. Setting a small body limit, concurrency semaphore/admission policy, and ingress rate limiting fits HMAC APIs far better than accepting arbitrary body sizes.

### 13.3. Backpressure Does Not Replace Memory Limits

Reactor backpressure coordinates demand rate between publisher and subscriber, yet **aggregation** intentionally retains the entire body before verification. A backpressure-compliant source can still stream 2 GiB slowly over time; without `maxBytes`, RAM grows with total bytes. Conversely, `join(maxBytes)` caps aggregated bytes but **does not stop slowloris uploads**—you need read timeouts and minimum-throughput policies at ingress.

Never allow a client to send `Content-Length: 1` and stream megabytes because a check only trusted the header. Test actual chunks/bytes and over-limit behavior.

### 13.4. Reactor `cache()` Differs from Business Caching

`Mono<byte[]>.cache()` can be useful if **the same request** needs the same snapshot across a few subscribers tied properly to the request lifecycle. However, using `Flux<DataBuffer>.cache()` over a pooled source risks holding references to released buffers or creating hard-to-control retry pipelines.

This lesson avoids `cache()` because **we only need to aggregate once**, then hold an immutable copy inside the request decorator's closure. Never store snapshots in a global map keyed only by client ID/URI; that causes cross-request, cross-tenant leaks and unbounded memory retention.

### 13.5. The Hazard of `onErrorContinue` in Authentication

`onErrorContinue` changes error semantics in upstream operators and is notoriously hard to reason about with resource management. A body-read or HMAC failure is not "one bad record to skip"; it is the **authentication of the entire HTTP request**. Fail closed, cancel upstream, release buffers, and return an explicit status.

Similarly, automatic `retry()` that re-subscribes to the original network `Flux<DataBuffer>` after a failure may not re-read the same body and risks duplicate nonce claims or side effects. If retrying Redis/KMS, do so **only on I/O operations designed to be idempotent**, never retrying the entire HTTP request pipeline automatically.

### 13.6. Principles for Large Streaming Payloads

If an API handles multi-GiB uploads, bounded copying is the wrong strategy. A streaming signature verification design needs:

- A signer contract signing the **digest of the entire stream** or a chunked signature protocol.
- Verification before committing irreversible side effects, using staging storage/quarantine for untrusted bytes.
- Associating digest + payload provenance through a transactional handoff.
- Verification of chunk ordering, finalization, cancellation, truncation, and backpressure.
- Never surfacing, authorizing, or committing payments merely because the first few chunks were valid.
- If storage/stream digest mismatches, delete/quarantine the staged record per policy.

**That is a completely different protocol and architecture**—never just crank `MAX_BODY_BYTES` up to gigabytes.

## 14. Reactive Body Caching Test Matrix

The cases below are a **test design**, not an assertion that they have been executed on a project. For every case, record: HTTP input, source `Flux<DataBuffer>`, snapshot size/hash, canonical bytes/HMAC, nonce claim count, `SecurityContext`, controller-received bytes, and business side-effect count.

### 14.1. Group B — Buffer Aggregation, Ownership, and Replay

| Test | Input/Setup | Proof Required |
| --- | --- | --- |
| B01 | 56 UTF-8 byte body fixture in 1 `DataBuffer` | Snapshot is exactly 56 bytes |
| B02 | Same body split into 3 chunks | Snapshot byte-for-byte identical to B01 |
| B03 | One byte per chunk | SHA-256/HMAC unchanged |
| B04 | Chunk boundary splits a multi-byte UTF-8 character | Hash exact bytes; never decode per chunk |
| B05 | Empty request body `Flux` | Snapshot `byte[0]`, not silent `Mono.empty` |
| B06 | Source emits zero-length `DataBuffer` | Empty snapshot, proper release |
| B07 | Body length exactly 65536 | Within limit (if endpoint allows that payload) |
| B08 | Body length 65537 | `DataBufferLimitException`, mapped to `413` |
| B09 | Declared `Content-Length` 1, actual 65537 | Actual byte limit still rejects |
| B10 | Missing `Content-Length`, chunked upload | Bounded aggregation |
| B11 | Source `Flux.error` after second chunk | No principal issued; release accumulated buffers |
| B12 | Cancel mid-join | Do not retain/reuse pooled chunks |
| B13 | Cancel immediately after join before downstream | Safe snapshot GC/lifecycle |
| B14 | Pooled Netty `DataBuffer` joined | Joined result released exactly once |
| B15 | Releasing both joined and individual source chunks | Negative test catches double release |
| B16 | Decorator downstream subscribed once | Receives exact signed bytes |
| B17 | Decorator downstream subscribed twice | Each receives fresh buffer, identical bytes |
| B18 | Subscriber A mutates read position/byte | Subscriber B unaffected |
| B19 | Subscriber cancels before consuming emitted buffer | Discard/release path does not leak |
| B20 | 1,000 concurrent bounded requests | Memory/admission metrics within limits |
| B21 | Reactor Netty leak detection on errors/cancels | Zero un-released `ByteBuf`s |
| B22 | Body fixture with trailing LF appended | SHA-256 differs, old HMAC rejected |

### 14.2. Group H — Canonical Request, HMAC, Key, and Nonce

| Test | Mutation/Setup | Proof Required |
| --- | --- | --- |
| H01 | Exact 56-byte body | SHA-256 `ac3c72a3...e7c79` |
| H02 | Canonical key B | 12 LF lines, 302 UTF-8 bytes, no trailing LF |
| H03 | Key A secret bytes `00..1f` | HMAC `HoP3n_EVOcec5o0p3vhQX7ib-gEXom355HGyOSyOeuQ` |
| H04 | Key B secret bytes `20..3f` | HMAC `fU9sZUSEz8Cr_d8S-ZZgII_Fy_7BG33mZ0Scbj9FDGM` |
| H05 | Same exact bytes split across different chunks | Canonical/HMAC unchanged |
| H06 | Alter amount by one byte in JSON | HMAC mismatch |
| H07 | Append trailing newline to body | HMAC mismatch |
| H08 | Reorder JSON fields | HMAC mismatch per raw-body policy |
| H09 | Change `X-Key-Id` keeping signature | Reject; never try other keys |
| H10 | Change `X-Client-Id` keeping signature | Reject; never impersonate another principal |
| H11 | Change method/path/query/authority | Reject or HMAC mismatch |
| H12 | Change Content-Type/Idempotency-Key | Reject signed input mismatch |
| H13 | Signature has Base64url padding `=` | Reject strict encoding |
| H14 | Signature truncated to 31 raw bytes | Reject strict length |
| H15 | Non-canonical / non-16-raw-byte nonce | Reject |
| H16 | Signed timestamp too old | Reject before nonce claim |
| H17 | Signed timestamp beyond future tolerance | Reject before nonce claim |
| H18 | Credential PREPARED or REVOKED | Reject even if MAC is mathematically valid |
| H19 | Credential VERIFY_ONLY within approved overlap | Verifies until deadline |
| H20 | Credential owner/algorithm mismatch | Reject before verified principal |
| H21 | MAC mismatch with fresh nonce | Nonce claim count equals 0 |
| H22 | Credential store outage/unknown result | Fail closed, no fallback |

### 14.3. Group R — Reactor Pipeline, Context, Cancellation, and Concurrency

| Test | Setup | Proof Required |
| --- | --- | --- |
| R01 | Valid HMAC/time/nonce | `WebFilter` invokes chain exactly once |
| R02 | Missing/malformed signed header | Neither original body nor chain subscribed |
| R03 | Bad HMAC | `401`, downstream count 0 |
| R04 | Body over limit | `413`, downstream count 0 |
| R05 | Replay store unavailable | `503`, downstream count 0 |
| R06 | Nonce claim returns `false` | `401`, no principal created |
| R07 | Nonce claim returns `Mono.empty()` | Fail-closed `503`, no silent completion |
| R08 | Verifier unexpectedly returns `Mono.empty()` | Filter `switchIfEmpty` fails |
| R09 | Valid principal put into Reactor Context | Downstream observes exact `VerifiedPrincipal` |
| R10 | Scheduler switches thread between authn and controller | Context persists through reactive chain |
| R11 | `ThreadLocal` `SecurityContextHolder` in WebFlux | Negative test catches wrong context mechanism |
| R12 | Two concurrent requests A/B with different bodies | No cross-request snapshot leak |
| R13 | One client 32 concurrent attempts with same nonce | At most one atomic claim succeeds |
| R14 | Key A then B with same nonce N | Second rejected per verified client |
| R15 | Two distinct client IDs with same nonce | Namespaced by verified principal per policy |
| R16 | Controller cancels body subscription | Safe buffer lifecycle/discard |
| R17 | Transport disconnect during aggregation | Controller not called |
| R18 | Authn retry re-subscribes original body a second time | Negative test fails; never retry one-shot flux |
| R19 | Global static `Mono.cache()` used | Negative test catches body/nonce leak |
| R20 | CORS `OPTIONS` under explicit policy | Does not bypass protected POST |
| R21 | Async error after controller | HMAC error mapping does not swallow business exception |
| R22 | `WebFilter` registered twice | Test detects double nonce claim |

### 14.4. Group I — Gateway, Business Isolation, Operations, and DR

| Test | Environment/Incident | Proof Required |
| --- | --- | --- |
| I01 | HTTP/1.1 → HTTP/2 lowercases header names | Signed semantics unchanged |
| I02 | Proxy lowercases `ClientId`/`KeyId` **values** | MAC/lookup rejects instead of shifting identity |
| I03 | Duplicate signed headers before coalescing | Rejected at raw ingress |
| I04 | `HttpHeaders` sees only 1 value after proxy drop | Security gate has raw-wire duplicate guard |
| I05 | Gateway rewrites path/query | Verifies exact trusted original boundary or rejects |
| I06 | Gateway re-serializes JSON body | MAC mismatch or verify-trusted-body consistency |
| I07 | Gzip compression enabled outside lab policy | Reject or explicit encoding contract |
| I08 | Decompression bomb / oversized expanded body | Post-transform size limits per policy |
| I09 | Forged `Content-Length` | Does not bypass actual byte counting |
| I10 | Valid HMAC for account not owned by client | Business authorization denies, effect 0 |
| I11 | Same idempotency key retried with new key | Stable intent → no second payment |
| I12 | Same idempotency key, different body | Fingerprint conflict |
| I13 | Authn failure when idempotency has cached result | Never return cached response before authn/authz |
| I14 | Both gateway and backend claim nonce | Integration test identifies single replay owner |
| I15 | Direct backend access bypassing gateway | Blocked or equivalent verification |
| I16 | Caller forges `X-Verified-Client` | Backend does not spoof principal |
| I17 | Redis/credential store network partition | Fail closed, no business effect |
| I18 | Key revoked while region cache stale | Negative canary fails if old key accepted |
| I19 | DR restores secrets while losing replay history | Fail-closed/reconcile/window drain |
| I20 | Request body/full signature in logs | Redaction security test fails |
| I21 | WebFlux filter registered outside Security chain | Matcher/order test catches bypass/duplicate |
| I22 | Endpoint > configured budget under load | Rate/concurrency/allocator metrics and 413/429 policy |

**88 test cases total**: B01–B22, H01–H22, R01–R22, and I01–I22. This is a proposed test matrix; the `StepVerifier` code in Section 12 covers **a subset**, not 88 tests already executed or QA-verified by a worker.

### 14.5. Property-Based Tests: Invariants to Preserve

- For any split of a byte sequence into ordered chunks `C1...Cn`, `SHA256(join(C1...Cn))` must equal the SHA-256 of the exact original bytes.
- For any body of length `>maxBytes`, no verified principal or controller invocation occurs.
- For every `DataBuffer` aggregated into a joined result, ownership/release causes neither leaks nor double releases across complete/error/cancel.
- For any two subscriptions to the **decorated** body, identical exact bytes are replayed without reusing a `DataBuffer` instance.
- For any single-byte alteration of a signed body keeping the tag, MAC verification fails barring negligible MAC collision probability.
- For any replayed nonce N in a verified client namespace, rotating `KeyId` never lets N be claimed a second time.
- For any invalid MAC/time, the atomic replay store claim count equals 0.
- For any authn failure, controller/business invocation count equals 0.
- For every success, the controller observes the **same bytes as the snapshot used by HMAC**; never parse/execute another representation.
- For concurrent requests, snapshots and verified principals stay isolated; no state leaks through the singleton `WebFilter`.
- For any body cancellation, no unauthorized side effects occur and no pooled buffer references are retained indefinitely.
- For any gateway transformation outside the signed contract, MAC never silently authenticates a different request semantics.

Passing a property test over a few thousand chunks does not by itself completely prove the absence of pooled buffer leaks or HMAC collisions. Combine proper JCA/signed contracts, real Netty runtime tests, resource ownership reviews, load/DR tests, and real proxy controls.

## 15. Real-World Scenarios: Where Does Reactive Body Caching Break?

### A. "Filter reads JSON, then controller receives an empty body"

A team wrote:

```java
return DataBufferUtils.join(exchange.getRequest().getBody())
    .flatMap(buffer -> {
        byte[] bytes = ...; // compute HMAC
        return chain.filter(exchange); // original request
    });
```

**Analysis:** The original body was already subscribed to and consumed. The controller reads `request.getBody()` from the **original exchange**, potentially receiving an empty stream or a one-shot error. Fix: copy a bounded snapshot, release the aggregate, create a `ServerHttpRequestDecorator` replaying exact bytes, and call `exchange.mutate().request(decorated).build()` before `chain.filter`.

### B. "Store `DataBuffer` in a field to replay fast"

The filter kept `private DataBuffer cached`; request A populated the buffer, then request B arrived and overwrote it; a request either read from a released buffer or got another client's payload.

**Analysis:** `DataBuffer` carries mutable read state and may wrap pooled memory. A singleton filter must never hold request-specific body state. Keep the `byte[]` snapshot scoped to the reactive request, wrap a fresh buffer on each subscription, and release per ownership. Test concurrent requests with distinct bodies.

### C. "Never release `DataBuffer` because the JVM has GC"

The server uses Netty pooled `ByteBuf`s. The filter copied bytes onto the heap without calling `DataBufferUtils.release(joined)`.

**Analysis:** Garbage collection does not reliably substitute for Netty reference counting. Pooled/direct memory can climb even while Java heap has plenty of headroom. Put release in `finally` and run leak detection across complete/error/cancel; do not release input chunks a second time after `join`.

### D. "One request uses two `DataBuffer`s when downstream subscribes twice"

A logging middleware subscribed once, and the controller deserialized (second subscription). The decorator returned the same pre-built `Flux.just(buffer)`.

**Analysis:** The first subscription may advance the read position or release the buffer; the second sees truncated data or errors. Use `Flux.defer(() -> Flux.just(factory.wrap(snapshot.clone())))` to emit a fresh `DataBuffer` per subscribe. Never use "re-readable" as an excuse to execute business logic twice; idempotency must still be enforced.

### E. "Loading 10 MB because `Content-Length: 20`"

A reverse proxy or client sent a small `Content-Length` while streaming chunks exceeding 64 KiB. The filter checked only the header and called unbounded `join(body)`.

**Analysis:** `Content-Length` is not the sole trustworthy byte-limit source; chunked transfer may omit length altogether. Use `DataBufferUtils.join(body, MAX_BODY_BYTES)`, map `DataBufferLimitException` to 413, and do not call the controller. Add ingress size/timeout/concurrency limits.

### F. "Catching overflow and substituting an empty body"

The filter had `onErrorResume(DataBufferLimitException.class, e -> Mono.just(new byte[0]))` and continued verification.

**Analysis:** This turns an oversized request into a request with a completely different body—dangerous if the signer or downstream has special-case empty-body handling. **Never "fix" errors by swapping payloads.** Abort with 413/fail closed, no principal and no business invocation.

### G. "HMAC passes when JSON is re-serialized, yet cross-language signer fails"

Client A sent `{"amount":125000,"currency":"VND"}`; the filter parsed JSON and re-serialized it as `{"currency":"VND","amount":125000}` to hash.

**Analysis:** Those are two distinct raw byte sequences despite identical business meaning. If the contract signs exact bytes, hash the **intact snapshot**. If canonical JSON is needed, adopt a dedicated protocol with golden cross-language normalization tests; never silently switch from raw HMAC to JSON canonicalization.

### H. "Gateway verifies compressed bytes, backend parses decompressed bytes"

Client sent a gzip body, API gateway computed the MAC over compressed bytes and accepted; downstream a component decompressed/transformed the body without the backend verifying binding to the executed payload.

**Analysis:** The authentication boundary must define **which representation is signed and executed**. The lab rejects non-identity content codings. Production supporting gzip needs a signed `Content-Encoding` contract, decompression limits, trusted verified-body forwarding, or verification after transformation with integrity protection against decompression bombs.

### I. "MAC check after `chain.filter(exchange)`"

A team wanted to avoid buffering to boost throughput, so they let the controller read JSON, create the payment, and called `verify` in `then()`.

**Analysis:** Payment may already be committed before a bad HMAC is detected. You cannot compensate by "deleting the payment" once an external provider was called. Verify the entire body/trusted signature before side effects, or use staging/quarantine architecture for streaming uploads.

### J. "Gateway loses nonce storage and still passes the body to the controller"

HMAC succeeded, Redis timed out, and the filter used `onErrorResume(e -> Mono.empty())`. The response either finished ambiguously or fallback logic invoked the controller.

**Analysis:** Nonce claiming is mandatory. An empty/unknown result is not a pass; map infrastructure failures to `503` with no authenticated principal. Write negative tests asserting `downstream count=0` and sanitized error code logging.

### K. "Using Reactor Context like ThreadLocal"

The filter stored the principal in `SecurityContextHolder` (Servlet `ThreadLocal`), called `publishOn(Schedulers.parallel())`, and the controller saw anonymous or a stale principal.

**Analysis:** Reactive chains switch threads; use `ReactiveSecurityContextHolder.withAuthentication(authentication)` inside `contextWrite`. Never call `subscribe()` outside the chain or pass client ID via a raw header. Test context propagation across scheduler switches.

### L. "Two key versions A/B allow the same nonce twice"

Client signed with A using nonce N, then with B using N. The replay cache keyed by `(clientId, keyId, nonce)` treated them as two separate requests.

**Analysis:** Under a "one nonce per verified client" policy, scope by `(environment, verifiedClient, rawNonce)` excluding `KeyId`. Signature B may be **mathematically valid**, yet request B must be **rejected as a replay**. Key rotation must not reset used-nonce history.

### M. "Payment retry after key rotation creates a second charge"

Attempt A committed a payment but the response was lost. Client retried with key B and a fresh nonce while keeping `X-Idempotency-Key: pay-041`; the server keyed idempotency by `KeyId` and created a new payment.

**Analysis:** Attempt B's HMAC/nonce are valid, yet business intent remains the original payment. Scope idempotency by **verified principal + operation + idempotency key**, keeping a stable intent fingerprint and transaction/provider reconciliation. Body caching and HMAC do not prevent duplicate charges alone.

### N. "HTTP/2 gateway lowercases header values too"

The gateway renamed `X-Key-Id` to `x-key-id` (valid), and also turned value `key-2026-B` into `key-2026-b` (invalid per contract).

**Analysis:** Header field **names** are case-insensitive; values have contract-defined semantics. Lowercasing values breaks credential lookup and signed input. Test HTTP/1.1/2/3 and gateway normalization; reject altered values and never `toLowerCase()` whole headers.

### O. "Reactor Netty is enabled, no capacity planning needed"

A team set a 64 KiB body limit yet allowed 30,000 connections to buffer requests concurrently while waiting on a slow Redis cluster.

**Analysis:** 64 KiB/request × 30,000 in-flight snapshots alone is nearly **1.83 GiB**, before counting direct buffers, allocator overhead, JSON models, or connections. Reactive I/O does not exempt you from memory budgeting; enforce admission/rate limits, bounded concurrency, timeouts, and service-level metrics.

### P. "One `WebFilter` registered twice"

The HMAC filter class was both a global `@Component WebFilter` and passed to `addFilterAt(..., AUTHENTICATION)` in `SecurityWebFilterChain`. Nonce claiming ran twice on the same request or the first pass drained the body before the Security chain saw it.

**Analysis:** Pick one intentional registration point, typically **inside the chain** for HMAC-only routes. Verify invocation counts, filter ordering, and CORS/error/async paths using `WebTestClient` integration tests.

### Q. "Gateway already verified, so backend trusts `X-Verified-Client`"

Caller sent `X-Verified-Client: merchant-73`; the gateway failed to strip it, and the backend trusted the string and acted on another tenant's account.

**Analysis:** Forwarded identity requires an authenticated internal assertion, mTLS/audience/request binding, and blocking direct backend bypass. Valid HMAC at the gateway never authorizes the backend to trust arbitrary headers containing "Verified"; business authorization must still check resource ownership.

### R. "Signature rejected because of one newline byte"

Client had a 56-byte JSON body and computed valid HMAC B. The HTTP client library appended `\n` to the body while sending.

**Analysis:** The actual transmitted body is 57 bytes, so SHA-256/HMAC differ. Never "trim newlines" on the server to let the signature pass, because doing so alters the raw-byte integrity contract. Fix the client signer/HTTP library to sign the **exact final outbound body bytes** and test golden vectors with and without trailing LF.

## 16. Safe Reactive Body Caching Implementation Checklist

### 16.1. Raw HTTP Boundary and Canonical Request

- [ ] Clearly define the **exact body representation** signed: after transport framing, content-coding policy, charset/bytes, and gateway transformations.
- [ ] HMAC signs method/raw path/raw query/trusted authority/selected headers/body digest per a **versioned canonical contract**.
- [ ] Client ID, key ID, timestamp, and nonce are signed fields; signature output is excluded from canonical input.
- [ ] Header names are case-insensitive while values follow the contract; never normalize/lowercase arbitrarily.
- [ ] Ingress rejects duplicate signed headers, ambiguous authority/HTTP framing, request smuggling/CRLF, and enforces size limits prior to coalescing.
- [ ] Never trust caller-supplied `X-Forwarded-Host`/`X-Original-URI`; use consistent trusted external canonical values.
- [ ] If gzip/deflate content codings are supported, define compressed vs. decompressed signed bytes, post-decompression size limits, and backend integrity binding.
- [ ] Golden SHA-256 fixture matches the **56 UTF-8 byte** body with no trailing LF.
- [ ] Golden HMAC A/B match **12 lines / 302 bytes** with the domain prefix and exact secret versions.
- [ ] Never parse/re-serialize JSON before hashing; sender and verifier sign the exact same outbound/on-receipt bytes.

### 16.2. Reactive Buffer Ownership and Memory Safety

- [ ] Never assume a network `Flux<DataBuffer>` can be subscribed to multiple times; aggregate the original body **exactly once**.
- [ ] `DataBufferUtils.join(body, maxByteCount)` enforces a byte limit; never call unbounded `join(body)`.
- [ ] `DataBufferLimitException` returns `413` and is **never** turned into an empty body.
- [ ] After joining, copy `readableByteCount()` to a request-scoped `byte[]`; never use `toString()`.
- [ ] `DataBufferUtils.release(joined)` runs in `finally`, without double-releasing individual source chunks.
- [ ] `ServerHttpRequestDecorator.getBody()` emits a **fresh `DataBuffer`** from a cloned snapshot per subscribe via `Flux.defer`.
- [ ] Snapshots reside only in request-scoped publishers/closures, never in singleton/static caches or a global `Mono.cache()`.
- [ ] A discard/cancellation strategy exists for buffers; leak tests cover pooled Netty and client disconnects.
- [ ] Empty body is intentionally handled as `byte[0]`, never silently completing the entire authentication publisher.
- [ ] Body MAX limit and concurrency/rate budgets account for heap/direct memory, JSON decoder objects, and in-flight requests.
- [ ] Ingress enforces request-size limits, read timeouts, slowloris protection, global/per-principal admission, and monitoring.
- [ ] For large streaming uploads, use staging/digest/final verification—**never** raise limits indefinitely or commit side effects before MAC.

### 16.3. Reactive Authentication and Spring Security

- [ ] Signed headers/method/URI metadata are validated before buffering the body to curb resource abuse.
- [ ] Verifier looks up **one credential** by environment/client/key; owner/status/algorithm/expiry match strictly, with no try-all fallback.
- [ ] Raw 32-byte HMAC-SHA-256 tags are compared with `MessageDigest.isEqual` after strict Base64url decoding.
- [ ] Signed timestamp is checked against a trusted `Clock`; nonce is claimed atomically **after MAC/time**.
- [ ] Replay namespace is scoped by verified client without `keyId`; key rotation does not reset used nonces.
- [ ] I/O to credential store/Redis/KMS is reactive or properly isolated blocking; never call `block()` on the Netty event loop.
- [ ] `Mono.empty()` from unknown credentials or nonce store maps to an explicit authn/infrastructure failure, never a silent 200.
- [ ] `WebFilter` invokes `chain.filter(mutatedExchange)` only once a verified principal is returned and the body snapshot is intact.
- [ ] `ReactiveSecurityContextHolder.withAuthentication` carries the principal in Reactor Context, avoiding Servlet `SecurityContextHolder` `ThreadLocal` usage.
- [ ] `SecurityWebFilterChain` matches the exact HMAC routes; the filter runs at authentication order before authorization decisions.
- [ ] Never combine a global `@Component WebFilter` with `addFilterAt` for the same logic causing double invocation.
- [ ] No silent fallback to Basic/Bearer/cookie auth on HMAC-only routes; CORS preflight/CSRF policies are explicit.
- [ ] Error mapping for `401/413/503` covers only the authn publisher; downstream authz/business errors are never mislabeled.
- [ ] HMAC success produces only a verified principal; resource/account authorization remains mandatory before business effects.
- [ ] Idempotency is scoped by verified principal/operation/key with a stable intent fingerprint; retries across rotation never double charge.

### 16.4. Integration, Observability, and Operations

- [ ] `StepVerifier` tests 1/3/n chunks, empty bodies, 65536/65537 boundaries, source errors/cancellations, and fresh replay buffers.
- [ ] `WebTestClient` runs through the Security chain/controller: signed bytes == controller bytes; invalid MAC/oversized/replayed/outage have **`downstream count=0`**.
- [ ] Netty leak detection checks pooled `ByteBuf`s under load/cancellation/timeout, not just unit mock heap buffers.
- [ ] Distributed nonce claiming achieves atomicity/TTL across replicas, Redis failover, and key rotation.
- [ ] Proxy/gateway raw URI/Host/header/body transformations have negative tests against signed/executed request mismatches.
- [ ] Credential revocation/key rotation is enforced across every gateway/region; stale caches cannot keep accepting compromised keys.
- [ ] Backups/DR never resurrect revoked secrets or lose nonce/idempotency data while reopening sensitive traffic.
- [ ] Logs/traces exclude raw secrets, full signatures, and sensitive raw bodies; include trace IDs, error codes, and metric cardinality bounds.
- [ ] Memory budgets test request concurrency/byte limits, direct allocators, and slow-client behavior under load.
- [ ] Never claim production readiness solely from passing golden unit tests; sample code relies on integration interfaces and gateway assumptions.
- [ ] Release gate proves: **HMAC verifies the exact bytes processed by the controller**, zero memory leaks, no bypass/replay, and no unauthorized business side effects.

## 17. Applied Exercises and Reference Documentation

### 17.1. Exercise 1 — Same Bytes Split Across Three Chunks

A client sends a 56-byte JSON body. Netty emits one `DataBuffer` in run A, and three buffers of 8/24/24 bytes in run B.

**Answer:** Provided byte order and concatenated bytes are identical, `SHA-256(exactBodyBytes)` and HMAC must be identical. Chunk boundaries are a transport/runtime detail outside the canonical HMAC contract.

### 17.2. Exercise 2 — Two Subscribers, Same `DataBuffer`

A decorator returns `Flux.just(cachedBuffer)`; the first subscriber reads all bytes and releases it, and the second subscriber reads next.

**Answer:** Broken design because read position and ref count may be altered. `Flux.defer(() -> Flux.just(factory.wrap(snapshot.clone())))` provides a fresh buffer per subscribe; test reading twice with identical bytes. Never reuse a released pooled `DataBuffer`.

### 17.3. Exercise 3 — Body Exceeds 64 KiB

A client declares `Content-Length: 10` yet actually sends 65,537 bytes. `DataBufferUtils.join(body, 65536)` throws an error.

**Answer:** Map to **413**, do not invoke the controller, and never convert to an empty body. Enforce the actual byte limit even when the header lies; add ingress timeout and concurrency policies.

### 17.4. Exercise 4 — Gateway Decompression

A client signs a gzip-compressed body; the gateway decompresses it, and the WebFlux verifier receives JSON bytes.

**Answer:** If the signed representation differs from the verified representation, HMAC mismatches. Require a contract signing the **exact bytes at the verification point**, enforcing content coding and identity assertion/transform boundaries; this lab allows only `identity` coding.

### 17.5. Exercise 5 — Valid HMAC, Nonce N Already Used with Key A

A client re-signs the same request using key B with nonce N unchanged; HMAC tag B is valid.

**Answer:** Under replay scope `(environment, verifiedClient, nonce)`, attempt B is rejected. A proper retry needs a fresh nonce/timestamp/HMAC while keeping the business idempotency key for the same intent.

### 17.6. Exercise 6 — `Mono.empty()` from Redis Claim

The verifier computes a valid HMAC, yet an anomalous Redis adapter returns `Mono.empty()` instead of true/false.

**Answer:** Do not create a principal and do not allow business logic to run; an empty outcome is **indeterminate**, requiring fail-closed/503 and alerting, never `defaultIfEmpty(true)`.

### 17.7. Exercise 7 — Storing Security Context in `ThreadLocal`

A WebFlux filter calls `SecurityContextHolder.getContext().setAuthentication(auth)`, after which the reactive chain switches threads.

**Answer:** This is not the proper context propagation mechanism for reactive authentication. Use `ReactiveSecurityContextHolder.withAuthentication` and `contextWrite` on the chain publisher; test across scheduler changes.

### 17.8. Exercise 8 — `WebFilter` Passes MAC, Yet Account Belongs to Another Merchant

The body is validly signed and contains an account ID owned by another merchant. HMAC and nonce pass.

**Answer:** HMAC authenticates the caller; it does not grant permission over the account. Business policy/DB tenant predicates must deny with business effect count 0; never treat this as a `Body caching` bug.

### 17.9. Technical Reference Documentation

APIs to cross-check against your project's dependency versions during implementation:

- **Spring Framework `DataBufferUtils`**: `join(Publisher, int)`, `release`, `retain`, `releaseConsumer`, and release/error/cancellation guarantees. Documentation: https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/core/io/buffer/DataBufferUtils.html
- **Spring Framework `ServerHttpRequestDecorator`**: `getBody()` returning `Flux<DataBuffer>` and delegating other request attributes. Documentation: https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/http/server/reactive/ServerHttpRequestDecorator.html
- **Spring Security reactive configuration**: `ServerHttpSecurity`, `SecurityWebFilterChain`, `SecurityWebFiltersOrder.AUTHENTICATION`. Documentation: https://docs.spring.io/spring-security/reference/reactive/configuration/webflux.html
- **Spring Security reactive method security**: `ReactiveSecurityContextHolder` and Reactor context. Documentation: https://docs.spring.io/spring-security/reference/reactive/authorization/method.html

These links are starting points for API research and **do not** substitute for testing on the exact Spring Framework/Spring Security/Reactor Netty versions used in your real application. This article illustrates modern Spring WebFlux with Java 17 and custom-defined contracts; never assume the code runs in production without supplying stores, gateway controls, and business rules.

### 17.10. Completion Criteria

Learners should be able to write a `WebFilter` that reads the body **once**, aggregates **within bounds**, copies **exact bytes**, properly releases the joined `DataBuffer`, replays the body to the controller using fresh buffers, and attaches the verified HMAC principal to the **Reactor Context**. Learners must explain why over-limit→413, bad MAC/replay→401, and auth infrastructure outage→503, and accurately verify the **56-byte SHA-256 fixture, 12-line/302-byte canonical request, and two golden HMAC tags**.

**Conclusion:** *Reactive body caching* in Spring WebFlux is a matter of **byte integrity, memory ownership, and reactive security ordering**. A sound design reads the body from `Flux<DataBuffer>` once, caps `DataBufferUtils.join`, copies the snapshot then releases the aggregate, and uses `ServerHttpRequestDecorator` to emit a **fresh `DataBuffer`** downstream. Yet the body must only be forwarded once the HMAC over those **exact bytes**, key status, signed timestamp, and atomic nonce claim are all valid. Placing the verified principal into Reactor Context and enforcing authorization/idempotency in the business layer keeps the API from suffering bad signatures, pooled memory leaks, or processing the wrong request body.
