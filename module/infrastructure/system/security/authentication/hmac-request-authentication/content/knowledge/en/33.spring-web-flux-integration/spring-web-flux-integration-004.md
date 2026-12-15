# Reactive Request Body

## 1. Why Does the Request Body in Spring WebFlux Need Special Handling?

With **HMAC-based HTTP request authentication**, client and server agree on a **canonical request** containing the HTTP method, URI, a set of headers, and/or **the hash of the exact body bytes**. The server accepts the request only when it knows the client holds the shared secret for the corresponding key version, the MAC matches, and timestamp/nonce anti-replay conditions are satisfied.

In **Spring MVC Servlet**, applications typically read the body via `InputStream`. In **Spring WebFlux**, the body is an asynchronous stream **`Flux<DataBuffer>`**. It is commonly emitted from Netty as chunks backed by reference-counted memory; **you cannot assume a `byte[]` is already available, nor can you read the body twice simply by re-subscribing**.

```mermaid
flowchart TD
    A[HTTP POST body through WebFlux] --> B[Flux<DataBuffer> receives chunks]
    B --> C[Read bounded body and release buffers]
    C --> D[Fixed raw bytes for SHA-256]
    D --> E[Canonical request + HMAC verification]
    E --> F{Key/MAC/timestamp/nonce valid?}
    F -- No --> G[401/413/503; do not invoke business]
    F -- Yes --> H[Reactive SecurityContext]
    H --> I[Request decorator replays same body bytes]
    I --> J[Spring authorization]
    J --> K[WebFlux handler / @RequestBody]
```

If a `WebFilter` calls `exchange.getRequest().getBody().subscribe(...)` separately and still passes the original request down to the controller, it can cause:

- Failure because the **body stream was already subscribed to/consumed**; the controller receives an empty stream or a rejected second subscription.
- **`DataBuffer` leaks** if pooled buffers are not released.
- **Unbounded reads into heap** (missing cap), leading to DoS.
- **Signature computed on bytes different from those processed by the controller**, e.g., a gateway modifying content or code parsing and re-serializing JSON.
- **Race conditions** if verification runs inside a `subscribe(...)` callback while `chain.filter(...)` is called before verification finishes.
- **Wrong security context** due to using Servlet `ThreadLocal` instead of Reactor Context.

The lesson **"Reactive Request Body"** belongs to the **Spring WebFlux integration** chapter of the **`SECURITY_AUTHENTICATION_HMAC_REQUEST_AUTHENTICATION`** module. The module's scope is designing HTTP request authentication using **HMAC/shared secrets**, canonical requests with method/URI/headers/body, signature verification, timestamp/nonce replay protection, key rotation, proxy/gateway testing, and separating authentication from authorization.

**After learning, you will be able to:**

- Explain `Flux<DataBuffer>`, `Publisher`, subscription, cancellation, backpressure, and pooled buffers.
- Read the body **once** with a size limit, preserve the **exact raw bytes**, and release the buffer after copying.
- Safely use `DataBufferUtils.join(..., maxByteCount)` for small bodies.
- Build a `ServerHttpRequestDecorator` whose body can be replayed downstream without relying on double subscription of the original source.
- Attach `Authentication` via `ReactiveSecurityContextHolder` only after HMAC, key policy, timestamp, and atomic nonce reservation succeed.
- Choose between **bounded buffering** and **streaming/spool-to-disk designs** according to your threat model.
- Test golden HMAC vectors, empty bodies, chunking, tampering, cancellation, byte limits, gateways, tenant isolation, and replays.

**Invariant:** only one canonical byte sequence of the body serves as the **source of truth** for both HMAC and the business handler. Downstream must execute **only after** verification of the entire request body completes.

## 2. How Do Servlet Bodies and Reactive Bodies Differ?

| Aspect | Spring MVC Servlet | Spring WebFlux |
| --- | --- | --- |
| HTTP request body | `ServletInputStream` | `Flux<DataBuffer>` |
| How data is read | Blocking reads per thread | Subscription, asynchronous signals |
| Repeated reads | Requires an appropriate wrapper/cache | Never auto-resubscribe source; requires body decorator/cache |
| Memory control | Byte array/stream, request limit | `DataBuffer`, potentially pooled/ref-counted |
| Client disconnect error | `IOException` | `onError` or `cancel` |
| Authentication context | `SecurityContextHolder` via ThreadLocal in servlet | `ReactiveSecurityContextHolder` via Reactor Context |
| Security integration | `OncePerRequestFilter`, `SecurityFilterChain` | `WebFilter`, `SecurityWebFilterChain` |
| Typical hazards | Read-once stream, thread leakage | Double subscribe, buffer leaks, races, event-loop blocking |

**WebFlux does not mean "every underlying library is non-blocking."** Calling synchronous `JDBC`, synchronous `Vault`, `Thread.sleep`, or `Mono.block()` on the Netty event loop stalls many other requests.

### 2.1. "One Body" Does Not Necessarily Mean One Buffer

Example on the wire:

```text
Content-Type: application/json
Transfer-Encoding: chunked

Chunk 1: {"orderId":"O-
Chunk 2: 42","amountMinor":
Chunk 3: 250000,"currency":"VND"}
```

The framework may emit three `DataBuffer` instances. HMAC must not sign individual text chunks instead of body bytes per contract, nor include **HTTP chunk framing** metadata in SHA-256 unless the contract explicitly defines it.

If the contract signs **raw HTTP entity body bytes after transfer decoding**, the assembled body is:

```json
{"orderId":"O-42","amountMinor":250000,"currency":"VND"}
```

The `bounded join` strategy only fits when the body has a clear maximum size. That limit is **a security decision**, not a stylistic preference.

### 2.2. Never Call `subscribe()` Manually in a WebFilter

**Wrong** pattern:

```java
// WRONG: subscription runs independently; the chain does not wait for verify.
exchange.getRequest().getBody().subscribe(buffer -> {
    verifyHmacAfterBodyArrives(buffer);
});
return chain.filter(exchange);
```

Replace with a **composed reactive publisher**:

```java
// Right idea: chain runs only after read + verify complete.
return bodyReader.read(exchange.getRequest())
        .flatMap(rawBody ->
            verifier.verify(exchange, rawBody)
                .flatMap(verified ->
                    chain.filter(decorate(exchange, rawBody))
                        .contextWrite(
                            ReactiveSecurityContextHolder
                                    .withAuthentication(
                                        toAuthentication(verified)))));
```

In subsequent sections, the full example adds error mapping, body ownership, and cancellation cleanup.

## 3. `DataBuffer`, Pooled Memory, and Ownership

`DataBuffer` is Spring's abstraction over a region of bytes; on Reactor Netty it can wrap a **reference-counted** `ByteBuf`. When reading a chunk:

- `readableByteCount()` reports how many bytes remain to be read.
- `read(byte[])` copies bytes and advances the buffer's read position.
- `DataBufferUtils.release(buffer)` releases the buffer according to its implementation's policy; this is especially critical for pooled buffers.
- `DataBufferUtils.join` may create a **composite buffer**; release the **joined buffer** at the right moment rather than mistakenly releasing its internally managed components.

### 3.1. Why Is "Read and Forget" Dangerous?

```java
// WRONG: no release, can leak pooled memory.
return exchange.getRequest().getBody()
        .map(dataBuffer -> {
            byte[] chunk = new byte[dataBuffer.readableByteCount()];
            dataBuffer.read(chunk);
            return chunk;
        });
```

Every `DataBuffer` coming from the I/O system needs a clear **ownership/release path**. Never retain a `ByteBuffer` view after the pooled buffer has been released.

### 3.2. Why Is "Releasing Twice" Also Dangerous?

```java
// WRONG regarding ownership if joined manages component buffers:
// manually releasing each component, then releasing the joined buffer again.
```

In this lesson's algorithm, `DataBufferUtils.join(body, limit)` takes ownership of the incoming chunks; when it emits `joined`, **our code owns exactly one joined buffer** and releases it after copying.

### 3.3. Never Rely on Chunk Size to Limit Body Size

A 100 MiB request can arrive as thousands of 8 KiB chunks. Checking `readableByteCount() <= MAX` **per chunk** does not bound the total bytes. The limit must be enforced **on the total data joined/read**.

## 4. Threat Model: Body Re-Consumption, Tampering, and DoS

| Risk | Example | Invariant |
| --- | --- | --- |
| **Double subscribe** | Filter and controller both subscribe to source body | Consume source once; downstream reads cached body |
| **Auth-before-body** | Calling chain before body hash finishes | Authorize business logic only after full verification |
| **Buffer leak** | Not releasing pooled `DataBuffer` | Release per ownership, including on error/cancel |
| **Unbounded buffering** | Attacker sends unbounded body | Hard bound + rate/concurrency limits |
| **JSON reserialization** | Filter parses into Map then re-serializes | Hash exact raw bytes per contract |
| **Content-Encoding ambiguity** | Gateway decompresses gzip, backend signs different bytes | Bind transformation/encoding into contract |
| **Proxy rewriting** | Path/header/query changed after client signed | Verify before rewrite or use trusted gateway metadata |
| **Duplicate signed headers** | Gateway first-wins, backend last-wins | Reject ambiguity at ingress |
| **Tenant/key confusion** | Same key ID across multiple clients/tenants | Scope resolver fully and sign tenant/client/key |
| **Replay** | Valid MAC resent with old nonce | Atomic nonce reserve after MAC |
| **Key rotation** | Key A revoked while cache keeps A VERIFY_ONLY | Check lifecycle via server clock and revocation SLO |
| **Event-loop blocking** | Sync secret lookup stalls Netty loop | Reactive I/O or bounded offload |
| **Cancellation** | Client disconnects mid-join/verify | Release buffers; create no context/business effects |
| **Payload smuggling** | CL/TE or HTTP2/HTTP1 ambiguity | Gateway/container rejects inconsistent framing |
| **Memory copies** | Body cached across multiple layers | Balance bounds, concurrent requests, and GC |
| **Reactive context confusion** | Using ThreadLocal in Reactor pipeline | `ReactiveSecurityContextHolder` at proper boundary |

HMAC protects **only the components signed under the contract**. If path, query, `Content-Type`, or `Content-Encoding` affect business semantics without being signed and/or validated, an attacker can alter how the server interprets the request even with a valid body MAC.

## 5. Choosing a Strategy: Bounded Buffering or Streaming?

No single solution fits every body size.

| Approach | Pros | Limitations / When Not to Use |
| --- | --- | --- |
| **Bounded in-memory join** | Easy to canonicalize, verify before handler, replay body | Increases heap/direct-memory; only for small bounded requests |
| **Spool-to-disk/object storage** | Supports large bodies, verify before business | Needs quotas, cleanup, encrypted temp storage, lifecycle, async I/O |
| **Incremental SHA-256 + durable spool** | Does not hold entire body in heap | Still must retain/re-read body after verification |
| **Incremental hash + stream straight into business** | Minimal buffering | **Unsafe** if business acts before final MAC |
| **Custom signed chunk/trailer protocol** | Can authenticate incrementally | Requires anti-reorder/truncation protocol and security review |
| **Gateway verify + protected internal assertion** | Backend avoids re-reading body | Gateway must be a clear trust boundary; downstream body cannot change |

This lesson picks **bounded in-memory join (1 MiB)** as the illustrative profile because correctness and resource caps are easy to verify. Do not treat 1 MiB as a fixed standard: every service must budget based on traffic, concurrency, copy count, and TLS/Netty memory.

### 5.1. Why Not Feed the Body to the Handler Before the MAC Is Verified?

A handler might write to the DB, send an email, or initiate a payment as soon as it receives the first chunk. Full-body HMAC-SHA-256 **can only be fully verified after reading the entire body**. If side effects occurred earlier, returning 401 after the last chunk **cannot undo** the payment.

**Design must guarantee all business side effects occur after authentication and authorization**, or else apply an independently reviewed cryptographically bound per-chunk protocol.

### 5.2. Memory Impact Must Factor in Concurrent Requests

An API with a 1 MiB cap and 2,000 concurrent requests can hold gigabytes of data if each request keeps multiple `byte[]` copies, Netty buffers, and JSON decoder buffers. Beyond the size limit, you need:

- Concurrency quotas, rate limits, and connection/read timeouts.
- Bounds on body copy counts and release timing.
- Codec limits (`maxInMemorySize`) at the appropriate layer.
- Monitoring of Netty direct memory, heap, GC, and pending reads.
- Streaming/spooling for use cases unsuitable for in-memory buffering.

## 6. Canonical HMAC Contract for Reactive Request Bodies

Choose a **custom-defined V1 profile** for the example. The server uses the **exact body bytes read from the reactive source** before JSON parsing.

Illustrative request:

```http
POST /v1/tenants/tenant-42/payments?merchantId=m-42 HTTP/1.1
Content-Type: application/json
X-Tenant-Id: tenant-42
X-Client-Id: client-api
X-Key-Id: k-2026-11
X-Timestamp: 1795856400
X-Nonce: AAAAAAAAAAAAAAAAAAAAAA
X-Signature: <Base64-Basic-full-HMAC-SHA256>

{"orderId":"O-42","amountMinor":250000,"currency":"VND"}
```

**Canonical request has exactly 11 lines**, joined by **LF `\n`**, **with no trailing LF**:

```text
HMAC-WEBFLUX-BODY-V1
POST
/v1/tenants/tenant-42/payments
merchantId=m-42
content-type:application/json
tenant-id:tenant-42
client-id:client-api
key-id:k-2026-11
x-timestamp:1795856400
x-nonce:AAAAAAAAAAAAAAAAAAAAAA
<lowercase-hex-SHA256(raw HTTP body bytes)>
```

Specific rules:

- `method` is strictly `POST`.
- `rawPath` is strictly `/v1/tenants/<tenantId>/payments` per V1 grammar.
- `rawQuery` is strictly a single `merchantId=m-<digits>`; V1 profile does not support complex queries.
- `Content-Type` has a single value `application/json`; do not implicitly normalize from `application/json; charset=UTF-8`.
- `tenantId`, `clientId`, and `keyId` from headers are format- and cardinality-validated, and **all are signed**; they are not principals until the MAC matches.
- `timestamp` is canonical Unix seconds; `nonce` is unpadded Base64URL of 16 random bytes (22 ASCII chars).
- `bodyHash` is lowercase hex SHA-256 over **raw bytes**; never trust a client-sent body digest without recomputing it.
- `X-Signature` holds standard padded Base64 of the **full 32-byte HMAC-SHA-256 tag**, and is not part of the canonical message.
- `Content-Encoding` **is disallowed** in the illustrative profile; upstream transformations must be controlled.

### 6.1. Why Sign Tenant/Client/Key IDs?

An attacker could swap `X-Client-Id` or `X-Key-Id` to force the verifier to look up the wrong key; signing these fields and verifying ownership binds them to the credential. In multi-tenant environments, lookup metadata is an **untrusted hint** until the MAC matches.

### 6.2. "Raw Body" Is Not Equivalent to Bytes on the TCP Wire

HTTP transfer decoding strips chunk framing; TLS is also outside the body. If a reverse proxy **decompresses** or **rewrites** the payload before WebFlux receives it, WebFlux's `rawBody` can differ from the bytes the client originally signed. The contract must state **at which point** HMAC is verified and which transformations are allowed.

## 7. Independently Computed Golden HMAC Vectors from Bytes

Data in this section is **for testing only**; never use fixed secrets, timestamps, or nonces in production.

Original body, **56 UTF-8 bytes**, no trailing LF:

```json
{"orderId":"O-42","amountMinor":250000,"currency":"VND"}
```

SHA-256 of body, lowercase hex:

```text
eaeb86c57439a64c80d023bc882535c45ebfcabb7617add8d2a628637faab41a
```

Test secret **32 raw bytes** (displayed as hex):

```text
00112233445566778899aabbccddeeff00112233445566778899aabbccddeeff
```

Canonical bytes **279 UTF-8 bytes**, all 11 lines:

```text
HMAC-WEBFLUX-BODY-V1
POST
/v1/tenants/tenant-42/payments
merchantId=m-42
content-type:application/json
tenant-id:tenant-42
client-id:client-api
key-id:k-2026-11
x-timestamp:1795856400
x-nonce:AAAAAAAAAAAAAAAAAAAAAA
eaeb86c57439a64c80d023bc882535c45ebfcabb7617add8d2a628637faab41a
```

Expected full HMAC-SHA-256:

```text
HEX (32 bytes):
654adca3d5ea477329b069b4092d0b1893335c829b9cf745351d5b3e9f60ce74

Base64 Basic padded (44 chars):
ZUrco9XqR3MpsGm0CS0LGJMzXIKbnPdFNR1bPp9gznQ=
```

### 7.1. Changing Amount While Keeping the Old Signature

If the body changes to:

```json
{"orderId":"O-42","amountMinor":250001,"currency":"VND"}
```

The body hash becomes:

```text
db14082abf9cce1c093d31baca5cb661e24b54afe5650eb13f5bef67bb217d28
```

The expected HMAC for the **new** canonical request is:

```text
w4AgH0X/ohjeka7weGGflBEod7tlbCXHM9EfC1+KWgQ=
```

Thus, the **old** signature `ZUrco9...` must be rejected when the body amount is tampered with.

### 7.2. Adding Just One Space in JSON

Body:

```json
{"orderId":"O-42", "amountMinor":250000,"currency":"VND"}
```

has **57 UTF-8 bytes**. Although a JSON parser produces the same business object, the SHA-256 of bytes changes to:

```text
5b77d34282272434a23d8586b8f9bbebe5acb0dcc9f444ad57efcaf3d0b2a597
```

New HMAC:

```text
8P5EMsW8fYiUsh9A3j5xL0DwaFXr8MGCOis8nLjSW74=
```

This proves you must not parse JSON and re-serialize it before HMAC **if the contract signs raw body bytes**.

### 7.3. Empty Body Still Has a Deterministic Hash

An empty body has SHA-256:

```text
e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855
```

Keeping all other fields the same, the HMAC for an empty body is:

```text
SrS5WNQvoRpHjbQ/Rw7k6uWOcKdfaeI0gR/vkVo4gy4=
```

A body with **zero bytes** differs from a body containing `{}` or a newline. A `Flux.empty()` must be represented as **`byte[0]`**, not null or an arbitrary placeholder hash.

### 7.4. Changing Tenant While Using the Same Test Secret

Changing only the path and signed tenant ID from `tenant-42` to `tenant-99` in the canonical fixture, still using the test secret above:

```text
Tyvg7nWcZntBb4FRSb0u5fXKN307BcRj9Hk0sXu+vg4=
```

The tag changes because canonical tenant/path changed. **In production**, tenant-99 must have its **own distinct secret**, so tenant-99's key lookup **must never return tenant-42's secret** in the first place. The golden vector proves cryptographic binding, not a substitute for authorization.

### 7.5. Summary of Test Fixtures

| Fixture | Body Bytes | Canonical Bytes | HMAC Base64 |
| --- | ---: | ---: | --- |
| Original | 56 | 279 | `ZUrco9XqR3MpsGm0CS0LGJMzXIKbnPdFNR1bPp9gznQ=` |
| Amount +1 | 56 | 279 | `w4AgH0X/ohjeka7weGGflBEod7tlbCXHM9EfC1+KWgQ=` |
| Added space | 57 | 279 | `8P5EMsW8fYiUsh9A3j5xL0DwaFXr8MGCOis8nLjSW74=` |
| Empty body | 0 | 279 | `SrS5WNQvoRpHjbQ/Rw7k6uWOcKdfaeI0gR/vkVo4gy4=` |
| Tenant changed | 56 | 279 | `Tyvg7nWcZntBb4FRSb0u5fXKN307BcRj9Hk0sXu+vg4=` |

**All five vectors were computed independently** from the raw key, body SHA-256, and canonical bytes prior to inclusion in this lesson. The test vectors have **fixed timestamps/nonces** and therefore cannot be sent as live production authenticated requests; real API calls must generate fresh timestamps/nonces.

## 8. Java 17: Reading `Flux<DataBuffer>` Once with a Size Cap

This is the core of the lesson. Read **up to 1 MiB** of body into a `byte[]`, use `DataBufferUtils.join` to manage chunks, and **release the joined buffer** once bytes are copied.

```java
import java.util.Objects;
import org.springframework.core.io.buffer.DataBuffer;
import org.springframework.core.io.buffer.DataBufferLimitException;
import org.springframework.core.io.buffer.DataBufferUtils;
import org.springframework.http.server.reactive.ServerHttpRequest;
import reactor.core.publisher.Mono;

public final class BoundedRawBodyReaderV1 {
    private BoundedRawBodyReaderV1() {}

    public static final int MAX_BODY_BYTES = 1_048_576;

    public static final class BodyTooLargeException
            extends RuntimeException {
        public BodyTooLargeException(Throwable cause) {
            super("HMAC request body too large", cause);
        }
    }

    public static Mono<byte[]> read(ServerHttpRequest request) {
        return read(request, MAX_BODY_BYTES);
    }

    // maxBytes must be positive and applies to total bytes.
    public static Mono<byte[]> read(
            ServerHttpRequest request, int maxBytes) {

        Objects.requireNonNull(request);
        if (maxBytes <= 0) {
            return Mono.error(new IllegalArgumentException(
                    "maxBytes must be positive"));
        }

        long contentLength =
                request.getHeaders().getContentLength();
        if (contentLength > maxBytes) {
            // Fast reject; actual byte bound still required because Content-Length
            // may be missing or fail to reflect total bytes received.
            return Mono.error(new BodyTooLargeException(null));
        }

        return DataBufferUtils
                .join(request.getBody(), maxBytes)
                .map(joined -> {
                    // DataBufferUtils.join owns chunks; once
                    // joined is emitted, we own the joined buffer.
                    try {
                        byte[] out =
                                new byte[joined.readableByteCount()];
                        joined.read(out);
                        return out;
                    } finally {
                        DataBufferUtils.release(joined);
                    }
                })
                // Flux.empty() is an empty body => SHA256(empty).
                .switchIfEmpty(Mono.fromSupplier(
                        () -> new byte[0]))
                .onErrorMap(DataBufferLimitException.class,
                        BodyTooLargeException::new);
    }
}
```

### 8.1. Why Use `join(body, maxBytes)` Instead of `collectList()`?

`collectList()` by default can accumulate an unbounded number of chunks and then allocate a massive byte array. `join` with `maxByteCount` enforces a **total-buffer-size bound** and handles buffer ownership/release through the operator.

Per `DataBufferUtils.join`'s contract, exceeding the limit emits `DataBufferLimitException`; input buffers are managed/released according to operator semantics. **Do not manually release individual upstream chunks** once `join` has taken ownership.

### 8.2. `onErrorMap` in the Right Place

`onErrorMap(DataBufferLimitException.class, BodyTooLargeException::new)` resides inside the **body reader**, so it converts only **body-join overflow** into a 413 error per contract.

Do not wrap **the entire `chain.filter(...)`** in `onErrorResume(DataBufferLimitException.class, ...)`, because doing so could accidentally turn downstream codec or business errors into "HMAC body too large," corrupting error semantics.

### 8.3. `Content-Length` Is Only an Early-Rejection Optimization

`Transfer-Encoding: chunked` or HTTP/2 may omit `Content-Length`; and if headers are misnormalized at a gateway, metadata can be inaccurate. **Bounding the actual bytes read remains mandatory.** Exact CL/TE ambiguity and framing checks belong at the HTTP server/ingress.

### 8.4. `doFinally`, Cancellation, and Buffer Ownership

If the client disconnects while `join` is accumulating chunks, the operator must release received buffers. `DataBufferUtils.join` is designed to release accumulated buffers on error/cancel; applications should not stash buffer references in an external `List` outside the pipeline.

Once `read(...)` returns `byte[]`, no `DataBuffer` is retained by this example code; the byte array is an **independent copy** for signing/verification and the downstream decorator.

### 8.5. Why Not Call `block()`?

Calling `block()` on the Netty event loop breaks reactive backpressure, risks deadlocks, and stalls the server. The entire body-reading flow must be **composed with `Mono`/`Flux`**, never switched to blocking just for the convenience of a synchronous method.

## 9. Java 17: Replaying Exact Body Bytes Downstream

After reading the body to check HMAC, the original `request.getBody()` source has been consumed. So that Spring WebFlux controllers or codecs receive the **exact verified bytes**, use `ServerHttpRequestDecorator`:

```java
import java.util.Objects;
import org.springframework.core.io.buffer.DataBuffer;
import org.springframework.core.io.buffer.DataBufferFactory;
import org.springframework.http.server.reactive.ServerHttpRequest;
import org.springframework.http.server.reactive.ServerHttpRequestDecorator;
import reactor.core.publisher.Flux;

public final class CachedBodyRequestV1
        extends ServerHttpRequestDecorator {

    private final DataBufferFactory factory;
    private final byte[] verifiedBodyBytes;

    public CachedBodyRequestV1(
            ServerHttpRequest delegate,
            DataBufferFactory factory,
            byte[] verifiedBodyBytes) {

        super(Objects.requireNonNull(delegate));
        this.factory = Objects.requireNonNull(factory);
        this.verifiedBodyBytes =
                Objects.requireNonNull(verifiedBodyBytes).clone();
    }

    @Override
    public Flux<DataBuffer> getBody() {
        // Each subscription gets a new DataBuffer, without
        // resubscribing the source body or sharing a mutable
        // data buffer position across consumers.
        return Flux.defer(() ->
                Flux.just(factory.wrap(
                        verifiedBodyBytes.clone())));
    }
}
```

### 9.1. Why Is `Flux.defer` Necessary?

`Flux.defer` creates a `DataBuffer` at the time of **downstream subscription**, so a request-body consumer receives a **fresh buffer with its own reader index**. Reusing a single previously read/released `DataBuffer` would cause a subsequent subscription to see an index at EOF or access already-freed pooled memory.

This lets handlers/decoders re-read the bytes verified by the verifier. However, `Flux.defer` **is not a license** for downstream to subscribe to the body indefinitely; limit read patterns and copy counts at the HTTP adapter/codec if there is DoS risk.

### 9.2. Preventing Downstream from Mutating the Cached Raw Body

The constructor keeps a clone of `verifiedBodyBytes`, and each subscription hands out a `clone()`. The original bytes used for MAC computation cannot be inadvertently overwritten by a decoder.

### 9.3. Fresh `byte[]` Copies Still Need a Security Lifecycle

`byte[]` is managed by GC; copies in wrappers and codecs can remain on the heap. For sensitive payloads, do not log or serialize raw bodies to debug output. `Arrays.fill(...)` after processing is **best effort**, and does not guarantee erasing every copy in the JVM or Netty buffers.

### 9.4. The Decorator Does Not Change the Canonical Target

`ServerHttpRequestDecorator` delegates path/query/headers/method by default. This is helpful because they must stay identical to the signed bytes/fields. If downstream middleware rewrites path/body after verification, business semantics can diverge; protect the trust boundary or verify after rewrite per contract.

## 10. Combining Body Reader, Verifier, and Decorator: Pre-Downstream Conditions

Conceptually, you need a **clearly ordered chain**:

```text
read bounded body
    -> verify canonical HMAC over same bytes
        -> check key version policy + server clock
        -> atomic nonce reservation
        -> create authenticated principal
            -> decorate request with verified bytes
                -> authorize and run handler
```

If any step prior to authentication fails, **do not call the downstream handler**.

### 10.1. An "Empty Publisher" Does Not Mean Verified

The `HmacReactiveVerifier.verify(...)` contract should specify:

```text
Mono.just(VerifiedCaller) = verified success
Mono.error(HmacRejectedException) = invalid/untrusted request
Mono.error(HmacUnavailableException) = cannot verify, fail closed
Mono.empty() = CONTRACT VIOLATION; caller must reject
```

Never use `Mono.empty()` to "skip HMAC if there is no key," because a subsequent `switchIfEmpty` could accidentally run business logic.

### 10.2. Never Manually Subscribe to the Verifier

```java
// WRONG: verifier runs asynchronously out-of-band;
// chain may receive the body before MAC verification completes.
verifier.verify(exchange, body).subscribe();
return chain.filter(exchange);
```

Use `flatMap` so downstream **depends directly on the success** of the verification publisher.

### 10.3. Pass Only the Verified Body Downstream

If the verifier hashes `bodyA` while the controller reads `bodyB`, the signature no longer protects the business data. The decorator must emit the **exact verified bytes**; never re-fetch data from untrusted request headers, external caches, or an unverified body source.

## 11. Reactive Context: Do Not Use Servlet ThreadLocal in WebFlux

Spring Security WebFlux uses **`ReactiveSecurityContextHolder`**, storing the security context in the **Reactor Context** bound to the subscriber chain. It is not equivalent to setting the `SecurityContextHolder` `ThreadLocal` on a Netty thread.

Example building the context after verification:

```java
import org.springframework.security.authentication.UsernamePasswordAuthenticationToken;
import org.springframework.security.core.Authentication;
import org.springframework.security.core.context.ReactiveSecurityContextHolder;
import reactor.core.publisher.Mono;

public final class ReactiveHmacContextV1 {
    private ReactiveHmacContextV1() {}

    public static <T> Mono<T> withVerifiedCaller(
            Mono<T> downstream,
            HmacVerifiedCallerV1 verified) {

        Authentication authentication =
                UsernamePasswordAuthenticationToken.authenticated(
                        verified.principal(),
                        null,                     // Must not hold secret.
                        verified.authorities());

        return downstream.contextWrite(
                ReactiveSecurityContextHolder
                        .withAuthentication(authentication));
    }
}
```

`HmacVerifiedCallerV1` in this example will be defined in Section 12.

**Never populate `Authentication` from `X-Client-Id` or `X-Tenant-Id` before the MAC matches.** Only a verified credential record may supply the principal and authorities.

### 11.1. Reactor Context Differs from ThreadLocal

Reactor Context propagates along the **reactive subscription**, not a global map. Do not write:

```java
// WRONG in WebFlux: thread may switch between signals.
SecurityContextHolder.getContext()
        .setAuthentication(tokenFromRequest);
```

Spring Security reactive authorization methods read context via `ReactiveSecurityContextHolder`. For asynchronous service calls, preserve the reactive chain or pass identity explicitly, avoiding mutable static variables for principals.

### 11.2. 401 Differs from 403

- Wrong signature, revoked key, stale timestamp, nonce replay → **401**, **no authenticated principal**.
- Secret store/Redis unavailable → **503/fail closed**, **no context created**.
- Valid HMAC, principal lacks `payments:create` or tenant/merchant scope → **403/404 per authorization policy** after authentication.
- Body exceeds limit → **413**, **neither verifier nor business invoked**.

## 12. Contract for Verified Principal and Reactive HMAC Verifier

Separate components into interfaces and never place the raw HMAC key into `Authentication`.

```java
import java.security.Principal;
import java.util.List;
import java.util.Objects;
import org.springframework.security.core.GrantedAuthority;
import org.springframework.web.server.ServerWebExchange;
import reactor.core.publisher.Mono;

public record HmacVerifiedCallerV1(
        HmacPrincipal principal,
        String keyId,
        List<GrantedAuthority> authorities) {

    public HmacVerifiedCallerV1 {
        Objects.requireNonNull(principal);
        Objects.requireNonNull(keyId);
        Objects.requireNonNull(authorities);
        if (keyId.isBlank()) {
            throw new IllegalArgumentException(
                    "Invalid verified key ID");
        }
        authorities = List.copyOf(authorities);
    }

    public record HmacPrincipal(
            String tenantId,
            String principalId,
            String clientId) implements Principal {

        public HmacPrincipal {
            Objects.requireNonNull(tenantId);
            Objects.requireNonNull(principalId);
            Objects.requireNonNull(clientId);
            if (tenantId.isBlank()
                    || principalId.isBlank()
                    || clientId.isBlank()) {
                throw new IllegalArgumentException(
                        "Invalid HMAC principal");
            }
        }

        @Override public String getName() {
            return tenantId + ":" + principalId;
        }
    }

    @FunctionalInterface
    public interface ReactiveVerifier {
        // Emit VerifiedCaller ONLY after:
        // key owner/state + full MAC + timestamp +
        // atomic nonce reserve.
        Mono<HmacVerifiedCallerV1> verify(
                ServerWebExchange exchange,
                byte[] verifiedRawBodyBytes);
    }
}
```

**Data forbidden from the principal:** raw secret, `SecretKeySpec`, signature, full body, Vault token, or internal secret path.

### 12.1. Proper Scoping in Multi-Tenant Systems

The key catalog must look up credentials by `(tenantId, clientId, environment, purpose, keyId)`. Before the MAC matches, request-supplied tenant/client IDs are merely **untrusted lookup hints**. Only extract principal and authorities from the **verified trusted key record**.

### 12.2. "Reactive Verifier" Does Not Mean Running Sync Work on the Event Loop

`Mono<...>` interfaces can mistakenly wrap blocking code. Secret-store/Redis/JDBC clients must be **non-blocking** or offloaded to an appropriately bounded executor with timeouts and bulkheads. Never call `block()` or `subscribe()` to force a result.

### 12.3. Distinguishing Domain Authentication from Authorization

The verifier returns `HmacVerifiedCallerV1` once it knows who the sender is, but **does not** decide whether that sender may create a payment for `merchantId=m-99`. The authorization layer must check `principal.tenantId`, authorities, and resource ownership afterward.


## 13. Java 17: Canonical Request Parser with Strict Policy

A valid body hash is still **unsafe** if the path, query, or identifier headers are parsed ambiguously. V1 chooses a small endpoint and validates format and cardinality right at the boundary.

```java
import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.security.MessageDigest;
import java.util.Base64;
import java.util.HexFormat;
import java.util.List;
import java.util.Objects;
import org.springframework.http.HttpMethod;
import org.springframework.http.server.reactive.ServerHttpRequest;

public final class ReactiveCanonicalHmacV1 {
    private ReactiveCanonicalHmacV1() {}

    public record SignedFields(
            String tenantId,
            String clientId,
            String keyId,
            String timestamp,
            String nonce,
            String signature) {}

    public static String one(
            ServerHttpRequest request, String name) {

        List<String> values =
                request.getHeaders().get(name);

        if (values == null || values.size() != 1
                || values.get(0) == null
                || values.get(0).isBlank()
                || values.get(0).indexOf('\r') >= 0
                || values.get(0).indexOf('\n') >= 0) {
            throw new ReactiveHmacFailureV1.Rejected();
        }

        return values.get(0);
    }

    public static SignedFields parse(
            ServerHttpRequest request) {

        Objects.requireNonNull(request);

        String tenant = one(request, "X-Tenant-Id");
        String client = one(request, "X-Client-Id");
        String keyId = one(request, "X-Key-Id");
        String timestamp = one(request, "X-Timestamp");
        String nonce = one(request, "X-Nonce");
        String signature = one(request, "X-Signature");

        String rawPath = request.getURI().getRawPath();
        String rawQuery = request.getURI().getRawQuery();

        if (!HttpMethod.POST.equals(request.getMethod())
                || !tenant.matches("tenant-[0-9]{1,12}")
                || !client.matches("[A-Za-z0-9._-]{1,80}")
                || !keyId.matches("[A-Za-z0-9._-]{1,80}")
                || !("/v1/tenants/" + tenant
                        + "/payments").equals(rawPath)
                || rawQuery == null
                || !rawQuery.matches("merchantId=m-[0-9]{1,12}")
                || !"application/json".equals(
                        one(request, "Content-Type"))
                || request.getHeaders()
                        .containsKey("Content-Encoding")
                || !timestamp.matches("0|[1-9][0-9]{0,11}")
                || !nonce.matches("[A-Za-z0-9_-]{22}")) {
            throw new ReactiveHmacFailureV1.Rejected();
        }

        final byte[] decodedNonce;
        try {
            decodedNonce =
                    Base64.getUrlDecoder().decode(nonce);
        } catch (IllegalArgumentException badNonce) {
            throw new ReactiveHmacFailureV1.Rejected();
        }

        if (decodedNonce.length != 16
                || !Base64.getUrlEncoder().withoutPadding()
                        .encodeToString(decodedNonce)
                        .equals(nonce)) {
            throw new ReactiveHmacFailureV1.Rejected();
        }

        return new SignedFields(
                tenant, client, keyId,
                timestamp, nonce, signature);
    }

    public static byte[] canonicalBytes(
            ServerHttpRequest request,
            byte[] rawBody,
            SignedFields signed)
            throws GeneralSecurityException {

        Objects.requireNonNull(rawBody);
        Objects.requireNonNull(signed);

        String bodySha256 = HexFormat.of().formatHex(
                MessageDigest.getInstance("SHA-256")
                        .digest(rawBody));

        String canonical = String.join("\n",
                "HMAC-WEBFLUX-BODY-V1",
                "POST",
                request.getURI().getRawPath(),
                request.getURI().getRawQuery(),
                "content-type:application/json",
                "tenant-id:" + signed.tenantId(),
                "client-id:" + signed.clientId(),
                "key-id:" + signed.keyId(),
                "x-timestamp:" + signed.timestamp(),
                "x-nonce:" + signed.nonce(),
                bodySha256);

        return canonical.getBytes(StandardCharsets.UTF_8);
    }
}
```

**Why is the parser strict?**

- `X-Tenant-Id`, `X-Client-Id`, and `X-Key-Id` are **lookup hints** yet are all signed and must match the trusted key record after verification.
- Path is compared against the tenant ID, preventing a situation where a header says `tenant-42` while routing goes to `tenant-99`.
- V1 raw query allows only `merchantId=m-42` as a single parameter; there is no sorted-query or percent-encoding ambiguity.
- `Content-Encoding` is rejected to prevent client and gateway from disagreeing on compressed body bytes.
- Timestamp is canonical Unix seconds; nonce is **16 raw bytes as unpadded Base64URL**, rejecting non-canonical variants outside the contract.
- `X-Signature` is excluded from the canonical bytes and verified by the full-tag helper in the next section.

### 13.1. Limitation of `getHeaders(name)`

`HttpHeaders` provides a list of values, yet if a reverse proxy already **merged two identically named headers** into one string before reaching WebFlux, the application cannot tell there were originally two fields. You must **reject duplicate/ambiguous signed headers at ingress** and test HTTP/1.1–HTTP/2 translation.

### 13.2. Production Cannot Rely on a Single Query Regex

An API with optional parameters, Unicode, percent-encoding, `+` signs, and duplicate keys requires **versioned canonical query rules**. The demo intentionally accepts only one fixed pattern to avoid introducing undefined normalization rules.

### 13.3. Is `ServerHttpRequest#getURI` Always the Public URI?

Not always. A gateway can rewrite path, host, or scheme. If the public raw request-target is signed while the backend receives an internal rewritten target, HMAC mismatches. Verify before rewrite or use a metadata protocol **protected from Internet callers** to reconstruct the public target.

## 14. Java 17: Full-Tag HMAC, Constant-Time Compare, and Explicit Errors

HMAC-SHA-256 produces 32 raw bytes. This profile requires **padded Standard Base64** of exactly **44 characters**:

```java
import java.security.GeneralSecurityException;
import java.security.MessageDigest;
import java.util.Base64;
import java.util.Objects;
import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;

public final class ReactiveFullHmacV1 {
    private ReactiveFullHmacV1() {}

    public static byte[] compute(
            byte[] ownedRawKey, byte[] canonicalBytes)
            throws GeneralSecurityException {

        Objects.requireNonNull(ownedRawKey);
        Objects.requireNonNull(canonicalBytes);

        if (ownedRawKey.length != 32) {
            // Server provisioning/configuration error,
            // not a normal MAC mismatch.
            throw new IllegalStateException(
                    "Invalid provisioned HMAC key size");
        }

        Mac mac = Mac.getInstance("HmacSHA256");
        mac.init(new SecretKeySpec(ownedRawKey, "HmacSHA256"));
        return mac.doFinal(canonicalBytes);
    }

    public static boolean matches(
            byte[] expected, String base64Signature) {

        if (expected == null || expected.length != 32
                || base64Signature == null
                || !base64Signature.matches(
                        "[A-Za-z0-9+/]{43}=")) {
            return false;
        }

        final byte[] actual;
        try {
            actual = Base64.getDecoder().decode(
                    base64Signature);
        } catch (IllegalArgumentException invalid) {
            return false;
        }

        // Full 32 raw bytes; canonical Base64 round-trip check.
        if (actual.length != 32
                || !Base64.getEncoder().encodeToString(actual)
                        .equals(base64Signature)) {
            return false;
        }

        return MessageDigest.isEqual(expected, actual);
    }
}
```

**Do not** do:

```java
// WRONG: attacker can send an empty or very short tag.
MessageDigest.isEqual(
    java.util.Arrays.copyOf(expectedTag, received.length),
    received);
```

With HMAC authentication, **truncated tags** are supported only if both sides fix a safe length under a separate security-reviewed contract; the client must never dictate how many bytes are compared.

### 14.1. Base64 Secret Differs from Base64 Signature

If a provisioning API delivers the secret in Base64, you must **decode it into raw bytes** before `SecretKeySpec`. Never pass `secretBase64.getBytes(UTF_8)` as the HMAC key.

In this profile:
- Secret: 32 random raw bytes.
- Nonce: 16 random raw bytes, unpadded Base64URL on the wire.
- Signature: 32 raw HMAC tag bytes, **padded** Standard Base64.

### 14.2. Constant-Time Compare Solves Only Part of the Problem

`MessageDigest.isEqual` avoids byte-by-byte comparisons that return `false` on the first mismatch. Yet the overall endpoint still exhibits lookup/cache/HTTP timing differences. Combine uniform public errors, rate limiting, bounded work, and avoid leaking key existence or key-scope policies.

## 15. Domain Ports: Catalog, Key Lifecycle, Secret, and Replay Store

To make a custom `WebFilter` truly non-blocking, the verifier must use **reactive contracts** whose dependency adapters signal errors accurately:

```java
import java.time.Instant;
import java.util.List;
import java.util.Objects;
import org.springframework.security.core.GrantedAuthority;
import reactor.core.publisher.Mono;

public final class ReactiveHmacPortsV1 {
    private ReactiveHmacPortsV1() {}

    public enum KeyState {
        PENDING, CURRENT_SIGNER, VERIFY_ONLY,
        REVOKED
    }

    public record Scope(
            String tenantId, String clientId,
            String environment, String purpose,
            String keyId) {}

    public record KeyRecord(
            Scope scope,
            String principalId,
            String trustedSecretLocator,
            List<GrantedAuthority> authorities,
            KeyState state,
            Instant verifyFrom,
            Instant verifyUntil) {

        public KeyRecord {
            Objects.requireNonNull(scope);
            Objects.requireNonNull(principalId);
            Objects.requireNonNull(trustedSecretLocator);
            Objects.requireNonNull(authorities);
            Objects.requireNonNull(state);
            Objects.requireNonNull(verifyFrom);
            Objects.requireNonNull(verifyUntil);
            authorities = List.copyOf(authorities);
        }

        public boolean canVerifyAt(Instant serverNow) {
            return (state == KeyState.CURRENT_SIGNER
                    || state == KeyState.VERIFY_ONLY)
                && !serverNow.isBefore(verifyFrom)
                && serverNow.isBefore(verifyUntil);
        }
    }

    @FunctionalInterface
    public interface Catalog {
        // Exact tuple. Empty means key absent.
        // Outage MUST be onError, never empty.
        Mono<KeyRecord> find(Scope requested);
    }

    @FunctionalInterface
    public interface SecretStore {
        // Return an OWNED raw 32-byte copy, not a mutable
        // array shared from a global key cache.
        // Failures MUST be onError.
        Mono<byte[]> readOwned(String trustedLocator);
    }

    @FunctionalInterface
    public interface ReplayStore {
        // Atomic insert-if-absent across all verifier nodes.
        // False=duplicate; failure=onError; no local fallback.
        Mono<Boolean> reserveOnce(
                String authenticatedTenant,
                String authenticatedPrincipal,
                String nonce,
                long ttlSeconds);
    }
}
```

**Important:** `Catalog.find` must return `Mono.empty()` **only when the key is absent**, never using empty to mask a timeout. `SecretStore.readOwned` must return an **owned copy**, because the verifier zeros out the copy after computing the HMAC. Never return a mutable `byte[]` shared across concurrent requests in a secret cache and then wipe it.

### 15.1. Why Not Store the Raw Secret in `KeyRecord`?

The key record contains the trusted locator, owner, principal, state/time window, and authorities. Secret material lives in Vault/KMS/secret manager per policy; if a service uses non-exportable HSM keys, the adapter can expose a `compute/verifyMac` primitive and the verifier interface can be adapted accordingly.

**Both server and client share the secret**; if the key is non-exportable on the server, provisioning must specify how the client receives the same secret without violating storage goals.

### 15.2. Never "Work Around" an Outage by Trying Another Secret

If `SecretStore` cannot read the selected key, **never fall back to an older REVOKED key**, try another client's key, or skip MAC verification. The outcome must be **unavailable/fail closed**.

### 15.3. Key Lifecycle Uses the Server Clock

`canVerifyAt(now)` takes the **server clock**, never using the caller-supplied signed timestamp to decide whether a key is eligible. A request signed before the grace deadline that arrives after `verifyUntil` is still rejected under this contract.

## 16. Domain Errors: Rejection vs. Dependency Unavailability

Define two concise exceptions without secrets:

```java
public final class ReactiveHmacFailureV1 {
    private ReactiveHmacFailureV1() {}

    public static final class Rejected
            extends RuntimeException {
        public Rejected() {
            super("HMAC request rejected");
        }
    }

    public static final class Unavailable
            extends RuntimeException {
        public Unavailable() {
            super("HMAC verifier unavailable");
        }

        public Unavailable(Throwable cause) {
            super("HMAC verifier unavailable", cause);
        }
    }
}
```

Meanings:

| Outcome | Meaning | Public HTTP |
| --- | --- | --- |
| `Rejected` | Credential/MAC/timestamp/nonce fails policy | Generic 401 |
| `Unavailable` | Catalog/Vault/KMS/replay store cannot verify | 503, fail closed |
| `BodyTooLargeException` | Body read exceeds 1 MiB | 413 |
| Unexpected `IllegalArgumentException` | Internal bug / contract mismatch | Generic 5xx; never accept |
| Downstream access denied | Authenticated, lacking permission | 403 via Spring Security |
| Downstream business exception | Business error | 4xx/5xx per business contract |

Do not map `Rejected` by catching over **the entire pipeline including `chain.filter`**. Doing so can convert downstream errors into authentication failures; the full example **isolates error mapping to the verification phase**.

## 17. Reactive Verifier: Emit Principal Only After Body HMAC + Nonce

An illustrative implementation running on WebFlux without calling `block()`. Each dependency port must emit `Unavailable` when its backend cannot serve.

```java
import java.security.GeneralSecurityException;
import java.time.Clock;
import java.time.Instant;
import java.util.Arrays;
import java.util.Objects;
import org.springframework.http.server.reactive.ServerHttpRequest;
import org.springframework.web.server.ServerWebExchange;
import reactor.core.publisher.Mono;

public final class ReactiveHmacVerificationServiceV1
        implements HmacVerifiedCallerV1.ReactiveVerifier {

    private static final long MAX_PAST_SECONDS = 300;
    private static final long MAX_FUTURE_SECONDS = 60;
    private static final long NONCE_MARGIN_SECONDS = 60;

    private final ReactiveHmacPortsV1.Catalog catalog;
    private final ReactiveHmacPortsV1.SecretStore secrets;
    private final ReactiveHmacPortsV1.ReplayStore replay;
    private final Clock clock;

    public ReactiveHmacVerificationServiceV1(
            ReactiveHmacPortsV1.Catalog catalog,
            ReactiveHmacPortsV1.SecretStore secrets,
            ReactiveHmacPortsV1.ReplayStore replay,
            Clock clock) {

        this.catalog = Objects.requireNonNull(catalog);
        this.secrets = Objects.requireNonNull(secrets);
        this.replay = Objects.requireNonNull(replay);
        this.clock = Objects.requireNonNull(clock);
    }

    @Override
    public Mono<HmacVerifiedCallerV1> verify(
            ServerWebExchange exchange,
            byte[] rawBodyBytes) {

        return Mono.defer(() -> {
            ServerHttpRequest request = exchange.getRequest();
            var signed = ReactiveCanonicalHmacV1.parse(request);

            final byte[] canonical;
            try {
                canonical =
                    ReactiveCanonicalHmacV1.canonicalBytes(
                        request, rawBodyBytes, signed);
            } catch (GeneralSecurityException cryptoConfigError) {
                // Server provider/configuration failure;
                // do not pretend it is a MAC mismatch.
                return Mono.error(
                    new ReactiveHmacFailureV1.Unavailable(
                        cryptoConfigError));
            }

            var scope = new ReactiveHmacPortsV1.Scope(
                    signed.tenantId(), signed.clientId(),
                    "PRODUCTION", "PAYMENT_REQUEST_AUTH",
                    signed.keyId());

            return catalog.find(scope)
                .switchIfEmpty(Mono.error(
                    new ReactiveHmacFailureV1.Rejected()))
                .flatMap(record -> {
                    // Defense in depth: catalog result MUST match.
                    if (!scope.equals(record.scope())
                            || !record.canVerifyAt(clock.instant())) {
                        return Mono.error(
                            new ReactiveHmacFailureV1.Rejected());
                    }

                    return secrets.readOwned(
                            record.trustedSecretLocator())
                        .switchIfEmpty(Mono.error(
                            new ReactiveHmacFailureV1.Unavailable()))
                        .flatMap(ownedSecret -> verifyWithKey(
                            record, signed, canonical, ownedSecret));
                });
        });
    }

    private Mono<HmacVerifiedCallerV1> verifyWithKey(
            ReactiveHmacPortsV1.KeyRecord key,
            ReactiveCanonicalHmacV1.SignedFields signed,
            byte[] canonical,
            byte[] ownedSecret) {

        // Each request owns its own secret array.
        final byte[] expectedTag;
        try {
            expectedTag = ReactiveFullHmacV1.compute(
                    ownedSecret, canonical);
        } catch (GeneralSecurityException e) {
            return Mono.error(
                    new ReactiveHmacFailureV1.Unavailable(e));
        } finally {
            Arrays.fill(ownedSecret, (byte) 0);
        }

        if (!ReactiveFullHmacV1.matches(
                expectedTag, signed.signature())) {
            return Mono.error(
                    new ReactiveHmacFailureV1.Rejected());
        }

        final long nowSeconds = clock.instant().getEpochSecond();
        final long signedSeconds;
        final long ttl;

        try {
            signedSeconds =
                    Long.parseLong(signed.timestamp());
            long earliest = Math.subtractExact(
                    nowSeconds, MAX_PAST_SECONDS);
            long latest = Math.addExact(
                    nowSeconds, MAX_FUTURE_SECONDS);

            if (signedSeconds < earliest
                    || signedSeconds > latest) {
                return Mono.error(
                    new ReactiveHmacFailureV1.Rejected());
            }

            long expiry = Math.addExact(
                    signedSeconds, MAX_PAST_SECONDS);
            ttl = Math.max(1L, Math.addExact(
                    Math.subtractExact(expiry, nowSeconds),
                    NONCE_MARGIN_SECONDS));
        } catch (NumberFormatException | ArithmeticException invalidTime) {
            return Mono.error(
                new ReactiveHmacFailureV1.Rejected());
        }

        // Recheck closer to the decision point in case
        // secret lookup/crypto took past verifyUntil.
        if (!key.canVerifyAt(clock.instant())) {
            return Mono.error(
                new ReactiveHmacFailureV1.Rejected());
        }

        return replay.reserveOnce(
                key.scope().tenantId(),
                key.principalId(),
                signed.nonce(),
                ttl)
            .switchIfEmpty(Mono.error(
                new ReactiveHmacFailureV1.Unavailable()))
            .flatMap(firstUse -> {
                if (!firstUse) {
                    return Mono.error(
                        new ReactiveHmacFailureV1.Rejected());
                }

                // Replay backend may respond late. Do not
                // accept a key that just expired at finalization.
                if (!key.canVerifyAt(clock.instant())) {
                    return Mono.error(
                        new ReactiveHmacFailureV1.Rejected());
                }

                return Mono.just(new HmacVerifiedCallerV1(
                    new HmacVerifiedCallerV1.HmacPrincipal(
                        key.scope().tenantId(),
                        key.principalId(),
                        key.scope().clientId()),
                    key.scope().keyId(),
                    key.authorities()));
            });
    }
}
```

### 17.1. Non-Blocking Aspects

`Mono.defer` only defers parser/canonical CPU execution until subscription. `Catalog`, `SecretStore`, and `ReplayStore` must provide non-blocking I/O or proper offloading. Never wrap a synchronous JDBC/Vault call in `Mono.just(syncLookup())` and assume it is non-blocking—`syncLookup()` already ran before the `Mono` was created.

If forced to use a blocking library:

```java
// Adapter pattern ONLY for MANDATORY blocking I/O;
// requires boundedElastic quota, timeouts, and backpressure.
Mono.fromCallable(() -> legacySecretStore.read(secretRef))
    .subscribeOn(reactor.core.scheduler.Schedulers.boundedElastic());
```

This is not the default choice for high-load production systems. Prefer reactive drivers/clients whenever possible.

### 17.2. Mapping Dependency Timeouts

Ports must translate Vault/Redis timeouts/errors into `ReactiveHmacFailureV1.Unavailable`, never `Mono.empty()`, so the custom `WebFilter` returns 503 and halts the chain.

### 17.3. Protecting Key Cache Integrity

`SecretStore.readOwned` returns a `byte[]` **owned by the request**. `Arrays.fill` performs a best-effort wipe of **that copy**. If a port returns a shared cache array directly, zeroing it corrupts other concurrent requests; never do that.

### 17.4. Replay Scope

`reserveOnce(tenantId, principalId, nonce, ttl)` uses the **authenticated tenant/principal from the trusted key record**, not pre-MAC headers. If keys A and B belong to the same principal during rotation, the nonce namespace should be shared across them when policy enforces single-use per principal.

## 18. WebFilter Integrating Body HMAC and Reactor SecurityContext

This is the core integration example: **body reading, verification, and downstream execution are composed sequentially**, with no manual `subscribe`. Error mapping wraps **only the stage producing the error**.

```java
import java.nio.charset.StandardCharsets;
import java.util.Arrays;
import java.util.Objects;
import org.springframework.core.io.buffer.DataBuffer;
import org.springframework.http.HttpStatus;
import org.springframework.http.MediaType;
import org.springframework.http.server.reactive.ServerHttpRequest;
import org.springframework.security.authentication.UsernamePasswordAuthenticationToken;
import org.springframework.security.core.Authentication;
import org.springframework.security.core.context.ReactiveSecurityContextHolder;
import org.springframework.web.server.ServerWebExchange;
import org.springframework.web.server.WebFilter;
import org.springframework.web.server.WebFilterChain;
import reactor.core.publisher.Mono;

public final class HmacBodyAuthenticationWebFilterV1
        implements WebFilter {

    private final HmacVerifiedCallerV1.ReactiveVerifier verifier;

    public HmacBodyAuthenticationWebFilterV1(
            HmacVerifiedCallerV1.ReactiveVerifier verifier) {
        this.verifier = Objects.requireNonNull(verifier);
    }

    private enum AuthKind {
        VALID, REJECTED, UNAVAILABLE
    }

    private record AuthDecision(
            AuthKind kind, HmacVerifiedCallerV1 caller) {
        static AuthDecision valid(HmacVerifiedCallerV1 caller) {
            return new AuthDecision(AuthKind.VALID, caller);
        }

        static AuthDecision rejected() {
            return new AuthDecision(AuthKind.REJECTED, null);
        }

        static AuthDecision unavailable() {
            return new AuthDecision(AuthKind.UNAVAILABLE, null);
        }
    }

    private record ReadDecision(
            byte[] body, boolean tooLarge) {
        static ReadDecision ok(byte[] body) {
            return new ReadDecision(body, false);
        }
        static ReadDecision oversized() {
            return new ReadDecision(null, true);
        }
    }

    @Override
    public Mono<Void> filter(
            ServerWebExchange exchange, WebFilterChain chain) {

        // Map ONLY body-reader errors to 413.
        Mono<ReadDecision> readPhase =
            BoundedRawBodyReaderV1.read(exchange.getRequest())
                .map(ReadDecision::ok)
                .onErrorResume(
                    BoundedRawBodyReaderV1.BodyTooLargeException.class,
                    err -> Mono.just(ReadDecision.oversized()));

        return readPhase.flatMap(read -> {
            if (read.tooLarge()) {
                return writeError(exchange,
                        HttpStatus.PAYLOAD_TOO_LARGE,
                        "payload_too_large");
            }

            byte[] rawBody = read.body();

            // Map ONLY verifier errors to 401/503.
            // Do not wrap chain.filter in this onErrorResume.
            Mono<AuthDecision> verificationPhase =
                verifier.verify(exchange, rawBody)
                    .switchIfEmpty(Mono.error(
                        new ReactiveHmacFailureV1.Rejected()))
                    .map(AuthDecision::valid)
                    .onErrorResume(
                        ReactiveHmacFailureV1.Rejected.class,
                        err -> Mono.just(
                            AuthDecision.rejected()))
                    .onErrorResume(
                        ReactiveHmacFailureV1.Unavailable.class,
                        err -> Mono.just(
                            AuthDecision.unavailable()));

            return verificationPhase.flatMap(decision -> {
                if (decision.kind() == AuthKind.REJECTED) {
                    return writeError(exchange,
                            HttpStatus.UNAUTHORIZED,
                            "invalid_hmac_authentication");
                }
                if (decision.kind() == AuthKind.UNAVAILABLE) {
                    return writeError(exchange,
                            HttpStatus.SERVICE_UNAVAILABLE,
                            "authentication_unavailable");
                }

                Authentication auth =
                    UsernamePasswordAuthenticationToken
                        .authenticated(
                            decision.caller().principal(),
                            null,  // Do not hold secret/tag.
                            decision.caller().authorities());

                ServerHttpRequest decorated =
                    new CachedBodyRequestV1(
                        exchange.getRequest(),
                        exchange.getResponse().bufferFactory(),
                        rawBody);

                ServerWebExchange next =
                    exchange.mutate().request(decorated).build();

                return chain.filter(next)
                    .contextWrite(
                        ReactiveSecurityContextHolder
                            .withAuthentication(auth));
            })
            // Clear reader copy on pipeline completion,
            // error, or subscriber cancel; decorator already cloned it.
            .doFinally(signal ->
                Arrays.fill(rawBody, (byte) 0));
        });
    }

    private static Mono<Void> writeError(
            ServerWebExchange exchange,
            HttpStatus status,
            String publicCode) {

        var response = exchange.getResponse();
        if (response.isCommitted()) {
            return Mono.error(new IllegalStateException(
                    "Response already committed"));
        }

        // publicCode passes internal constants only.
        response.setStatusCode(status);
        response.getHeaders().setContentType(
                MediaType.APPLICATION_JSON);
        response.getHeaders().setCacheControl("no-store");

        if (status == HttpStatus.UNAUTHORIZED) {
            // Private HMAC auth scheme of this API, not a universal
            // HTTP HMAC standard across vendors.
            response.getHeaders().set(
                "WWW-Authenticate",
                "HMAC realm=\"payments\"");
        }

        byte[] json = (
                "{\"error\":\"" + publicCode + "\"}")
            .getBytes(StandardCharsets.UTF_8);

        return response.writeWith(Mono.fromSupplier(() ->
            response.bufferFactory().wrap(json)));
    }
}
```

### 18.1. Why Must `verificationPhase` Be Constructed Separately?

Notice:

```java
Mono<AuthDecision> verificationPhase = verifier.verify(...)
    .onErrorResume(ReactiveHmacFailureV1.Rejected.class, ...);

return verificationPhase.flatMap(result ->
    chain.filter(decoratedExchange));
```

`onErrorResume` sits **before** the downstream `flatMap`. It classifies only verifier errors; it **does not swallow exceptions** such as `AccessDeniedException` or business DB errors raised inside `chain.filter`.

If you wrote:

```java
// WRONG: can catch errors thrown by controller/authz.
return verifier.verify(...)
    .flatMap(v -> chain.filter(exchange))
    .onErrorResume(Throwable.class, e -> return401());
```

then a downstream 403/500 could be turned into a "bad HMAC" 401.

### 18.2. Why Not Return `Mono.empty()` When HMAC Fails?

`Mono.empty()` in `WebFilter.filter` signals successful completion; if no response was written and no security policy blocks it, the server may emit an unexpected response. The filter must **write the error and complete**, or propagate an error handled by the framework. Never use empty to mean "allow to continue."

### 18.3. Why Is `doFinally` Applied on the Downstream Mono?

Whether the verifier fails, downstream succeeds, downstream errors, or cancellation occurs, `doFinally` runs. It performs a best-effort zeroing of the `byte[]` created by the body reader. The decorator already cloned the bytes for downstream, so downstream does not depend on the original array cleared when the pipeline terminates.

**Never** interpret `Arrays.fill` as guaranteeing deletion of all copies across Netty buffers, codecs, or heap dumps; other sensitive-data policies are required.

### 18.4. Never Create `SecurityContext` Before the Request Is Verified

`UsernamePasswordAuthenticationToken.authenticated(...)` sits **exclusively in the `AuthKind.VALID` branch**. Only `HmacVerifiedCallerV1` produced by the verifier after MAC/key/timestamp/nonce is placed into the Reactor Context. Never trust caller-declared `X-Roles` or `X-Authenticated-Principal`.

### 18.5. Handling Errors Before Body Reading Finishes

Body overflow returns 413 **before the verifier runs**. Network I/O errors while reading `Flux<DataBuffer>` propagate as infrastructure/request-stream failures without creating authentication or business side effects. The system may map them to 400/499-like internal metrics at ingress per contract, but never treat them as a valid MAC.

## 19. `SecurityWebFilterChain`: Placing the Filter in the Right Position

Reactive Spring Security configuration for HMAC endpoints, Java 17:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.annotation.Order;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.web.server.ServerHttpSecurity;
import org.springframework.security.web.server.SecurityWebFilterChain;
import org.springframework.security.config.web.server.SecurityWebFiltersOrder;
import org.springframework.security.web.server.context.NoOpServerSecurityContextRepository;
import org.springframework.security.web.server.util.matcher.PathPatternParserServerWebExchangeMatcher;

@Configuration
public class ReactiveHmacSecurityConfigV1 {

    @Bean
    @Order(1)
    SecurityWebFilterChain hmacApi(
            ServerHttpSecurity http,
            HmacVerifiedCallerV1.ReactiveVerifier verifier) {

        var hmacFilter =
            new HmacBodyAuthenticationWebFilterV1(verifier);

        return http
            .securityMatcher(
                new PathPatternParserServerWebExchangeMatcher(
                    "/v1/**"))
            .securityContextRepository(
                NoOpServerSecurityContextRepository.getInstance())
            .csrf(ServerHttpSecurity.CsrfSpec::disable)
            .httpBasic(ServerHttpSecurity.HttpBasicSpec::disable)
            .formLogin(ServerHttpSecurity.FormLoginSpec::disable)
            .exceptionHandling(errors -> errors
                .authenticationEntryPoint(
                    (exchange, error) ->
                        ReactiveErrorHandlerV1.unauthorized(exchange))
                .accessDeniedHandler(
                    (exchange, error) ->
                        ReactiveErrorHandlerV1.forbidden(exchange)))
            .authorizeExchange(authorize -> authorize
                .pathMatchers(
                    HttpMethod.POST,
                    "/v1/tenants/*/payments")
                    .hasAuthority("payments:create")
                .anyExchange().authenticated())
            .addFilterAt(
                hmacFilter, SecurityWebFiltersOrder.AUTHENTICATION)
            .build();
    }
}
```

This code references `ReactiveErrorHandlerV1` for errors produced by the Spring authorization layer; defined in Section 20.

### 19.1. Why Use `SecurityWebFiltersOrder.AUTHENTICATION`?

The HMAC filter must run **before authorization** so the Reactor Context holds the verified principal when authorization evaluates permissions. Placing it outside the Spring Security chain or after authorization can make authentication invisible or let handlers run before MAC verification.

When an application also uses Bearer, OAuth2, or cookie/session auth, design **route matchers and mechanism selection** explicitly; never let an HMAC-required route be accepted by another accidentally enabled mechanism.

### 19.2. Why Use `NoOpServerSecurityContextRepository`?

Per-request HMAC does not restore authentication from a prior request's `WebSession`. Each attempt must carry a fresh timestamp/nonce/signature. `NoOpServerSecurityContextRepository` prevents persisting context for subsequent requests.

Yet the system **still needs a stateful replay store**, such as Redis atomic insert-if-absent, so a nonce cannot be reused across pods/regions. "Stateless API" does not mean skipping anti-replay.

### 19.3. Do Not Register the Filter Twice

Do not simultaneously annotate `HmacBodyAuthenticationWebFilterV1` with `@Component`—causing Spring Boot to add it to the global `WebFilter` chain—and register it via `addFilterAt` inside `SecurityWebFilterChain`. Double execution can cause:

- The body to be read twice.
- The nonce to be reserved on the first pass and treated as a replay on the second.
- Reactor Context or response handling to run out of order.

Here the filter is instantiated with `new` and registered only inside the dedicated HMAC chain.

### 19.4. Security Matcher Does Not Protect Every Route

`securityMatcher("/v1/**")` is the boundary chosen for this example. Endpoints like `/v2/payments`, `/admin/rotate-key`, actuator, and WebSocket routes need their own security policies; never assume they are automatically protected by this chain.


## 20. Reactive Error Handler: 401 Differs from 403

In WebFlux, `ServerHttpSecurity.exceptionHandling(...)` lets you configure a reactive authentication entry point and access denied handler. A custom HMAC filter must also emit explicit responses when signatures fail or dependencies are unavailable.

```java
import java.nio.charset.StandardCharsets;
import org.springframework.http.HttpStatus;
import org.springframework.http.MediaType;
import org.springframework.web.server.ServerWebExchange;
import reactor.core.publisher.Mono;

public final class ReactiveErrorHandlerV1 {
    private ReactiveErrorHandlerV1() {}

    public static Mono<Void> unauthorized(
            ServerWebExchange exchange) {
        return write(exchange, HttpStatus.UNAUTHORIZED,
                "invalid_hmac_authentication");
    }

    public static Mono<Void> forbidden(
            ServerWebExchange exchange) {
        return write(exchange, HttpStatus.FORBIDDEN,
                "access_denied");
    }

    private static Mono<Void> write(
            ServerWebExchange exchange,
            HttpStatus status,
            String publicCode) {

        var response = exchange.getResponse();
        if (response.isCommitted()) {
            // Do not attempt a second response write after commit.
            return Mono.error(new IllegalStateException(
                    "Response already committed"));
        }

        response.setStatusCode(status);
        response.getHeaders().setContentType(
                MediaType.APPLICATION_JSON);
        response.getHeaders().setCacheControl("no-store");

        if (status == HttpStatus.UNAUTHORIZED) {
            // Private scheme of the illustrative API.
            response.getHeaders().set(
                "WWW-Authenticate", "HMAC realm=\"payments\"");
        }

        byte[] json = (
            "{\"error\":\"" + publicCode + "\"}")
            .getBytes(StandardCharsets.UTF_8);

        return response.writeWith(Mono.fromSupplier(() ->
            response.bufferFactory().wrap(json)));
    }
}
```

**`HMAC realm="payments"` in the example is a private scheme**, not a universal HMAC authentication standard across APIs. Real protocols should publish an appropriate HTTP challenge that clients know how to handle.

| Case | Authenticated Principal Present? | Outcome per Profile |
| --- | --- | --- |
| Missing signature, bad MAC | No | 401 |
| Unknown key ID, revoked/expired key | No | Generic public 401 |
| Stale timestamp, reused nonce | No | 401 |
| Body exceeds limit | No | 413 |
| Catalog/Vault/Redis timeout | No | 503, fail closed |
| Valid HMAC but lacks `payments:create` | Yes | 403 |
| Valid HMAC but wrong merchant/tenant permission | Yes | 403/404 per authz policy |
| Business error in handler | Possibly present | Business 4xx/5xx, never misreport as bad HMAC |
| Gateway rate limit before authentication | No | 429 |
| Client closes connection before response | No reliable response | Cancel/I/O error, no fake success |

### 20.1. Why Not Catch Downstream Errors as 401?

In `HmacBodyAuthenticationWebFilterV1`, `onErrorResume(Rejected.class, ...)` applies only to `verifier.verify(...)`, before calling `chain.filter(...)`. A downstream `AccessDeniedException` or database exception **is not an HMAC authentication failure**.

### 20.2. Never Send Exception Details to Callers

Do not include `exception.getMessage()`, Vault secret paths, key ID existence, full expected HMAC, or server stack traces in public responses. Record safe internal error categories in telemetry instead.

### 20.3. Response Already Committed

If a handler has already streamed a `200 OK` body and then fails, you cannot change the already-sent response to `401`. Therefore, **reading and verifying the entire body before the handler** is a security boundary, not just coding style.

## 21. Controller Receiving the Verified Raw Body via Decorator

Once the filter authenticates and passes `ServerHttpRequestDecorator`, the WebFlux codec can re-read the body to decode JSON for the controller.

```java
import org.springframework.http.ResponseEntity;
import org.springframework.security.core.annotation.AuthenticationPrincipal;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;
import reactor.core.publisher.Mono;

@RestController
@RequestMapping("/v1/tenants/{tenantId}")
public final class ReactivePaymentControllerV1 {

    private final PaymentService service;

    public ReactivePaymentControllerV1(PaymentService service) {
        this.service = service;
    }

    public record PaymentInput(
            String orderId, long amountMinor, String currency) {}

    public interface PaymentService {
        Mono<String> create(
                String tenantId,
                String principalId,
                String merchantId,
                PaymentInput input);
    }

    @PostMapping("/payments")
    public Mono<ResponseEntity<String>> create(
            @AuthenticationPrincipal
            HmacVerifiedCallerV1.HmacPrincipal principal,
            @RequestParam String merchantId,
            @RequestBody Mono<PaymentInput> input) {

        return input.flatMap(body ->
            service.create(
                principal.tenantId(),
                principal.principalId(),
                merchantId,
                body))
            .map(ResponseEntity::ok);
    }
}
```

**Important:** `@AuthenticationPrincipal` retrieves the principal from the **Reactor SecurityContext** populated by the HMAC filter after MAC/freshness/replay checks. Never take a self-declared `tenantId` from the path/header as resource authorization, though it may serve as a routing hint.

### 21.1. Authority Does Not Replace Resource-Level Authorization

`hasAuthority("payments:create")` only checks the permission type. The service or authorization manager must still verify that the principal is authorized to operate on `merchantId=m-42` inside `tenant-42`. A valid HMAC does not grant access to all merchants.

### 21.2. Never Re-Verify the Nonce in the Controller

If the filter already reserved the nonce, the controller must not call the same verifier to "double-check"; the second pass will be treated as a replay. In a model where a gateway verifies HMAC and the backend receives a protected assertion, establish a clear trust protocol and never consume the nonce in both places.

### 21.3. Never Mutate the Body After Verification

Downstream must process only the **verified bytes**. If subsequent middleware rewrites the body or decodes gzip outside the signed contract, business semantics may differ from what HMAC protected.

## 22. Memory, Backpressure, and Concurrency Budget

`DataBufferUtils.join(body, 1_048_576)` is a **per-request cap**, and does not by itself prevent resource exhaustion under many concurrent requests.

```text
Peak memory per request:
  joined DataBuffer up to ~1 MiB
  + rawBody byte[] up to ~1 MiB
  + decorator copy up to ~1 MiB
  + downstream buffer copy up to ~1 MiB
  + codec JSON allocations
  + runtime/I/O overhead
```

With 1,000 in-flight requests, total memory can grow very large even if each body is only 1 MiB. Buffer allocations may also come from Netty direct memory, not just heap.

### 22.1. Coordinated Limit Layers

- Gateway/WAF HTTP body and header limits.
- Server connection quotas, read deadlines, and HTTP/2 stream concurrency.
- HMAC body cap in `DataBufferUtils.join(..., maxByteCount)`.
- WebFlux codec `maxInMemorySize` for `@RequestBody` where applicable.
- KMS/Vault/Redis concurrency limits, timeouts, and circuit breakers.
- Memory/GC/direct-memory metrics and rejected-request telemetry.
- Quotas per tenant/client post-authentication and per network identity pre-authentication.

### 22.2. A Single Oversized Chunk Still Incurs Transient Overhead

If a client sends a large `DataBuffer` exceeding the cap, Netty/the server may have already allocated that chunk before `join` emits `DataBufferLimitException`. Hence 413 in a `WebFilter` does not replace ingress hard limits.

### 22.3. Backpressure Does Not Replace Quotas

Reactive backpressure regulates demand, yet an unbounded `collectList()` can still accumulate enormous byte counts. A safe pipeline requires a **hard total-byte bound** plus overflow/cancellation tests.

### 22.4. Blocking I/O Increases In-Flight Memory

If the HMAC verifier calls synchronous JDBC/Vault on the event loop, requests wait longer while holding body arrays. Prefer reactive drivers; if offloading sync work, use a bounded scheduler, timeouts, and bulkheads, and measure throughput.

## 23. Cancellation, Timeouts, and Lifecycle Cleanup

A reactive request can be **cancelled** at any time:

- Client disconnects while Netty is still emitting the body.
- Gateway times out while the filter waits on the secret manager.
- Nonce store has not responded yet and the caller disconnects.
- Downstream client disconnects as the handler begins sending the response.

### 23.1. Cancellation During Join

`DataBufferUtils.join` has semantics to release accumulated buffers on error/cancel. Once `joined` is emitted, code calls `DataBufferUtils.release(joined)` in `finally` after copying.

Never hold `DataBuffer` instances in a `List` outside the publisher without a cleanup path; never retain views of pooled bytes after the buffer is released.

### 23.2. Cancellation After Obtaining `byte[]`

`HmacBodyAuthenticationWebFilterV1` uses `doFinally` for best-effort zeroing of the reader's body copy on complete/error/cancel. The decorator already cloned the array; never claim `Arrays.fill` wipes every copy in codecs, heap, or Netty.

### 23.3. Do Not Unconditionally Roll Back Nonce Reservations

If Redis atomically reserved nonce N1 and the client disconnects, do not delete N1 just so the caller can resend the exact same HTTP request; that can reopen a replay window. The client retries with a **new timestamp, nonce N2, and new HMAC**, while keeping the business `Idempotency-Key` for the same intent.

### 23.4. Scope Timeouts Properly

`Mono.timeout(...)` on the Vault/Redis stage can be mapped by the adapter to `Unavailable` → 503. Never wrap `chain.filter` in a catch-all that turns a business timeout into an HMAC failure.

Verify cancellation of non-blocking clients, avoid unbounded retries, and never emit an authenticated principal without proof.

### 23.5. Client Cancellation Does Not Roll Back a Business Commit

A request that authenticated and committed a transaction can lose its response over the network. Retries wanting to avoid double payments need an idempotency ledger; `SecurityContext` and the nonce store do not provide exactly-once business semantics.

## 24. Large Uploads: Why Not `join` Gigabytes?

For large file uploads, the 1 MiB cached body profile in this lesson is inappropriate. HMAC over a **whole-body digest** requires **reading the entire body before allowing business side effects**.

```mermaid
flowchart TD
    A[Flux<DataBuffer> large upload] --> B[Quota/stream into protected temporary storage]
    B --> C[Incremental SHA-256 in byte order]
    C --> D[Finish reading and compute expected HMAC]
    D --> E{MAC/key/timestamp/nonce pass?}
    E -- No --> F[Delete temp object, reject]
    E -- Yes --> G[Authorization]
    G --> H[Consume verified temporary body]
    H --> I[Cleanup/audit]
```

### 24.1. Requirements When Spooling

- Temporary storage has encryption at rest, per-request/tenant quotas, retention limits, and cleanup on cancel/crash.
- Digest calls `update(chunk bytes)` in **exact order**; never parse/serialize JSON before hashing.
- Never allow downstream to consume data before the entire body is verified.
- Never let the request supply a trusted temporary storage path.
- If resume is needed, build a dedicated chunk/part protocol with hash chains, truncation/order checks, and idempotency.
- Use async file/object-store I/O or properly offloaded blocking I/O.

### 24.2. "Verify While Streaming" Can Be Insecure

If the business handler creates a payment on receiving the first chunk and the whole-body signature fails at the last chunk, returning 401 **does not undo** the payment. Never treat a trailing HMAC as retroactive.

If a use case demands processing before an upload completes, design an **authenticated per-chunk protocol and commit barrier** instead of copying the bounded-join solution to a different problem.

### 24.3. Incremental Hashing Does Not Solve Downstream Body Delivery

`MessageDigest.update(...)` avoids buffering the whole body solely to compute SHA-256, yet the controller still needs the body to process it. You must spool and replay or change the application contract to pass a verified object reference.

## 25. JUnit 5 + StepVerifier: Reading Chunks, Empty Body, and Size Boundaries

`BoundedRawBodyReaderV1` can be tested with `MockServerHttpRequest` and `reactor-test` without opening an HTTP port:

```java
import static org.junit.jupiter.api.Assertions.*;
import java.nio.charset.StandardCharsets;
import org.junit.jupiter.api.Test;
import org.springframework.core.io.buffer.DataBufferFactory;
import org.springframework.core.io.buffer.DefaultDataBufferFactory;
import org.springframework.mock.http.server.reactive.MockServerHttpRequest;
import reactor.core.publisher.Flux;
import reactor.test.StepVerifier;

class BoundedRawBodyReaderV1Test {

    private static final DataBufferFactory FACTORY =
            new DefaultDataBufferFactory();

    @Test
    void readsMultipleChunksInOrder() {
        var req = MockServerHttpRequest.post("/test")
            .body(Flux.just(
                FACTORY.wrap("hel".getBytes(
                    StandardCharsets.UTF_8)),
                FACTORY.wrap("lo".getBytes(
                    StandardCharsets.UTF_8))));

        StepVerifier.create(
                BoundedRawBodyReaderV1.read(req, 8))
            .assertNext(bytes -> assertArrayEquals(
                "hello".getBytes(StandardCharsets.UTF_8),
                bytes))
            .verifyComplete();
    }

    @Test
    void emptyFluxMeansEmptyBodyNotNull() {
        var req = MockServerHttpRequest
                .post("/test").build();

        StepVerifier.create(
                BoundedRawBodyReaderV1.read(req, 8))
            .assertNext(bytes -> assertEquals(0, bytes.length))
            .verifyComplete();
    }

    @Test
    void exactlyAtLimitPasses() {
        var req = MockServerHttpRequest.post("/test")
                .body("12345678");

        StepVerifier.create(
                BoundedRawBodyReaderV1.read(req, 8))
            .assertNext(bytes -> assertEquals(8, bytes.length))
            .verifyComplete();
    }

    @Test
    void oneByteOverLimitRejects() {
        var req = MockServerHttpRequest.post("/test")
                .body("123456789");

        StepVerifier.create(
                BoundedRawBodyReaderV1.read(req, 8))
            .expectError(
                BoundedRawBodyReaderV1.BodyTooLargeException.class)
            .verify();
    }
}
```

### 25.1. Non-Pooled Unit Tests Do Not Prove Netty Pooled Cleanup

`DefaultDataBufferFactory` suffices for checking bytes and caps, but does not prove reference-counted pooled buffers are released. In integration tests, use `NettyDataBufferFactory` or `PooledDataBuffer` to verify refcounts and cleanup during:

- Normal success.
- `join` exceeding the bound.
- Client cancel mid-stream.
- Verifier rejection after reading the body.
- Downstream codec error or cancellation.

### 25.2. Add Tests Splitting Chunks at UTF-8 Boundaries

Split bytes of a multi-byte Unicode character across multiple `DataBuffer` chunks. The hash must depend on **concatenated raw bytes in exact order**; never decode each chunk into a `String` and concatenate text (which can corrupt multi-byte characters).

### 25.3. Content-Length and Chunked Transfer

Test a 1 MiB+1 body with no `Content-Length`, and a forged `Content-Length` smaller than the actual payload. Ingress must block framing ambiguity, while the body reader still bounds total received bytes.

## 26. JUnit 5: Verifying Cached Decorator Emits Exact Verified Bytes

`ServerHttpRequestDecorator` must replay bytes from the cache, without trying to subscribe to the already-consumed `source.getBody()`.

```java
import static org.junit.jupiter.api.Assertions.*;
import java.nio.charset.StandardCharsets;
import java.util.Arrays;
import org.junit.jupiter.api.Test;
import org.springframework.core.io.buffer.DataBufferUtils;
import org.springframework.core.io.buffer.DefaultDataBufferFactory;
import org.springframework.mock.http.server.reactive.MockServerHttpRequest;
import reactor.core.publisher.Mono;
import reactor.test.StepVerifier;

class CachedBodyRequestV1Test {

    static Mono<byte[]> read(CachedBodyRequestV1 request) {
        return DataBufferUtils.join(request.getBody())
            .map(joined -> {
                try {
                    byte[] bytes =
                        new byte[joined.readableByteCount()];
                    joined.read(bytes);
                    return bytes;
                } finally {
                    DataBufferUtils.release(joined);
                }
            });
    }

    @Test
    void replaysExactBodyTwice() {
        byte[] verified =
            "verified-body".getBytes(StandardCharsets.UTF_8);

        var source = MockServerHttpRequest
            .post("/test").body("not-the-verified-source");

        var decorated = new CachedBodyRequestV1(
            source, new DefaultDataBufferFactory(), verified);

        StepVerifier.create(read(decorated))
            .assertNext(bytes ->
                assertArrayEquals(verified, bytes))
            .verifyComplete();

        StepVerifier.create(read(decorated))
            .assertNext(bytes ->
                assertArrayEquals(verified, bytes))
            .verifyComplete();
    }

    @Test
    void changingSourceArrayCannotAlterCachedCopy() {
        byte[] original =
            "safe".getBytes(StandardCharsets.UTF_8);

        var decorated = new CachedBodyRequestV1(
            MockServerHttpRequest.post("/test").build(),
            new DefaultDataBufferFactory(),
            original);

        Arrays.fill(original, (byte) 0);

        StepVerifier.create(read(decorated))
            .assertNext(bytes -> assertEquals(
                "safe", new String(
                    bytes, StandardCharsets.UTF_8)))
            .verifyComplete();
    }
}
```

**Limitation:** this is a byte-replay unit test and does not prove real WebFlux codecs/controllers or proxy transformations. `WebTestClient`/integration tests are required to confirm downstream reads the **exact verified body**.


## 27. JUnit 5: Verifying 5 Golden HMAC Vectors with Java Crypto API

The following test suite is independent of `WebFilter`. It takes raw JSON body bytes, computes SHA-256 and HMAC-SHA-256 per Section 6's profile, and checks them against the precomputed results in Section 7.

```java
import static org.junit.jupiter.api.Assertions.*;
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.util.Base64;
import java.util.HexFormat;
import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;
import org.junit.jupiter.api.Test;

class ReactiveBodyHmacGoldenV1Test {

    static byte[] body(long amountMinor, boolean withSpace) {
        String separator = withSpace ? ", " : ",";
        String json = "{\"orderId\":\"O-42\""
            + separator
            + "\"amountMinor\":" + amountMinor
            + ",\"currency\":\"VND\"}";
        return json.getBytes(StandardCharsets.UTF_8);
    }

    static byte[] canonical(
            String tenantId, byte[] rawBody)
            throws Exception {

        String sha256 = HexFormat.of().formatHex(
            MessageDigest.getInstance("SHA-256")
                .digest(rawBody));

        String message = String.join("\n",
            "HMAC-WEBFLUX-BODY-V1",
            "POST",
            "/v1/tenants/" + tenantId + "/payments",
            "merchantId=m-42",
            "content-type:application/json",
            "tenant-id:" + tenantId,
            "client-id:client-api",
            "key-id:k-2026-11",
            "x-timestamp:1795856400",
            "x-nonce:AAAAAAAAAAAAAAAAAAAAAA",
            sha256);

        return message.getBytes(StandardCharsets.UTF_8);
    }

    static String sign(
            String tenantId, byte[] rawBody)
            throws Exception {

        byte[] key = HexFormat.of().parseHex(
            "00112233445566778899aabbccddeeff"
          + "00112233445566778899aabbccddeeff");

        Mac mac = Mac.getInstance("HmacSHA256");
        mac.init(new SecretKeySpec(key, "HmacSHA256"));

        byte[] tag = mac.doFinal(
            canonical(tenantId, rawBody));

        return Base64.getEncoder().encodeToString(tag);
    }

    @Test
    void originalGoldenFixture() throws Exception {
        byte[] raw = body(250000L, false);
        assertEquals(56, raw.length);
        assertEquals(279, canonical("tenant-42", raw).length);

        assertEquals(
            "eaeb86c57439a64c80d023bc882535c45ebfcabb7617add8d2a628637faab41a",
            HexFormat.of().formatHex(
                MessageDigest.getInstance("SHA-256")
                    .digest(raw)));

        assertEquals(
            "ZUrco9XqR3MpsGm0CS0LGJMzXIKbnPdFNR1bPp9gznQ=",
            sign("tenant-42", raw));
    }

    @Test
    void amountTamperingChangesTag() throws Exception {
        assertEquals(
            "w4AgH0X/ohjeka7weGGflBEod7tlbCXHM9EfC1+KWgQ=",
            sign("tenant-42", body(250001L, false)));
    }

    @Test
    void whitespaceOnlyChangesTag() throws Exception {
        byte[] raw = body(250000L, true);
        assertEquals(57, raw.length);
        assertEquals(
            "8P5EMsW8fYiUsh9A3j5xL0DwaFXr8MGCOis8nLjSW74=",
            sign("tenant-42", raw));
    }

    @Test
    void emptyBodyHasKnownTag() throws Exception {
        assertEquals(
            "SrS5WNQvoRpHjbQ/Rw7k6uWOcKdfaeI0gR/vkVo4gy4=",
            sign("tenant-42", new byte[0]));
    }

    @Test
    void changingTenantChangesSignedBytes()
            throws Exception {
        assertEquals(
            "Tyvg7nWcZntBb4FRSb0u5fXKN307BcRj9Hk0sXu+vg4=",
            sign("tenant-99", body(250000L, false)));
    }
}
```

**Limitation:** this is a deterministic cryptographic test. It does not prove the nonce store is atomic, the key is `CURRENT_SIGNER`, the timestamp is fresh, or the principal is authorized for the merchant. Those require separate domain/integration tests.

### 27.1. Never Use Fixture Timestamps for Live APIs

`1795856400` and nonce `AAAAAAAAAAAAAAAAAAAAAA` are fixed for byte-for-byte comparison. Freshness tests can inject an appropriate `Clock.fixed(...)`; production always uses a valid timestamp and random nonce per attempt.

## 28. JUnit 5 + StepVerifier: WebFilter Never Runs Downstream Before Verification

`WebFilter` tests focus on verifying **reactive ordering, Reactor Context, and downstream body bytes**. The fake verifier in this test is an intentional stub and **does not replace golden HMAC and integration tests with the real verifier**.

```java
import static org.junit.jupiter.api.Assertions.*;
import java.nio.charset.StandardCharsets;
import java.util.List;
import java.util.concurrent.atomic.AtomicBoolean;
import java.util.concurrent.atomic.AtomicReference;
import org.junit.jupiter.api.Test;
import org.springframework.core.io.buffer.DataBufferUtils;
import org.springframework.http.HttpStatus;
import org.springframework.mock.http.server.reactive.MockServerHttpRequest;
import org.springframework.mock.web.server.MockServerWebExchange;
import org.springframework.security.access.AccessDeniedException;
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import org.springframework.security.core.context.ReactiveSecurityContextHolder;
import org.springframework.web.server.WebFilterChain;
import reactor.core.publisher.Mono;
import reactor.test.StepVerifier;

class HmacBodyAuthenticationWebFilterV1Test {

    static HmacVerifiedCallerV1 trustedTestCaller() {
        return new HmacVerifiedCallerV1(
            new HmacVerifiedCallerV1.HmacPrincipal(
                "tenant-42", "svc-payments-42", "client-api"),
            "k-2026-11",
            List.of(new SimpleGrantedAuthority(
                "payments:create")));
    }

    static MockServerWebExchange request(String body) {
        return MockServerWebExchange.from(
            MockServerHttpRequest.post(
                "/v1/tenants/tenant-42/payments?merchantId=m-42")
                .body(body));
    }

    @Test
    void downstreamSeesVerifiedPrincipalAndExactBody() {
        String json = "{\"orderId\":\"O-42\"}";
        var exchange = request(json);

        var filter = new HmacBodyAuthenticationWebFilterV1(
            (ex, body) -> Mono.just(trustedTestCaller()));

        AtomicBoolean reached = new AtomicBoolean();
        AtomicReference<byte[]> seenBody =
            new AtomicReference<>();

        WebFilterChain downstream = ex ->
            ReactiveSecurityContextHolder.getContext()
                .switchIfEmpty(Mono.error(
                    new AssertionError("Missing reactive context")))
                .doOnNext(ctx -> {
                    reached.set(true);
                    var auth = ctx.getAuthentication();
                    assertNotNull(auth);
                    assertTrue(auth.isAuthenticated());
                    assertEquals(
                        "tenant-42:svc-payments-42",
                        auth.getName());
                    assertNull(auth.getCredentials());
                })
                .then(DataBufferUtils.join(
                    ex.getRequest().getBody())
                    .doOnNext(buffer -> {
                        try {
                            byte[] bytes = new byte[
                                buffer.readableByteCount()];
                            buffer.read(bytes);
                            seenBody.set(bytes);
                        } finally {
                            DataBufferUtils.release(buffer);
                        }
                    })
                    .then());

        StepVerifier.create(filter.filter(
            exchange, downstream))
            .verifyComplete();

        assertTrue(reached.get());
        assertArrayEquals(
            json.getBytes(StandardCharsets.UTF_8),
            seenBody.get());
    }

    @Test
    void rejectedHmacReturns401WithoutDownstream() {
        var exchange = request("{}");
        var filter = new HmacBodyAuthenticationWebFilterV1(
            (ex, body) -> Mono.error(
                new ReactiveHmacFailureV1.Rejected()));

        StepVerifier.create(filter.filter(
            exchange,
            ex -> Mono.error(new AssertionError(
                "Invalid request reached downstream"))))
            .verifyComplete();

        assertEquals(
            HttpStatus.UNAUTHORIZED,
            exchange.getResponse().getStatusCode());
    }

    @Test
    void verifierUnavailableReturns503FailClosed() {
        var exchange = request("{}");
        var filter = new HmacBodyAuthenticationWebFilterV1(
            (ex, body) -> Mono.error(
                new ReactiveHmacFailureV1.Unavailable()));

        StepVerifier.create(filter.filter(
            exchange,
            ex -> Mono.error(new AssertionError(
                "Backend outage must not run business"))))
            .verifyComplete();

        assertEquals(
            HttpStatus.SERVICE_UNAVAILABLE,
            exchange.getResponse().getStatusCode());
    }

    @Test
    void downstreamAccessDeniedIsNotMappedTo401() {
        var filter = new HmacBodyAuthenticationWebFilterV1(
            (ex, body) -> Mono.just(trustedTestCaller()));

        StepVerifier.create(filter.filter(
            request("{}"),
            ex -> Mono.error(new AccessDeniedException(
                "downstream denies"))))
            .expectError(AccessDeniedException.class)
            .verify();

        // Standalone filter test lacks WebFlux
        // ExceptionTranslationWebFilter; real integration chain
        // translates denial into 403.
    }
}
```

### 28.1. Asserting the Exact Body Is Essential Proof

A test asserting only 2xx is insufficient. Downstream must observe the **exact bytes** the verifier received; otherwise the body signature could protect different data from what business logic executes.

### 28.2. Testing Context Isolation Across Requests

Run request A with fake success followed by request B with fake rejection; B must never inherit A's principal. `ReactiveSecurityContextHolder` propagates via **subscriber context**, not a custom global variable or `ThreadLocal`.

### 28.3. Testing `Mono.empty()` from Verifier

`HmacBodyAuthenticationWebFilterV1` converts `Mono.empty()` into `Rejected`. Write a test confirming no downstream call and status 401. If the service unexpectedly returns empty, the filter must never "fall through" to a permissive default branch.

## 29. WebTestClient: Testing the Full Security Chain and Gateway Behavior

A `WebFilter` unit test does not prove `SecurityWebFilterChain` is wired properly, authorization runs correctly, or HTTP headers/bodies traverse Reactor Netty without normalization.

WebFlux typically uses **`WebTestClient`** to test:

- Booting the Spring test application context with `@SpringBootTest` and `@AutoConfigureWebTestClient`; or
- Binding `WebTestClient` to the `ApplicationContext` and applying appropriate Spring Security test configurers.

Skeleton:

```java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.autoconfigure.web.reactive.AutoConfigureWebTestClient;
import org.springframework.http.MediaType;
import org.springframework.test.web.reactive.server.WebTestClient;

@SpringBootTest
@AutoConfigureWebTestClient
class ReactiveHmacApiWebTestClientIT {

    @Autowired WebTestClient client;

    @Test
    void unsignedPaymentIsUnauthorized() {
        client.post()
            .uri("/v1/tenants/tenant-42/payments?merchantId=m-42")
            .contentType(MediaType.APPLICATION_JSON)
            .bodyValue("{}")
            .exchange()
            .expectStatus().isUnauthorized();
    }

    // Testing the real verifier requires:
    // - Public key fixtures per Section 7.
    // - Clock.fixed for timestamp freshness.
    // - Dedicated test catalog/secret source/replay store.
    // - Signed headers and signature computed over raw body.
    // - Assertion that business side effects do not run on rejection.
}
```

**This is a skeleton to guide integration setup**, and does not claim those beans/controllers/test dependencies already exist in the current project. STEP 4 only authors documentation; Gradle/Content QA is not run in the Worker workflow.

### 29.1. Required WebTestClient Test Suite

| Input | HMAC/Authentication | Expected |
| --- | --- | --- |
| Missing signature | Reject | 401, handler does not run |
| Wrong MAC | Reject | 401 |
| Body amount altered after signing | Reject | 401 |
| JSON body differing only in whitespace | Reject if keeping old signature | 401 |
| Full valid MAC + fresh nonce | Verified | Handler runs after authorization |
| Valid HMAC, missing `payments:create` | Verified | 403 |
| Valid HMAC, different merchant tenant | Verified | 403/404 |
| Empty body + valid signature | HMAC may be valid | Codec/business may return 400 if JSON required |
| Body at size limit | Per policy | May proceed to verification |
| Body 1 byte over limit | Not verified | 413 |
| Unknown/revoked key | Reject | Generic 401 |
| Redis/Vault unavailable | Cannot verify | 503 fail closed |
| Reused nonce | Reject | 401, no side effects |
| Two regions with same nonce | Only one succeeds | Atomic replay |
| Gateway rewrites public URI | Mismatch or trusted metadata flow | No silent bypass |
| Duplicate signed headers | Reject at ingress | 400/401 per contract |
| Authenticated principal wrong tenant | Reject/deny | No cross-tenant data access |

### 29.2. Is `@WithMockUser` Sufficient to Prove HMAC?

No. `@WithMockUser` or Spring Security test context helpers can pre-populate a principal to test authorization, but **do not** exercise the MAC verifier against real signed HTTP bytes. Keep **two separate test groups**:

1. Authentication integration: send signed requests through `WebFilter`/verifier/catalog/nonce.
2. Authorization integration: pre-authenticated principal (can use test helpers), testing resource policies.

### 29.3. HTTP/1.1 vs. HTTP/2

Test requests through a real ingress with HTTP/1.1 and HTTP/2, paying attention to:

- Lowercase header names in HTTP/2 (values remain case-sensitive per contract).
- Duplicate signed headers and header merging.
- Raw percent-encoding of query/path.
- Body split across multiple chunks/frames.
- Missing `Content-Length`, `Transfer-Encoding: chunked`.
- CDN/WAF/gateway decompression or JSON normalization.

### 29.4. Never Invoke the Verifier Twice Across Two Layers

If the API Gateway already performed HMAC verification and reserved the nonce, the backend must not re-verify and reserve **the same nonce** a second time and treat it as a replay. Use a protected internal assertion with backend trust rules or pick a single verification boundary.

## 30. QA Matrix: Correctness of Reactive Body and HMAC

### 30.1. Unit Tests for Bytes, Parsing, and Crypto

| ID | Scenario | Check Required |
| --- | --- | --- |
| U01 | `Flux.empty()` | Body `byte[0]`, SHA-256 of empty |
| U02 | Single chunk containing full body | Exact raw bytes |
| U03 | Arbitrary multiple chunks | Bytes concatenated in order |
| U04 | Split across multi-byte UTF-8 bytes | Hash unchanged |
| U05 | Body at exact max | Accepted by body reader |
| U06 | Body max+1 | `BodyTooLargeException` |
| U07 | Chunked body without `Content-Length` | Total-byte cap still enforced |
| U08 | Forged small `Content-Length` | Bound enforced on actual bytes |
| U09 | Joined buffer normal completion | Released per ownership |
| U10 | Buffer error/cancel | No pooled buffer leak |
| U11 | Decorator first read | Exact verified bytes |
| U12 | Decorator second read | Fresh buffer, fresh reader index |
| U13 | Mutating input `byte[]` after decorator constructor | Cached copy unchanged |
| U14 | JSON body differing only in whitespace | Different SHA/HMAC |
| U15 | Body amount tampered | MAC mismatch |
| U16 | Empty body vs. `{}` | Different body hashes |
| U17 | Golden fixture original | Tag `ZUrco9...` matches |
| U18 | Golden fixture amount+1 | Tag `w4Ag...` matches |
| U19 | Golden fixture whitespace | Tag `8P5...` matches |
| U20 | Golden fixture empty | Tag `SrS5...` matches |
| U21 | Golden fixture tenant-changed | Tag `Tyvg...` matches |
| U22 | Truncated Base64 tag | Rejected, no prefix comparison |
| U23 | Noncanonical Base64 tag | Rejected |
| U24 | Noncanonical Base64URL nonce | Rejected |
| U25 | Timestamp overflow/outside window | Rejected |
| U26 | Signed key ID altered | Canonical/MAC changes |
| U27 | Signed tenant ID/path mismatch | Rejected |
| U28 | Duplicate signed header | Rejected at ingress/adapter |
| U29 | `Content-Encoding` with any value | Rejected per V1 |
| U30 | Unexpected internal exception | Fail closed, not authenticated |

### 30.2. WebFlux Integration/Security Tests

| ID | Scenario | Check Required |
| --- | --- | --- |
| I01 | Valid signed request | Handler gets exact body; correct principal |
| I02 | Missing signature | 401, handler does not run |
| I03 | Revoked key with mathematically valid MAC | 401 |
| I04 | Verify-only key within grace window | Verifiable per policy |
| I05 | Key past `verifyUntil` | Rejected per server clock |
| I06 | Vault/KMS outage | 503, no bypass |
| I07 | Redis replay outage | 503, no bypass |
| I08 | Nonce N1 used twice | Only first request accepted |
| I09 | Nonce N1 concurrent across two pods | Atomic reserve passes only one |
| I10 | Nonce N1 across HMAC key rotation A→B same principal | Replay rejected per policy |
| I11 | Valid HMAC missing `payments:create` | 403 |
| I12 | Valid HMAC with wrong merchant ownership | 403/404 |
| I13 | Same client/key ID text across tenants | Secret resolver does not cross tenants |
| I14 | Gateway rewrites signed public URI | Rejected or trusted metadata path |
| I15 | HTTP/2 lowercase headers | Canonical headers intact |
| I16 | Duplicate signature headers | Rejected |
| I17 | Gzip `Content-Encoding` / decompression | Rejected per V1 profile |
| I18 | Body size max+1 | 413 before verifier |
| I19 | Client disconnect mid-body | Cancel/release, no side effects |
| I20 | Client disconnect after nonce reserve | Retry with fresh nonce policy |
| I21 | Downstream business 500 | Not mapped to HMAC 401 |
| I22 | Reactive Context across operators | Principal neither lost nor leaked |
| I23 | Request A verified then request B missing MAC | B returns 401, no auth reuse |
| I24 | `WebFilter` registered twice | Test detects double nonce reserve |
| I25 | New WebFlux route outside HMAC matcher | Coverage test catches missing auth |
| I26 | Memory pressure with many 1 MiB bodies | Backpressure/quotas/GC within SLO |
| I27 | Response already committed then downstream fails | No fake 401 sent |
| I28 | Verified body altered between filter and codec | Test detects byte mismatch |
| I29 | Payment retry A→B with stable `Idempotency-Key` | No double commit |
| I30 | HTTP auth gateway and backend both reserve nonce | Test detects double consumption |

### 30.3. Fault Injection Across the Reactive Lifecycle

```text
F1. Cancel before the first chunk.
F2. Cancel after join has accumulated several pooled buffers.
F3. Final chunk pushes body from MAX to MAX+1.
F4. Content-Length is valid but Flux emits more bytes.
F5. DataBuffer source emits onError during join.
F6. Catalog.find loses connection.
F7. SecretStore.readOwned times out after catalog lookup.
F8. ReplayStore.reserveOnce times out, write outcome unknown.
F9. Nonce reserve succeeds, then client disconnects.
F10. Verifier unexpectedly returns Mono.empty().
F11. Verifier throws an unexpected runtime exception.
F12. WebFilter verifies successfully, then downstream denies access.
F13. Downstream Mono.error after body read.
F14. Gateway rewrites path/header/body between client and verifier.
F15. Two tenants share identical clientId/keyId strings.
F16. Key A is revoked while one region cache still sees VERIFY_ONLY.
F17. HMAC filter accidentally registered twice.
F18. Very large upload with no ingress cap.
F19. Response committed, then late business error occurs.
F20. Async job holds old principal after permissions are revoked.
```

For every case, inspect **release/cancellation behavior, whether an authenticated principal is created, response contract, business side effects, tenant isolation, and non-leaking telemetry**.

## 31. Operating WebFlux HMAC When 401, 413, or 503 Spikes

### 31.1. When 401 Spikes

1. Inspect route, region, canonical version, and client/key identifier **in access-controlled audit logs**.
2. Distinguish internal reasons: `BAD_MAC`, `UNKNOWN_KEY`, `REVOKED`, `STALE_TIMESTAMP`, `NONCE_REPLAY`.
3. Check whether client and server agree on **method, raw path/query, signed headers, and raw body bytes**.
4. Specifically inspect gateway compression, decompression, path rewriting, and `Content-Type` normalization.
5. Compare golden vectors in a test environment (never ask partners to send production raw secrets via support tickets).
6. Check key rotation grace periods, timestamp skew, and whether clients retry with fresh nonces.
7. Check Reactor Context chain, filter ordering, and duplicate `WebFilter` registrations.

### 31.2. When 413 Spikes

1. Verify whether the max-body policy suits traffic.
2. Measure request body sizes, concurrency, heap/direct memory, and pooled buffers.
3. Determine if oversized uploads need a **streaming/spooling protocol** instead of raising max indefinitely.
4. Inspect ingress caps, `Content-Length`/chunked behavior, and read timeouts.
5. Test the exact MAX/MAX+1 boundary; ensure verifier and business logic **do not run** on 413.

### 31.3. When 503 Spikes

1. Check secret manager/KMS, key catalog, and replay store health and latency.
2. Measure HTTP client connection pools, bounded concurrency, event-loop blocking, and backpressure.
3. Stay **fail closed**: never fall back to revoked secrets, never bypass nonces.
4. Apply backoff, bounded retries, and per-dependency circuit breakers/bulkheads.
5. After recovery, verify nonce-store consistency and revocation propagation.

### 31.4. Valuable Metrics

```text
hmac_body_bytes_received_bucket
hmac_body_limit_rejected_total
hmac_body_read_duration_seconds
hmac_auth_rejected_total{reason="bad_mac"}
hmac_auth_backend_unavailable_total{backend="replay_store"}
hmac_nonce_replay_total
hmac_key_revocation_propagation_seconds
webflux_event_loop_blocked_duration
reactor_netty_pooled_memory_used
http_request_inflight_count
payment_idempotency_hit_total
```

Metric names are **illustrative** and depend on your observability stack. Never put raw secrets, HMAC tags, nonces, or full request payloads into logs/metrics. Avoid high-cardinality labels keyed on raw `clientId`/`keyId` when counts are large.

### 31.5. Code Review Checklist

- [ ] Source body `Flux<DataBuffer>` is consumed **only once** prior to verification.
- [ ] Body reader enforces a **total-byte bound**; no unbounded `collectList()`.
- [ ] `DataBufferUtils.join` handles cancellation/errors; joined buffer is released after copying.
- [ ] Empty body becomes `byte[0]`, not null or a special-case hash.
- [ ] Cached request decorator emits a **fresh DataBuffer** for every downstream subscription.
- [ ] HMAC signs the exact raw body bytes; JSON is not parsed/re-serialized outside the contract.
- [ ] Path/query/headers/`Content-Encoding` follow a versioned canonical contract, accounting for gateway transformations.
- [ ] Ingress rejects duplicate signed headers and framing ambiguities.
- [ ] Full 32-byte HMAC-SHA-256 tag + canonical Base64, compared via `MessageDigest.isEqual`.
- [ ] Key lookup is scoped by tenant/client/environment/purpose/keyId; checks current/verify-only/revoked states.
- [ ] Timestamp and nonce are signed; replay reservation is atomic and fails closed on store outage.
- [ ] `Mono.empty()` from the verifier is rejected, never treated as authentication success.
- [ ] No `block()` or manual `subscribe()` in `WebFilter`.
- [ ] 401/413/503 mapping wraps only the **verify/body stage**, never catching downstream 403/500 by mistake.
- [ ] `ReactiveSecurityContextHolder.withAuthentication` is applied only after a verified result.
- [ ] Servlet `ThreadLocal` is not used to pass principals across reactive operators.
- [ ] `NoOpServerSecurityContextRepository` is configured when the API enforces sessionless per-request HMAC.
- [ ] `WebFilter` is registered **only once**, at `SecurityWebFiltersOrder.AUTHENTICATION`.
- [ ] Business handler receives only the **verified** body; no side effects occur before authentication.
- [ ] 401 challenge/error bodies never disclose secrets or key existence.
- [ ] Both body size and in-flight request count have quotas and telemetry.
- [ ] Cancellation, pooled buffers, and Netty direct memory are tested separately.
- [ ] `WebTestClient` tests cover 401/403/413/503, body tampering, replays, tenant isolation, and gateway rewrites.
- [ ] Retries after timeout use a new nonce/signature while preserving the business `Idempotency-Key` for the same intent.

## 32. Hands-On Exercise: HMAC for a Reactive Payment API

You are building an HMAC-signed Spring WebFlux API for `POST /v1/tenants/tenant-42/payments?merchantId=m-42`. The body is `Flux<DataBuffer>`, the gateway uses HTTP/2, Secret Manager holds per-client keys, and Redis handles atomic nonce reservation. Clients submit payments with JSON bodies and occasionally retry after timeouts.

**Questions:**

1. Why can't the body in WebFlux be assumed to be a pre-available `byte[]`?
2. Why can't the filter and controller independently subscribe to the source body like a collection?
3. Can `DataBuffer` be pooled/ref-counted? Why does that matter?
4. What problem does `DataBufferUtils.join(body, maxByteCount)` solve?
5. Why is checking each chunk size ≤ 1 MiB insufficient?
6. Who is responsible for releasing the joined `DataBuffer` after copying?
7. What happens when the upstream body source is cancelled mid-stream?
8. What SHA-256 should a `Flux.empty()` body produce?
9. Why shouldn't you parse JSON and re-serialize it if the contract signs raw bytes?
10. If just one space is added to JSON, is the old HMAC signature still valid?
11. If amount increases from 250000→250001 while keeping the old MAC, what status is expected?
12. Why is `ServerHttpRequestDecorator` needed after the filter consumes the body?
13. What bug does `Flux.defer` inside `getBody()` prevent?
14. Why shouldn't a previously read/released `DataBuffer` instance be reused?
15. When should you choose spool-to-disk/object storage over in-memory join?
16. Why is "streaming straight into business logic while verifying HMAC at the end of the body" dangerous?
17. Why is `Content-Length` insufficient as a DoS defense?
18. How should gzip `Content-Encoding` be handled in profile V1?
19. Why shouldn't `block()` be called on the Netty event loop?
20. If the Vault client only offers a blocking API, what is the minimal mitigation?
21. How does `ReactiveSecurityContextHolder` differ from Servlet `SecurityContextHolder`?
22. Why must `Authentication` be created only after timestamp and nonce checks?
23. Should `Mono.empty()` from the verifier allow the request through?
24. How does a nonce store returning `false` differ from a timeout?
25. If requests A and B share the same authenticated principal and reuse the same nonce across key rotation, how does a per-principal replay policy handle it?
26. Valid HMAC but principal lacks `payments:create` returns which status code?
27. Valid HMAC and valid role, but merchant belongs to a different tenant—which layer denies it?
28. When a gateway rewrites the public path before backend verification, what agreement is required?
29. Why is `X-Authenticated-Principal` from the Internet not a trusted identity?
30. When a client retries after a network timeout, which business field should stay the same to prevent double charging?
31. Does `@WithMockUser` prove the HMAC filter reads the body and verifies real signatures?
32. Name the three most important tests for verifying pooled buffer cleanup and body integrity.

### Suggested Answers

1. It is an asynchronous publisher of chunks, not a whole array.
2. The reactive body source may only be readable once; verification and byte replay must be composed.
3. Yes; failing to release leaks direct memory.
4. Bounded total-byte joining and managing cleanup of upstream chunks.
5. The sum of many small chunks can still exceed the limit.
6. The code receiving the joined buffer, releasing it in `finally` after copying.
7. The `join` operator must clean up accumulated buffers; no authenticated business side effects may occur.
8. Empty SHA-256 = `e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855`.
9. JSON bytes can change even when representing the same object.
10. No; raw-body SHA-256 differs, so the tag differs.
11. Generic 401 if the old signature is kept.
12. Downstream needs a fresh publisher emitting the exact verified bytes.
13. Creates a new buffer at subscription time without reusing a spent reader index.
14. The reader index has advanced or pooled memory may already be released.
15. When bodies are large or concurrency makes heap caching unsuitable.
16. Side effects may occur before the final MAC arrives and cannot be undone.
17. The header can be absent/forged; actual byte bounds and ingress limits are required.
18. Profile V1 rejects it; if supported, transformation/encoding must be explicitly signed/verified.
19. Blocking the event loop stalls many requests.
20. Offload with bounds/timeouts, though a non-blocking driver is preferable.
21. Reactor Context follows the subscriber chain vs. `ThreadLocal`.
22. No principal may be created for replayed or stale requests.
23. No; fail closed.
24. `false` = known duplicate; timeout = unknown, fail closed / 503.
25. Reject reuse if nonces are single-use across key versions for the same principal.
26. 403.
27. Resource-level authorization.
28. Verify before rewrite or use protected canonical public target metadata.
29. Callers can spoof it; gateway stripping and a protected assertion are required.
30. Keep the `Idempotency-Key` for the same business intent; use a fresh nonce/timestamp/signature.
31. No; it merely supplies a pre-built test principal—real signed HTTP requests must be used.
32. Normal-completion release, max-overflow/cancellation release, and byte-for-byte intact verified body delivered downstream.

## 33. Summary

**Reactive request body** in Spring WebFlux is a `Flux<DataBuffer>` that may span multiple chunks and pooled memory, not a `byte[]` that can be arbitrarily re-read. To authenticate HMAC over a body, the application must **consume the source once**, cap total bytes, compute SHA-256 over the **exact raw body bytes**, and allow downstream to process data only after full HMAC, key lifecycle, timestamp, and nonce checks pass.

For small bodies, `DataBufferUtils.join(..., maxByteCount)` paired with `DataBufferUtils.release(joined)` and `ServerHttpRequestDecorator` replaying cached bytes is an easily verifiable illustrative approach. For large uploads, you need **streaming digests + protected spool/storage + a verify-before-business barrier**, rather than endlessly raising the in-memory limit.

Spring Security WebFlux places the verified principal into **`ReactiveSecurityContextHolder` (Reactor Context)**, not Servlet `ThreadLocal`. Errors for **401 bad credentials, 413 over-limit, and 503 verifier unavailable** must halt before the controller; **403 authorization denied** is a subsequent layer after valid HMAC. Avoid `block()`, manual `subscribe()`, and catch-all error handlers that swallow downstream exceptions.

Production readiness must be demonstrated through **golden raw-byte/HMAC vectors, pooled-buffer release/cancellation tests, body-replay tests, WebTestClient security integration, key rotation/revocation, gateway rewrites, tenant isolation, Redis atomic nonces, and business idempotency tests**. What needs protection is not just a valid signature, but **the exact bytes that business logic actually processes**.
