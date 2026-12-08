# Connection, Request Rate, and Per-Client Resource Limits

In the **RUNTIME_NETWORK_ENGINE_NETTY** module, Netty enables building asynchronous clients/servers based on `EventLoop`, `Channel`, pipeline handlers, codecs, and TCP/UDP transports. Precisely because every connection and message can generate new work, a buggy or malicious client sending excessive data can exhaust file descriptors, memory, CPU, business worker threads, or database connections. **Protocol protection** requires bounding resources across multiple layers, from connection acceptance through request completion.

This lesson focuses on three questions: *how many connections may one client hold*, *how many requests may it send within a time window*, and *how many resources may it occupy while executing*. These are three distinct caps; limiting requests per second alone will not stop a client from opening thousands of idle sockets, nor stop a single request from consuming too much memory.

## 1. Learning Objectives

After this lesson, you can:

- Distinguish **connection limit**, **request rate limit**, **in-flight limit**, and **resource quota**; choose appropriate keys by IP, verified identity, Channel, and global system.
- Place limits at the right positions in the Netty pipeline, including pre-TLS, frame decoding, authentication, and business processing.
- Write connection-limiting and simple token-bucket handlers that update counters safely across multiple `EventLoop`s.
- Use `Channel.isWritable()`, queue bounds, timeouts, and reference counting to avoid overload and `ByteBuf` leaks.
- Design quota-exceeded responses, observe metrics, and test abuse, slow connections, NAT, proxies, and multi-node scenarios.

## 2. Starting from Threat Model and Resource Budget

An endpoint accepting TCP frames up to 64 KiB can be overloaded in several ways:

1. **Connection flood:** clients open many Channels yet send almost no data; each Channel still consumes sockets, pipeline objects, and TLS state.
2. **Request flood:** clients hold a few connections yet push tens of thousands of requests/second; decoders, authentication, and business handlers all work nonstop.
3. **Slow client / slowloris:** clients trickle headers/frames very slowly or read responses slowly, holding resources and buffers long-term.
4. **Large payload / decompression bomb:** a single request has abnormal size, field count, nesting depth, or expansion ratio.
5. **Expensive request:** low rate, yet each query consumes seconds of CPU, connection pools, or external service calls.
6. **Retry storm:** many clients auto-retry simultaneously after failures; total load spikes right when the server is weakest.
7. **High-cardinality identity:** clients fabricate many IDs/source addresses, causing quota tracking tables to grow unboundedly.

Every resource needs a **finite, well-unitized budget with a reclamation mechanism**.

| Limit Type | Illustrative Example | Protects Against | When Reclaimed |
| --- | --- | --- | --- |
| Open connections per IP | Max 20 Channels/IP | Socket and pipeline-state floods | On Channel close or handler removal from pipeline |
| Server-wide concurrent connections | Max 10,000 Channels | File descriptor, heap/TLS exhaustion | On Channel close |
| In-flight TLS handshakes | Max 200 server-wide, 10 s timeout | CPU and state exhaustion during TLS handshakes | On handshake completion, failure, or timeout |
| Request rate per principal | 5 requests/s, burst 20 | Command floods over legitimate connections | Tokens refill over time |
| In-flight requests | Max 8 in-flight/client | Slow requests tying up CPU/DB | When logic finishes or is canceled |
| Frame size | Max 64 KiB/frame | Buffer bloat and parsing huge payloads | When frame processing completes |
| Pending outbound data | High/low `WriteBufferWaterMark` | Slow-reading clients, growing outbound | When data flushes and frees |
| Per-client queue capacity | Max N items and M bytes | Unbounded queue growth | On dequeue, cancel, or timeout |
| Total memory budget | Process-level alerts/limits | Many small clients accumulating into OOM | Across buffer and job lifecycles |

**Numbers in the table are illustrative assumptions, not universal defaults or recommendations.** Choose thresholds from traffic measurements, CPU capacity, file descriptor limits, message sizes, SLAs, and load tests; separate normal traffic, bursts, and incident headroom.

An initial estimation example: if each Channel holds an average of 48 KiB of state and each in-flight request holds 80 KiB, then 10,000 Channels plus 10,000 in-flight requests occupy roughly 1.22 GiB for just those two state groups (10,000 × (48 + 80) KiB), excluding TLS native memory, direct buffers, threads, caches, and other overhead. Measure real footprints rather than assuming estimates are fixed.

## 3. Identifying the Right "Client" Key for Quotas

**One Channel does not equal one user; one IP does not equal one client.** Choose the rate-limiting key by stage:

| Stage | Available Key | Limitations |
| --- | --- | --- |
| Pre-TLS and pre-auth | Peer IP/socket address | May be NAT, proxy, load balancer; real user unknown |
| After valid TLS client certificate | Verified certificate identity | Must verify trust chain and map principal properly |
| After token/session auth | Server-verified `tenantId`/`userId`/`clientId` | Never take raw values from unverified headers/bodies |
| On one connection | `ChannelId` | Client can open multiple Channels to bypass quota |
| System-wide | Total Channels, requests, bytes, pools | Does not guarantee per-client fairness |

Apply **multiple layers**: bound very early by peer IP to curb pre-auth abuse; post-auth, bound further by principal/tenant as well as server-wide totals. Combine *per-client* and *global limits* so many clients acting together cannot bring down the server.

Cases that must be considered:

- **NAT/CGNAT:** many legitimate users share one IP. Overly low per-IP limits cause false blocks; combine with account-based quotas and suitable burst policies.
- **IPv6:** a client can rotate addresses within the same prefix; choose per-address or per-prefix policies when justified, avoiding overly broad prefixes that cause collateral blocks.
- **Reverse proxy / load balancer:** `channel.remoteAddress()` is usually the proxy. Trust `X-Forwarded-For`, `Forwarded`, or PROXY protocol only if connections come from trusted proxies with strict parser/hop-chain rules. Never trust self-declared headers from Internet clients.
- **One user, multiple devices:** if a total user quota is needed, track it on a shared principal; `Channel.attr(...)` stores only a single Channel's identity.
- **Multi-tenant:** quotas may span tenant, user, and global levels. Do not let one tenant exhaust the pool while each individual user stays below limit.

When no trusted identity can be determined, apply policies to the connecting peer and/or reject unauthenticated requests. For UDP, there is no per-client Channel lifecycle like TCP; limit by datagram endpoint/identity with anti-spoofing rather than "counting UDP connections".

## 4. TCP Connection Limits: Block Early and Reclaim Counts Accurately

Netty usually creates one child `Channel` per TCP connection on the server. A shared handler can sit at the head of the pipeline to check active Channels per IP before proceeding to TLS and costlier steps. **Global limits** should use a dedicated counter in the admission layer; the example below intentionally illustrates **per-IP quota** logic.

### 4.1. Handler Managing Active Connections per IP

The handler below uses `ConcurrentHashMap.compute(...)` to atomically increment/decrement per IP key. Each channel records its counted IP in an `AttributeKey` to guarantee decrementing at most once, even if the handler is removed before the Channel closes.

~~~java
import io.netty.channel.ChannelHandler;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInboundHandlerAdapter;
import io.netty.util.AttributeKey;
import java.net.InetAddress;
import java.net.InetSocketAddress;
import java.net.SocketAddress;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.atomic.AtomicBoolean;

@ChannelHandler.Sharable
public final class IpConnectionQuota extends ChannelInboundHandlerAdapter {
    private static final AttributeKey<InetAddress> COUNTED_IP =
            AttributeKey.valueOf("ipConnectionQuota.countedIp");

    private final int maxPerIp;
    private final ConcurrentHashMap<InetAddress, Integer> counts =
            new ConcurrentHashMap<>();

    public IpConnectionQuota(int maxPerIp) {
        if (maxPerIp <= 0) throw new IllegalArgumentException("maxPerIp");
        this.maxPerIp = maxPerIp;
    }

    @Override
    public void channelActive(ChannelHandlerContext ctx) {
        SocketAddress address = ctx.channel().remoteAddress();
        if (!(address instanceof InetSocketAddress)) {
            ctx.close();
            return;
        }

        InetAddress ip = ((InetSocketAddress) address).getAddress();
        if (ip == null) {
            ctx.close();
            return;
        }

        AtomicBoolean admitted = new AtomicBoolean(false);
        counts.compute(ip, (key, count) -> {
            int current = count == null ? 0 : count;
            if (current >= maxPerIp) return count;
            admitted.set(true);
            return current + 1;
        });

        if (!admitted.get()) {
            ctx.close();                 // Count not incremented, so no decrement needed
            return;
        }

        ctx.channel().attr(COUNTED_IP).set(ip);
        ctx.fireChannelActive();          // Propagate only admitted clients
    }

    private void release(ChannelHandlerContext ctx) {
        InetAddress ip = ctx.channel().attr(COUNTED_IP).getAndSet(null);
        if (ip != null) {
            counts.computeIfPresent(ip,
                (key, count) -> count <= 1 ? null : count - 1);
        }
    }

    @Override
    public void channelInactive(ChannelHandlerContext ctx) {
        release(ctx);
        ctx.fireChannelInactive();
    }

    @Override
    public void handlerRemoved(ChannelHandlerContext ctx) {
        release(ctx);                     // Guard against early handler removal
    }
}
~~~

This example has an important property: increments/decrements for the same IP execute inside `compute`/`computeIfPresent`, while `getAndSet(null)` ensures only one cleanup path decrements. This is a **single-JVM** model. Across multiple server instances, each instance maintains its own counts, and cluster-wide caps require additional coordination.

**Additions needed for production:**

1. Enforce **global channel count** and concurrent handshakes; if many distinct IPs flood simultaneously, per-IP quotas alone are insufficient.
2. Place quota guards before expensive handlers; restrict resources allocated during accept/TLS.
3. Define over-limit behavior: close early, or reject per protocol if already ready and resources allow replying.
4. Set deadlines for unauthenticated connections, TLS handshakes, incomplete frames, and idle channels. Never hold slots forever just because the socket stays open.
5. Test races between `channelActive`, rapid close, handler removal, and shutdown; verify counters return to 0. When handlers sit in different pipelines, use non-conflicting attribute keys.
6. Monitor quota key counts; when source addresses churn rapidly, total connection/handshake caps and network-edge controls must also participate.

**`ServerBootstrap.option(ChannelOption.SO_BACKLOG, n)` does not replace connection quotas**: backlog relates to the OS TCP accept queue, not active Channel counts. Also never rely solely on thread count: Netty can serve many Channels on a single EventLoop.

## 5. Request Rate Limits: Token Bucket per Principal

A client holding a single admitted Channel can still send thousands of messages over it. Connection limits do not cap **rate**. Token bucket is a simple algorithm:

- Bucket capacity is `B` tokens (burst capacity).
- Tokens refill at rate `r` tokens/second, capped at `B`.
- Each valid request consumes a token; when insufficient tokens remain, the request is rejected or bounded-delayed.
- With `B = 20`, `r = 5/s`, a client can burst up to 20 requests when full and sustain roughly 5 requests/s on average absent other load.

Formula at time `t`:

~~~text
tokens = min(B, tokens + (t - lastRefill) * r)
if tokens >= cost:
    tokens -= cost
    allow
else:
    reject_or_queue_with_deadline
~~~

Use a monotonic clock (`System.nanoTime()`) for elapsed time to avoid system-clock jumps. Bucket data must be synchronized if multiple `EventLoop`s access the same principal's quota.

### 5.1. Netty Handler After Decoding *One Frame = One Request*

The example assumes a `ByteBuf` emitted by `LengthFieldBasedFrameDecoder` represents **exactly one complete request**. If the app codec packs multiple requests in one frame, move rate limiting to the post-split message layer; if one request spans multiple frames, do not charge every frame as a separate request. The client identifier is set into `Channel.attr` by a trusted authentication handler.

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.channel.ChannelHandler;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInboundHandlerAdapter;
import io.netty.util.AttributeKey;
import io.netty.util.ReferenceCountUtil;
import java.net.InetSocketAddress;
import java.net.SocketAddress;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.atomic.AtomicBoolean;

@ChannelHandler.Sharable
public final class RequestTokenBucket extends ChannelInboundHandlerAdapter {
    public static final AttributeKey<String> AUTH_CLIENT_ID =
            AttributeKey.valueOf("auth.clientId");

    private static final double BURST = 20.0;
    private static final double REFILL_PER_SECOND = 5.0;

    private static final class Bucket {
        double tokens;
        long updatedNanos;

        Bucket(long now) {
            tokens = BURST;
            updatedNanos = now;
        }
    }

    private final ConcurrentHashMap<String, Bucket> buckets =
            new ConcurrentHashMap<>();

    @Override
    public void channelRead(ChannelHandlerContext ctx, Object msg) {
        if (!(msg instanceof ByteBuf)) {
            ctx.fireChannelRead(msg);
            return;
        }

        String clientId = ctx.channel().attr(AUTH_CLIENT_ID).get();
        // Never take clientId from unauthenticated payload/headers.
        if (clientId == null) {
            SocketAddress address = ctx.channel().remoteAddress();
            if (!(address instanceof InetSocketAddress)
                    || ((InetSocketAddress) address).getAddress() == null) {
                ReferenceCountUtil.release(msg);
                ctx.close();
                return;
            }
            clientId = "ip:" + ((InetSocketAddress) address).getAddress()
                    .getHostAddress();
        } else {
            clientId = "principal:" + clientId;
        }

        long now = System.nanoTime();
        AtomicBoolean allowed = new AtomicBoolean(false);
        buckets.compute(clientId, (key, bucket) -> {
            Bucket state = bucket == null ? new Bucket(now) : bucket;
            double seconds = Math.max(0L, now - state.updatedNanos) / 1e9;
            state.tokens = Math.min(
                    BURST, state.tokens + seconds * REFILL_PER_SECOND);
            state.updatedNanos = now;

            if (state.tokens >= 1.0) {
                state.tokens -= 1.0;
                allowed.set(true);
            }
            return state;
        });

        if (allowed.get()) {
            ctx.fireChannelRead(msg);      // Transfer ownership downstream
        } else {
            ReferenceCountUtil.release(msg); // Must release ByteBuf when rejecting
            ctx.close();                   // Example chooses to close connection
        }
    }
}
~~~

This snippet is only **an illustrative quota layer**, not a complete rate-limiting system:

- `ConcurrentHashMap.compute` creates a short critical section per key. Never perform I/O, sleep, DB queries, or CPU-heavy logic inside this callback; the EventLoop must keep serving other Channels.
- Per-principal buckets **do not disappear automatically when a Channel closes**; production systems need key count caps and idle-bucket eviction. Eviction must synchronize with concurrent arrivals so quota state is not lost unexpectedly.
- Also add **pre-auth per-IP quotas** and global rate limits to mitigate brute-force or account rotation. Falling back to IP only when principal is null is insufficient for protecting the entire auth phase.
- The example charges by **request count** without weighting endpoints. Use `cost = 1` for cheap reads and `cost = 5` for expensive queries, combined with concurrency caps.
- The example **closes the Channel** when tokens run out to keep code short and ensure message cleanup. A protocol with standard error replies can return `RATE_LIMITED` (or HTTP 429 with `Retry-After`) and continue or close per policy; never silently drop if callers wait until timeout.
- Never create unbounded buckets from attacker-supplied IDs. Authentication, state-table memory caps, and eviction strategies are part of the design.

### 5.2. Difference Between Rate and Concurrency

Suppose one request takes 10 seconds to process and a client sends 5 requests/s. Even within rate limits, after 10 seconds roughly 50 requests from that client may be in flight simultaneously. Therefore add a semaphore/counter:

~~~text
onRequest(client, request):
    if not rateBucket(client).tryConsume(cost(request)):
        reject(RATE_LIMITED)
        return

    if not inFlightCounter(client).tryAcquire(maxInFlight):
        reject(TOO_MANY_CONCURRENT_REQUESTS)
        return

    try:
        runBusinessAsync(request).whenComplete(result, error):
            inFlightCounter(client).releaseOnce()
            sendResultOrError(result, error)
    catch immediateFailure:
        inFlightCounter(client).releaseOnce()
        rejectOrFail(immediateFailure)
~~~

`tryAcquire` and `releaseOnce` must be safe on timeout, cancellation, error callbacks, and Channel close. Do not release in-flight immediately upon `writeAndFlush` of the **inbound request** (or before business completion): sending a response is not always the end of all processing resources, and background jobs may still be running. If jobs continue after client disconnect, maintain an independent cancellation/reclamation policy.

If one request spawns multiple subtasks, quotas must also account for DB pool concurrency, HTTP client pools, and background tasks. Rate limiters do not replace circuit breakers, bulkheads, or execution timeouts.

## 6. Blocking Large Payloads at the Decoder Layer

Netty receives TCP data as a **byte stream**: one `channelRead` may contain part of a header, a whole message, or many messages. Never infer request size from individual socket read sizes. Enforce framing and frame limits.

Example binary protocol with a 4-byte payload length header (big-endian) followed by payload:

~~~java
import io.netty.channel.ChannelPipeline;
import io.netty.handler.codec.LengthFieldBasedFrameDecoder;
import io.netty.handler.ssl.SslHandler;

void configure(ChannelPipeline p,
               IpConnectionQuota connectionQuota,
               RequestTokenBucket rateQuota,
               SslHandler ssl,
               io.netty.channel.ChannelHandler auth,
               io.netty.channel.ChannelHandler business) {
    // Admission before CPU/heap-intensive application stages.
    p.addLast("connectionQuota", connectionQuota);
    ssl.setHandshakeTimeoutMillis(10_000);
    p.addLast("tls", ssl);

    // maxFrameLength includes the 4-byte length field.
    p.addLast("frame", new LengthFieldBasedFrameDecoder(
            64 * 1024, 0, 4, 0, 4, true));

    p.addLast("authentication", auth);
    p.addLast("requestQuota", rateQuota);
    p.addLast("business", business);
}
~~~

`LengthFieldBasedFrameDecoder` with `maxFrameLength` prevents buffering gigantic frames. When length exceeds the cap, the decoder emits `TooLongFrameException`; the app must handle it per policy, typically recording metrics and closing the Channel. Do not log full rejected payloads.

Other layers still need quotas:

- **TLS:** handshake timeouts and concurrent handshake limits; aborted handshakes burn CPU and state. When TLS terminates at an edge proxy, still protect the protocol behind the proxy.
- **Authentication:** rate-limit failed attempts per IP/principal; never run expensive password/token verification directly on the EventLoop if blocking steps exist. When offloading, bound queues and thread pools.
- **Codecs:** cap string lengths, field counts, object counts, nesting depth, batch sizes, and total decompressed bytes. `maxFrameLength` alone does not prevent decompression bombs.
- **Aggregation:** for HTTP/WebSocket, apply HTTP aggregator/WebSocket frame/handshake limits appropriate for your Netty version; never aggregate unbounded bodies before checking sizes.
- **Slow reads:** `IdleStateHandler` detects inactivity, yet a client sending 1 byte steadily can evade idle timeouts. Headers/frames need **absolute completion deadlines**, minimum byte/second rates, or suitable read-timeout policies.
- **UDP:** limit datagram sizes, packet rates, and parsing CPU per source; do not apply TCP's `channelActive/channelInactive` lifecycle model directly to endpoints.

Whenever closing a Channel while messages still reference `ByteBuf`s, know which component owns each buffer and release it exactly once. `SimpleChannelInboundHandler` auto-releases messages it handles; `ChannelInboundHandlerAdapter` does not auto-release inbound messages. Calling `ctx.fireChannelRead(msg)` transfers ownership downstream; dropping inside an adapter requires `ReferenceCountUtil.release(msg)` when applicable.

## 7. Backpressure and Per-Client Memory Budgets

A server can overload even at low request rates: clients reading responses slowly keep outbound writes from draining. Netty provides `Channel.isWritable()` and `channelWritabilityChanged()` based on outbound buffer watermarks. Example:

~~~java
import io.netty.channel.ChannelOption;
import io.netty.channel.WriteBufferWaterMark;

serverBootstrap.childOption(
    ChannelOption.WRITE_BUFFER_WATER_MARK,
    new WriteBufferWaterMark(32 * 1024, 64 * 1024)
);
~~~

High 64 KiB and low 32 KiB thresholds are examples. When pending outbound bytes cross the high watermark, the Channel normally becomes non-writable; when drained below the low watermark, writability returns. This is a **backpressure signal**, not a hard memory cap across all client data.

A handling strategy includes:

1. When `!channel.isWritable()`, pause or throttle outbound producers instead of creating thousands more `ByteBuf`s.
2. Bound queues by **message count, total bytes, and age**; once exceeded, fail fast, drop per contract, or close the Channel.
3. When `channelWritabilityChanged()` signals writable again, resume flushing in small batches so the EventLoop can serve other work.
4. Use `ChannelConfig.setAutoRead(false)` or controlled `channel.read()` to slow **inbound** traffic; ensure a re-enable path to prevent deadlock/starvation. `AUTO_READ` does not immediately stop peers from sending data.
5. Track `pendingOutboundBytes`, in-flight counts, allocator usage, and queue wait times; checking `isWritable()` alone is insufficient.

**Reference-counting note:** a `ByteBuf` with ref count > 0 continues occupying native/direct memory. When requests are rate-limited, timed out, or canceled in queues, cleanup paths must release the proper owner; never release a buffer already forwarded downstream, and never forget to release a `retain()`ed buffer. `ResourceLeakDetector` can assist in tests, yet does not replace disciplined ownership.

## 8. Coordinating Quotas Across Multiple Nodes

`ConcurrentHashMap` counters and token buckets in these examples track state **within one process**. With 4 nodes each allowing 20 requests/s/node, a balanced client can send roughly 80 requests/s across the cluster. Options for cluster-wide enforcement:

| Approach | Advantage | Trade-off |
| --- | --- | --- |
| Quotas at API gateway / reverse proxy | Blocks at edge, reduces Netty server load | Must trust identity headers and block paths bypassing gateway |
| Sticky routing per client | Keeps local quotas accurate for most requests | Uneven load, node restarts reset state |
| Shared rate-limit service or atomic Redis | Shares buckets/counters across the cluster | Adds latency, dependency failure modes, needs fallbacks and TTLs |
| Local quota + coarse global guard | Low latency, reduces backend load | Cluster cap is only approximate in some cases |

With Redis/Lua or a quota service, "read bucket → check → deduct token" must be atomic for accuracy under concurrency. Call Redis via async clients with timeouts and circuit breakers; **never perform blocking I/O on a Netty EventLoop**. Define behavior when the quota store fails: fail-open, fail-closed, or local fallback quotas depending on endpoint and risk. Each policy trades off safety versus availability.

Set TTLs on keys, cap principal table growth, and avoid per-IP/user metric labels that explode cardinality. Never default to fail-open on sensitive side-effecting APIs, nor blindly default to fail-closed on all public traffic.

## 9. Over-Limit Responses and Avoiding Self-Inflicted Retry Storms

Rejection behavior should depend on **stage** and **protocol**:

| Stage | Typical Action |
| --- | --- |
| Pre-TLS / pre-authentication | Reject or close Channel early; avoid expensive replies |
| Request-response protocol ready | Return explicit quota error (HTTP 429 or `RATE_LIMITED` per protocol) |
| Server-wide overload | Controlled load shedding; e.g., 503/`SERVER_BUSY` per protocol |
| Payload over max frame or malformed | Reject/close; avoid parsing or echoing huge payloads |
| Very slow reading client | Backpressure, queue caps, timeout then close if needed |

If the protocol supports `Retry-After` or backoff hints, return policy-aligned values that prevent clients from retrying in lockstep. Netty clients must also use exponential backoff + jitter and **deadlines/retry budgets**; synchronized retries worsen overload. Running out of tokens does not prove prior requests were not processed; if errors happen after sending, apps still need correlation IDs/idempotency to determine business outcomes.

Quota responses must not leak sensitive data, detailed internal state, or information allowing identity guessing. Distinguish user quotas, auth failures, and app errors for accurate logging and monitoring.

## 10. Deployment Scenario: Command Service over TCP/TLS

Suppose a Netty server accepts device/app requests with client auth and a downstream business service. Sample **example parameters**:

- Per IP: max 20 open Channels.
- Global: max 5,000 Channels and 100 concurrent TLS handshakes.
- Post-auth: 5 requests/s/client, burst 20; max 8 in-flight requests/client.
- Payload: max 64 KiB frame, max 10 commands per batch, max JSON depth 16.
- Timeouts: max 10 s TLS handshake; frames must finish within a dedicated deadline.
- Queues: max 50 requests or 2 MiB per client, whichever hits first.

Defense flow:

~~~mermaid
flowchart TD
    A[TCP accept] --> B{Per-IP & global channel quota?}
    B -->|No| X[Close early]
    B -->|Yes| C{TLS handshake quota & timeout?}
    C -->|No| X
    C -->|Yes| D[Frame decoder with max length]
    D --> E{Valid frame within deadline?}
    E -->|No| X
    E -->|Yes| F[Authentication & pre-auth per-IP rate]
    F --> G{Valid principal?}
    G -->|No| Y[Reject / limit auth attempts]
    G -->|Yes| H{Principal rate bucket has tokens?}
    H -->|No| Z[Return quota error or close]
    H -->|Yes| I{In-flight & memory budget left?}
    I -->|No| Z
    I -->|Yes| J[Async processing with deadline]
    J --> K[Release in-flight, buffers, and state]
~~~

Suppose one device opens 30 connections from the same IP. The first 20 may be admitted if below the global cap; the next 10 close immediately at admission. Another device holds one valid connection yet fires 30 consecutive requests: the token bucket permits a burst up to 20 and rejects the rest until tokens refill. If all 20 run slowly, the in-flight cap of 8 shields the downstream service; excess requests must be rejected or wait in bounded queues per contract.

**Notable detail:** closing a Channel on rate violation does not automatically cancel an offloaded business task. Wire up cancellation/deadlines, handle late callbacks, and clean up pools, buffers, and quotas even after the socket drops.

## 11. Testing and System Observability

In Netty, `EmbeddedChannel` tests pure handlers and reference counting; kernel accept queues, real TLS handshakes, many TCP sockets, and multi-node load require separate integration/load tests.

| Test Scenario | Passing Criteria |
| --- | --- |
| Exactly `maxPerIp` concurrent Channels | Admitted up to limit; next Channel rejected |
| Channel closes or handler removed | Count decrements exactly once, never negative or leaked |
| Two EventLoops concurrently accept same IP | Total active never exceeds limit due to increment race |
| Multiple requests on one Channel | Rate limiter counts decoded requests, not TCP packets |
| Burst 20 requests, then refill | Bucket allows burst within cap and refills by elapsed time |
| Exceed rate with ref-counted `ByteBuf` | Dropped messages released; allowed messages transfer ownership cleanly |
| Attacker sends oversized length frame | Decoder rejects early without buffering unbounded payload |
| Slowloris trickling small bytes | Frame/handshake completion deadlines still trigger |
| Client disconnects mid-business task | In-flight slot and buffers reclaimed once per lifecycle |
| Client reads responses very slowly | Write buffers and queues stay bounded; backpressure engages |
| Account hits multiple nodes | Cluster quota follows chosen design, not multiplied silently by node count |
| Quota store times out or fails | Configured fallback engages without blocking EventLoop |

Metrics should split by cause:

- `active_channels`, `rejected_connections_total{reason}`, `tls_handshake_inflight`, and `tls_handshake_timeout_total`.
- `requests_total{operation}`, `rate_limited_requests_total{rule}`, `inflight_requests`, and `request_duration_seconds`.
- `frame_too_large_total`, `queue_depth`, `queued_bytes`, `channel_nonwritable_total`, and direct/heap memory usage.
- `quota_backend_errors_total`, `quota_fallback_total{policy}`, client retry ratio, and upstream timeouts.

Avoid putting `userId`, tokens, IPs, or raw `requestId`s into high-cardinality metric labels; for investigation, use bounded/privacy-safe logs, trace IDs, and sampling. Alerts should combine rejection rates, actual saturation, and request latency; high blocks may mean guards are working or thresholds are set too tightly.

## 12. Pre-Production Design Checklist

1. Choose quotas by stage: **peer IP pre-auth**, **principal/tenant post-auth**, and **global caps** for system resources.
2. Separate **connection count**, **request rate**, **in-flight count**, **frame size**, **queued bytes**, and **memory usage**.
3. Trust only authenticated client identities or verified proxies; account for NAT, IPv6, and multi-node distribution.
4. Enforce quotas **before** expensive decoding, authentication, or business steps wherever possible.
5. Use atomic algorithms across EventLoops; clean up slots, idle token buckets, tasks, and `ByteBuf` lifecycles properly.
6. Set deadlines on handshakes, slow frames, and business work; cancel or reclaim resources when connections drop.
7. Bound every queue by count, bytes, and deadline; respond to `Channel.isWritable()` and backpressure signals.
8. Define quota error codes, backoff/retry behavior, and rate-limit backend fallbacks; test burst and failure scenarios.
9. Observe metrics per rule, test for leaks/reference-counting bugs, and verify load shedding above design capacity.

**Self-check question:** a client sends only 2 requests/second, well under a 5 requests/second rate limit, yet each request holds a 30-second task. Is the system safe? **Not necessarily.** Over time many requests accumulate in flight despite valid rates. You must also add concurrency caps, deadlines, queue bounds, and resource budgets for those tasks.
