# Request Body Backpressure in Spring WebFlux for HMAC Authentication

## 1. Problem Statement: Verifying HMAC Before Processing the Body

In the `SECURITY_AUTHENTICATION_HMAC_REQUEST_AUTHENTICATION` module, an HTTP client generates an HMAC signature from a shared secret and a **canonical request**. The signing contract may bind the method, URI, headers, key ID, timestamp, nonce, and a digest of the request body. The server must verify the signature, protect against replay via timestamps/nonces, check credential state during key rotation, and only then allow business logic to proceed. In **Spring WebFlux**, the request body is not an ordinary `InputStream` as in Spring MVC, but is typically represented as a stream:

~~~java
Flux<DataBuffer> body = exchange.getRequest().getBody();
~~~

This is a **reactive** stream featuring demand-based data flow (*demand/backpressure*). However, a protocol-valid HTTP body can still be gigabytes in size. If an HMAC filter collects every `DataBuffer` into RAM, the system can run out of memory **even when upstream respects backpressure**.

The lesson **Request Body Backpressure** in the **Spring WebFlux integration** chapter focuses on answering four questions:

1. **When** must the body be read to verify HMAC, and why must it be preserved for the handler to read next?
2. What does **backpressure** solve, versus what do byte limits, timeouts, and concurrency limits solve?
3. How do you manage the lifecycle of `DataBuffer`—including buffers backed by pooled memory—on success, error, cancellation, or client disconnect?
4. How do you test the pipeline from WebFlux `WebFilter`, `ReactiveAuthenticationManager`, and `SecurityWebFilterChain` through to the controller and gateway?

The goal is to understand and design **a non-blocking, resource-bounded HMAC authentication flow that triggers no side effects before proving request integrity**.

## 2. Distinguishing Backpressure, Buffering, and Request Body Limits

### What Is Backpressure?

In Reactive Streams, a subscriber signals how many elements it wants to receive via `request(n)`. A compliant publisher emits no more elements than requested. In WebFlux on Reactor Netty, this coordinates production and consumption speeds alongside the corresponding I/O flow controls.

However, **one `DataBuffer` element does not mean one byte**. Two requests may both emit 10 elements yet differ hugely in total bytes. An operator requesting elements sequentially can also **accumulate all received data**.

### Three Distinct Limits

| Mechanism | What It Controls | What It Does **Not** Guarantee by Itself |
| --- | --- | --- |
| Backpressure | Element demand rate over time | Bounding **total bytes** of a request |
| Per-request body limit | Never buffering bodies past `maxBodyBytes` | Bounding concurrent large requests |
| Concurrency, rate, and timeout limits | Total requests/heap/connections consumed simultaneously | Correctness of canonical HMAC or replay protection |

For example: 1,000 concurrent requests, each buffering up to **1 MiB**, can already hold nearly **1 GiB** of raw body in RAM, before counting copies, objects, Netty direct memory, and overhead. Therefore, setting `maxBodyBytes = 1 MiB` alone is insufficient without limiting concurrent requests.

**Conclusion:** backpressure regulates stream flow, while **byte caps, concurrency caps, read deadlines, and error policies** establish concrete resource boundaries for authentication.

## 3. HMAC Authentication Flow in WebFlux

A design may use a `WebFilter` inside `SecurityWebFilterChain`, or an `AuthenticationWebFilter` with a matching `ServerAuthenticationConverter`. Components must sit at proper boundaries:

~~~mermaid
flowchart TD
    C["Client sends HMAC request"] --> G["Gateway / Reactor Netty"]
    G --> F["WebFlux SecurityWebFilterChain"]
    F --> L["Parse signed headers and limit input"]
    L --> B["Read DataBuffer with max bytes + timeout"]
    B --> D["Digest raw body bytes + canonical request"]
    D --> A["ReactiveAuthenticationManager / HMAC verifier"]
    A --> K{"Credential, HMAC, timestamp, nonce valid?"}
    K -->|No| E["401 / 413 / 503 by cause"]
    K -->|Yes| R["Attach Authentication to Reactor Context"]
    R --> W["Replayable body for downstream"]
    W --> P["Tenant/action/resource authorization"]
    P -->|Denied| X["403 or resource-hiding policy"]
    P -->|Allowed| H["WebFlux handler / controller"]
~~~

Mandatory rules:

- Treat the **principal/client** as authenticated only after verifying the signature with the right secret along with credential, timestamp, and nonce conditions.
- The body fed to `SHA-256` must be the **exact bytes specified in the signing contract**, not JSON that was deserialized and re-serialized.
- Once the body has been read for verification, the controller/codec must still receive that exact body rather than receiving `Flux.empty()` from an exhausted stream.
- Only after authentication should a trusted `Authentication` be placed into **Reactor Context**; never use Servlet `ThreadLocal` in WebFlux.
- Valid HMAC must still pass **authorization**: whether the principal is permitted to invoke that specific action, tenant, and resource.

## 4. What Is a DataBuffer and Why Can It Leak Memory?

`DataBuffer` is an abstraction over a byte memory region. In practice, `DataBuffer` instances may use heap memory or **pooled/direct buffers** managed by Netty. For pooled buffers, holding onto references without proper release can cause **memory leaks** outside the Java heap.

Three dangerous situations:

- **Collecting without releasing:** code reads a `DataBuffer` into a byte array and skips `DataBufferUtils.release(buffer)` where required, especially on error paths.
- **Releasing too early:** passing a `DataBuffer` downstream and releasing it before the consumer reads it, resulting in reading invalid/freed data.
- **Releasing twice:** the same buffer is released by both an intermediate operator and `DataBufferUtils.join`/the consumer that already owns it.

In Reactor, `onNext`, `onError`, `onComplete`, and `cancel` all govern data lifecycles. A request cancelled mid-flight may bypass the "happy path" a developer expected.

### DataBuffer Ownership

| Situation | Who Is Responsible? |
| --- | --- |
| `DataBufferUtils.join(...)` succeeds | Caller must **release the joined buffer** after use |
| `DataBufferUtils.join` cancels/errors/exceeds limit | Operator manages and releases accumulated buffers per contract |
| Manually storing `DataBuffer`s in a `List` | Your code manages ownership, including release on error/cancel |
| Creating a `DataBuffer` via `bufferFactory.wrap(bytes)` and passing to HTTP response/handler | Ownership transfers to the consuming pipeline; do not release prematurely before consumer |
| Operator discards a `DataBuffer` element | Check discard behavior and attach appropriate cleanup per operator |

Because managing pooled buffers directly is error-prone, for **small bodies requiring verification before the controller**, an easy-to-control strategy is: **bounded join → copy to `byte[]` → release joined buffer once → create fresh `DataBuffer` for replay**.

## 5. Common Mistake: Unbounded Body Joining

**Unsafe** example:

~~~java
Mono<DataBuffer> allBody =
    DataBufferUtils.join(exchange.getRequest().getBody());
~~~

That overload **imposes no total-byte limit**. Even with backpressure, the operator can accumulate the entire request in memory before producing a result.

Another unsafe variant:

~~~java
Mono<List<DataBuffer>> allChunks =
    exchange.getRequest().getBody().collectList();
~~~

`collectList()` guarantees no byte limit; if pooled `DataBuffer`s are held without proper release on error/cancel, it also risks memory leaks.

Likewise, never use unbounded `onBackpressureBuffer()` or unconditional `cache()` on `Flux<DataBuffer>` to "let the controller read again." These operators can hold buffers across multiple subscribers, accumulate memory, or retain pooled memory after the request finishes.

**Minimum safeguard:** use the `DataBufferUtils.join(Publisher, maxByteCount)` overload with a positive byte limit, alongside ingress/gateway limits and caps on concurrent HMAC requests.

## 6. Bounded Body Reading and Safe Release

Java 17, Spring WebFlux on Reactor example extracting the whole body **when the body is small enough to hold in RAM**:

~~~java
import org.reactivestreams.Publisher;
import org.springframework.core.io.buffer.DataBuffer;
import org.springframework.core.io.buffer.DataBufferUtils;
import reactor.core.publisher.Mono;

public final class BoundedBodyCapture {
    private BoundedBodyCapture() {}

    public static Mono<byte[]> read(
            Publisher<? extends DataBuffer> body,
            int maxBodyBytes) {

        if (maxBodyBytes <= 0) {
            throw new IllegalArgumentException(
                "maxBodyBytes must be positive");
        }

        return Mono.defer(() ->
            DataBufferUtils.join(body, maxBodyBytes)
                .map(joined -> {
                    try {
                        byte[] bytes =
                            new byte[joined.readableByteCount()];
                        joined.read(bytes);
                        return bytes;
                    } finally {
                        // Release joined buffer even if read/copy fails.
                        DataBufferUtils.release(joined);
                    }
                })
                // Requests without a body still have deterministic signing input:
                // SHA-256 of an empty byte array.
                .defaultIfEmpty(new byte[0])
        );
    }
}
~~~

Key points to understand:

1. `DataBufferUtils.join(body, maxBodyBytes)` accumulates up to the byte limit; exceeding it emits `DataBufferLimitException` and manages accumulated buffers.
2. Code copies bytes from the joined buffer into `byte[]` once and **releases the joined buffer in `finally`**.
3. `Mono.defer` ensures subscribing to read data happens when the subscriber subscribes, not eagerly during chain assembly.
4. `Mono.empty()` from an empty body turns into `byte[0]` so bodyless GETs or empty-body POSTs have a deterministic hash.
5. Use this helper for **single consumption of the request body source**. It does not make the original publisher re-readable.
6. The limit applies to data arriving at `ServerHttpRequest.getBody()`. If a proxy decompresses/compresses or mutates payloads, define **which bytes are signed** and enforce limits before/after transformation as appropriate.

### What Happens When the Limit Is Exceeded?

If a body exceeds `maxBodyBytes`, `DataBufferLimitException` must be mapped to **413 Content Too Large** or the equivalent error policy. Never:

- Drop excess bytes and verify the digest of a **truncated body**;
- Automatically raise the limit based on a client-supplied `Content-Length`;
- Fall back to verifying only headers without signing the body;
- Invoke the controller when the body has not been verified.

Additional limits should be set at ingress/Netty, read timeouts, and concurrency budgets. `maxInMemorySize` on WebFlux codecs helps during body decoding, **not replacing** the byte cap in a custom HMAC filter reading raw `Flux<DataBuffer>`.

## 7. Replaying the Body to the Controller After Valid HMAC

In WebFlux, `ServerHttpRequestDecorator` can return **a new publisher** emitting the captured bytes. This lets downstream handlers/codecs read the body the filter already consumed.

~~~java
import org.springframework.core.io.buffer.DataBuffer;
import org.springframework.http.server.reactive.ServerHttpRequest;
import org.springframework.http.server.reactive.ServerHttpRequestDecorator;
import org.springframework.core.io.buffer.DataBufferFactory;
import reactor.core.publisher.Flux;

final class HmacReplayableRequest extends ServerHttpRequestDecorator {
    private final byte[] originalBody;
    private final DataBufferFactory bufferFactory;

    HmacReplayableRequest(
            ServerHttpRequest request,
            byte[] originalBody,
            DataBufferFactory bufferFactory) {
        super(request);
        this.originalBody = originalBody.clone();
        this.bufferFactory = bufferFactory;
    }

    @Override
    public Flux<DataBuffer> getBody() {
        // Create a separate DataBuffer on EACH subscription;
        // never hand the same pooled buffer to two subscribers.
        return Flux.defer(() ->
            Flux.just(bufferFactory.wrap(originalBody.clone()))
        );
    }
}
~~~

This wrapper targets requests that have been **fully buffered within bounds**. In a standard pipeline, only the downstream handler/codec subscribes to `getBody()`. Giving each subscription its own copy prevents one consumer from mutating memory another consumer is reading, at the cost of **memory overhead**; bound the body and avoid unnecessary subscriptions.

When building the request decorator, you can use `exchange.getResponse().bufferFactory()` as the `DataBufferFactory` of the active runtime. Emitting the buffer in `Flux` transfers ownership to the WebFlux consumer; **do not release it immediately after `Flux.just`**, or the buffer will become invalid when the codec reads it.

For an empty body, the publisher emits a zero-length `DataBuffer`; if a component expects `Flux.empty()` instead, ensure empty-body handling remains consistent. Never reuse a single cached `DataBuffer` across requests or across subscriptions.

### Why Not Call `getBody()` Twice on the Original Request?

The original request's `getBody()` makes no promise of re-readability. If the filter subscribes once and the controller subscribes again, the controller may observe an empty body, an I/O error, or adapter-dependent behavior. **Replay from the captured byte copy**, never by re-subscribing to the raw request.

## 8. Authentication Placement and Reactor Context in WebFlux

Spring Security reactive provides `SecurityWebFilterChain`, `AuthenticationWebFilter`, `ReactiveAuthenticationManager`, and `ReactiveSecurityContextHolder`. Never use Servlet-style thread-local `SecurityContextHolder` to pass principals through a reactive pipeline, because execution can switch threads.

Simplified custom `WebFilter` architectural example:

~~~java
import org.springframework.core.io.buffer.DataBufferLimitException;
import org.springframework.http.HttpStatus;
import org.springframework.http.server.reactive.ServerHttpRequest;
import org.springframework.security.core.Authentication;
import org.springframework.security.core.AuthenticationException;
import org.springframework.security.core.context.ReactiveSecurityContextHolder;
import org.springframework.web.server.ServerWebExchange;
import org.springframework.web.server.WebFilter;
import org.springframework.web.server.WebFilterChain;
import reactor.core.publisher.Mono;

record CaptureOutcome(
    byte[] body,
    boolean tooLarge
) {}

record AuthDecision(
    Authentication authentication,
    HttpStatus failureStatus
) {
    static AuthDecision accepted(Authentication value) {
        return new AuthDecision(value, null);
    }
    static AuthDecision rejected(HttpStatus status) {
        return new AuthDecision(null, status);
    }
}

interface ReactiveHmacVerifier {
    // Non-blocking registry/secret lookup, build canonical request
    // from HTTP data and raw body, verify HMAC + timestamp/nonce.
    Mono<Authentication> authenticate(
        ServerWebExchange exchange, byte[] rawBody);
}

interface SafeErrorResponder {
    // Controlled JSON response without leaking keys/secrets.
    Mono<Void> reject(ServerWebExchange exchange, HttpStatus status);
}

public final class HmacBodyWebFilter implements WebFilter {
    private static final int MAX_BODY_BYTES = 1024 * 1024;

    private final ReactiveHmacVerifier verifier;
    private final SafeErrorResponder responder;

    public HmacBodyWebFilter(
            ReactiveHmacVerifier verifier,
            SafeErrorResponder responder) {
        this.verifier = verifier;
        this.responder = responder;
    }

    @Override
    public Mono<Void> filter(
            ServerWebExchange exchange, WebFilterChain chain) {

        return BoundedBodyCapture
            .read(exchange.getRequest().getBody(), MAX_BODY_BYTES)
            .map(bytes -> new CaptureOutcome(bytes, false))
            .onErrorResume(DataBufferLimitException.class,
                error -> Mono.just(new CaptureOutcome(null, true)))
            .flatMap(captured -> {
                if (captured.tooLarge()) {
                    return responder.reject(
                        exchange, HttpStatus.PAYLOAD_TOO_LARGE);
                }
                byte[] rawBody = captured.body();
                ServerHttpRequest replay =
                    new HmacReplayableRequest(
                        exchange.getRequest(),
                        rawBody,
                        exchange.getResponse().bufferFactory());

                ServerWebExchange mutated =
                    exchange.mutate().request(replay).build();

                // Handle errors ONLY of the authentication step here;
                // never mis-catch controller exceptions as 401.
                Mono<AuthDecision> decision =
                    verifier.authenticate(mutated, rawBody)
                        .map(AuthDecision::accepted)
                        .onErrorResume(AuthenticationException.class,
                            error -> Mono.just(AuthDecision.rejected(
                                HttpStatus.UNAUTHORIZED)));

                return decision.flatMap(result -> {
                    if (result.failureStatus() != null) {
                        return responder.reject(
                            exchange, result.failureStatus());
                    }

                    Authentication auth = result.authentication();
                    if (auth == null || !auth.isAuthenticated()) {
                        return responder.reject(
                            exchange, HttpStatus.UNAUTHORIZED);
                    }

                    // Context must sit on the reactive subscription.
                    return chain.filter(mutated)
                        .contextWrite(
                            ReactiveSecurityContextHolder
                                .withAuthentication(auth));
                });
            });
    }
}
~~~

**This code is an architectural skeleton with applicability constraints**, not a complete production configuration: you must still scope which routes the filter authenticates, construct canonical URI/headers, guard against writing after response commit, and classify auxiliary dependency failures. Registry/secret-manager/replay-store errors **must never turn into 2xx**; a distinct auxiliary exception type can be mapped to 503 by the verifier/responder per policy. In this pattern, `DataBufferLimitException` becomes `CaptureOutcome` inside the capture stage before `chain.filter`, so downstream handler errors are never confused with an HMAC oversized-body error. Other publisher errors must fail closed, never treated as an empty body.

**Example limitation:** `rawBody` remains in memory until the processing branch drops references. Under high concurrency or slow downstream processing, memory footprint can be substantial even if each request is under 1 MiB. The filter does not support large bodies or unbounded streaming.

### Wiring the Filter in SecurityWebFilterChain

With WebFlux, use `SecurityWebFilterChain` and `ServerHttpSecurity`, **never Spring MVC's `HttpSecurity`**:

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.annotation.Order;
import org.springframework.security.config.web.server.ServerHttpSecurity;
import org.springframework.security.config.web.server.SecurityWebFiltersOrder;
import org.springframework.security.web.server.SecurityWebFilterChain;
import org.springframework.security.web.server.context.NoOpServerSecurityContextRepository;
import org.springframework.security.web.server.util.matcher.PathPatternParserServerWebExchangeMatcher;

@Configuration
class HmacWebFluxSecurityConfig {

    @Bean
    @Order(1)
    SecurityWebFilterChain hmacChain(
            ServerHttpSecurity http,
            HmacBodyWebFilter hmacFilter) {

        return http
            .securityMatcher(
                new PathPatternParserServerWebExchangeMatcher(
                    "/api/hmac/**"))
            .securityContextRepository(
                NoOpServerSecurityContextRepository.getInstance())
            .csrf(ServerHttpSecurity.CsrfSpec::disable)
            .authorizeExchange(auth -> auth
                .anyExchange().authenticated())
            .addFilterAt(
                hmacFilter, SecurityWebFiltersOrder.AUTHENTICATION)
            .build();
    }
}
~~~

Because `HmacBodyWebFilter` is inserted at the authentication stage, verify the **actual filter ordering** and the authentication/authorization handlers. If a `WebFilter` is simultaneously registered globally outside `SecurityWebFilterChain`, it can execute **twice**, flagging legitimate nonces as replays. Other endpoints need appropriate chains with explicit order and matchers. Disabling CSRF in the example makes sense only for stateless machine-to-machine APIs that **do not** rely on browser cookies/sessions for authentication.

## 9. Reactive HMAC Verification: Never Block the Event Loop

Once body bytes are captured, the verifier must:

1. Look up the **exact key ID** in the credential registry; retrieve principal/tenant owner and client/key status.
2. Fetch the secret from the secret manager via an asynchronous API if available; never run synchronous JDBC, blocking Vault SDKs, or `block()` on the event loop.
3. Construct the canonical request per contract: method, raw URI/query, signed headers, timestamp, nonce, body SHA-256.
4. Compute HMAC-SHA-256 with the selected key ID's secret; compare signature bytes with a timing-safe operation.
5. Check the timestamp against the server clock and **atomically register the nonce** in a store shared across verifiers, after HMAC succeeds.
6. Put the authenticated `Authentication` into the Reactor Context, and only then run authorization.

Distinguishing work types:

| Work | How to Structure |
| --- | --- |
| HMAC-SHA-256 over a small buffered body | Can run as local CPU work in the auth stage, within byte and load limits |
| Fetching secret via non-blocking client | Use `Mono` from the asynchronous API |
| Credential/Vault library has only blocking API | Isolate onto a suitable scheduler such as `boundedElastic` with caps and timeouts; a reactive driver is preferable |
| `Thread.sleep`, `Mono.block()`, `Future.get()` on event loop | **Forbidden** |
| Checking nonce in Redis/DB | Use atomic insert-if-absent with a non-blocking client |
| CPU hashing multi-MiB bodies across thousands of requests | Budget body/concurrency limits and evaluate offloading when needed |

Never call `.subscribe()` manually inside a `WebFilter` to "authenticate in the background," because the filter could return before verification finishes. All mandatory work must live inside **the single returned reactive chain** so errors and cancellation are managed consistently.

### Distinguishing Authentication from Authorization

If client A signs a request targeting `tenant-b` with A's valid secret, the HMAC may pass yet **does not prove A has rights in B**. Bind tenant claim integrity into the canonical request, then verify tenant ownership/delegated grants, action, and resource. The effective tenant used in data queries must come from the authenticated and authorized context, never straight from `X-Tenant-Id` or the body.

## 10. Canonical Request and Raw Body Bytes

Example:

~~~http
POST /api/hmac/orders?currency=VND HTTP/1.1
Host: api.example.test
Content-Type: application/json
X-Client-Id: partner-a
X-Key-Id: partner-a-k4
X-Tenant-Id: tenant-a
X-Timestamp: 2026-11-28T04:00:00Z
X-Nonce: 5bd283aa-4208-4b12-8c70-b3ac54f84bc0
X-Signature: <base64-hmac-sha256>

{"orderId":"o-301","amount":180000}
~~~

This is an illustrative request; the signature is not a precomputed test vector. A V1 canonical contract could use these UTF-8 lines:

~~~text
HMAC-REQUEST-V1
POST
/api/hmac/orders?currency=VND
application/json
partner-a
partner-a-k4
tenant-a
2026-11-28T04:00:00Z
5bd283aa-4208-4b12-8c70-b3ac54f84bc0
<sha256-hex-of-raw-body-bytes>
~~~

The final hash line is a placeholder. A real contract must define **exact bytes**: `LF` vs. `CRLF`, trailing newline or none, which query string is signed, parameter ordering, duplicate header handling, percent-encoding, charset, empty bodies, and transformations before the verification point.

### Variants That Must Not Be Silently Merged

| Variant | Consequence When Signing Raw Body Bytes |
| --- | --- |
| `{"a":1,"b":2}` vs. `{"b":2,"a":1}` | Different body digest |
| JSON body with added whitespace | Different digest |
| Empty body vs. `{}` | Different digest |
| `LF` vs. `CRLF` | Different digest |
| Body decompressed or re-encoded by gateway | Digest may differ |
| `X-Tenant-Id` changed after signing | Signature must differ if tenant is in signing contract |
| URI rewritten by proxy | Canonical target must follow gateway's trust contract |

Hashing the body:

~~~java
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.util.HexFormat;

final class BodyHash {
    static String sha256LowerHex(byte[] rawBody) {
        try {
            return HexFormat.of().formatHex(
                MessageDigest.getInstance("SHA-256")
                    .digest(rawBody));
        } catch (NoSuchAlgorithmException e) {
            throw new IllegalStateException(
                "SHA-256 not available", e);
        }
    }
}
~~~

The SHA-256 digest of an **empty body** is `e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855`. If the contract includes a body hash field, do not omit that field when the body is empty.

### Proxies/Gateways Must Not Alter Signed Data Outside the Contract

With WebFlux `ServerHttpRequest`, `getURI().getRawPath()`/`getRawQuery()` can help construct the target, but only **when the application sees the URI required by the contract**. Ingress may rewrite the path before the request reaches the JVM. Never trust `X-Original-URI` or `X-Forwarded-Host` from Internet callers; the gateway must strip self-declared headers and set metadata over a trusted link.

## 11. When Bodies Are Too Large: Can You Truly Stream Authentication?

If a body is several GiB, **buffering it completely in RAM to verify before letting the controller run** is unsuitable. You might want to compute HMAC-SHA-256 incrementally:

~~~text
for each DataBuffer:
    update SHA-256(body bytes)
onComplete:
    finalize digest
    build canonical request
    verify HMAC
~~~

This **reduces memory for digest calculation**, yet leaves two other problems unsolved:

1. If the controller still needs the exact original body afterward, the data must be **staged within bounds or re-supplied from a trusted store**; you cannot rely on re-subscribing to the HTTP request.
2. If the controller is permitted to **write to the database, send emails, or transfer funds before the whole body arrives and HMAC is verified**, side effects may occur before integrity is proven.

Hence there are three architectural patterns:

| Approach | When Suitable | Trade-Offs |
| --- | --- | --- |
| Buffer bounded body before verification | Small JSON, machine-to-machine APIs | Easy HMAC check; RAM scales with concurrency |
| Stream digest to temp storage; replay only after verification | Large uploads needing whole-request signatures | Needs disk quotas, cleanup, encryption/access control, and cancel handling |
| Dedicated chunk-signing / signed-manifest protocol | Long-lived streaming services | More complex; must bind order, offset, total length, end-of-stream, and anti-replay |

**Chunk signing does not mean** simply taking `Flux<DataBuffer>` and signing each buffer ad hoc. HTTP transports can re-chunk arbitrarily between client and proxy; you need an **application-layer signing protocol** with versioning, framing, hash chaining, and independent security testing.

If an endpoint has no need for large uploads, it is safer to **reject with 413** than to expose an ad-hoc streaming mode lacking a solid security contract.

## 12. Timeouts, Cancellation, and Client Disconnects

A request can be cancelled when:

- The client closes the TCP connection mid-transfer;
- A gateway timeout or load balancer severs the connection;
- An authentication dependency times out;
- The controller actively cancels the subscription;
- Server shutdown or resource-limit policies reject the request.

When cancellation happens while `DataBufferUtils.join` is collecting data, the operator manages releasing accumulated buffers per contract. However, any buffers **held manually by your own code** must be cleaned up reliably. Never attach only `doOnComplete` assuming every request completes normally; `cancel` is not `complete`.

For custom buffers or temporary files:

- Use `doFinally(signalType -> ...)` or `usingWhen` to run cleanup on success, error, **and** cancel.
- Never stash pooled `DataBuffer`s in a global cache/field expecting cleanup in an uncommon branch.
- When using `DataBufferUtils.write` to a file, manage ownership and release strictly per the operator's API, and tie temp-file deletion to the request lifecycle.
- Enforce **read timeouts**, dependency timeouts, concurrency limits, and disk quotas to stop slowloris attacks from pinning requests indefinitely below the byte cap.
- Consider metrics for `CANCEL`, `ERROR`, body-size rejections, and buffer/resource cleanup.

### Timeout and Retry Boundaries

If the body was consumed and HMAC verification times out, **never** let downstream proceed with a "default" principal. If a gateway retries the exact same request with the same nonce after a verifier already recorded the nonce, the retry may be rejected as a replay by design; distinguish **network retries**, **replay protection**, and business **idempotency**.

## 13. Key Rotation and Multi-Client Handling on a Reactive Pipeline

In multi-client/multi-tenant systems, accurate body handling is only half the story.

| Component | Security Condition |
| --- | --- |
| Key lookup | Look up exact `X-Key-Id`; each key version maps to one secret |
| Key rotation | K3/K4 may both be ACTIVE during an overlap window; never try fallback keys when signature fails |
| Revocation | REVOKED or expired keys must be rejected even if the HMAC matches |
| Client disabled | Block all credentials belonging to the client per policy |
| Tenant disabled | Block requests targeting the tenant per policy, even with a valid secret |
| Tenant claim | Sign the target tenant and verify grants; never merely trust `X-Tenant-Id` |
| Nonce store | Atomic cross-node writes with TTL covering the timestamp window |
| Secret store | Never place secrets into Reactor Context, logs, or `Authentication.getCredentials()` post-auth |

If the registry caches state, asynchronous events plus TTL **do not by themselves guarantee** immediate revocation. To uphold "every request starting after REVOKED commits is rejected," the verifier must query sufficiently fresh state or fail closed when freshness cannot be proven. This applies equally to WebFlux and Spring MVC, even though their I/O stacks differ.

**Authorization does not live in body capture.** It must evaluate principal/tenant/action/resource after authentication; a valid HMAC request must never access another client's or tenant's data merely because both arrive through the same gateway.

## 14. Request Body and Backpressure Test Matrix

| Test ID | Scenario | Expectation |
| --- | --- | --- |
| BP-01 | Small JSON body in one `DataBuffer`, valid HMAC | Handler gets exact bytes; response matches permissions |
| BP-02 | Same body split into multiple `DataBuffer`s | Digest/HMAC independent of chunk sizes |
| BP-03 | Empty body | Empty SHA-256 used per contract |
| BP-04 | `{}` body instead of empty | Different digest; old signature cannot be reused |
| BP-05 | Single byte altered after signing | Bad HMAC; handler does not run |
| BP-06 | Body equals `maxBodyBytes` | Proceeds to further checks if credential/signature valid |
| BP-07 | Body 1 byte over limit | `DataBufferLimitException` → 413, no business execution |
| BP-08 | `Content-Length` smaller than actual bytes | Limit enforced on actual bytes |
| BP-09 | Missing `Content-Length` / chunked body | Byte limit and timeout still enforced |
| BP-10 | 1,000 requests near body limit | Concurrency/admission limits prevent OOM |
| BP-11 | Client trickles slowly below byte limit | Timeout stops connection from holding resources forever |
| BP-12 | Client cancels mid-buffers | No pooled memory or temp file leaks |
| BP-13 | Bad HMAC | Nonce not recorded; controller not called |
| BP-14 | Duplicate nonce across two instances | Only first accepted |
| BP-15 | Registry/secret manager/replay store disconnected | Fail closed; never `block()` event loop |
| BP-16 | REVOKED key | Rejected even though raw body/HMAC match |
| BP-17 | Client A signs target tenant B without grant | Authorization denies; zero data from B leaked |
| BP-18 | Gateway rewrites URI outside contract | Signature mismatch detected |
| BP-19 | Client sends duplicate or spoofed headers | Parser rejects; `X-Original-URI` untrusted |
| BP-20 | Handler subscribes to `getBody()` after filter | Receives full verified body intact |
| BP-21 | Handler/codec subscribes more than once safely | Never replays a released pooled buffer |
| BP-22 | `WebFilter` registered twice | Test catches it; no false replay |
| BP-23 | Upstream operator errors before `onComplete` | Releases buffers; never authenticates incomplete body |
| BP-24 | Large multipart/streaming upload | Returns 413 or routes to dedicated upload architecture |
| BP-25 | Request B follows request A on another thread | Reactor Context leaks neither principal nor tenant |

### Unit Testing with StepVerifier

Example testing chunk merging and body limits. Tests use `spring-core`, Reactor Test, JUnit Jupiter, and `DefaultDataBufferFactory`:

~~~java
import static org.junit.jupiter.api.Assertions.assertArrayEquals;
import java.nio.charset.StandardCharsets;
import org.junit.jupiter.api.Test;
import org.springframework.core.io.buffer.DataBuffer;
import org.springframework.core.io.buffer.DataBufferLimitException;
import org.springframework.core.io.buffer.DefaultDataBufferFactory;
import reactor.core.publisher.Flux;
import reactor.test.StepVerifier;

class BoundedBodyCaptureTest {
    private final DefaultDataBufferFactory buffers =
        new DefaultDataBufferFactory();

    @Test
    void mergesChunksWithoutChangingBytes() {
        Flux<DataBuffer> chunks = Flux.just(
            buffers.wrap("abc".getBytes(StandardCharsets.UTF_8)),
            buffers.wrap("123".getBytes(StandardCharsets.UTF_8))
        );

        StepVerifier.create(BoundedBodyCapture.read(chunks, 6))
            .assertNext(bytes -> assertArrayEquals(
                "abc123".getBytes(StandardCharsets.UTF_8), bytes))
            .verifyComplete();
    }

    @Test
    void refusesBodyBeyondLimit() {
        Flux<DataBuffer> chunks = Flux.just(
            buffers.wrap("abc".getBytes(StandardCharsets.UTF_8)),
            buffers.wrap("1234".getBytes(StandardCharsets.UTF_8))
        );

        StepVerifier.create(BoundedBodyCapture.read(chunks, 6))
            .expectError(DataBufferLimitException.class)
            .verify();
    }

    @Test
    void emptyBodyIsAnEmptyByteArray() {
        StepVerifier.create(
                BoundedBodyCapture.read(Flux.empty(), 1024))
            .assertNext(bytes ->
                assertArrayEquals(new byte[0], bytes))
            .verifyComplete();
    }
}
~~~

This is a **unit test** for capture logic and does not prove requests through a gateway, HMAC, nonce store, or controller. `DataBuffer` instances here use the default factory to check data; for Netty pooled buffers, add tests and leak detection in an appropriate integration environment.

## 15. Integration Testing with WebTestClient and TestPublisher

A `WebTestClient` test should execute through the real `SecurityWebFilterChain`, using an HMAC signer **independent** of the verifier. Never mock the manager to return `authenticated=true` for every request and conclude security is tested.

Test skeleton:

~~~java
import static org.assertj.core.api.Assertions.assertThat;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.reactive.AutoConfigureWebTestClient;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.http.MediaType;
import org.springframework.test.web.reactive.server.WebTestClient;

@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
@AutoConfigureWebTestClient
class HmacWebFluxIntegrationTest {
    @Autowired WebTestClient client;

    @Autowired IndependentHmacTestSigner signer; // Project-defined test fixture.

    @Test
    void bodyIsAvailableToHandlerAfterHmacVerification() {
        String body = "{\"orderId\":\"o-301\",\"amount\":180000}";
        String timestamp = "2026-11-28T04:00:00Z";
        String nonce = "case-webflux-001";

        String signature = signer.sign(
            "POST",
            "/api/hmac/orders?currency=VND",
            "application/json",
            "partner-a",
            "partner-a-k4",
            "tenant-a",
            timestamp, nonce, body);

        client.post()
            .uri("/api/hmac/orders?currency=VND")
            .contentType(MediaType.APPLICATION_JSON)
            .header("X-Client-Id", "partner-a")
            .header("X-Key-Id", "partner-a-k4")
            .header("X-Tenant-Id", "tenant-a")
            .header("X-Timestamp", timestamp)
            .header("X-Nonce", nonce)
            .header("X-Signature", signature)
            .bodyValue(body)
            .exchange()
            .expectStatus().is2xxSuccessful();

        // Also assert the service/DB received the exact body and tenant.
    }
}
~~~

`IndependentHmacTestSigner` is an illustrative fixture, not a built-in API. **Fix `Clock` in tests** or generate valid timestamps at runtime; an example 2026 timestamp will fall outside the acceptance window later on. Test credentials, secrets, a nonce store, and a real handler must be provided; never use production secrets.

### Cancellation and Backpressure Must Be Tested Separately

Use `TestPublisher<DataBuffer>` or a controlled publisher to emit individual chunks, emit `error`, or `cancel` before completion. Verify:

- The maximum byte cap is always enforced when upstream splits data into varying chunks.
- Cancellation stops downstream execution and releases pooled buffers.
- Source errors are never misconverted into "empty body and valid HMAC."
- No `block()` during request handling on the event loop, and no out-of-band `subscribe()`.
- Under many simultaneous slow requests, concurrency limits cap memory held by `byte[]` arrays.
- Authentication/authorization cleanly distinguish 401/403; 413 is never turned into 500 or non-contract HTML.

In real Netty tests, enable an appropriate leak detector in the test environment and observe direct memory. A passing `StepVerifier` unit test **does not automatically prove** the absence of memory leaks under cancellation and pooled buffers.

## 16. Common Implementation Mistakes

### Mistake 1 — Using Unbounded `collectList()` to Support HMAC

Even when upstream emits on demand, all chunks accumulate. Fix by using byte-bounded capture, timeouts, and concurrency caps, or a streaming upload architecture with temporary storage.

### Mistake 2 — Calling `block()` Waiting for Secrets or Nonces in `WebFilter`

The event loop stalls and throughput collapses; in some Reactor contexts blocking calls throw exceptions outright. Use non-blocking APIs; if unavailable, offload in a controlled way onto an appropriate scheduler without dropping timeouts.

### Mistake 3 — Releasing `DataBuffer` Yet Replaying the Same Object

Downstream receives a buffer already returned to the pool. Copy data into `byte[]` before releasing the joined buffer, then create a fresh `DataBuffer` for each subscription.

### Mistake 4 — Using `Flux.cache()` on a Pooled Body

The cache retains references to potentially released buffers or holds data across subscriptions, causing errors or memory leaks. Cache **bounded** bytes per request and emit fresh buffers.

### Mistake 5 — Limiting Only the Codec `maxInMemorySize`

A custom filter calling unbounded `DataBufferUtils.join` still accumulates the body. Use the overload taking `maxByteCount` in the filter's read step and test it in practice.

### Mistake 6 — Letting the Handler Start Writing Before the Signature Completes

If the digest finishes only at end-of-stream while the controller already wrote to the DB, a forged request can cause side effects. Verify before running business logic, or design a staging-and-commit protocol.

### Mistake 7 — Swallowing `DataBufferLimitException` and Proceeding with a Partial Body

HMAC might verify against truncated data while the controller sees something else. When the limit is exceeded, fail closed, return 413, and do not execute business logic.

### Mistake 8 — Reusing a Per-JVM Local Nonce Store

Replays hitting another gateway/instance are accepted. Use atomic insert-if-absent in a shared store with proper TTL.

### Mistake 9 — Treating Successful HMAC as Global Authorization

Client A holds a secret and signs a request for tenant B. HMAC may pass, yet authorization must check grants and the target resource.

### Mistake 10 — Trusting Unvalidated `Content-Length` and Forwarded Headers

Client-supplied headers can be forged or modified by gateways. Enforce limits on actual bytes; canonical target/headers must originate from a designed and tested trust boundary.

## 17. Scenario Exercise

A WebFlux service authenticates HMAC for `POST /api/hmac/uploads`. The implementation team wrote:

~~~java
Mono<List<DataBuffer>> body =
    exchange.getRequest().getBody().collectList();

return body.flatMap(buffers -> {
    // Concatenate all chunks, compute SHA-256, then verify HMAC.
    // Afterward pass the old buffers to the controller to reuse.
    return verifyAndContinue(buffers);
});
~~~

Direct memory starts climbing when clients send many large requests. Some requests get cancelled, others reach the controller failing with "buffer released," and when the nonce store goes down, the system skips nonce checks to keep throughput up.

Analyze:

1. Why can `collectList()` cause memory growth even though Reactor has backpressure?
2. Which API can enforce a byte limit instead of `collectList()`?
3. In which scenarios must the joined `DataBuffer` be released? Who is responsible on mid-stream cancellation?
4. Why must the same pooled buffer never be replayed after release? How can `ServerHttpRequestDecorator` be used?
5. How can multi-GiB bodies be verified before side effects without buffering everything in RAM?
6. When the verifier fetches secrets from a blocking SDK, what must change?
7. When the nonce store fails, why must replay checks never be skipped?
8. Should client A signing a request for tenant B be granted access to B?
9. Which test cases prove the application does not leak direct memory on client cancel or upstream error?

**Hint:** use `DataBufferUtils.join(body, maxByteCount)` for small bodies, copy to bytes, and release in `finally`; enforce timeouts and concurrency limits. For large uploads, use bounded temporary staging/storage or a specified chunk-signing protocol. Never trigger side effects before valid HMAC. Use reactive secret/nonce clients or controlled blocking offload; fail closed when authentication evidence is insufficient. Authorization separately checks principal–tenant–action–resource.

## 18. Production Deployment Checklist

- Define the canonical request contract for method, URI, signed headers, body digest, key ID, timestamp, and nonce; client/gateway/server must produce identical bytes.
- Define at which point the HMAC body equals raw bytes, especially with proxy rewrites, compression/decompression, or streaming uploads.
- Never use unbounded `DataBufferUtils.join`, `collectList`, or unbounded `onBackpressureBuffer` on untrusted request streams.
- Configure `maxBodyBytes` in the filter, matching ingress/codec limits, read timeouts, concurrency admission, and rate limits.
- Use `DataBufferUtils.join(..., maxByteCount)`, copy body bytes, and release the joined buffer exactly once; test error/cancel paths and pooled-memory leaks.
- When replaying the body, emit a fresh `DataBuffer` per subscription; never reuse or prematurely release the same pooled buffer.
- Never call `block()`, `Thread.sleep()`, or manual `subscribe()` on the authentication path on the event loop.
- Verify HMAC **before business logic and before side effects**; oversized bodies must reject with 413 or follow a dedicated upload architecture.
- `ReactiveAuthenticationManager`/verifier looks up the exact key ID with sufficiently fresh key/client/tenant status and protects secrets.
- Timestamps and anti-replay nonces use an atomic shared store; when the store fails, fail closed.
- Principals propagate via Reactor Context, independent of `ThreadLocal`; authorization checks target tenant, action, and resource.
- Error responses distinguish 401, 403, 413, and 503 per contract without leaking secrets, signatures, or sensitive raw bodies.
- Test with `StepVerifier`, `WebTestClient`, pooled-buffer leak detection, cancel/error paths, multi-chunk bodies, proxy/gateway rewrites, and concurrent requests.
- Key rotation, revocation, stale caches, and out-of-order events are tested to the required guarantee level; never fall back to another secret.
- Dashboards track rejections by body size, replay, signature mismatch, timeouts, memory, event-loop saturation, and auxiliary dependency errors.

**Request body backpressure in WebFlux is a coordination problem across data flow, memory, and security boundaries.** Reactor backpressure regulates buffer demand, yet does not replace total-byte caps, cancellation cleanup, or concurrency limits. With HMAC request authentication, read the exact raw body bytes per contract, verify before side effects, preserve the body for downstream, and continue enforcing anti-replay, key rotation, and authorization independently.
