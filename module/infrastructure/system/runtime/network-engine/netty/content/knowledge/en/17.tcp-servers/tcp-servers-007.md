# Limiting Connections by Server and Identity

A TCP server cannot sustain an unlimited number of connections. Every Channel consumes a socket and OS resources, pipeline handlers, EventLoop scheduling, decoder cumulation, ByteBufs, TLS state, session metadata, and possibly pending requests/responses. With only a global limit, one client can consume most of the resources. With only an IP limit, many users behind a shared NAT can block each other, while an attacker can also distribute connections across many addresses.

Admission control therefore usually needs multiple layers: **a server-wide limit**, **a pre-authentication peer-address limit**, and **an authenticated-identity limit**. Each connection is granted a quota lease and must return that lease exactly once when the Channel closes. These limits must coordinate with handshake timeouts, in-flight request limits, backpressure, memory caps, and cluster-level quotas if the server runs multiple instances.

This lesson belongs to the **TCP server** chapter of module `RUNTIME_NETWORK_ENGINE_NETTY`. The module teaches how to build asynchronous clients/servers with Netty, understanding EventLoop, Channel, pipeline handlers, codecs, and TCP/UDP; while managing ByteBuf, reference counting, backpressure, TLS, EmbeddedChannel, and avoiding blocking the EventLoop. This lesson focuses on limiting connections by server and identity, safe implementation in Netty 4.x, and testing quota lifecycles.

## 1. Why Must Connections Be Limited?

A connection is not just a socket. In a Netty server, each Channel can pull in:

- Socket and OS resources.
- Channel objects, pipelines, handlers, and metadata.
- EventLoop registration and pending tasks.
- Decoder cumulation, inbound/outbound ByteBufs, and TLS buffers.
- Session, principal, request map, and timeouts.
- Backend work queues, pending outbound responses, and asynchronous callbacks.

If the server accepts unlimited connections, resources can exhaust before CPU reaches high utilization. The server can hit open file/socket errors, direct memory growth, heap pressure, EventLoop lag, or congested backend queues.

~~~text
Client connections
       |
       v
+--------------------------+
| TCP listener / accept    |
+--------------------------+
       |
       v
+--------------------------+
| Global server quota      |  total Channels
+--------------------------+
       |
       v
+--------------------------+
| Pre-auth IP quota        |  verified network source
+--------------------------+
       |
       v
+--------------------------+
| TLS + protocol handshake |
+--------------------------+
       |
       v
+--------------------------+
| Authentication           |
+--------------------------+
       |
       v
+--------------------------+
| Per-identity quota       |  tenant + principal
+--------------------------+
       |
       v
+--------------------------+
| Active session           |
+--------------------------+
~~~

**Connection limits do not replace request limits.** A client opening only one connection can still send thousands of concurrent requests, hold many responses, or produce huge payloads. Conversely, a legitimate client may need multiple valid connections across multiple devices or workflows. Clearly identify which resource is being bounded.

## 2. Three Quota Layers Commonly Needed

### 2.1. Server-Wide Limit

Limits the total number of Channels a server process accepts to maintain. For instance, the server allows at most 20,000 concurrent connections. When reached, new connections are rejected or closed early per policy.

The global limit protects total process resources, but does not prevent one IP or one identity from consuming most of the quota.

### 2.2. Pre-Authentication IP Limit

Limits the number of open connections from the same source address. This layer is useful before the server knows who the client is.

IP limits have caveats:

- Many users may share a single NAT address, corporate proxy, or mobile carrier network.
- A user may change IP addresses or switch across networks.
- IPv6 privacy addresses can rotate over time.
- Behind a load balancer, the socket address seen may be only the proxy's IP.

Thus, IP quota is **an admission and anti-abuse signal**, not a user identity.

### 2.3. Post-Authentication Identity Limit

After TLS/application authentication succeeds, the server can limit connections per principal, tenant, or account. For instance, one account may maintain at most 5 concurrent sessions.

Identity quotas must use a canonical identifier issued by the authentication service, never a client-declared username/header as the quota key. In multi-tenant systems, the key should include issuer, tenant, and subject to prevent principals with the same name from colliding.

| Layer | When applied | Key | Goal |
|---|---|---|---|
| Global server | When Channel is accepted/active | Server process or instance | Protect total resources |
| Per-IP | Before authentication | Normalized peer address | Curb one source from opening many connections |
| Per-identity | After authentication | Canonical principal | Fairness per user/tenant |
| Per-tenant | After determining tenant | Tenant ID | Protect each customer's budget |
| Per-device | After device authentication | Verified device ID | Stop one device from monopolizing sessions |
| In-flight requests | After parsing request | Channel/principal/tenant | Protect backend and queues |

You do not necessarily need every layer enabled. Choose based on threat model, client types, and resource budgets.

## 3. Distinguish Accept Backlog from Active Connection Count

In Netty, a TCP server uses `ServerBootstrap` to bind a listener and accept child Channels. Two concepts are easily confused:

- `SO_BACKLOG` tunes the queue size of connections awaiting accept according to OS behavior.
- The application's global connection quota limits how many child Channels the process allows to stay open after acceptance and pipeline activation.

~~~text
Client SYN
   |
   v
TCP stack / listen backlog
   |
   | handshake completes, awaiting accept
   v
Netty accept loop
   |
   v
Child SocketChannel created
   |
   v
channelActive -> application admission quota
   |
   +---- quota OK ----> proceed with pipeline
   |
   +---- quota full --> close child Channel
~~~

`SO_BACKLOG` is **not** a limit on concurrent connections. Increasing backlog does not enable the server to serve more sessions; it only changes how the OS queues connections awaiting accept. File descriptor limits, kernel TCP settings, and container limits still must be accounted for separately.

An admission handler in `channelActive` can close a Channel immediately when quota is full, though the socket was briefly accepted. To reject earlier at the network layer, use a load balancer, firewall, proxy, or infrastructure-level accept/connection limits; the application still needs internal quotas because outer layers cannot substitute for per-identity controls.

## 4. IP Quotas Must Compute the Right Peer Address

For a child `SocketChannel`, the TCP source address can be read from `channel.remoteAddress()`:

~~~java
import java.net.InetAddress;
import java.net.InetSocketAddress;
import java.net.SocketAddress;

static InetAddress peerAddress(SocketAddress remote) {
    if (!(remote instanceof InetSocketAddress address)) {
        return null;
    }
    return address.getAddress(); // May be null if unresolved.
}
~~~

This address is the peer address seen by the socket. Behind a proxy/load balancer, the peer may be the proxy. Never trust a header like `X-Forwarded-For` from arbitrary clients to use as a quota key; clients can spoof that header.

If the original client address is needed:

1. Trust address metadata only from proxies in a trusted proxy list.
2. The proxy must strip client-supplied headers and write its own verified value.
3. Explicitly specify the order and parsing rules for proxy chains.
4. Bound hop counts and reject malformed formats.
5. Never use a proxy-reported IP as an authenticated identity.

If using the PROXY protocol, enable its decoder only on protected listeners so Internet clients cannot forge that metadata directly.

### NAT and Fairness

An office network can put hundreds of devices behind one public IP. A limit of 10 connections/IP could block an entire organization even when every user is legitimate. For consumer systems, IP quotas can be set relatively generously alongside post-auth identity limits.

IPv6 also needs clear policy: limit by full address, by prefix, or by network block. Aggregating too broad a prefix affects unrelated users; using exact addresses can be bypassed with privacy addresses. This is an operational decision; no single prefix fits every network.

## 5. Identity Quotas Apply Only After Successful Authentication

Before authentication, the server does not know the real principal. A client could send someone else's account name, an arbitrary tenant ID, or a fake device ID. Therefore:

- Enforce IP/global quotas and handshake timeouts prior to authentication.
- Grant an identity lease only after the authentication service verifies the principal.
- Key quotas by canonical principal, never display names or client-asserted fields.
- In multi-tenant setups, include issuer and tenant in the key.
- If a Channel switches principals after authentication, enforce an explicit quota transfer flow.
- When the Channel closes, release the identity lease alongside global/IP leases.

An example identity key can be a record:

~~~java
record PrincipalKey(
        String issuer,
        String tenantId,
        String subjectId) {

    PrincipalKey {
        if (issuer == null || issuer.isBlank()
                || tenantId == null || tenantId.isBlank()
                || subjectId == null || subjectId.isBlank()) {
            throw new IllegalArgumentException(
                    "principal key must be canonical and non-empty");
        }
    }
}
~~~

Avoid concatenating strings with arbitrary delimiters if components could contain that delimiter. A record or structured key with well-defined equality avoids collisions from inconsistent serialization.

### Limits Before and After Authentication

| Phase | Quotas to use | Risks to block |
|---|---|---|
| TCP accept/Channel active | Global + per-IP | Connection floods |
| TLS handshake | Global + per-IP + handshake concurrency | Exhausting sockets and TLS CPU |
| Application HELLO/AUTH | Global + per-IP + handshake timeout/retry | Holding unauthenticated connections open |
| Authenticated session | Global + per-IP + identity + tenant/device if needed | One principal hoarding sessions |
| Request processing | In-flight count/bytes + backend queue | One session flooding requests |
| Outbound | Pending bytes + writable state | Slow-reading clients pinning memory |

Do not wait until authentication completes to bound connections. A flood of unauthenticated connections can still consume sockets, TLS state, ByteBufs, and EventLoop tasks.

## 6. Acquiring and Releasing Quotas as a Lease

Every counter increment needs clear ownership. When a Channel is admitted, acquire the global lease and IP lease. After authentication, acquire the identity lease. When the Channel closes, release the identity lease if held, then release the IP and global leases.

~~~text
Channel accepted
     |
     v
tryAcquireGlobal()
     |
     v
tryAcquireIp()
     |
     v
TLS / application authentication
     |
     v
tryAcquireIdentity()
     |
     v
ACTIVE SESSION
     |
     v
channelInactive / cleanup
     |
     +--> releaseIdentity() (if held)
     +--> releaseIp()
     +--> releaseGlobal()
~~~

Rejection paths must also roll back already-acquired leases. For instance, if global succeeded but IP quota failed, global must decrement immediately. Otherwise, every rejection leaks a counter slot.

**Do not equate the number of `channelActive` calls with the number of releases.** Lifecycles have multiple branches: immediate rejection, abnormal Channel closure, handshake timeout, exceptions, server shutdown, or handler removal. Track lease state per Channel and make cleanup idempotent.

## 7. Implementing ConnectionQuota Safely Across Concurrent EventLoops

Multiple EventLoops can process Channels concurrently. Use `AtomicInteger` for server totals and `ConcurrentHashMap.compute()` to update per-key counts. Never use separate `get -> if -> put` steps because two threads can both observe available quota and exceed the limit together.

~~~java
import java.net.InetAddress;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.ConcurrentMap;
import java.util.concurrent.atomic.AtomicBoolean;
import java.util.concurrent.atomic.AtomicInteger;

public final class ConnectionQuota {
    private final int maxServer;
    private final int maxPerIp;
    private final int maxPerIdentity;

    private final AtomicInteger activeServer = new AtomicInteger();
    private final ConcurrentMap<InetAddress, Integer> byIp =
            new ConcurrentHashMap<>();
    private final ConcurrentMap<PrincipalKey, Integer> byIdentity =
            new ConcurrentHashMap<>();

    public ConnectionQuota(
            int maxServer, int maxPerIp, int maxPerIdentity) {
        if (maxServer <= 0 || maxPerIp <= 0 || maxPerIdentity <= 0) {
            throw new IllegalArgumentException("limits must be positive");
        }
        this.maxServer = maxServer;
        this.maxPerIp = maxPerIp;
        this.maxPerIdentity = maxPerIdentity;
    }

    public boolean tryAcquireServer() {
        for (;;) {
            int current = activeServer.get();
            if (current >= maxServer) {
                return false;
            }
            if (activeServer.compareAndSet(current, current + 1)) {
                return true;
            }
        }
    }

    public void releaseServer() {
        int remaining = activeServer.decrementAndGet();
        if (remaining < 0) {
            activeServer.incrementAndGet();
            throw new IllegalStateException("server quota released twice");
        }
    }

    public boolean tryAcquireIp(InetAddress ip) {
        return ip != null && tryAcquire(byIp, ip, maxPerIp);
    }

    public void releaseIp(InetAddress ip) {
        release(byIp, ip);
    }

    public boolean tryAcquireIdentity(PrincipalKey principal) {
        if (principal == null) {
            return false;
        }
        return tryAcquire(byIdentity, principal, maxPerIdentity);
    }

    public void releaseIdentity(PrincipalKey principal) {
        release(byIdentity, principal);
    }

    private static <K> boolean tryAcquire(
            ConcurrentMap<K, Integer> counts, K key, int limit) {
        AtomicBoolean acquired = new AtomicBoolean();
        counts.compute(key, (ignored, current) -> {
            int count = current == null ? 0 : current;
            if (count >= limit) {
                return current;
            }
            acquired.set(true);
            return count + 1;
        });
        return acquired.get();
    }

    private static <K> void release(
            ConcurrentMap<K, Integer> counts, K key) {
        AtomicBoolean released = new AtomicBoolean();
        counts.computeIfPresent(key, (ignored, current) -> {
            if (current <= 1) {
                released.set(true);
                return null;
            }
            released.set(true);
            return current - 1;
        });
        if (!released.get()) {
            throw new IllegalStateException(
                    "quota lease released twice or missing");
        }
    }

    public int activeServerConnections() {
        return activeServer.get();
    }

    public int activeForIp(InetAddress ip) {
        return byIp.getOrDefault(ip, 0);
    }

    public int activeForIdentity(PrincipalKey principal) {
        return byIdentity.getOrDefault(principal, 0);
    }
}
~~~

`ConcurrentHashMap.compute()` performs atomic updates per key. Different IPs can proceed in parallel; updates for the same IP are serialized within their `compute` call. The global counter uses CAS so it cannot overshoot when multiple EventLoops accept Channels simultaneously.

This code provides **in-JVM** quotas. It does not enforce a strict cluster-wide limit when the server runs across multiple processes or pods. Also consider `compute` contention cost if a single IP is very hot; quota sits on the admission path and should be benchmarked under realistic load.

## 8. Tying Leases to the Channel Lifecycle

The admission handler is installed per child Channel and holds its granted lease flags. The example below enforces global + per-IP on Channel active, then exposes a method for the authentication handler to acquire the identity quota.

~~~java
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInboundHandlerAdapter;

import java.net.InetAddress;
import java.net.InetSocketAddress;
import java.net.SocketAddress;

public final class ConnectionAdmissionHandler
        extends ChannelInboundHandlerAdapter {

    private final ConnectionQuota quota;
    private final InetAddress testPeerOverride;

    private InetAddress peerIp;
    private PrincipalKey identityKey;
    private boolean serverLease;
    private boolean ipLease;
    private boolean identityLease;

    public ConnectionAdmissionHandler(ConnectionQuota quota) {
        this(quota, null);
    }

    // Package-private seam for EmbeddedChannel tests without real sockets.
    ConnectionAdmissionHandler(
            ConnectionQuota quota, InetAddress testPeerOverride) {
        this.quota = quota;
        this.testPeerOverride = testPeerOverride;
    }

    @Override
    public void channelActive(ChannelHandlerContext ctx) throws Exception {
        InetAddress remoteIp = resolvePeerIp(ctx.channel().remoteAddress());

        if (remoteIp == null || !quota.tryAcquireServer()) {
            ctx.close();
            return;
        }
        serverLease = true;

        if (!quota.tryAcquireIp(remoteIp)) {
            releaseAll();
            ctx.close();
            return;
        }

        peerIp = remoteIp;
        ipLease = true;
        ctx.fireChannelActive();
    }

    private InetAddress resolvePeerIp(SocketAddress remote) {
        if (testPeerOverride != null) {
            return testPeerOverride;
        }
        if (!(remote instanceof InetSocketAddress address)) {
            return null;
        }
        return address.getAddress();
    }

    /** Call after authentication has verified the principal. */
    public boolean onAuthenticated(
            ChannelHandlerContext ctx, PrincipalKey principal) {

        if (!ctx.executor().inEventLoop()) {
            throw new IllegalStateException(
                    "identity quota must be acquired on Channel EventLoop");
        }
        if (!ctx.channel().isActive()
                || principal == null) {
            ctx.close();
            return false;
        }

        if (identityLease) {
            if (identityKey.equals(principal)) {
                return true;
            }
            // Changing principals requires a dedicated quota transfer procedure.
            ctx.close();
            return false;
        }

        if (!quota.tryAcquireIdentity(principal)) {
            ctx.close();
            return false;
        }

        identityKey = principal;
        identityLease = true;
        return true;
    }

    @Override
    public void channelInactive(ChannelHandlerContext ctx) throws Exception {
        releaseAll();
        ctx.fireChannelInactive();
    }

    @Override
    public void handlerRemoved(ChannelHandlerContext ctx) throws Exception {
        // Prevent removing the admission handler from letting a live Channel
        // escape quota accounting.
        if (ctx.channel().isActive()) {
            ctx.close().addListener(future -> releaseAll());
        } else {
            releaseAll();
        }
        super.handlerRemoved(ctx);
    }

    private void releaseAll() {
        if (identityLease) {
            quota.releaseIdentity(identityKey);
            identityLease = false;
            identityKey = null;
        }
        if (ipLease) {
            quota.releaseIp(peerIp);
            ipLease = false;
            peerIp = null;
        }
        if (serverLease) {
            quota.releaseServer();
            serverLease = false;
        }
    }
}
~~~

The handler lacks `@Sharable` because it maintains lease state for a single Channel. All state/lease updates occur on the Channel's EventLoop. When both `channelInactive` and `handlerRemoved` trigger cleanup, the lease booleans ensure each quota is released at most once.

In real applications, keep the admission handler in the pipeline for the Channel's entire lifetime. Removing the handler while the Channel is still active closes the Channel in this example to prevent bypassing quotas. If principal switching within a session is needed, define a transfer operation: acquire the new quota first, then release the old quota once switching succeeds.

## 9. Acquiring Identity Quota After Authentication Completes

Authentication may run asynchronously, such as calling an identity provider or verifying signatures. Never block the EventLoop with JDBC, synchronous HTTP clients, or `Future.get()`.

~~~text
Channel EventLoop
      |
      | HELLO / AUTH
      v
Authentication handler
      |
      | submit bounded task
      v
Business executor
      |
      | verify credentials / token
      v
Authentication result
      |
      | schedule back to Channel EventLoop
      v
ConnectionAdmissionHandler.onAuthenticated(...)
      |
      +---- quota granted ---> ACTIVE session
      |
      +---- quota full ------> close / generic limit response
~~~

Example integration in the callback:

~~~java
// Callback may complete on a worker thread.
void onAuthenticationResult(
        ChannelHandlerContext ctx,
        PrincipalKey principalKey,
        boolean authenticated) {

    ctx.executor().execute(() -> {
        if (!ctx.channel().isActive()) {
            return; // Connection closed while auth was running.
        }
        if (!authenticated) {
            ctx.close();
            return;
        }

        ConnectionAdmissionHandler admission =
                ctx.pipeline().get(ConnectionAdmissionHandler.class);

        if (admission == null
                || !admission.onAuthenticated(ctx, principalKey)) {
            return;
        }

        // Transition session to ACTIVE only after identity lease is granted.
        activateSession(ctx, principalKey);
    });
}
~~~

The callback passes the `PrincipalKey` verified by the authentication service directly into the quota manager, avoiding collision-prone string serialization. `activateSession` updates session state only after the identity quota is granted. If the callback runs after the Channel has closed, it acquires no quota and creates no session.

If the EventLoop is shutting down and rejects the callback task, the application must clean up authentication result resources on the executor side. Do not pass an inbound ByteBuf to workers solely for auth when a copied DTO/token suffices; if holding a ByteBuf is unavoidable, retain/copy and release along every branch.

## 10. Integrating into ServerBootstrap

The admission handler must be placed early in the child Channel pipeline to enforce global/IP limits before TLS handshake and application parsing:

~~~java
import io.netty.bootstrap.ServerBootstrap;
import io.netty.channel.Channel;
import io.netty.channel.ChannelInitializer;
import io.netty.channel.ChannelOption;
import io.netty.channel.EventLoopGroup;
import io.netty.channel.WriteBufferWaterMark;
import io.netty.channel.nio.NioEventLoopGroup;
import io.netty.channel.socket.SocketChannel;
import io.netty.channel.socket.nio.NioServerSocketChannel;

public final class QuotaTcpServer {
    private QuotaTcpServer() {}

    public static Channel bind(
            int port,
            EventLoopGroup boss,
            EventLoopGroup workers,
            ConnectionQuota quota) throws InterruptedException {

        return new ServerBootstrap()
                .group(boss, workers)
                .channel(NioServerSocketChannel.class)
                .option(ChannelOption.SO_BACKLOG, 512)
                .childOption(ChannelOption.TCP_NODELAY, true)
                .childOption(ChannelOption.SO_KEEPALIVE, true)
                .childOption(ChannelOption.WRITE_BUFFER_WATER_MARK,
                        new WriteBufferWaterMark(32 * 1024, 64 * 1024))
                .childHandler(new ChannelInitializer<SocketChannel>() {
                    @Override
                    protected void initChannel(SocketChannel ch) {
                        ch.pipeline().addLast(
                                "admission",
                                new ConnectionAdmissionHandler(quota));

                        // TLS, frame decoder, codec, authentication,
                        // and business handlers are installed after admission.
                        installProtocolHandlers(ch.pipeline());
                    }
                })
                .bind(port)
                .sync() // Call only from startup thread.
                .channel();
    }

    private static void installProtocolHandlers(
            io.netty.channel.ChannelPipeline pipeline) {
        // Application installs SslHandler, frame decoder,
        // authentication handler, and business handlers here.
    }
}
~~~

`SO_BACKLOG` tunes the accept queue; `ConnectionQuota` is the application's actual Channel limit. `SO_KEEPALIVE` helps detect some dead peers per OS policy, but does not replace protocol idle timeouts. Watermarks signal outbound backpressure, not total connection quotas.

In production, boss/worker groups and the server Channel need a lifecycle coordinator for deadline-bounded shutdown. During shutdown, stop accepting new connections, close or drain child channels per policy so `channelInactive` returns leases, and then stop EventLoop groups.

## 11. Limiting Handshakes and Unauthenticated Connections

Global/IP quotas cap Channel counts, yet a client could keep an unauthenticated connection open for a long time. Also add:

- TLS handshake timeout.
- Application HELLO/AUTH deadline.
- Failed authentication attempt limits per IP and per verified principal.
- Cap on concurrent in-progress handshakes.
- Bounded executor for authentication work.
- Rate limits on bootstrap messages.
- Generic error or close policy that does not disclose an account's current session count.

Use the Netty SSL handler's SSL handshake timeout (depending on API version) and `IdleStateHandler` for application inactivity. Do not use a single timeout for all phases if TLS handshakes and authentication have different time budgets.

Attackers can use multiple IPs to evade per-IP limits, open many unauthenticated connections to evade per-identity limits, or use multiple accounts to evade identity quotas. Therefore, these layers must work together with global limits, rate limits, challenge/abuse controls, and network infrastructure.

## 12. Connection Quotas Differ from Request, Memory, and Bandwidth Quotas

An accepted connection does not get unlimited resource usage. Server design should separate:

| Resource | Example limit | Unit |
|---|---|---|
| Active connections | Server-wide, IP, identity max | Channel |
| Concurrent handshakes | Max active TLS/auth handshakes | Handshake |
| In-flight requests | Max uncompleted requests | Request |
| In-flight bytes | Total payload under processing | Byte |
| Outbound pending | Watermarks and queue cap | Byte/message |
| Rate | Requests or bytes per second | req/s, bytes/s |
| Idle duration | Time without valid activity | Seconds |
| Per-tenant work | CPU/backend concurrency | Task/weight |
| File descriptors | Process/container/OS limit | Descriptor |

If each connection is allowed up to 2 MiB of inbound/outbound state, 10,000 connections could create a budget of tens of GiB before overhead. That is only a rough multiplication; in practice measure ByteBuf capacity, TLS buffers, queues, and application memory.

### Backpressure When Channel Is Not Writable

When `Channel.isWritable()` returns false, producers must stop/slow down, defer response creation, or reject new work per policy. Do not keep enqueueing ByteBufs into an unbounded application queue. For asynchronous backend requests, limit both task count and total bytes retained by tasks.

Global connection quotas protect Channel counts, whereas backpressure protects **data volume and work per Channel**. Both are required.

## 13. Process Quotas Are Not Cluster-Wide Quotas

If running 4 pods, each with a global limit of 10,000, the cluster can accept up to roughly 40,000 Channels, aside from uneven connection distribution. Similarly, a per-pod identity limit of 5 allows an account to open more than 5 sessions across multiple pods.

Solutions:

1. **Gateway/load balancer quotas:** bound total or keyed connections at the edge layer.
2. **Sticky routing:** route the same principal to one node/partition so local quotas are more meaningful; still handle failover.
3. **Distributed lease service:** use storage with atomic operations to issue/release identity quotas cluster-wide.
4. **Partition ownership:** shard principals so only a designated node group owns quota enforcement.
5. **Approximate quotas:** accept bounded error if the goal is fairness/abuse prevention rather than strict billing or security invariants.

Distributed leases must handle node crashes and network partitions. Lease TTL/heartbeats can be used, but too short a TTL prematurely frees live sessions on delayed heartbeats, while too long a TTL leaves quotas stuck after crashes. Fencing tokens or generation numbers are needed if lease reuse can race with an old owner.

Never call a distributed database synchronously from the EventLoop on every `channelActive`. Use asynchronous/bounded admission services, short-lived caches where appropriate, or edge enforcement; if quotas are strict security/billing invariants, design consistency explicitly.

## 14. Behavior When Quotas Are Full

When a quota is full, policies must be consistent and avoid leaking unnecessary details:

| Situation | Suggested response |
|---|---|
| Global server full | Fast-close or reject at edge; record global metric |
| Per-IP full | Fast-close, rate-limit, and sample logs |
| Identity full after auth | Return generic `SESSION_LIMIT` if protocol permits, then close or keep existing sessions per policy |
| Handshake concurrency full | Reject before invoking backend auth |
| In-flight requests full | Return overload/retry-after or pause reads |
| Outbound non-writable | Pause producer, cap queues, and enforce timeouts |
| Distributed quota service unavailable | Fail-open/fail-closed per threat model; never silently drop quotas |

Do not return existing session counts or other sessions' IP addresses to clients lacking authorization to view them. Error codes should tell the client whether to retry or ask the user to close another session, without exposing session lists.

For identity quotas, define the policy at threshold: reject the new connection, evict the oldest session, or prioritize active sessions. If choosing kick-oldest, define what "oldest" means, handle races between two simultaneous logins, and avoid closing a newer session by mistake. Never automatically kick a session executing a critical transaction unless the protocol supports handoff.

## 15. Metrics and Operations

Monitor quotas at each layer:

| Metric | Type | Meaning |
|---|---|---|
| `tcp_active_connections` | Gauge | Total Channels managed by quotas |
| `tcp_connection_rejected_total{reason}` | Counter | Rejections by global/IP/identity |
| `tcp_authenticated_sessions` | Gauge | Sessions holding an identity lease |
| `tcp_identity_limit_rejected_total` | Counter | Rejections due to identity quota |
| `tcp_handshakes_in_flight` | Gauge | Active TLS/application handshakes |
| `tcp_auth_duration_seconds` | Histogram | Authentication latency |
| `tcp_channel_non_writable` | Gauge/count | Non-writable Channels |
| `tcp_pending_outbound_bytes` | Gauge | Data awaiting write |
| `tcp_eventloop_lag_seconds` | Histogram/gauge | EventLoop task scheduling lag |

Do not use arbitrary IPs, user IDs, tenant IDs, or session IDs as metric labels if cardinality can grow without bound. For investigating specific principals, use sampled and access-controlled logs/traces; grouped aggregate metrics are safer.

Alert when active connections approach the global cap, rejection rates spike, in-flight handshakes stall, identity quota rejections jump unexpectedly, or non-writable channels climb. Too low a quota rejects valid users; too high a quota fails to protect resources. Tune thresholds based on real load, resource budgets, and SLAs.

## 16. Testing ConnectionQuota and Lifecycle with JUnit 5/EmbeddedChannel

Tests must prove quotas are never exceeded under concurrent arrivals; IP-layer rejection rolls back the global lease; identity rejection still returns global/IP leases when the Channel closes; `channelInactive` releases each lease exactly once; and one principal cannot exceed limits across multiple Channels in the same process.

### 16.1. Testing the Quota Manager

~~~java
import org.junit.jupiter.api.Test;

import java.net.InetAddress;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.atomic.AtomicInteger;

import static org.junit.jupiter.api.Assertions.*;

class ConnectionQuotaTest {

    @Test
    void globalLimitKhongBiVuotKhiAcquireDongThoi() throws Exception {
        ConnectionQuota quota = new ConnectionQuota(10, 100, 100);
        int workers = 40;
        CountDownLatch ready = new CountDownLatch(workers);
        CountDownLatch start = new CountDownLatch(1);
        AtomicInteger accepted = new AtomicInteger();

        Thread[] threads = new Thread[workers];
        for (int i = 0; i < workers; i++) {
            threads[i] = new Thread(() -> {
                ready.countDown();
                try {
                    start.await();
                    if (quota.tryAcquireServer()) {
                        accepted.incrementAndGet();
                    }
                } catch (InterruptedException e) {
                    Thread.currentThread().interrupt();
                }
            });
            threads[i].start();
        }

        ready.await();
        start.countDown();
        for (Thread thread : threads) {
            thread.join();
        }

        assertEquals(10, accepted.get());
        assertEquals(10, quota.activeServerConnections());

        for (int i = 0; i < accepted.get(); i++) {
            quota.releaseServer();
        }
        assertEquals(0, quota.activeServerConnections());
    }

    @Test
    void ipAndIdentityLimitDuocDemTheoKey() throws Exception {
        ConnectionQuota quota = new ConnectionQuota(10, 2, 1);
        InetAddress ip = InetAddress.getByName("192.0.2.10");

        assertTrue(quota.tryAcquireIp(ip));
        assertTrue(quota.tryAcquireIp(ip));
        assertFalse(quota.tryAcquireIp(ip));

        PrincipalKey principal =
                new PrincipalKey("issuer", "tenant", "subject-1");
        assertTrue(quota.tryAcquireIdentity(principal));
        assertFalse(quota.tryAcquireIdentity(principal));

        quota.releaseIdentity(principal);
        quota.releaseIp(ip);
        quota.releaseIp(ip);

        assertEquals(0, quota.activeForIp(ip));
        assertEquals(0, quota.activeForIdentity(principal));
    }
}
~~~

The concurrency test uses `CountDownLatch` so multiple threads contend to acquire simultaneously. Do not check only the final result; verify accepted counts never exceed `maxServer`.

### 16.2. Testing IP Admission with EmbeddedChannel

~~~java
import io.netty.channel.embedded.EmbeddedChannel;
import org.junit.jupiter.api.Test;

import java.net.InetAddress;

import static org.junit.jupiter.api.Assertions.*;

class ConnectionAdmissionHandlerTest {

    @Test
    void ipLimitTuChoiChannelThuHaiVaHoanTacGlobal() throws Exception {
        ConnectionQuota quota = new ConnectionQuota(10, 1, 2);
        InetAddress peer = InetAddress.getByName("192.0.2.20");

        EmbeddedChannel first = new EmbeddedChannel(
                new ConnectionAdmissionHandler(quota, peer));
        EmbeddedChannel second = new EmbeddedChannel(
                new ConnectionAdmissionHandler(quota, peer));

        try {
            assertTrue(first.isActive());
            assertFalse(second.isActive());
            assertEquals(1, quota.activeServerConnections());
            assertEquals(1, quota.activeForIp(peer));
        } finally {
            first.finishAndReleaseAll();
            second.finishAndReleaseAll();
        }

        assertEquals(0, quota.activeServerConnections());
        assertEquals(0, quota.activeForIp(peer));
    }

    @Test
    void identityLimitDuocCapSauAuthentication() throws Exception {
        ConnectionQuota quota = new ConnectionQuota(10, 10, 1);
        InetAddress ip1 = InetAddress.getByName("192.0.2.21");
        InetAddress ip2 = InetAddress.getByName("192.0.2.22");

        ConnectionAdmissionHandler handler1 =
                new ConnectionAdmissionHandler(quota, ip1);
        ConnectionAdmissionHandler handler2 =
                new ConnectionAdmissionHandler(quota, ip2);

        EmbeddedChannel first = new EmbeddedChannel(handler1);
        EmbeddedChannel second = new EmbeddedChannel(handler2);

        try {
            PrincipalKey identity =
                    new PrincipalKey("issuer", "tenant", "subject-42");
            assertTrue(handler1.onAuthenticated(
                    first.pipeline().context(handler1), identity));
            assertFalse(handler2.onAuthenticated(
                    second.pipeline().context(handler2), identity));

            assertEquals(1, quota.activeForIdentity(identity));
            assertFalse(second.isActive());
        } finally {
            first.finishAndReleaseAll();
            second.finishAndReleaseAll();
        }

        assertEquals(0, quota.activeServerConnections());
        assertEquals(0, quota.activeForIdentity(
                new PrincipalKey("issuer", "tenant", "subject-42")));
    }
}
~~~

`EmbeddedChannel` does not open real sockets; the constructor override in the handler simply lets tests supply a fixed peer IP. Production always takes peers from remote addresses verified per proxy topology. The identity test invokes the admission method on EmbeddedChannel's EventLoop to simulate completed authentication.

Add tests for client disconnects, TLS/application handshake timeouts, failed authentication, auth callbacks arriving after Channel close, duplicate cleanup, handler removal, multiple IPs per principal, multiple principals per IP, and cluster-wide quotas if required by your system.

## 17. Common Pitfalls

| Mistake | Consequence | Fix |
|---|---|---|
| Using only `SO_BACKLOG` as connection limit | Backlog does not limit active child Channels | Application global quota and OS limits |
| Using `ChannelGroup.size()` as atomic admission | Multiple EventLoops can concurrently see capacity | Atomic counters/leases |
| Using `get` then `put` for per-IP counts | Races and exceeding quota | `ConcurrentHashMap.compute()` or atomic counters |
| Limiting only by IP | NAT users penalized; attackers rotate IPs | Combine global and identity quotas |
| Using client-supplied username as identity key | Spoofing or cross-tenant collisions | Canonical principal post-authentication |
| Trusting `X-Forwarded-For` from any peer | Clients forge source addresses | Trust only trusted proxies and sanitized headers |
| Not rolling back global when IP quota fails | Global counter leaks | Release acquired leases on rejection branch |
| Releasing in multiple callbacks without guards | Double-release and negative counters | Boolean lease flags / idempotent cleanup |
| Granting identity quota before auth | Unauthenticated clients exhaust account quotas | Grant only after verification |
| Calling blocking auth on EventLoop | All Channels on same loop stall | Bounded executor, callback to EventLoop |
| Limiting connections without limiting requests | One Channel creates unbounded backlog | In-flight request/byte and rate limits |
| Local quota expected to enforce cluster limit | One identity exceeds limit across pods | Gateway/distributed leases/partition ownership |
| No timeout on pre-auth connections | Sockets held indefinitely | TLS and application handshake deadlines |
| Raising quotas without measuring resource budgets | Exhausting FDs, heap/direct memory, or backend | Load tests and per-connection budgets |

## 18. Pre-Launch Operational Checklist

- Is the global connection cap grounded in load tests and memory/FD budgets?
- Does per-IP policy account for NAT, IPv6, and proxy topology?
- Do only trusted proxies supply client address metadata?
- Does the identity key have canonical issuer/tenant/subject?
- Is the identity quota granted only after authentication succeeds?
- Do rejection paths roll back already-acquired leases?
- Is cleanup across `channelInactive`/shutdown/handler removal idempotent?
- Do TLS and application handshakes have separate deadlines?
- Are the auth executor and concurrent handshakes bounded?
- Are there separate quotas for requests, in-flight bytes, and outbound queues?
- Is backpressure applied when a Channel becomes non-writable?
- Is a cluster-wide quota needed, or are local quotas sufficient?
- Are metrics tracked for active/rejected connections, handshakes, identity, and pending writes?
- Do tests cover concurrent acquisition, disconnects, timeouts, auth failures, and shutdown?
- Do error responses avoid disclosing session information of other principals?

### Self-Check Questions

1. **Does `SO_BACKLOG` limit active Channels?** No. It relates to the OS queue of connections awaiting accept.
2. **What does the global quota protect?** Total connection resources a server process permits itself to sustain.
3. **Why is a pre-authentication per-IP quota needed?** Because the server does not yet know real identities while still needing to protect sockets and handshake resources.
4. **Which legitimate users can IP quotas affect?** Users sharing NAT/proxies or networks with many devices behind one public IP.
5. **When should identity quota be acquired?** After authentication verifies the canonical principal.
6. **Why not use a client-supplied username as the quota key?** It can be spoofed, lack namespaces, or collide across tenants.
7. **How do you prevent overshooting quotas when multiple EventLoops accept Channels concurrently?** Use CAS/atomic operations or per-key `ConcurrentHashMap.compute()`.
8. **Why track lease state per Channel?** To return exact acquired quotas on close, timeout, rejection, or shutdown.
9. **Can `channelInactive` be the primary cleanup path?** Yes, provided cleanup is idempotent and handles handler removal/special lifecycles.
10. **Does a local counter limit the whole cluster?** No; each process only knows the Channels it manages.
11. **Does an identity quota replace request quotas?** No; one connection can still generate many in-flight requests.
12. **Do watermarks automatically stop producers?** No. The application must react to writable status and bound queues.
13. **Should you call a database synchronously to check quotas in `channelActive`?** Not on the EventLoop; use an async/bounded admission service or edge enforcement.
14. **When an identity quota is full, should you return the count of existing sessions?** Not if the client lacks permission to view it; return a generic protocol error.
15. **Why test late authentication callbacks?** The Channel may have closed; late callbacks must not allocate new leases/sessions.

**Remember:** Safe connection limiting coordinates **global server quotas**, **pre-auth per-IP quotas**, and **post-auth per-identity quotas**. Every acquisition is a lease that must be released exactly once; counter updates must be atomic because multiple EventLoops run concurrently. `SO_BACKLOG` does not replace active connection caps, IPs are not identities, local counters are not cluster quotas, and connection quotas do not replace request/memory/backpressure limits. Tie admission to the Channel lifecycle, authenticate on bounded executors, monitor metrics, and test rejections, disconnects, timeouts, and shutdowns so the server maintains fairness and resource budgets under real load.
