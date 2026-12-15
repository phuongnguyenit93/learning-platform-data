# Connection Handling: Managing Connections Efficiently in HMAC Authentication

## 1. Lesson Objectives and Scope

The **Connection Handling** lesson belongs to the **Performance** chapter in the **SECURITY_AUTHENTICATION_HMAC_REQUEST_AUTHENTICATION** module. This module covers authenticating HTTP requests using **HMAC with a shared secret** and a **canonical request** spanning HTTP method, URI, headers, or body per the signing contract. Learners practice verifying MACs, preventing *replay* attacks with timestamps/nonces, managing key rotation, testing through proxies/gateways, and separating **authentication** from **authorization**.

In production, a request traverses multiple layers: TCP connection establishment, TLS handshake, gateway, HMAC verifier, secret and nonce stores, backend connection pool, and response receipt. Although HMAC-SHA256 computation itself is relatively lightweight, systems can still slow down or overload due to **connection management**, body buffering, event-loop resources, pool queues, retries, and network calls to credentials/Redis.

This lesson focuses on the **HTTP connection lifecycle in HMAC-authenticated systems**, not replacing lessons on HMAC algorithms. After completing it, learners can:

1. Distinguish TCP/TLS connections, HTTP requests, HMAC verification contexts, and authorization decisions.
2. Explain keep-alive, connection pooling, HTTP/2 multiplexing, TLS reuse, and their impact on throughput/latency.
3. Handle bodies in Spring WebFlux in a bounded, non-blocking, backpressure-aware manner, and understand key considerations in Spring MVC.
4. Design early rejection for missing credentials, oversized bodies, nonce replays, or rate limits without exhausting connections.
5. Configure timeouts, pools, retries, and concurrency limits per hop while preserving the security invariant of **per-request HMAC verification**.
6. Track connection, queue, latency, and auth error metrics to separate resource saturation from invalid signatures.
7. Plan before/after benchmarks for connection handling changes and test safely through gateways/proxies.

## 2. One Connection Can Carry Many Requests, Never an "HMAC Session"

Distinguish three concepts:

| Concept | What It Proves or Provides | What Must Never Be Inferred |
|---|---|---|
| **TCP/TLS connection** | Transport channel; TLS protects confidentiality/integrity in transit between connection endpoints | Does not prove subsequent HTTP requests on it have valid HMACs |
| **mTLS peer identity** (if used) | Identity of the entity holding the TLS certificate private key for that connection | Does not prove business client, tenant, permissions, or body bytes of individual HMAC requests |
| **HMAC authentication decision** | Proof of a valid MAC for **one request/canonical request**, credential, and freshness condition at verify time | Does not cover other requests on the same connection and does not grant resource permissions |

In HTTP/1.1 keep-alive, one TCP connection can serve multiple requests sequentially. In HTTP/2, multiple streams/requests can share **one TLS connection concurrently**, and requests may belong to different principals when the gateway/backend supports multi-client traffic. Therefore **never cache `authenticated=true` per socket, channel, or connection ID**.

Example:

```text
Connection C1 (HTTPS keep-alive)
  Request R1: X-Key-Id=partner-a-k2; valid MAC, nonce N1 → principal A
  Request R2: X-Key-Id=partner-b-k1; valid MAC, nonce N2 → principal B
  Request R3: X-Key-Id=partner-a-k2; invalid MAC         → 401

R1, R2, and R3 all use C1, yet receive THREE independent authentication decisions.
```

Revoking a shared secret while a connection remains open must cause **new requests** using that key to be rejected per the system's freshness policy. Do not wait for the TCP connection to close before enforcing key rotation/revocation. A connection is purely a transport resource; request identity belongs in a **request-scoped security context** (such as Servlet `SecurityContext` or WebFlux Reactor Context) after successful authentication.

### 2.1. Hops Have Different Connections and Keys

```mermaid
flowchart LR
  A["Client"] -- "TLS + client HMAC" --> B["Gateway / reverse proxy"]
  B -- "TLS/mTLS + gateway HMAC if re-signed" --> C["Backend"]
  B --> D["Credential registry / cache"]
  B --> E["Replay store (Redis)"]
  C --> F["Authorization / business handler"]
```

Connection pools for gateway → backend and gateway → Redis are **internal resources**. Never confuse them with external client connections. When a gateway re-signs a request after modifying the method, raw URI, or body, the backend verifies the gateway signature over the **actually received** bytes/URI and still checks the client/tenant policy asserted by the gateway.

## 3. Request Lifecycle and Connection Setup Cost

An HTTPS request can pass through the following phases:

```text
DNS (when needed)
  → TCP connect (new connection)
  → TLS handshake (new connection or resumption per config)
  → Send/receive HTTP headers
  → Send/receive body under limits and flow control
  → Parse HMAC credentials, read body if signed
  → Lookup key, verify body digest/canonical/MAC
  → Check timestamp, atomic nonce claim
  → Authorization
  → Gateway acquires/waits for backend connection pool and calls backend
  → Backend processes, streams response
  → Keep or close connection per protocol/policy
```

Not every request repeats DNS/TCP/TLS: **keep-alive and connection pools** reuse established connections. TLS session resumption trims part of the cost when opening new connections; exact availability and benefit depend on TLS version, configuration, network, and security policy.

Reuse is not "the longer the better": idle connections get closed by NATs/firewalls, backends roll out new versions, certificates rotate, pools fill up, or connections go unhealthy and cause failures. Set maximum connection lifetime, idle timeouts, health/eviction checks, and controlled retry policies.

A rough latency model helps locate bottlenecks:

```text
T_request ≈ T_queue_or_pool_acquire
          + T_new_connect_and_TLS_if_needed
          + T_body_receive
          + T_authentication
          + T_authorization
          + T_backend_and_response
```

Phases can **overlap** in streaming pipelines, HTTP/2, or proxy buffering; this formula is only a diagnostic map, not a universal sum for every request. Measure individual phases to find root causes rather than assuming HMAC-SHA256 is the bottleneck.

### 3.1. Keep-Alive and Connection Reuse

HTTP/1.1 supports persistent connections by default under appropriate conditions. Pools keep outbound connections to send requests sequentially; HTTP/2 multiplexes concurrent streams on one connection. Benefits include fewer TCP/TLS handshakes, reduced socket churn, and improved latency across high-RTT links.

However, keep-alive is safe only when:

- HTTP message boundaries are parsed consistently; the prior request's body is consumed/handled properly before reuse.
- Request-scoped attributes and security contexts never leak to the next request.
- Connections time out or close when a client or upstream sends data slowly or anomalously.
- Pools never reuse connections across mismatched protocols, authorities, or TLS identities.
- Credentials/key IDs are verified **per request**, never assuming the next request on the same connection comes from the "same sender."

### 3.2. HTTP/2 Multiplexing and Stream Limits

HTTP/2 multiplexes multiple requests onto independent streams. Connections enforce flow control at both connection and stream levels; one stream sending a large or slow body can pressure shared resources if handled poorly by server or gateway.

Therefore cap **concurrent streams**, header sizes, pending requests, and memory budgets; do not cap only max TCP connections and assume workload is bounded. When a backend/gateway supports connection coalescing or authority rewrites, bind HMAC via request-target/audience per contract and verify at the right hop. Sharing a connection does not imply sharing a service or principal.

## 4. Per-Request HMAC: Security Invariants When Optimizing Performance

### 4.1. Never Cache "HMAC Passed" per Connection

A dangerous optimization:

```java
// WRONG: illustrative antipattern to recognize.
if (channelAttributes.get("hmacAuthenticated") == Boolean.TRUE) {
    return chain.filter(exchange); // Skips verification on subsequent requests!
}
```

Once R1 passes MAC verification, skipping verification on R2/R3 lets an attacker send unsigned requests, tamper with bodies, swap tenants, or hit different routes merely because the connection was reused. Over HTTP/2, concurrent streams can inherit the wrong principal or share corrupted state if stored in mutable channel attributes.

Every new request must verify an active credential, canonical request, body digest/MAC, timestamp, and nonce per policy. You may **cache credential lookup metadata** by key ID/version with TTL/invalidation and secret protection, but never cache "request is authenticated." Revocation must respect committed freshness guarantees; stale caches can let revoked keys pass.

### 4.2. Separate Resource-Level Authorization

HMAC proves the client holds a credential permitted to sign requests; **it does not automatically grant access** to every tenant, API, or resource. Once the verifier yields a principal, Spring Security or business logic still validates scope/tenant/resource. A request with a valid MAC lacking permission normally returns **403 Forbidden** (or 404 per resource-hiding policy)—never turn it into 401 and never reuse an authorization decision from an earlier request.

### 4.3. Never Drop Nonces to Boost Throughput

Nonces paired with timestamps prevent validly signed requests from being replayed within the time window. Distributed nonce stores should use **atomic** claims (such as Redis `SET key value NX EX ttl`); calling `GET` then `SET` creates a race. Never use local in-memory data structures across multi-instance gateways, which would let the same nonce succeed on another node.

You can optimize Redis connectivity with proper pooling, bounded queues, and timeouts, yet never treat a Redis timeout as "nonce unused." When freshness cannot be verified per policy, **fail closed** with an appropriate infrastructure error (e.g., 503)—never report an invalid signature or disable anti-replay.

## 5. Request Body Handling and Backpressure

If the canonical request signs the body's SHA-256, the verifier must compute the digest over the **actual body bytes** at the verification point. This heavily impacts connection handling: you cannot conclude a full-body MAC is valid until the full body arrives, unless a mutually agreed streaming/chunked signing protocol is used.

### 5.1. Body Framing Differs from Signed Body Content

An HTTP/1.1 request using `Transfer-Encoding: chunked` carries chunk-length framing; HTTP frameworks normally strip framing and pass body content upward. HTTP/2 uses DATA frames and separate flow-control mechanisms. The HMAC contract must specify **which layer's bytes** are hashed: for example, "the bytes received by the HTTP application after transport framing is stripped and before JSON parsing/re-serialization."

If a proxy decompresses `Content-Encoding: gzip`, alters line endings, rewrites JSON, or normalizes text, bytes at the gateway and backend can diverge. Lock down **where signing and verification occur**. If a gateway transforms the body, verify the client's signature at ingress and re-sign the outbound request with a gateway/backend secret afterward. Never expect the original client signature to validate on altered bytes.

### 5.2. Never Buffer Unbounded Bodies in RAM

SHA-256 can stream a body with minimal memory, yet **both verifying and letting the handler re-read the body** is nontrivial: in WebFlux, the body is a single-use stream. If verification must finish before the handler sees the body, one approach is bounded buffering followed by replaying the body after verification.

Choose a **maximum signed body size** per API—e.g., 1 MiB for standard JSON—and reject larger payloads with **413 Content Too Large**. This is an illustrative practice threshold, not a universal product recommendation. Large bodies/videos/files require streaming signatures, body-bound signed digests, or dedicated upload protocols.

### 5.3. Spring WebFlux: Bounded Read, Buffer Release

The Java/Spring WebFlux snippet below illustrates only **bounded body capture and decorating the request for downstream reads**; it assumes the filter already parsed headers, enforces payload size policy, and verifies HMAC **before invoking the chain**.

```java
import java.util.Arrays;

import org.springframework.core.io.buffer.DataBuffer;
import org.springframework.core.io.buffer.DataBufferUtils;
import org.springframework.core.io.buffer.DataBufferLimitException;
import org.springframework.http.server.reactive.ServerHttpRequest;
import org.springframework.http.server.reactive.ServerHttpRequestDecorator;
import org.springframework.web.server.ServerWebExchange;

import reactor.core.publisher.Flux;
import reactor.core.publisher.Mono;

public final class BoundedHmacBody {
    private static final int MAX_BODY_BYTES = 1_048_576;

    // Subscribed within the request lifecycle; never call block()/subscribe() manually.
    public static Mono<byte[]> readBytes(ServerHttpRequest request) {
        return DataBufferUtils.join(request.getBody(), MAX_BODY_BYTES)
                .map(buffer -> {
                    try {
                        byte[] bytes = new byte[buffer.readableByteCount()];
                        buffer.read(bytes);
                        return bytes;
                    } finally {
                        // Crucial when DataBuffer is pooled/ref-counted.
                        DataBufferUtils.release(buffer);
                    }
                })
                .defaultIfEmpty(new byte[0]);
    }

    // Call only after HMAC verification succeeds.
    public static ServerWebExchange withReplayableBody(
            ServerWebExchange exchange, byte[] verifiedBody) {

        // Private snapshot; do not retain external mutable byte[] references.
        byte[] snapshot = Arrays.copyOf(verifiedBody, verifiedBody.length);

        ServerHttpRequest decorated = new ServerHttpRequestDecorator(
                exchange.getRequest()) {
            @Override
            public Flux<DataBuffer> getBody() {
                // Fresh DataBuffer per subscription to avoid reusing a released pooled buffer.
                return Flux.defer(() -> Flux.just(
                        exchange.getResponse()
                                .bufferFactory()
                                .wrap(Arrays.copyOf(snapshot, snapshot.length))));
            }
        };

        return exchange.mutate().request(decorated).build();
    }
}
```

Flow usage:

```text
WebFilter:
  validate headers/canonical metadata early
  → BoundedHmacBody.readBytes(request)
  → SHA-256 body + HMAC verify + timestamp + atomic nonce claim
  → if failed: return mapped error, do not invoke handler
  → if passed: withReplayableBody(exchange, verifiedBody)
  → chain.filter(decoratedExchange) with reactive SecurityContext
```

Mandatory caveats:

- `DataBufferUtils.join(..., limit)` fails with `DataBufferLimitException` when exceeded; map it to **413** per contract. Verify error/cancel paths release pooled buffers. Never use unbounded `DataBufferUtils.join` on Internet input.
- `getBody()` is a reactive stream; never call `block()` or `subscribe()` inside a `WebFilter`. If secret/nonce lookup uses blocking I/O, switch to reactive drivers or isolate blocking calls on a dedicated concurrency-bounded scheduler; never stall the Netty event loop.
- When decorating, downstream must see consistent body and headers. If a gateway alters body length/encoding, update `Content-Length`/`Transfer-Encoding` and content headers per HTTP rules; never leave stale headers on a modified body.
- This example takes one `byte[]` copy plus one copy per emission to isolate buffer lifecycles. Include this **memory cost** in capacity planning; production should select caching/replay aligned with framework and threat model.
- With body HMAC, never dispatch to a side-effecting handler before verification finishes. Never accept a MAC purely from a client-declared digest header without verifying the body bytes.
- In WebFlux, return the `Mono<Void>` from `chain.filter(...)` for the framework to subscribe; never manage subscriptions manually in ways that break context/cancellation/backpressure.

### 5.4. Servlet MVC and Thread-per-Request

In Spring MVC on a Servlet stack, bodies are read via `ServletInputStream`; a filter that reads upfront so the controller can read again needs a proper replayable request wrapper. Bound the size and **never assume every caching wrapper replays the body downstream**. Some wrappers only observe bytes read by the handler without supplying a second read.

Thread-per-request can exhaust worker threads waiting on I/O when many clients trickle bodies slowly or the nonce store slows down. Tune connector/thread pools, request timeouts, body limits, and async processing. Platform differences do not change the rule: every request must verify completely without holding streams/buffers/sockets past allowed deadlines.

## 6. Early Rejection: When to Fail Before Reading the Entire Body?

An HMAC API should check early whatever **does not need the body**: whether the route requires auth, header limits, key ID/timestamp/nonce/signature syntax, excessive `Content-Length` (if present and parser-validated), request target, and initial rate limits. Requests missing credentials or with malformed headers can be rejected early.

However, when the signature covers the **body**, the final MAC cannot be evaluated before obtaining the signed body bytes. Constraints on *early responses* must also account for connection reuse.

| Case | Early Detection Possible? | Typical HTTP Status | Connection Risk |
|---|---|---|---|
| Missing required auth headers | Yes, right after header parse | 401 + appropriate challenge | Client may still keep sending a large body |
| `Content-Length` exceeds policy | Yes, if metadata is valid | 413 | Must handle unread body and connection state |
| Oversized headers / invalid request line | At connector/gateway | 400/431 or parser error | May require closing the connection |
| Ingress rate limit | Yes, before HMAC if policy applies | 429 | Avoid holding streams/connections waiting unnecessarily |
| Wrong MAC when body is signed | Usually must read all signed bytes | 401 | Cost of receiving body before rejecting |
| Nonce replay with valid MAC | After MAC verify and nonce claim | 401 | Never claim before MAC just to optimize |
| Credential/nonce store unavailable | At lookup step | 503/5xx, fail-closed | Bound queues and timeouts to avoid hanging connections |

### 6.1. Unread Request Bodies and Keep-Alive

In HTTP/1.1, to safely reuse a connection for the next request, the server must respect the current request's boundary. If it rejects right after headers while the body remains unread, remaining bytes must never be parsed as the start of a new request. Depending on framework/protocol, the server may **drain/discard the body up to a bound**, signal the client to stop (e.g., via `Expect: 100-continue` handling), or **close the connection** to protect parser state. Never promise that `response.setComplete()` always leaves the socket immediately reusable.

**Trade-off:** draining an attacker's large body preserves the connection at the expense of bandwidth, time, and memory; closing the connection incurs TCP/TLS setup cost next time. Policy should be enforced by the HTTP server/gateway with total-byte caps, timeouts, and backpressure. Test slow chunked bodies, clients that keep sending after 401, and HTTP/2 connections with multiple streams.

### 6.2. `Expect: 100-continue` and Large Uploads

In HTTP/1.1, clients can send `Expect: 100-continue` to wait for a preliminary response before transmitting the body. When able to reject immediately from headers, route, validated `Content-Length`, or policy, the server can return a final error without encouraging the client to send the full body, depending on framework and client behavior. Do not rely on this as complete protection: a malicious client can send the body regardless.

When HMAC signs the body, sending `100 Continue` does not replace receiving the body and computing its digest. Benchmark real clients/proxies and verify that no bytes are skipped due to divergent `100-continue` handling across hops.

## 7. Gateway → Backend Connection Pools

Gateways act as HTTP clients toward backends. Creating a fresh connection per request incurs heavy handshake costs and short-lived sockets; an oversized pool can overwhelm the backend; an undersized pool causes long queues and timeouts.

Essential parameters:

| Parameter | Meaning | When Poorly Configured |
|---|---|---|
| `maxConnections` | Max connections in the pool per provider scope | Too small causes queueing; too large causes socket/resource exhaustion |
| `pendingAcquireMaxCount` | Max requests allowed to wait for a connection | Unbounded builds up memory and latency |
| `pendingAcquireTimeout` | Max wait time for an idle connection | Too long masks pool saturation |
| `maxIdleTime` | How long a connection stays idle before eviction | Stale connections behind firewalls/NATs/backend rotations |
| `maxLifeTime` | Max total lifetime of a connection | Long-lived connections resist infra/TLS rotation policies |
| `responseTimeout` | Wait limit for upstream response per API/client | Too short triggers retries; too long ties up resources |
| `connectTimeout` | TCP setup limit for new connections | Slow connects stall backlogs |
| HTTP/2 concurrent stream limit | Max simultaneous streams on one connection | Flow-control bottlenecks before hitting `maxConnections` |

### 7.1. Reactor Netty Example: Bounding Pool, Queue, and Timeouts

The Java snippet below **constructs a Reactor Netty `HttpClient`** to illustrate configuration. Its presence in an application **does not automatically replace Spring Cloud Gateway's `HttpClient`**: the framework must be configured/injected properly for your version.

```java
import java.time.Duration;

import io.netty.channel.ChannelOption;
import reactor.netty.http.client.HttpClient;
import reactor.netty.resources.ConnectionProvider;

final class HmacUpstreamHttpClient {
    static ConnectionProvider newProvider() {
        return ConnectionProvider.builder("hmac-upstream")
                .maxConnections(200)
                .pendingAcquireMaxCount(400)
                .pendingAcquireTimeout(Duration.ofSeconds(1))
                .maxIdleTime(Duration.ofSeconds(30))
                .maxLifeTime(Duration.ofMinutes(10))
                .evictInBackground(Duration.ofSeconds(30))
                .metrics(true)
                .build();
    }

    static HttpClient newClient(ConnectionProvider provider) {
        return HttpClient.create(provider)
                .keepAlive(true)
                .option(ChannelOption.CONNECT_TIMEOUT_MILLIS, 3_000)
                .responseTimeout(Duration.ofSeconds(8));
    }
}
```

Numbers like 200/400/1s/30s/10m/8s are **hypothetical study parameters**. Pick real values from benchmarks and backend/gateway limits. Manage `ConnectionProvider` as an application-scoped resource (shared, disposed on shutdown), never creating a new provider **per** HTTP request. Provider metrics help spot active/idle connections, pending acquires, and timeouts.

**Note:** configuration options vary across Reactor Netty/Spring Cloud Gateway versions; this example is not a complete production config. TLS trust stores, mTLS, load balancing, DNS, HTTP/2, proxies, end-to-end timeouts, and retry policies belong at their respective layers.

### 7.2. Pool Queues Are Also a Form of Backpressure

When a backend slows down, requests hold connections longer; the pool reaches `maxConnections` and new requests enter the pending acquire queue. Unbounded queues can exhaust gateway memory before meaningful errors appear.

When the pending queue fills or wait time expires, the gateway must respond per **infrastructure/overload error contract** and emit clear metrics. Never turn a pool acquire timeout into `401 Invalid HMAC` when the client's signature may be completely valid.

A helpful capacity planning rule is **Little's Law** (in steady state and scoped cleanly to one system/queue):

```text
average_in_flight_requests ≈ request_rate_per_second
                             × average_time_in_system_seconds
```

When backend latency grows, concurrent requests needing resources increase even at constant arrival rate. Distinguish *in-flight requests*, *active TCP connections*, and *HTTP/2 streams*: they are not always equal.

### 7.3. Pools and Internal Authentication Context

A gateway connection pool may call multiple backend instances. HMAC signs a **specific outbound request**, never "logging in" a pooled connection once. If the gateway re-signs requests after rewrites, every outbound attempt needs its own canonical request, timestamp, nonce, and route-appropriate key ID/audience. Never place `X-Verified-Client-Id` or an HMAC signature into mutable default headers of a shared `HttpClient` and risk forgetting to overwrite it on the next call.

When mTLS is used from gateway → backend, the certificate authenticates the gateway at transport level; the backend must still verify internal HMAC signatures if the contract mandates two-layer authentication. mTLS certificates and rotation lifecycles are separate from HMAC shared secrets.

## 8. Timeouts, Cancellation, and Retries Must Share a "Deadline Budget"

A request can wait in many places: ingress body read, key lookup, Redis nonce check, pool acquire, connect/TLS, backend response, and writing the response to the client. If every layer sets an independent long timeout, total duration can exceed the API SLO.

Define timeouts around a **request deadline** and allocate budgets across hops. Downstream layers should know the remaining budget or at least cap local timeouts appropriately; avoid letting lookup/forwarding continue consuming resources after the gateway has disconnected from the client.

| Deadline/Timeout | Scope | Common Mistake |
|---|---|---|
| Header read timeout | Waiting for complete HTTP headers | Slowloris holds many connections open |
| Body receive timeout / minimum throughput policy | Waiting for body bytes; rate floors may apply | Very slow clients hog memory/buffers |
| Credential lookup timeout | Registry/cache/Vault/KMS | Blocks event loop or hangs requests indefinitely |
| Replay store timeout | Atomic nonce claim command | Treating timeout as "nonce unused" and failing open |
| Pool acquire timeout | Waiting for backend connection | Queue buildup and latency spikes |
| Connect/TLS handshake timeout | Establishing new upstream connection | Hung sockets on broken networks |
| Response timeout | Waiting for upstream response | Retries causing duplicate business actions |
| End-to-end deadline | Total ingress request budget | Local step timeouts not bounded by total budget |

### 8.1. Cancellation Does Not Mean the Backend Never Executed

Suppose the gateway sent `POST /payments` to the backend, then lost the connection **before receiving a response**. The backend may already have committed the transaction. Never infer from `connection reset` or `504` that the request "definitely did not run" and retry blindly.

When retrying an HMAC request:

1. Distinguish **client → gateway retries** from **gateway → backend retries**.
2. Re-sign every attempt with a **fresh timestamp/nonce** if the verifier checks replay; never resend the same nonce when an earlier attempt may have claimed it.
3. Freeze body bytes/method/raw URI for the new attempt; recompute digest/canonical/HMAC if anything changes.
4. Use **business-layer idempotency keys** for side-effecting operations; HMAC nonces do not stop two valid requests with different nonces from creating two payments.
5. Cap retry attempts, apply backoff/jitter, and retry only when policy permits, since connection outages can amplify load onto a struggling backend.

If a connection drops after the **nonce was claimed** but before the handler ran, a client replaying the exact same signature may receive a 401 replay. That is expected anti-replay behavior; design retries and idempotency transparently. Never delete a claimed nonce because "the request seemed to fail," unless backed by a rigorously proven recovery protocol and corresponding anti-replay model.

### 8.2. Mapping Errors to HTTP Statuses at the Right Layer

| Cause | Error Class | Typical HTTP Status |
|---|---|---|
| Missing/invalid MAC, revoked key, out-of-window timestamp, nonce replay | Authentication failure | 401 + appropriate `WWW-Authenticate` |
| Valid HMAC, client lacks resource/tenant permission | Authorization failure | 403 or 404 per policy |
| Invalid headers/request-target at HTTP parser | Malformed HTTP | 400/431 depending on error |
| Body exceeds limit | Payload limit | 413 |
| Rate limit exceeded | Throttling | 429 |
| Redis/credential store unavailable | Authentication dependency failure | 503 or appropriate 5xx, fail-closed |
| Backend connection pool full/wait timed out | Gateway infra/overload | 503/5xx per contract |
| Upstream returns invalid response | Gateway failure | 502 |
| Upstream fails to respond within gateway budget | Gateway timeout | 504 |

No single status table fits every network edge case: applications/gateways must define policies and test real framework mappings. Crucially, **never collapse connection, pool, or Redis errors into HMAC signature failures**. Clients receiving 5xx may retry within bounds; clients receiving 401 should inspect signing contracts/credentials and mint a fresh nonce before a new attempt.

## 9. Proxies, Gateways, and Request Normalization Across Connection Pools

Proxies do more than forward TCP bytes: they terminate TLS, translate HTTP/1.1 to HTTP/2, rewrite paths, normalize queries, decompress bodies, or inject headers. Changing connection/protocol layers can **indirectly** alter the canonical request.

| Scenario | HMAC Risk | Control |
|---|---|---|
| Gateway rewrites `/api/v1/orders` → `/internal/orders` | Client signs old raw path; backend sees new path | Verify client at ingress; if re-signing, sign the final raw path |
| Proxy normalizes `%2F` into `/` | MAC fails despite visually similar URIs | Explicitly define raw path/query contract, test end-to-end |
| Reordering query parameters or percent-encoding | Canonical diverges between sides | Never auto-sort/decode if contract specifies raw query |
| HTTP/1.1 chunked translated to HTTP/2 | Different framing; signing framing/`Content-Length` causes mismatches | Sign application-level body bytes and contract-normalized headers |
| Proxy decompresses/re-gzips body | Body SHA-256 differs | Define signing/verification point and `Content-Encoding` policy |
| HTTP/2 `:authority` differs from downstream `Host` | Authority unstable if arbitrary `Host` is signed | Specify authority/audience and proxy trust policy |
| Gateway forwards credential headers unselectively | Backend misidentifies key/hop or suffers header spoofing | Strip internal headers at ingress; emit fresh headers, re-sign per hop |
| HTTP parser disagreement on `Content-Length`/`Transfer-Encoding` | HTTP request smuggling, message boundary mismatch | Reject ambiguous framing at edge, harden parsers, keep stacks updated |
| Connection pooling across multiple backends | Stale default headers or wrong audience | Build signature, principal, and context per request; scope routes/keys |

In particular, the signing contract must cover fields that affect backend interpretation or enforce fixed policy checks. For example, if `Content-Type` and `Content-Encoding` are neither in the canonical string nor policy-pinned, they could be altered with a valid MAC, yielding two different interpretations of the body.

Never blindly trust Internet-supplied `X-Forwarded-*` or `Forwarded` headers to construct canonical requests; use only data sanitized/attested by a trusted reverse proxy. When a gateway re-signs internal requests, the backend should verify **audience** and MAC-protected client/tenant claims from the gateway, never inferring authority from unsigned headers.

## 10. Load Limiting and Preventing Resource Exhaustion

An HMAC verifier can have its resources attacked **before** authentication succeeds. An attacker needs no secret to open thousands of connections sending slow headers, huge bodies, or requests with random key IDs.

Complementary defense layers:

1. **Network/HTTP server layer:** cap connections, request header size, header timeout, idle timeout, HTTP/2 stream concurrency, request rate, and body size. Enforce ingress caps before classifying clients by `keyId`.
2. **Body layer:** cap size, total buffered memory, and concurrent body reads; leverage backpressure and cancellation handling. A 1 MiB *per-request* cap does not stop thousands of concurrent requests from occupying gigabytes.
3. **Credential lookup layer:** cap concurrent lookups, timeouts, and cache churn under random key IDs; prevent attackers from thrashing the registry/cache.
4. **Crypto layer:** use standard `Mac(HmacSHA256)`, deterministic canonicalization, bounded signature decoding, and constant-time comparison. Avoid extra allocations without skipping verification.
5. **Replay store layer:** atomic claim on TTL-bounded credential-scoped keys; cap pools/queues, and fail closed when nonces cannot be checked.
6. **Backend/pool layer:** cap pending acquires, max connections, per-route concurrency, and circuit breakers/backpressure per policy; prevent retry storms.
7. **Authenticated client quota layer:** only after establishing a trusted principal, apply per-tenant/per-client quotas. Before that, apply ingress/IP/network limits per threat model.

**Never rate-limit by `X-Key-Id` as a trusted identity before the MAC is verified.** Doing so lets an attacker spoof a partner's key ID and throttle that partner even though the partner sent nothing. For operations, you may record claimed key references in controlled internal logs, never as a principal.

### 10.1. Connection Exhaustion and HMAC DoS

Systems have multiple distinct bottlenecks: open connections, HTTP/2 streams, requests buffering bodies, coroutines/reactive subscriptions, Redis lookups, outbound pool leases, and business handler concurrency. Raising `maxConnections` without scaling or tuning downstream layers can simply shift bottlenecks to the backend or nonce store.

Set **concurrency budgets** and observe actual queueing points. On overload signals, apply backpressure, bound queues, reject early per policy, curb retries, and autoscale where appropriate. Never extend timeouts indefinitely to mask hung connections.

## 11. Observing Connection Handling Without Leaking HMAC Data

Separate **resource metrics**, **authentication metrics**, and **business metrics**:

| Group | Suggested Metrics | Interpretation |
|---|---|---|
| Ingress connections | Open/active/idle connections, accepted/rejected connections | HTTP server health; do not infer authenticated client counts |
| HTTP/2 | Active streams, stream resets/flow-control stalls if exposed | Detect multiplexing bottlenecks |
| Outbound pool | Active/idle connections, pending acquires, acquire timeouts | Detect queue/pool saturation |
| Network/TLS | Connect/TLS handshake durations, connection errors | RTT/infra/certificate issues |
| Body | Received bytes, rejected-by-size count, body read duration | Bandwidth/buffering pressure |
| HMAC | Verification duration histogram, success/failure by bounded reason | Signing errors and verification cost |
| Dependencies | Credential lookup/nonce store latency and errors | Identify infra-driven 503s |
| Security | Timestamp rejects, nonce replays, revoked-key requests | Distinguish integration bugs from attacks |
| Gateway | Upstream response duration, 502/503/504, and retry attempts | Backend connectivity |
| Authorization | 403 after HMAC success, tenant/scope policy denials | Do not blame HMAC |

Never put `nonce`, raw URI/query, signature, shared secret, request ID, or arbitrary key IDs into **metric labels**. For routes, use **route templates** like `/partner/orders/{id}` and bounded reason enums to avoid cardinality explosions. Security logs may capture request IDs and internal reasons under appropriate access controls; never log secrets, expected MACs, or full canonical strings containing sensitive data.

### 11.1. Reference Prometheus Queries

Metric names below are **hypothetical examples** for illustration; verify actual emitted instrument names from your exporter:

```promql
# Error rate waiting on backend connection pool (5m window).
sum(rate(hmac_gateway_pool_acquire_timeout_total[5m]))
```

```promql
# P95 HMAC verifier decision time from histogram buckets.
histogram_quantile(
  0.95,
  sum by (le) (
    rate(hmac_verify_duration_seconds_bucket[5m])
  )
)
```

```promql
# Nonce store errors: must be separated from nonce replays.
sum(rate(hmac_nonce_store_errors_total[5m]))
```

When reading P95, ensure sample counts are large enough and histogram buckets fit your latency range. Never average per-node P95s to obtain cluster-wide P95. Distinguish missing metric data from zero; dashboards should show scrape/exporter health, queue lag, and freshness timestamps.

### 11.2. Runbook: 401 Spikes Coinciding with Connection Errors

Structured investigation steps:

1. **Locate the failing hop:** client → gateway or gateway → backend? Is the backend verifying the client's signature or the gateway's signature?
2. **Inspect 401s by internal reason:** `invalid_mac`, `timestamp_window`, `nonce_replay`, `unknown_key`. Never guess from public status codes alone.
3. **Check pool/connect metrics:** pending acquires, connection resets, TLS handshake failures, backend 502/504s. These may be separate concurrent failures alongside 401s.
4. **Diff gateway/proxy changes:** raw path/query rewrites, encoding normalization, HTTP version translation, body compression/decompression. Canonical mismatches can appear after deploys without any key changes.
5. **Check nonces and retries:** did connection resets cause clients/gateways to resend the same nonce? Are attempts re-signed and backed by business idempotency?
6. **Check key rotation/revocation:** credential versions/cached state; connection reuse must never preserve stale principals/active keys.
7. **Act on root cause:** roll back bad rewrites, fix pools/timeouts/circuit breakers, fix clock/nonce handling, or help clients update signers. Never rotate secrets if evidence points purely to proxy bugs.

## 12. Benchmarking Connection Handling in Controlled Scenarios

Measure **before/after** using the same infrastructure, algorithms, bodies, client count, routes, and nonce policies. Never reuse one signature/nonce in a load test and conclude the pool caused high 401s: the replay guard is doing its job.

| Benchmark Scenario | Varied Parameter | What to Observe |
|---|---|---|
| HTTP/1.1 new connection per request | No TCP/TLS reuse | TCP/TLS cost, CPU, end-to-end p95 |
| HTTP/1.1 keep-alive | Connection reuse | Pool active/idle, req/s, latency |
| HTTP/2 multiplexing | Concurrent stream count | Flow control, stream resets, p95/p99 |
| Small pool ↔ large pool | `maxConnections`/pending acquire | Queue wait, saturation, upstream errors |
| Header-only GET, empty body | Small request size | Baseline HMAC/nonce overhead |
| POST JSON 4 KiB, 64 KiB, up to limit | Body size | Memory, body read time, MAC/digest cost |
| Valid / invalid HMAC mix | Early rejection ratio | Resource consumption, 401 mapping |
| Key lookup cache hit/miss | Credential registry latency | Auth time, cache staleness policy |
| Slow/disconnected Redis nonce store | Dependency behavior | Timeouts, 503, and fail-closed behavior |
| Gateway rewrite/compression | Canonical/body transformations | 401s, end-to-end correctness |
| Gateway retry on upstream reset | Single vs multiple outbound attempts | Nonce uniqueness, business idempotency |
| Key revoked mid keep-alive connection | Credential active state transition | New requests with old key must be rejected |
| Slow clients + large bodies | Slow/chunked/HTTP2 body reads | Open connections, memory, early close/drain behavior |

### 12.1. Test Execution Order

1. **Establish a correctness baseline:** signer creates fresh timestamps and random nonces per attempt; backend verifies exact raw URI/body; rate limits and resource policies are documented.
2. **Load long enough to warm pools:** run warmup and steady-state measurement; record hardware, network RTT, TLS policy, HTTP version, concurrency, and body sizes.
3. **Measure across dimensions:** p50/p95/p99 latency, throughput, 401/403/413/429/5xx, CPU, GC, memory, file descriptors, active connections, pending acquires, Redis latency.
4. **Probe near saturation:** ramp concurrency carefully and watch queues/timeouts rather than only peak throughput. Monitor error budgets without overloading unauthorized environments.
5. **Inject faults:** drop Redis, reset backend connections, fail TLS, restart gateway, rotate/revoke keys, send over-limit bodies, and replay nonces.
6. **Verify invariants:** bad-MAC requests never reach handlers; HTTP statuses reflect root causes; revoked keys never bypass; duplicate nonces never succeed across nodes; zero pooled-buffer leaks.
7. **Evaluate trade-offs:** a configuration with higher throughput yet terrible p99 or fail-open anti-replay **fails**.

### 12.2. Hypotheses Worth Verifying

- When many small requests cross networks with noticeable RTT, keep-alive usually cuts connection setup cost and improves latency; real measurement quantifies the gain.
- If traffic is mostly large JSON bodies, CPU/GC/buffer memory and body read time can dominate HMAC computation; do not micro-optimize `Mac` before measuring.
- If Redis is the bottleneck, raising `maxConnections` toward the backend will not fix `nonce claim` latency.
- With HTTP/2, fewer TCP connections do not necessarily mean fewer concurrent requests; monitor stream concurrency and flow control.
- If auth failures spike after a proxy release, inspect canonical requests and body transformations before blaming clients.
- Holding pooled connections too long can raise errors from network idle timeouts; tune idle eviction or keepalives and measure reset rates.

## 13. Integrated Practice Lab

Suppose a system comprises:

- Clients signing `POST /api/v1/orders` with HMAC-SHA256; canonical request covers method, raw path/query, timestamp, nonce, and body SHA-256.
- Spring Cloud Gateway verifying client HMAC, enforcing Redis anti-replay, rewriting `/api/v1/orders` to `/internal/orders`, and re-signing requests to the backend with a separate secret.
- A Spring WebFlux backend verifying the gateway signature, attaching the verified client/tenant to Reactor Context, and checking order permissions.
- A gateway-to-backend connection pool; clients may use HTTP/1.1 keep-alive or HTTP/2.

Carry out these steps:

1. **Define the signing contract at each hop.** Specify method, raw URI, body bytes, key ID, audience, timestamp, and nonce. Re-sign after all final transformations.
2. **Configure resource bounds.** Choose header/body size limits, concurrent request budgets, HTTP/2 streams, pool size/queue/timeouts, and Redis timeouts; explain what each limit protects.
3. **Protect request scope.** Send two requests from different clients over the same connection. Verify principals and authorities never mix. Send a bad-MAC request on the same connection and confirm 401.
4. **Test body handling.** Send small JSON, near-limit, over-limit, slow bodies, chunked transfers, raw queries with `%2F`, and HTTP/2 requests. Verify digest/canonical output and memory.
5. **Test retries.** Deliberately reset a connection after the backend may have processed it. Replay per policy with a new nonce while keeping the business idempotency key; confirm only one order exists.
6. **Test revocation.** Revoke an old key while the client holds an open TCP/TLS connection. New requests with the revoked key must fail even on the live connection; observe cache freshness and logs.
7. **Benchmark.** Compare no pooling, keep-alive, HTTP/2, and multiple pool sizes; collect p95/p99, active connections, pending acquires, buffered bytes, auth decision latency, and Redis errors.
8. **Diagnose failure scenarios.** When gateway rewrites spike 401s, prove canonical mismatch from raw path. When Redis drops, confirm an infrastructure error (never masquerading as invalid HMAC).

### Self-Assessment Questions

1. Why do TLS/mTLS or sharing a keep-alive connection not allow skipping HMAC verification on the next request?
2. Why does increasing max TCP connections alone fail to guarantee higher throughput when HTTP/2 multiplexes streams per connection?
3. Do HTTP/1.1 chunked bodies and application-level WebFlux bodies expose identical framing? Which bytes should the signing contract pick?
4. Why must `DataBufferUtils.join` be bounded and pooled buffers released after reading?
5. When returning 401 early before reading the body, why isn't the connection automatically safe for immediate reuse?
6. Distinguish `pool acquire timeout`, `nonce replay`, and `invalid MAC` by HTTP status class.
7. Why must a new request on an existing connection still check for revoked credentials?
8. Why doesn't a connection reset while sending a payment prove the backend never executed the payment?
9. Why do retries need fresh timestamps/nonces yet keep the same idempotency key?
10. When 401s spike after enabling a reverse proxy, which bytes and headers should you inspect before rotating secrets?

**Expected outcome:** learners can operate HTTP connection handling for HMAC authentication with keep-alive, pooling, HTTP/2, body limits, backpressure, timeouts, and controlled retries; preserve **per-request** HMAC verification, freshness, and authorization; pinpoint connection/pool/nonce-store bottlenecks; measure performance accurately; and never trade security for throughput.
