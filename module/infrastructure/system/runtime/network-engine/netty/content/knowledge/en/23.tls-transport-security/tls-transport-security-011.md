# Certificate Rotation and TLS Configuration Lifecycle

> **Chapter:** TLS and Transport Security  
> **Module:** `RUNTIME_NETWORK_ENGINE_NETTY` — building asynchronous network clients and servers with Netty; understanding `EventLoop`, `Channel`, pipeline handlers, codecs, and TCP/UDP; managing `ByteBuf`, reference counting, backpressure, TLS, `EmbeddedChannel` testing, and avoiding blocking the EventLoop.

TLS certificates do not last forever: certificates expire, private keys must rotate, domains change, CAs get replaced, services adopt mTLS, or TLS settings must be upgraded. In Netty, simply **overwriting PEM files on disk** does not make every running `SslHandler` immediately switch to the new certificate. Each TLS connection owns an `SSLEngine`/`SslHandler`; that engine is instantiated from the TLS configuration active when the connection was established.

A sound rotation design must answer four questions simultaneously:

1. **How are new certificates/keys read and validated** so broken material is never loaded?
2. **How is the new configuration published atomically** so new connections adopt it?
3. **When do existing connections** keep running versus drain or close?
4. **How are observability, rollback, and resource reclamation** handled on error or key incidents?

This lesson implements a **TLS certificate hot-reload solution on Netty 4.2**, defaulting to the JSSE/JDK provider to keep concurrency and lifecycle clear, then extending to native OpenSSL, multi-domain SNI, ALPN, mTLS, client certificates, session resumption, testing, and operational runbooks.

## 1. Learning Outcomes

After this lesson, you will be able to:

- Explain the differences among certificate chains, private keys, trust anchors, `SslContext`, `SSLEngine`, and `SslHandler`.
- Design the `LOADED → VALIDATED → ACTIVE → RETIRING → RELEASED` lifecycle for each configuration generation.
- Rotate certificates/keys without restarting listeners using an `AtomicReference` pointing to immutable snapshots.
- Create a fresh `SslHandler` only per accepted Channel, never reusing one handler across Channels.
- Understand why existing TLS connections do not automatically renegotiate to adopt a new leaf certificate.
- Distinguish server certificate rotation, client truststore/CA rotation, and mTLS client certificate rotation.
- Handle SNI, TLS ALPN, and certificate changes consistently.
- Define policies for fail-safe handling, rollback, draining, session resumption, and emergency key-compromise rotation.
- Design debounced watchers/pollers that read consistent file revisions without blocking the EventLoop.
- Test certificate swaps, hostname verification, handshakes, TLS versions, mTLS, and failure cases with integration tests.

## 2. Objects with Distinct Lifecycles

| Object | Function | Scope / Lifecycle |
| --- | --- | --- |
| Server certificate / leaf cert | Identifies the TLS endpoint for client verification. | Issued with `notBefore`/`notAfter`, serial, SAN; rotated periodically. |
| Certificate chain | Path from leaf to intermediate CA; normally excludes root CA. | Sent to peer during handshake when needed; versioned with material. |
| Private key | Proves server owns the key bound to the leaf cert. | Top secret, must match leaf; rotated on renewal/rekey. |
| Trust anchors / truststore | CA certificates or pins trusted by the verifying side. | Lifecycle independent of server cert; may overlap old/new CAs. |
| `SslContext` | Service/generation-level TLS configuration and factory. | Reused across connections; rebuilt when config/material changes. |
| `SSLEngine` | TLS protocol state for a single TLS connection. | Created per connection. |
| `SslHandler` | Netty handler wrapping `SSLEngine` for handshake and encrypt/decrypt. | One per Channel, placed early in the pipeline. |
| `Channel` | Concrete TCP connection. | Can outlive the moment TLS configuration rotates. |
| `ServerBootstrap`/listener | Socket bound to accept connections. | Normally does not need rebinding on certificate rotation. |

**Critical invariant:** One `SslContext` can be used by many Channels to instantiate **distinct** `SslHandler` instances. One `SslHandler` or `SSLEngine` must never be shared as a singleton across connections.

~~~mermaid
flowchart TB
    FILES["Cert chain + private key + TLS policy"] --> BUILD["Build + validate candidate"]
    BUILD --> SNAP["Atomic TLS snapshot v2"]
    SNAP --> ACCEPT["New accepted TCP Channel"]
    ACCEPT --> ENGINE["New SSLEngine / SslHandler"]
    ENGINE --> HS["TLS handshake"]
    HS --> APP["Application pipeline"]
    OLD["Existing Channel: SslHandler v1"] --> OLDAPP["Continue current session or drain"]
    SNAP -. "Does not mutate running engines" .-> OLD
~~~

### Example to Prevent Misunderstandings

A server holds 2,000 long-lived WebSocket connections; at 12:00 the operator rotates cert v1 to cert v2. With snapshot design, connections **accepted after rotation** use config v2 (aside from a small race already initializing with snapshot v1). The 2,000 previously handshaken connections continue using their existing TLS session keys and do not swap leaf certificates mid-session. If old certs/keys must be evicted strictly, implement a **drain/close/reconnect** strategy with a deadline.

## 3. Lifecycle of a TLS Configuration Generation

~~~mermaid
stateDiagram-v2
    [*] --> STAGED: Cert/key delivered
    STAGED --> VALIDATING: Read consistent material
    VALIDATING --> REJECTED: Invalid SAN/key/chain/policy
    VALIDATING --> VALIDATED: Build + handshake test PASS
    VALIDATED --> ACTIVE: Atomic snapshot publish
    ACTIVE --> RETIRING: Replaced by new snapshot
    RETIRING --> RELEASED: Zero dependent connections and cleanup done
    REJECTED --> [*]: Keep previous snapshot
    RELEASED --> [*]
~~~

**Separate preparation from publication:**

1. **Stage:** load certificate chain, key, password, or secret reference; read a **consistent revision**.
2. **Validate:** verify parsing, key ↔ cert match, CA chain, SAN/hostname, validity dates, key usage, TLS protocols, mTLS policy; execute a real handshake probe.
3. **Build:** construct the new `SslContext` on a dedicated management thread.
4. **Publish:** atomically swap a reference to the ready snapshot; never mutate snapshot fields afterward.
5. **Observe:** check new-handshake success rates, leaf fingerprint/serial, hostname errors, and post-rotation error rates.
6. **Retire:** retain old connections per policy, draining if mandated; release native contexts only when zero owners remain.
7. **Rollback:** if canary checks fail, republish a **previously validated snapshot** rather than trying to patch live `SSLEngine` instances.

Do not conflate `VALIDATED` and `ACTIVE`. `SslContextBuilder.build()` succeeding only means the context built; **it does not prove** fleet clients trust the new chain, hostnames match, or handshakes/ALPN work as intended.

## 4. Choose a Rotation Policy Before Writing Code

| Scenario | Transition Approach | Handling Existing Connections |
| --- | --- | --- |
| Routine cert renewal (same hostname/CA, non-emergency) | Hot-swap context; canary handshake. | Let run until natural close; drain by quota/app rules if needed. |
| Controlled private key change | Hot-swap cert + key as one bundle. | Can continue; watch session resumption and drain gradually. |
| CA/intermediate change | Stage chain and trust policy, overlap CAs if needed. | Confirm client fleet trusts new CA before cutover. |
| Cert issued with wrong SAN | Keep old snapshot if still valid, fix candidate, retry. | Existing connections unaffected. |
| Key compromise | Deploy new cert/key, revoke old cert, rotate session ticket keys, drain/close affected connections ASAP per incident policy. | Close proactively when security outweighs availability. |
| Enabling mandatory mTLS | Roll out trust anchors and client certs first; enable `ClientAuth.REQUIRE` via canary. | Existing sessions are not re-authenticated; require reconnect to enforce. |
| Removing insecure versions/ciphers | Swap TLS context after compatibility testing; drain policy often needed. | Previously negotiated connections do not renegotiate protocols/ciphers. |

**Fail-safe on invalid reload:** during routine renewals, retain the active TLS snapshot **if it remains valid and secure**; report `RELOAD_FAILED` and alert. Never silently continue serving an expired, revoked, or compromised certificate without an explicit incident/availability decision.

## 5. Netty: Immutable `SslContext`, Per-Connection `SslHandler`

In Netty, server pipelines are typically arranged in order:

~~~text
Accepted SocketChannel
  HEAD
    SslHandler            (TLS handshake, decrypt/encrypt)
    [ALPN selector]       (if HTTP/2; selects h2 after TLS handshake)
    HttpServerCodec       (or HTTP/2 codec installed per ALPN)
    BusinessHandler
  TAIL
~~~

`SslHandler` must precede application decoders/encoders on TLS connections. With SNI, `SniHandler` sits at the head of the pipeline, chooses `SslContext` by `ClientHello` hostname, and installs the matching `SslHandler`; **never** add a standalone `SslHandler` ahead of `SniHandler`.

~~~java
// RIGHT: read current snapshot when initializing each child Channel.
SslContext context = tlsSnapshots.current().context();
SslHandler sslHandler = context.newHandler(channel.alloc());
sslHandler.setHandshakeTimeoutMillis(10_000);
channel.pipeline().addFirst("tls", sslHandler);

// WRONG: create a global SslHandler and attach to many Channels.
// static final SslHandler SHARED = context.newHandler(...);
~~~

When certificates change, never call `setCertificate(...)` on a handshaking `SSLEngine` or mutate private keys/KeyManagers inside a live context without a concurrency contract. The cleanest design is **building a new context and atomically swapping the reference** for new Channels.

### Why Do Default Examples Use the JDK Provider?

`SslProvider.JDK` leverages JSSE, reducing native reference-counted context cleanup complexity while learning rotation. If production uses `SslProvider.OPENSSL` or `OPENSSL_REFCNT` for performance/features, native lifetimes and retain/release rules must be handled separately (covered later); never copy JDK garbage-collection assumptions onto native contexts.

## 6. Design Pattern: TLS Snapshot + Atomic Swap

Suppose the server receives a PEM bundle laid out as:

~~~text
certs/releases/
  release-104/
    fullchain.pem    # Leaf certificate + intermediate certificates.
    privkey.pem      # Leaf private key; restricted permissions.
  release-105/
    fullchain.pem
    privkey.pem
~~~

**Design point:** Never overwrite `fullchain.pem` and then `privkey.pem` in place at the path being read; the two files could come from mismatched generations. Use **versioned directories** holding complete bundles, updating a pointer to the new version only once validation succeeds.

Java 17/Netty 4.2 example using an `AtomicReference<TlsSnapshot>`. Each snapshot pairs `generation`, `SslContext`, and metadata together, preventing races between a standalone `AtomicLong` version and a context reference.

~~~java
import io.netty.buffer.ByteBufAllocator;
import io.netty.handler.ssl.ClientAuth;
import io.netty.handler.ssl.SslContext;
import io.netty.handler.ssl.SslContextBuilder;
import io.netty.handler.ssl.SslHandler;
import io.netty.handler.ssl.SslProvider;

import javax.net.ssl.SSLException;
import java.nio.file.Path;
import java.time.Instant;
import java.util.Objects;
import java.util.concurrent.atomic.AtomicReference;

record TlsMaterial(
        Path fullChainPem,
        Path privateKeyPem,
        String keyPassword,
        String releaseId) {
    TlsMaterial {
        Objects.requireNonNull(fullChainPem);
        Objects.requireNonNull(privateKeyPem);
        Objects.requireNonNull(releaseId);
    }
}

record TlsSnapshot(
        long generation,
        String releaseId,
        SslContext context,
        Instant loadedAt) {}

@FunctionalInterface
interface TlsCandidateValidator {
    void verify(TlsMaterial material, SslContext candidate) throws Exception;
}

final class ReloadableTlsContext {
    private final AtomicReference<TlsSnapshot> active;

    ReloadableTlsContext(TlsMaterial initial,
                         TlsCandidateValidator validator) throws Exception {
        SslContext first = build(initial);
        validator.verify(initial, first);
        this.active = new AtomicReference<>(
            new TlsSnapshot(1L, initial.releaseId(), first, Instant.now()));
    }

    TlsSnapshot current() {
        return active.get();
    }

    SslHandler newHandler(ByteBufAllocator allocator) {
        TlsSnapshot snapshot = active.get();
        return snapshot.context().newHandler(allocator);
    }

    // Runs on management thread, NEVER on Netty EventLoop.
    synchronized TlsSnapshot rotate(
            TlsMaterial nextMaterial,
            TlsCandidateValidator validator) throws Exception {
        TlsSnapshot old = active.get();

        // Build offline; candidate does not serve clients yet.
        SslContext candidate = build(nextMaterial);
        validator.verify(nextMaterial, candidate);

        TlsSnapshot next = new TlsSnapshot(
            old.generation() + 1L,
            nextMaterial.releaseId(),
            candidate,
            Instant.now());
        active.set(next); // Single atomic publication point.
        return next;
    }

    private static SslContext build(TlsMaterial material)
            throws SSLException {
        return SslContextBuilder
            .forServer(
                material.fullChainPem().toFile(),
                material.privateKeyPem().toFile(),
                material.keyPassword())
            .sslProvider(SslProvider.JDK)
            .protocols("TLSv1.3", "TLSv1.2")
            .clientAuth(ClientAuth.NONE)
            .build();
    }
}
~~~

### What Is Guaranteed?

- `active.get()` is atomic: readers never observe a half-built snapshot.
- `rotate()` is `synchronized` so two control-plane rotations cannot overwrite each other's generation.
- If `build` or `validator.verify` throws, `active` **remains unchanged**. The control plane records metrics, alerts, and retries per policy without crashing the server over a bad candidate.
- A child Channel reading the snapshot just before swap may use the older version; that is a valid **point-in-time selection** race. Channels reading afterward observe the new snapshot.
- The old JDK `SslContext` is never mutated. Existing `SSLEngine`/`SslHandler` instances stay live on old connections without being forced onto the new cert.

### What Is Not Yet Guaranteed?

This is **the hot-swap core**, omitting authorization to call `rotate`, secret provisioning, real canary handshakes, watchers, multi-host SNI, and cluster rollouts. `TlsCandidateValidator` is a **mandatory contract**—never pass a no-op `(m, c) -> {}` lambda in production.

With native `ReferenceCountedOpenSslContext`, you cannot simply call `active.set(next)` and immediately `release()` the old context while handlers or handler-creation paths may still reference it. Dedicated snapshot lease/ref-count accounting is needed; this example intentionally uses `SslProvider.JDK` to avoid that lifetime trap.

## 7. Wiring Into `ServerBootstrap`: New Handler Per Channel

`ReloadableTlsContext` holds the current service-wide snapshot. `ChannelInitializer` receives it via constructor and creates a **new `SslHandler`** for each accepted Channel.

~~~java
import io.netty.channel.Channel;
import io.netty.channel.ChannelInitializer;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.channel.socket.SocketChannel;
import io.netty.handler.codec.LineBasedFrameDecoder;
import io.netty.handler.codec.string.StringDecoder;
import io.netty.handler.codec.string.StringEncoder;
import io.netty.handler.ssl.SslHandler;

import java.nio.charset.StandardCharsets;

final class ReloadableTlsInitializer
        extends ChannelInitializer<SocketChannel> {
    private final ReloadableTlsContext tls;

    ReloadableTlsInitializer(ReloadableTlsContext tls) {
        this.tls = tls;
    }

    @Override
    protected void initChannel(SocketChannel ch) {
        TlsSnapshot snapshot = tls.current();
        SslHandler ssl = snapshot.context().newHandler(ch.alloc());
        ssl.setHandshakeTimeoutMillis(10_000);

        ch.pipeline()
            .addLast("tls", ssl)
            .addLast("line", new LineBasedFrameDecoder(8192))
            .addLast("decode", new StringDecoder(StandardCharsets.UTF_8))
            .addLast("encode", new StringEncoder(StandardCharsets.UTF_8))
            .addLast("echo", new SimpleChannelInboundHandler<String>() {
                @Override
                protected void channelRead0(
                        ChannelHandlerContext ctx, String request) {
                    ctx.writeAndFlush("OK:" + request + "\n")
                       .addListener(future -> {
                           if (!future.isSuccess()) ctx.close();
                       });
                }

                @Override
                public void exceptionCaught(
                        ChannelHandlerContext ctx, Throwable cause) {
                    ctx.close();
                }
            });

        ssl.handshakeFuture().addListener(future -> {
            if (future.isSuccess()) {
                // Metric: TLS handshake success per generation/releaseId.
                recordTlsHandshakeSuccess(snapshot.generation());
            } else {
                // Metric: TLS handshake failure; may be untrusted cert,
                // protocol mismatch, timeout, or transport error.
                recordTlsHandshakeFailure(
                    snapshot.generation(), future.cause());
                ch.close();
            }
        });
    }

    private static void recordTlsHandshakeSuccess(long generation) {
        // Application metric hook.
    }

    private static void recordTlsHandshakeFailure(
            long generation, Throwable cause) {
        // Metric hook, never log secrets.
    }
}
~~~

The pipeline illustrates TLS + line-framed echo, not HTTP or WebSocket. When a module uses HTTP/1.1, HTTP/2, or WebSocket, swap the application codecs for matching protocol handlers while keeping **`SslHandler` at the head**.

Example Netty 4.2 NIO listener setup:

~~~java
EventLoopGroup boss =
    new MultiThreadIoEventLoopGroup(1, NioIoHandler.newFactory());
EventLoopGroup workers =
    new MultiThreadIoEventLoopGroup(NioIoHandler.newFactory());

ServerBootstrap server = new ServerBootstrap()
    .group(boss, workers)
    .channel(NioServerSocketChannel.class)
    .option(ChannelOption.SO_BACKLOG, 128)
    .childHandler(new ReloadableTlsInitializer(tls));

Channel listener = server.bind("0.0.0.0", 8443)
    .syncUninterruptibly().channel();

// listener.closeFuture().syncUninterruptibly() on lifecycle thread;
// at shutdown: close child Channels, shutdownGracefully both groups.
~~~

Corresponding imports: `ServerBootstrap`, `MultiThreadIoEventLoopGroup`, `NioIoHandler`, `EventLoopGroup`, `ChannelOption`, `NioServerSocketChannel`, and `Channel`. Never call `syncUninterruptibly()` on the EventLoop; this snippet assumes the startup/lifecycle thread.

## 8. Executing Reloads: Prepare, Validate, Publish

A control-plane entrypoint can accept a path to an **immutable release** and invoke:

~~~java
// Run on an administrative executor separate from EventLoops:
TlsMaterial next = new TlsMaterial(
    Path.of("/secrets/tls/releases/105/fullchain.pem"),
    Path.of("/secrets/tls/releases/105/privkey.pem"),
    null,
    "release-105");

try {
    TlsSnapshot promoted = tls.rotate(next, (material, candidate) -> {
        // Execute off the EventLoop:
        // 1. Check expiry, SAN, chain, trust, cert/key pair match.
        // 2. Run a real handshake using candidate on a canary listener.
        // 3. Verify hostname, ALPN/mTLS policy, and expected fingerprint.
        validateAndProbeCandidate(material, candidate);
    });
    logRotationSuccess(promoted.generation(), promoted.releaseId());
} catch (Exception failure) {
    logRotationRejected(failure);
    // Keep old snapshot; do not change active pointer.
}
~~~

`validateAndProbeCandidate`, `logRotationSuccess`, and `logRotationRejected` must be implemented by the control plane; this snippet does not imply a candidate is verified if validation/probing is left empty.

Building the context without testing a handshake can miss flaws such as:

- Chain missing a needed intermediate, preventing clients from building trust paths.
- Leaf missing a SAN matching the client's hostname.
- Mismatched private key and certificate (some errors surface only at build or handshake).
- New CA not yet deployed to client truststores.
- Disjoint TLS protocols/ciphers/ALPN between server and supported clients.
- Not-yet-valid, expired, or wrong-Extended-Key-Usage certificates.
- SNI hostname mapped to another tenant's cert.

Once `rotate` returns success, every Channel **selecting a snapshot after publication** uses the new version. Neither re-running `ServerBootstrap.bind()` nor restarting `EventLoopGroup` is required.

### Never Build Contexts on the EventLoop

Reading PEMs, parsing X.509, building key managers, checking chains, and calling canary endpoints burn CPU and I/O. Never run them inside `channelRead()`, `channelActive()`, or handler callbacks. Use a dedicated bounded executor; swap `AtomicReference` only once the candidate is ready.

~~~java
ExecutorService reloadExecutor = Executors.newSingleThreadExecutor(
    runnable -> new Thread(runnable, "tls-reload"));

// When a new version arrives:
reloadExecutor.execute(() -> {
    try {
        tls.rotate(nextMaterial, validator);
    } catch (Exception failure) {
        reportReloadFailure(failure);
    }
});

// On service shutdown: reloadExecutor.shutdown();
~~~

Avoid spawning overlapping reload jobs when watchers fire repeatedly. An **unbounded** executor queue is also undesirable; coalesce to "keep only the latest revision," debounce, and use a small bounded queue in practice.

## 9. Existing TLS Connections: Hot Swap Is Not a Re-Handshake

This is the single most important boundary of rotation.

~~~text
11:59  Client A ---handshake cert v1---> Channel A / SslHandler v1
12:00  admin publishes TlsSnapshot v2
12:01  Client B ---handshake cert v2---> Channel B / SslHandler v2
12:02  Client A continues its existing encrypted session (no new leaf)
~~~

A handshaken Channel keeps using its negotiated TLS session state and traffic keys. Replacing `SslContext` does **not**:

- Push the new certificate onto existing connections.
- Force browsers/clients to re-verify hostnames mid-connection.
- Upgrade an unauthenticated connection into an mTLS-authenticated one.
- Change negotiated ciphers/versions on existing connections.
- Immediately invalidate TLS sessions and session tickets clients may hold.

If policy mandates only the new certificate generation after time T:

1. Stop accepting new requests on old connections.
2. Send application-layer drain signals (e.g., WebSocket Close 1001; HTTP/2 `GOAWAY`; HTTP/1.1 `Connection: close` when appropriate).
3. Wait for in-flight requests to finish within a deadline, then close old Channels.
4. Force clients to reconnect and handshake against the new generation.

On key compromise, do not let old connections live for days just because the leaf hot-swapped; operations need an explicit emergency drain policy.

### Relation to TLS 1.3 `KeyUpdate`

TLS 1.3 `KeyUpdate` refreshes **symmetric traffic keys** inside an established session, yet does not change the server certificate/key from initial authentication. Never confuse key updates with certificate rotation; for peers to observe a new certificate, a **new full handshake on a new connection** is generally required.

## 10. Session Resumption, Session Caches, and TLS Tickets

TLS session resumption lets clients reuse session state, cutting handshake overhead. However, it complicates verifying "new clients received the new cert": **resumed sessions may omit transmitting the full certificate chain seen in a full handshake**.

| Case | What to Watch |
| --- | --- |
| TLS 1.2 session ID/cache | May resume from old session state if cache and peer permit. |
| TLS 1.2 session tickets | Server-issued tickets can remain valid for their configured lifetime. |
| TLS 1.3 PSK/session tickets | Resumption does not imply a fresh full certificate exchange. |
| Compromised old cert/key | Address session caches, ticket keys, and PSK lifetimes alongside cert swaps—not PEMs alone. |
| Probing the new certificate | Use a fresh full handshake, new client context/session cache, or a test tool disabling resumption. |
| Multi-node cluster | Ticket/session key sharing and mixed cert generations can yield inconsistent behavior across nodes. |

Never assert every resumed session sends the new leaf cert, nor assume Netty/JDK clears or preserves old caches identically across all providers. **Measure and test against your actual provider and configuration.** To enforce new certs/keys strictly, pair rotation with session/ticket controls and connection draining.

TLS 1.3 `early data` (0-RTT), if supported and enabled, introduces application replay risks. Rotation does not eliminate that risk; allow only idempotent or explicitly protected requests. Never enable a feature solely because "TLS 1.3 is newer" without reviewing semantics.

## 11. SNI: Multiple Hostnames, One TCP Listener

One endpoint can serve `api.example.com` and `chat.example.com` with distinct certificates on port 443. Clients send an SNI hostname in `ClientHello`; Netty's `SniHandler` picks the `SslContext` from a mapping.

~~~text
TLS ClientHello SNI=api.example.com
             |
         SniHandler
             |
 AtomicReference<SniSnapshot>
             |
      api.example.com  -> SslContext API v5
      chat.example.com -> SslContext Chat v8
      default          -> SslContext default
             |
      Matching SslHandler
             |
   Handshake / application codecs
~~~

To rotate hosts consistently, build a **new domain mapping** and atomically swap the entire mapping rather than mutating individual entries in a map being read by EventLoops:

~~~java
import io.netty.handler.ssl.SniHandler;
import io.netty.handler.ssl.SslContext;
import io.netty.util.DomainNameMapping;
import io.netty.util.DomainNameMappingBuilder;
import io.netty.util.Mapping;
import java.util.concurrent.atomic.AtomicReference;

final class ReloadableSniContexts {
    private final AtomicReference<DomainNameMapping<SslContext>> active;

    ReloadableSniContexts(DomainNameMapping<SslContext> initial) {
        active = new AtomicReference<>(initial);
    }

    void promote(DomainNameMapping<SslContext> validated) {
        active.set(validated);
    }

    SniHandler newHandler() {
        Mapping<String, SslContext> lookup =
            hostname -> active.get().map(hostname);
        return new SniHandler(lookup);
    }

    static DomainNameMapping<SslContext> mapping(
            SslContext defaultCtx,
            SslContext apiCtx,
            SslContext chatCtx) {
        return new DomainNameMappingBuilder<SslContext>(defaultCtx)
            .add("api.example.com", apiCtx)
            .add("chat.example.com", chatCtx)
            .build();
    }
}
~~~

In the child Channel initializer, attach `newSniHandler` at the **head of the pipeline**; it handles selection by SNI/`ClientHello`. Never add a separate `SslHandler` ahead of it simultaneously:

~~~java
ch.pipeline().addFirst("sni", reloadableSni.newHandler());
// After SNI: install application handlers per negotiated protocol.
~~~

### Mandatory SNI Considerations

- SNI hostname is **client-supplied data**, not proof of client identity. Enforce SAN validation and auth at TLS/application layers.
- Wildcards, IDN/Punycode, and hostname casing require explicit policy; avoid ad-hoc regex domain matching.
- When a hostname misses the mapping, this example returns a default context; production must decide whether fallback is safe for multi-tenancy or whether unknown SNI must reject the handshake.
- SNI selects only the cert; HTTP `Host`/`:authority` must still be checked against routing/tenant policy to prevent domain fronting or cross-tenant confusion.
- Keep SNI rotation synchronized with ALPN and trust policies if hostnames serve different protocols.
- When using native OpenSSL contexts across hosts, the mapping snapshot must keep references to **all contexts** until no reader can select them.

## 12. ALPN: Do Not Break HTTP/2 When Rotating Certificates

ALPN lets TLS client and server choose an application protocol, typically `h2` or `http/1.1`. Certificate rotation must never accidentally drop working ALPN configuration.

~~~java
import io.netty.handler.ssl.ApplicationProtocolConfig;
import io.netty.handler.ssl.ApplicationProtocolNames;
import io.netty.handler.ssl.SslContext;
import io.netty.handler.ssl.SslContextBuilder;

SslContext h2Context = SslContextBuilder
    .forServer(chainFile, keyFile, password)
    .sslProvider(SslProvider.JDK)
    .protocols("TLSv1.3", "TLSv1.2")
    .applicationProtocolConfig(new ApplicationProtocolConfig(
        ApplicationProtocolConfig.Protocol.ALPN,
        ApplicationProtocolConfig.SelectorFailureBehavior.NO_ADVERTISE,
        ApplicationProtocolConfig.SelectedListenerFailureBehavior.ACCEPT,
        ApplicationProtocolNames.HTTP_2,
        ApplicationProtocolNames.HTTP_1_1))
    .build();
~~~

This snippet is a **builder fragment** inside the TLS context factory; `chainFile`, `keyFile`, and `password` must come from a verified bundle, and `SslProvider` must be imported from Netty. After `SslHandler`, `ApplicationProtocolNegotiationHandler` selects the HTTP/2 or HTTP/1.1 pipeline by negotiated ALPN; never send HTTP/2 frames over a connection that negotiated `http/1.1`.

**Testing rotation with HTTP/2:** probes must send the right SNI, verify cert/hostname, inspect negotiated ALPN, and issue a real HTTP/2 preface/request. TLS handshake success that silently falls back to `http/1.1` does not mean the `h2` service is healthy.

If only `h2` is supported, enforce an explicit rejection policy when ALPN fails to select `h2` rather than silently wiring HTTP/1.1 codecs for HTTP/2 traffic.

## 13. mTLS: Server Certs and Client Trust Do Not Share One Lifecycle

mTLS requires mutual certificate verification: the server serves its cert, while **the server authenticates client certs** via its trust manager/client CA; the client authenticates the server via its trust anchors.

Example server mandating client certificates:

~~~java
SslContext mtlsServer = SslContextBuilder
    .forServer(serverChainPem, serverPrivateKeyPem, password)
    .sslProvider(SslProvider.JDK)
    .trustManager(clientCaBundlePem)
    .clientAuth(ClientAuth.REQUIRE)
    .protocols("TLSv1.3", "TLSv1.2")
    .build();
~~~

Here:

- `serverChainPem` + `serverPrivateKeyPem`: certificate/key for **the server to prove its identity**.
- `clientCaBundlePem`: CA trusted by the server to **verify client certificates**.
- `ClientAuth.REQUIRE`: clients must present valid certificates during handshake; `OPTIONAL` still needs application authz policy when certificates are omitted.
- `ClientAuth.NONE`: no client certificate required; typical default for standard TLS servers.

### Safe mTLS Rotation Sequence

1. **Stage the new trust CA** on servers, temporarily trusting both old and new CAs if policy allows.
2. Issue new client certs and let clients roll out and verify handshakes.
3. Monitor adoption: how many connections present old vs. new issuers.
4. At deadline, stop trusting old client certs: remove the old trust anchor and drain/reconnect existing connections.
5. When rotating server leaf/CA simultaneously, phase rollouts in small batches so both sides never lose trust at once.

Never assume rebuilding server `SslContext` with `ClientAuth.REQUIRE` re-authenticates previously handshaken TLS sessions. Any client-auth policy change for existing connections needs its own reconnect/re-authentication plan.

### Client Certificates Can Also Hot-Rotate

On a Netty client, `SslContextBuilder.forClient()` takes `keyManager(clientChain, clientKey)` for mTLS and `trustManager(serverCa)` to authenticate the server:

~~~java
SslContext clientContext = SslContextBuilder.forClient()
    .sslProvider(SslProvider.JDK)
    .keyManager(clientChainPem, clientKeyPem)
    .trustManager(serverCaPem)
    .protocols("TLSv1.3", "TLSv1.2")
    .build();

SslHandler tlsHandler =
    clientContext.newHandler(ch.alloc(), "api.example.com", 443);
SSLParameters params = tlsHandler.engine().getSSLParameters();
params.setEndpointIdentificationAlgorithm("HTTPS");
tlsHandler.engine().setSSLParameters(params);
ch.pipeline().addFirst("tls", tlsHandler);
~~~

Hostname verification is mandatory for HTTPS-style endpoints; `newHandler(alloc, host, port)` supplies peer host for TLS/SNI/session handling yet **does not replace** enabling provider-appropriate endpoint identification. Peer names and trust CAs must come from trusted policy, never from unauthenticated HTTP requests.

Clients can maintain separate snapshots for **identity** (client cert/key) and **trust** (server CA/pins), or bundle both inside one immutable client `SslContext` for synchronized publication. Test handshakes and hostname checks against a real server before deploying to production.

## 14. Detecting New Versions Automatically: `WatchService`, Polling, and Secret Mounts

Most services prefer not to restart processes when certificates renew. However, naively "watching a file and reloading immediately" risks reading **half a bundle**:

~~~text
01. cert-manager / secret agent writes new fullchain
02. file watcher receives event for fullchain
03. app reloads immediately, yet privkey is still the old version
04. build/handshake fails, or loads mismatched generation
05. new privkey finishes writing a few milliseconds later
~~~

Better design:

~~~text
ACME / Vault / cert-manager / K8s Secret
      |
      v
Stage an immutable release bundle
      |
      v
Atomic update of revision pointer / manifest
      |
      v
Watcher or poll detects "release-id changed"
      |
      v
Debounce + verify version identity
      |
      v
Single TLS reload executor: build → validate → probe → publish
      |
      v
Telemetry + rollback if post-promotion probe degrades
~~~

### `WatchService` Is Not Proof a File Is Complete

Java `WatchService` can deliver bursts of events, coalesce events, or drop events in certain conditions; in Kubernetes projected secrets, updates often happen via **symlink switches** rather than modifying a watched file in place. Network filesystems and container mounts also vary in behavior.

Practical approach:

- The issuer writes bundles into a new revision directory and publishes a **release-id manifest** only once complete.
- The application reads the manifest and files from that exact revision rather than mutable paths being overwritten mid-write.
- Watch the appropriate **directory/pointer** for your environment, or poll revision/hashes on a controlled interval to recover from missed events.
- Coalesce duplicate events, skip already-active revisions, and prevent concurrent rotations.
- If reading while pointers update, verify `release-id` before and after or read strictly from finalized versioned directories.
- Bound retries/backoff with jitter; never parse PEMs thousands of times per second when a secret provider fails.

### Use Hashes/Fingerprints Properly

Use SHA-256 fingerprints of the **leaf certificate** or version IDs as audit labels; never log private keys or private-key hashes as metric labels. Certificate fingerprints identify "which leaf is served," yet **cannot replace** validating issuer, chain, SAN, EKU, validity dates, and trust.

Keep private keys out of repositories, Docker images, CLI argv, or long-lived environment variables whenever secure secret stores/mounts exist. Restrict read permissions (`0400`/`0600` per runtime/OS), audit access, and scrub temp files once unnecessary. Log only controlled paths/revisions, never raw material.

## 15. Pre-Publish Validation: Ordered Checklist

A real validator should include at least these layers:

| Check Layer | What Errors It Catches | How to Verify |
| --- | --- | --- |
| Format | Corrupt PEM/DER, missing blocks, wrong encrypted key | X.509 parse + `SslContext` build |
| Time validity | Not yet valid, expired, clock skew | `X509Certificate.checkValidity()` against trusted clock |
| Key pair | Leaf does not match private key | Build context and perform full signing/handshake |
| X.509 attributes | Wrong SAN, `serverAuth` EKU, key usage, algorithm/bit strength | Certificate parser + policy checker |
| Chain | Missing intermediate or wrong chain order | Full handshake against real client truststore or equivalent |
| Domain | SAN omits hostname client connects to | TLS client enforcing endpoint identification |
| TLS policy | Incompatible version, cipher, sig alg, ALPN | Probe across client matrix (`h2`, HTTP/1.1, mTLS...) |
| SNI | Host mapping points to wrong leaf or default tenant | Probe each hostname with SNI and verify cert |
| Client-auth trust | Client CA, mandatory mTLS, revocation policy | Probe with/without client cert + untrusted CA cert |
| Availability | Reload concurrent with accepts, timeouts, memory pressure | Canary/integration tests + load test |

### Checking Certificate Expiration in Java

~~~java
import java.io.InputStream;
import java.nio.file.Files;
import java.nio.file.Path;
import java.security.cert.CertificateFactory;
import java.security.cert.X509Certificate;
import java.time.Duration;
import java.time.Instant;

static X509Certificate checkLeafValidity(Path pem) throws Exception {
    X509Certificate leaf;
    try (InputStream in = Files.newInputStream(pem)) {
        leaf = (X509Certificate) CertificateFactory
            .getInstance("X.509")
            .generateCertificate(in); // First certificate must be leaf.
    }
    leaf.checkValidity();
    Duration left = Duration.between(
        Instant.now(), leaf.getNotAfter().toInstant());
    if (left.compareTo(Duration.ofDays(7)) < 0) {
        throw new IllegalStateException(
            "Certificate has under 7 days before expiration");
    }
    return leaf;
}
~~~

The **7-day** threshold illustrates rotation policy, not a Netty default. For ACME/short-lived certificates, choose alert/renewal thresholds proportionally (e.g., percentage of lifetime). `CertificateFactory.generateCertificate` assumes PEM puts the **leaf first**; if bundle ordering differs, parse the collection and pick the leaf by policy instead of assuming position 0.

**Reading X.509 and calling `checkValidity` is not enough to establish trust.** Verify chain/hostname/EKU with a real TLS client or PKIX validator, and confirm key-pair match.

### Testing Old and Candidate Versions Side by Side

Before publishing, open a canary loopback listener using the **candidate context** (untouched production listener), then connect from a client with real trust config. The probe must verify:

1. TLS handshake completes within deadline.
2. Peer leaf serial/fingerprint matches the expected revision.
3. Endpoint identification (DNS SAN/hostname) succeeds.
4. Negotiated TLS version/cipher satisfies policy.
5. ALPN selected protocol matches: `h2`, `http/1.1`, or custom.
6. With mTLS, valid client certificates verify while missing/untrusted ones are rejected.
7. A simple application request/response succeeds over TLS, not just TCP open.

Never use `trustAll` or disable hostname checks when qualifying a production candidate; such tests can "PASS" even for misissued certs or untrusted CAs.

## 16. Rollback, Reload Failures, and Fail-Safe Decisions

Once published, new handshakes start using the new snapshot. Rollback must distinguish **bad configuration** from **old material that is no longer safe**.

| Failure | Action |
| --- | --- |
| Candidate PEM/parse/key mismatch | Do not publish; keep old snapshot if still trusted. |
| Candidate SAN mismatch / client distrusts CA | Do not publish; fix cert/chain or roll out trust. |
| Subset of clients fails new TLS policy | Halt rollout, analyze compatibility; roll back if policy allows. |
| Published snapshot spikes handshake failures | Roll back by publishing a previously validated snapshot, monitor new handshakes. |
| Old certificate expired | Never roll back to an expired cert as default; restore with another valid cert. |
| Old private key compromised | Never roll back to a compromised key; run incident response, revoke/drain/rotate tickets. |
| Old CA distrusted | Never revert to old chain merely because some clients still run. |
| Agent cannot fetch new cert | Alert early before expiry, retry with backoff, hold known-good until safety deadline. |

### A Useful Invariant

> **Promote only verified snapshots, and roll back only to snapshots that still satisfy current security policy.**

Snapshot `generation` is an **internal promotion counter**; never use `generation++` as proof that the leaf certificate changed. The same cert may reload due to ALPN or trust policy updates. Record release ID, SHA-256 fingerprint, expiry, and state metadata for auditing.

If rollback occurs due to certificate mismatch, connections already handshaken with the bad candidate remain running; swapping the pointer does not fix them. You may need to close/drain connections bound to the bad generation, especially under strict security policies.

## 17. OpenSSL/Native Provider: Handling Reference Counting

`SslContext` created by Netty can use JDK/JSSE or a native provider. Not all providers share identical resource lifecycles.

| Provider | Primary Lifecycle | Hot-Reload Notes |
| --- | --- | --- |
| `SslProvider.JDK` | Java `SSLContext`/`SSLEngine`, GC manages Java objects. | Immutable snapshot swap is simplest; still close Channels/threads cleanly. |
| `SslProvider.OPENSSL` | Native TLS context/objects managed by Netty implementation. | Consult provider/version docs; never guess when native memory frees. |
| `SslProvider.OPENSSL_REFCNT` | Reference-counted native `ReferenceCountedOpenSslContext`. | Requires safe owner retain/release and preventing release while Channels create handlers or handshake. |

### Dangerous Trap

~~~java
SslContext old = active.getAndSet(newContext);
((ReferenceCounted) old).release(); // NEVER do this blindly!
~~~

Just before or after the swap, another EventLoop may have read `old` without yet calling `newHandler`. Releasing the native context then causes use-after-release races when creating the engine. Conversely, **never releasing** old native contexts leaks memory across rotations.

With `OPENSSL_REFCNT`, proper design uses a **lease/ref-count ownership protocol**: readers safely acquire usage permission, create the handler, and drop the lease; retired snapshots release the owner reference only when zero readers/handlers retain it. Consult the Javadoc of `ReferenceCountedOpenSslContext`, `SslHandler`, and release semantics for your pinned Netty version. Until a verified native ownership design exists, **prefer the JDK provider** for initial hot-reload setups.

### `ByteBuf` Ownership Remains Unchanged

Certificate rotation does not alter message reference counting:

- Inbound and outbound `ByteBuf`s keep standard pipeline ownership.
- A `ByteBuf` handed off via `ctx.writeAndFlush` must not be released again in a Future listener.
- Applications must clean up un-handed-off queues when a Channel closes or handshake fails.
- `SslHandler` may buffer pending encrypted/handshake data; never rip it out of a live Channel mid-flight just to rotate certs.
- Close Channels per policy and clean up resources accordingly; never manipulate internal `SSLEngine` buffers directly.

## 18. Handshake Lifecycle, Timeouts, and Error Classification

After `SslHandler` joins a Channel, the TLS handshake runs asynchronously. `handshakeFuture()` reports success or failure. Even when `Channel.isActive()` is `true`, the handshake may still be pending; application data must not yet be treated as authenticated.

~~~mermaid
sequenceDiagram
    participant Client
    participant Socket as TCP Channel
    participant TLS as SslHandler
    participant App as Business handler
    Client->>Socket: TCP connect
    Socket->>TLS: new SSLEngine from snapshot generation G
    Client->>TLS: ClientHello, SNI/ALPN, key exchange
    TLS-->>TLS: Validate/complete handshake
    alt Handshake success
        TLS-->>App: handshakeFuture success
        Client->>TLS: Encrypted application data
        TLS->>App: Decrypted request
    else Handshake failed / timed out
        TLS-->>App: handshakeFuture failure
        TLS-->>Socket: close
    end
~~~

### Common Errors by Root Cause

| Symptom | Primary Possibility | How to Verify |
| --- | --- | --- |
| `SSLHandshakeException: PKIX path building failed` on client | Client lacks CA trust or intermediate, not Netty "failing to read file." | Client truststore/chain, certificate path. |
| `No subject alternative DNS name matching ...` | SAN does not match connecting hostname. | Leaf SAN and endpoint identification; SNI. |
| `handshake_failure` / `no cipher suites in common` | Disjoint TLS versions/ciphers/signature algorithms. | Client matrix, server config, JDK security policy. |
| `bad_certificate` / client certificate required | Wrong, missing, or untrusted mTLS client cert. | Server trust manager, client key manager, and EKU. |
| `certificate_expired` | Expired cert or skewed clock. | `notAfter`, `notBefore`, NTP/time skew. |
| `unknown_ca` | Peer does not trust chain. | Deployed CAs and intermediates. |
| Handshake timeout | Network, CPU stall, hung client, slow/incomplete handshake. | Handshake duration, EventLoop latency, timeout. |
| ALPN picks `http/1.1` instead of `h2` | Candidate missing ALPN config or client lacks `h2`. | `SslHandler.applicationProtocol()` / client negotiated protocol. |
| TLS closes on first request | Handshake incomplete, wrong app pipeline protocol, or peer close. | Lifecycle callbacks and decoder exceptions. |
| Some nodes serve new leaf, others still serve old leaf | Unsynchronized rollout; LB targets mixed instances. | Per-instance generation/fingerprint and per-node canaries. |

### Never Leak Sensitive Details in Errors

Log **error category**, generation, normalized hostname, Channel ID, protocol/cipher, and handshake duration. Avoid logging PEMs/private keys, sensitive decrypted TLS content, or full client certificates at INFO level. Bound SNI hostname metric cardinality via allowlists/domain mappings rather than arbitrary raw SNI strings.

## 19. Real Probes Using JSSE Client and Hostname Verification

`EmbeddedChannel` helps test pipeline logic and callbacks, yet cannot replace **full TLS handshake** probes with trust and hostname verification. The example below connects to a **loopback canary listener** while still verifying application hostname `api.example.com` and sending its SNI.

~~~java
import javax.net.ssl.SSLContext;
import javax.net.ssl.SSLParameters;
import javax.net.ssl.SSLSocket;
import javax.net.ssl.SNIHostName;
import java.net.Socket;
import java.security.SecureRandom;
import java.security.cert.X509Certificate;
import java.util.List;

public final class TlsProbe {
    static X509Certificate check(
            String remoteAddress, int port, String expectedDnsName)
            throws Exception {
        // Fresh SSLContext to avoid reusing old cached TLS sessions.
        SSLContext trustedClient = SSLContext.getInstance("TLS");
        trustedClient.init(null, null, new SecureRandom());

        try (Socket tcp = new Socket(remoteAddress, port);
             SSLSocket ssl = (SSLSocket) trustedClient
                 .getSocketFactory()
                 .createSocket(tcp, expectedDnsName, port, true)) {

            ssl.setSoTimeout(5_000);
            SSLParameters params = ssl.getSSLParameters();
            params.setEndpointIdentificationAlgorithm("HTTPS");
            params.setServerNames(List.of(new SNIHostName(expectedDnsName)));
            params.setApplicationProtocols(
                new String[] { "h2", "http/1.1" });
            ssl.setSSLParameters(params);

            ssl.startHandshake();
            String selected = ssl.getApplicationProtocol();
            if (!"h2".equals(selected) && !"http/1.1".equals(selected)) {
                throw new AssertionError("ALPN unexpected: " + selected);
            }

            X509Certificate leaf =
                (X509Certificate) ssl.getSession().getPeerCertificates()[0];
            leaf.checkValidity();
            return leaf;
        }
    }
}
~~~

**Critical notes when running probes:**

- This snippet uses default JVM trust managers (no `trustAll`), so internal/self-signed CAs are rejected unless the JVM trusts them properly. For private PKIs, initialize `SSLContext` with securely managed trust managers.
- If the service serves `h2` exclusively, require `"h2".equals(selected)` instead of accepting either.
- `SSLSocket.setSoTimeout` covers read operations; to bound **TCP connect timeout**, connect via `connect(InetSocketAddress, timeout)` before wrapping in TLS.
- Returning `X509Certificate` proves the peer sent that leaf on this handshake; compare fingerprint/serial/SAN against the expected release and verify CA truststore.
- For mTLS, configure client certificate/key on the probe; otherwise probes will rightly fail when the server requires client auth.
- To ensure **non-resumed** handshakes, use a fresh `SSLContext` or test tools disabling resumption per provider.
- Never run one `h2`-only probe and assume HTTP/1.1 or WebSocket configs also work: probe each supported application protocol.

### Is Probing Alone Enough to Verify Rotation?

Not yet. Probing one hostname/port may hit a single load-balanced instance; in multi-node services, verify generation and leaf fingerprint on **every node** or canary target. Also verify real application traffic after promotion, not just certificate fields.

## 20. Stratifying `EmbeddedChannel` and Integration Tests

Separate tests into three tiers to avoid testing the wrong thing.

### Tier A — Snapshot Unit Tests

Requires no real sockets. Goal: when `build`/`validator` fails, `AtomicReference` stays unchanged; on success, generation increments once; concurrent readers calling `current()` never observe partial state.

~~~java
// Pseudo-assertions in test harness:
TlsSnapshot before = tls.current();
try {
    tls.rotate(invalidMaterial, (material, candidate) -> {
        throw new IllegalStateException("Candidate rejected by policy");
    });
    throw new AssertionError("Expected validation failure");
} catch (IllegalStateException expected) {
    // Test preserves previous generation.
}
if (tls.current() != before) {
    throw new AssertionError("Invalid TLS candidate must not be promoted");
}
~~~

Also test: 50 threads reading `tls.current()` continuously while one thread rotates; every reader must see a **complete snapshot**, never generation v2 paired with context v1. Versioned records keep state atomic.

### Tier B — `EmbeddedChannel` Pipeline Tests

Build an `EmbeddedChannel` with `SslHandler` and verify it sits at the head of the pipeline, timeouts are configured, and **distinct `SslHandler` instances are created for two Channels**. You can simulate paired TLS client/server handlers by piping encrypted outbound buffers between two `EmbeddedChannel`s, though that requires driving handshake tasks and reference counting carefully.

Never conclude from adding `SslHandler` to `EmbeddedChannel` that client certificate chains are trusted. `EmbeddedChannel` provides no automatic DNS/SNI/PKIX trust unless you wire both peers completely.

### Tier C — TLS Integration / Canary Tests

This tier decides whether a candidate promotes:

1. Bind a local server / canary instance with the new context on an isolated port or namespace.
2. Create a **trusted JSSE client** or Netty TLS client with hostname verification.
3. Verify leaf serial/fingerprint, SAN/CA chain, protocol/cipher, ALPN, and real request/response.
4. For mTLS, test valid client cert, missing cert, expired cert, and untrusted CA.
5. Open a connection under v1, promote v2, open a new connection and confirm it sees v2; v1 continues running until drained.
6. Feed a broken candidate, verify active generation stays unchanged and new handshakes keep using known-good.
7. Roll back to an allowed generation, verify new connections use the rollback; old connections do not mutate mid-stream.
8. Run repeatedly under concurrent accepts to catch races, timeouts, and native memory leaks.

### Rotation Testing Cannot Wait Until Expiration

Trigger alerts/renewals **well before** expiration; in tests, use short-lived certs or controllable clocks instead of waiting for production expirations to expose bugs. The goal is proving the full issuance → publish → rollback pipeline **while serving live traffic**.

## 21. Monitoring Generations, Certificates, and Emerging Risks

Suggested metrics/telemetry:

| Metric / Field | Measured Value | Alert Condition |
| --- | --- | --- |
| `tls_active_generation` | Current snapshot version per instance. | Node generation lags past rollout window. |
| `tls_active_cert_not_after_timestamp` | Leaf expiry timestamp. | Remaining lifetime below threshold. |
| `tls_active_cert_serial` / fingerprint in metadata | Active leaf for auditing; avoid high-cardinality labels. | Fingerprint mismatches expected release. |
| `tls_reload_attempts_total` | Total candidate load attempts. | Repeated consecutive failures. |
| `tls_reload_failures_total{reason}` | Parse/validate/handshake/policy errors. | Reload failures close to expiry. |
| `tls_reload_duration_seconds` | Build/validate/probe duration. | Abnormal spikes or slow probes. |
| `tls_handshake_success_total` | Handshake successes per instance/generation. | Success rate drops post-promotion. |
| `tls_handshake_failures_total{cause}` | Handshake failures by bounded cause class. | Hostname/CA/protocol mismatches rise. |
| `tls_handshake_duration_seconds` | Handshake latency. | TLS CPU/entropy/client latency spikes. |
| `tls_connections_by_generation` | Live Channels per generation. | Old connections survive past drain deadline. |
| `tls_negotiated_protocol` / `tls_alpn_selected` | Actual TLS version and ALPN. | Unexpected downgrade or missing `h2`. |
| `tls_mtls_client_issuer_distribution` | Normalized client cert issuers. | Too many connections still on old CA. |

### Incidents Can Have Two Sides

`tls_active_generation` reports 7 on every node, yet clients still report the old cert. Causes can include session resumption, long-lived TCP connections, an upstream CDN/TLS edge, a load balancer routing elsewhere, or an SNI map falling back to a stale default context.

Telemetry must therefore separate:

- **Cert at actual TLS termination:** proxy/CDN/ingress or Netty app?
- **Current snapshot:** context listener will select for new connections.
- **Generation used at handshake:** recorded when `SslHandler` was created.
- **Session resumption status:** if exposed by provider.
- **Client-observed leaf on full handshake:** verified externally.

A single "TLS config reload success" metric never proves clients actually receive the new certificate.

## 22. Runbook: Rotating TLS Certificates Without Stopping the Listener

This runbook applies when the application **terminates TLS directly in Netty**. If TLS terminates at an ingress/proxy/CDN, real rotation occurs at the ingress controller, load balancer, or edge secret store—updating backend `SslContext` alone will not rotate edge certs.

### Before Rotation

1. Confirm the TLS termination point, hostname/SNI list, client TLS versions, ALPN, and mTLS policies.
2. Record leaf serial, fingerprint, SANs, issuer, chain, and `notAfter` across **all production instances**.
3. Check deadlines: remaining validity, rollback window, any key compromise?
4. Provision leaf + key + chain for the new release; restrict permissions in secret store / immutable bundle.
5. Verify private key matches leaf, chain completeness, and client CA trust.
6. If rotating CAs, roll out client trust anchors first or use an overlap window.
7. Prepare alerts, dashboards, and a still-secure rollback target.

### During Rotation

1. Stage the release bundle on canary; run `build` and validators.
2. Run full handshakes (never `trustAll`) verifying hostname, SNI, TLS versions, and ALPN.
3. Run positive/negative mTLS tests if policy mandates mTLS.
4. Promote the immutable snapshot on **one canary instance**, not the whole cluster at once.
5. Open fresh connections to that instance and confirm the new leaf.
6. Watch handshake success/failure, latency, and application errors.
7. Once canary stabilizes, roll out batch by batch; confirm generations converge before deadline.
8. Track old connections; drain/close per policy, especially long-lived WebSocket/HTTP/2 sessions.

### After Rotation

1. Verify every node serves the expected fingerprint (via fresh full handshakes).
2. Verify live production traffic, not just open TLS ports.
3. For mTLS/CA rotation, confirm clients migrated to new certs/CAs on schedule.
4. Revoke/block old certificates per policy; remove unneeded secret material.
5. Clean up session caches, ticket keys, and old native contexts safely per provider and incident policy.
6. Record audit trail: actor/source of promotion, release ID, timestamp, outcome, rollback/canary evidence.
7. Update expiry alerts to the new leaf and schedule the next renewal.

**Success criteria:** fresh full handshakes see the right cert; supported clients authenticate and exchange data normally; active connections follow drain deadlines; zero native memory/Channel leaks; and zero listener restarts.

## 23. Graceful Drain When Old Certificates Must Leave the System

Hot-swapping is the **publish** step; draining is **completing migration**. In applications with long-lived connections, swapping pointers alone can leave old generations running for hours or days.

Tagging the generation onto each Channel when initializing `SslHandler` helps:

~~~java
import io.netty.util.AttributeKey;
import io.netty.channel.Channel;

static final AttributeKey<Long> TLS_GENERATION =
    AttributeKey.valueOf("tls.generation");

static void initializeTls(Channel ch, ReloadableTlsContext provider) {
    TlsSnapshot selected = provider.current();
    ch.attr(TLS_GENERATION).set(selected.generation());
    SslHandler tls = selected.context().newHandler(ch.alloc());
    ch.pipeline().addFirst("tls", tls);
}
~~~

Track child Channels via `ChannelGroup` or a generation-indexed connection registry. When retiring an old generation:

~~~text
ACTIVE gen 5: accepts new connections
RETIRED gen 4: never selected for new, existing channels remain
  |
  +-- HTTP/1.1: stop keep-alive / send Connection: close if appropriate
  +-- HTTP/2: GOAWAY, drain streams until deadline
  +-- WebSocket: stop producer, Close(1001), await reply/timeout
  +-- Custom TCP: application shutdown signal if protocol defines one
  |
  +-- deadline elapsed -> close residual Channels
  |
  +-- all old channels gone -> eligible to retire old resources
~~~

### Avoid Closing Tens of Thousands of Connections Simultaneously Unless Emergency

Mass reconnects trigger "thundering herds" against TLS CPU, auth backends, and downstream services. For routine renewals, drain in batches with jitter/backoff respecting connection capacity. For **key compromise**, security policy may require faster termination, accepting the availability trade-off.

If a Channel has an in-flight request, distinguish "stop accepting new requests" from "aborting an active response." Snapping sockets mid-write drops responses; graceful draining uses deadlines and protocol-native shutdown signals.

### Items Requiring Separate Cleanup

- Netty-owned TLS Channels and handlers: close Channels / handle `channelInactive()` per lifecycle.
- Un-handed-off app buffers: release or cancel bounded tasks.
- Dedicated worker executors: stop accepting and shut down per policy, never blocking in the EventLoop.
- Staged cert/key files: delete/revoke when no longer needed per secret-retention rules.
- Native contexts: release per ownership protocol **after** zero readers/leases remain.
- Cached certificate metadata: purge retired entries while keeping secret-free audit logs.

## 24. Private Key Lifecycle and Trust Chain Security

Certificate rotation is part of **key lifecycle management**, not merely swapping files.

| Risk | Recommended Control |
| --- | --- |
| Private keys in git/images/logs | Secret stores, ephemeral mounts, least-privilege permissions, secret scanning. |
| New cert reuses compromised private key | Generate fresh key pair, run incident response, revoke old cert. |
| Cert issued with wrong SAN | Validate SAN/hostname before publish; canary hostname verification. |
| Root/intermediate silently changed | Version trust bundles and evaluate chains. |
| New CA missing from client fleet | Deploy trust before identity; overlap with deadline. |
| Server cert expires due to broken agent | Expiry alerts + controlled manual issuance fallback. |
| Secret files updated half-way | Versioned immutable bundles + atomic pointer; never reload per file event. |
| Old certs/keys lingering on disk | Retention policy and secure deletion per storage/secret-store capabilities. |
| Session tickets stay valid too long post-incident | Bound ticket lifetimes/keys, drain and reset per provider. |
| Trying TLS renegotiation to push new cert | Do not rely on renegotiation; require reconnect/full handshake. |
| Downgrading TLS versions/ciphers | Explicit TLS policy, client compatibility tests, mismatch alerts. |
| SNI and Host routing diverge | Validate hostname/tenant in application/gateway. |

### Correct Trust Direction

For standard HTTPS:

~~~text
Server presents: leaf + intermediate chain
Client trusts:   root/intermediate anchors in client truststore
Client verifies: chain + time + SAN hostname + key usage + policy
~~~

Adding mTLS:

~~~text
Client presents: client leaf + chain
Server trusts:   client issuing CA(s) in server trustManager
Server verifies: client cert chain + validity + EKU + identity/authorization mapping
~~~

**A CA-valid client certificate does not automatically grant access.** Applications must still map Subject/SAN/SPIFFE ID to principals, roles, and authorization policies; truststores perform **certificate authentication**, not access control.

## 25. Troubleshooting Table

| Symptom | Typical Cause | Remediation |
| --- | --- | --- |
| Replaced PEM files yet server returns old leaf | `SslContext` built once at startup and never reloaded. | Build new context, publish atomically for new Channels. |
| Reload succeeded yet existing WebSockets see old state | Existing `SslHandler` keeps original cert. | Drain/reconnect per policy; never mutate live engines. |
| Only some clients fail after rotation | Chain/CA/SAN/ALPN/ciphers incompatible with that client group. | Client compatibility matrix and full-handshake canary. |
| New CA breaks mTLS clients | New trust CA not rolled out before client identities. | Controlled CA overlap, phased rollout. |
| TLS 1.3 resumption hides cert verification | Resumed session omits full cert exchange. | Fresh client context, test full handshake and ticket policy. |
| `SSLHandshakeException: PKIX ...` | Client distrusts new chain. | Fix intermediate/truststore; never use `trustAll`. |
| Handshake timeouts spike right after reload | EventLoop building certs, disk I/O, or TLS CPU overload. | Build off EventLoop, canary, monitor TLS CPU. |
| Native memory grows after each rotation | Failed to release retired OpenSSL ref-counted contexts. | Snapshot lease/refcount protocol or JDK provider. |
| Crash/race when releasing old context | Premature release while another Channel calls `newHandler` on old snapshot. | Synchronize leases before release; never release blindly. |
| SNI A serves tenant B's cert | Mutated map entries individually, bad fallback/hostname. | Atomic mapping snapshots, allowlists, SNI probes. |
| HTTP/2 breaks after cert renewal | Candidate dropped ALPN config. | Probe negotiated protocol and `h2` request before promotion. |
| One node misses reload | Dropped file watch event or symlink secret mount swap. | Poll version ID + watcher, per-instance metrics. |
| Reloads fire continuously without cert changes | Watcher emits multiple events / no revision dedupe. | Debounce and skip active revision/fingerprint. |
| Rollback restores a compromised key | Rollback skipped current security policy check. | Roll back only to snapshots that remain safe. |
| Client succeeds despite wrong server cert hostname | Client omitted endpoint identification. | Enable hostname verification and matching SNI. |
| Private key appears in logs or heap dumps | Overly broad object/config dumps. | Redact, restrict dump access, tighten secret handling. |
| Cannot tell which generation served a connection | Logged active generation at query time instead of Channel init. | Stamp generation onto Channel when creating `SslHandler`. |
| Dropped requests during drain | Snapped TCP before completing response. | Protocol-level graceful shutdown, deadlines, retry/idempotency. |

## 26. Practice Exercises

### Exercise 1 — Hot-Swapping Certificates Without Listener Restart

Generate two certificate chain + private key sets for the same lab hostname (using distinct keys). Run `ReloadableTlsContext` and `ReloadableTlsInitializer` in a TCP TLS echo server.

Requirements:

1. Start with release A and confirm TLS echo succeeds.
2. Open connection A and record the leaf certificate/fingerprint on the client.
3. Promote release B via `rotate` after full validator checks.
4. Open connection B; confirm fresh handshakes receive leaf B.
5. Confirm the listener stays on the same port and connection A keeps working until closed intentionally.
6. Feed a broken candidate C; confirm the active generation stays unchanged.
7. Measure handshake success rate, active generation, and reload duration.

**Acceptance criteria:** rotate certs without rebinding ports or stopping `EventLoopGroup`; zero Channels observe half-built contexts; failed candidates never disrupt live traffic.

### Exercise 2 — TLS Certificate SAN/CA/ALPN Validation Matrix

Build a client matrix covering:

| Case | Input | Expectation |
| --- | --- | --- |
| 1 | Valid DNS SAN, trusted CA | TLS handshake succeeds. |
| 2 | Wrong DNS SAN, valid CA | Hostname verification fails. |
| 3 | Valid SAN, untrusted CA | PKIX/trust verification fails. |
| 4 | Expired certificate | Validation/publication rejected. |
| 5 | Mismatched cert and private key | Build/handshake rejected before publish. |
| 6 | Client supports only server-blocked protocols | Handshake fails. |
| 7 | Server requires `h2`, candidate omits ALPN | `h2` canary must FAIL. |
| 8 | mTLS server `REQUIRE`, client omits cert | mTLS handshake fails. |
| 9 | mTLS client holds valid cert/CA | Handshake and endpoint authorization succeed. |
| 10 | Session resumption permitted post-rotation | Never assume new leaf was sent; probe with full handshake. |

### Exercise 3 — Multi-Tenant SNI

Use `ReloadableSniContexts` to serve two hostnames on one port. Rotate hostname A's certificate while keeping hostname B intact:

1. Create generation 1 mapping with two certificate contexts.
2. Execute full handshakes for SNI A, SNI B, and an unmapped hostname.
3. Build a new mapping replacing only A's context while reusing B's context.
4. Atomically publish the mapping; repeat handshake tests.
5. Confirm B keeps trust, A serves the new cert, and unknown SNI follows policy.
6. Under concurrent load, verify zero half-swapped mapping entries ever appear.

### Exercise 4 — Missed File Events and Failed Reloads

Simulate a watcher firing on `fullchain.pem` before `privkey.pem`. Then switch to versioned directories plus a manifest:

- Never promote a partial bundle.
- Ignore duplicate events for the same release ID.
- Coalesce incoming updates while a reload job is running so only the latest release executes.
- When a secret store is transiently unreachable, retry with backoff while preserving expiry alerts.
- On genuine expiration, execute fail-safe/incident policy rather than running indefinitely.

### Exercise 5 — Long-Lived Connections and Emergency Rotation

Keep 100 WebSocket/TCP TLS connections open. Promote a new release and observe how many Channels stay on the old generation. Design:

1. Graceful drain for routine renewal over 5 minutes with jitter.
2. Emergency drain on key compromise.
3. Certificate revocation / CA notifications.
4. Session ticket / PSK cache handling per provider.
5. Monitoring for reconnect storms, handshake CPU, and error budgets.

**Never put a blocking `Thread.sleep` flow on the EventLoop to drain.** Use scheduled tasks, Futures, and `ChannelGroup`s aligned with lifecycle.

## 27. Self-Assessment Questions

1. **Why does replacing cert files on disk not update certificates on existing connections?** Because `SslHandler`/`SSLEngine` were already constructed and handshaken earlier; TLS sessions do not swap leaf certs automatically.
2. **Can `SslContext` be shared?** Yes, as a factory across connections; never share **one `SslHandler`** across Channels.
3. **What should the publication point for new configuration be?** An atomic swap of a validated immutable snapshot.
4. **Why keep generation and context in the same record?** So readers never observe one revision's generation paired with another revision's context.
5. **Why keep cert building off the EventLoop?** Parsing keys/chains, I/O, and probing can block/consume CPU and stall all Channels sharing that EventLoop.
6. **What should happen if a reload fails?** Refuse to promote the candidate, alert, and keep the known-good snapshot if still secure.
7. **If the old private key leaked, can you roll back to it?** No; follow incident response—rotate keys, revoke, and drain/reset tickets.
8. **Does session resumption guarantee peers see the new certificate?** No; probe with full handshakes and manage ticket/cache policies.
9. **Does TLS 1.3 `KeyUpdate` swap the leaf certificate?** No; it updates traffic keys without altering initial server authentication.
10. **Should an SNI mapping mutate entries in place while serving?** No; build a fresh mapping and swap atomically.
11. **Does an SNI hostname authenticate the client?** No; SNI is solely a client-supplied hint for picking a server cert.
12. **How does ALPN tie into cert rotation?** Candidate TLS contexts must preserve `h2`/http1 configuration; handshake success with the wrong negotiated protocol is still a rollout failure.
13. **What two roles do server cert/key and client truststore play in mTLS?** Server proves its own identity and authenticates client certificates.
14. **Does enabling `ClientAuth.REQUIRE` re-authenticate already-open connections?** No; it requires new handshakes or dedicated re-authentication.
15. **Why can file-watcher events arrive at bad times?** Events can fire before cert/key match the same revision; symlink mounts and OS watchers also drop or duplicate events.
16. **Can `SslProvider.OPENSSL_REFCNT` release the old context immediately on swap?** Not while readers/handlers still hold ownership; a lease/ref-count protocol is needed.
17. **What does `handshakeFuture()` report?** Handshake outcome for one `SslHandler`/connection, not cluster health.
18. **Why must probes enable hostname verification?** To catch certs trusted by a CA whose SAN fails to match the endpoint.
19. **What harm comes from closing 10,000 connections simultaneously?** Causes reconnect storms, spiking TLS CPU and backend load.
20. **If TLS terminates at ingress, does rotating backend `SslContext` change the cert clients see?** Usually no; rotate where TLS actually terminates.

## 28. Production Deployment Checklist

- [ ] Identify exact TLS termination points and all hostnames/SNIs/ports.
- [ ] Maintain inventory of leaf fingerprints/serials/expiry, issuers, chains, and owners.
- [ ] Store cert/key/chain in immutable release bundles; never update half a bundle.
- [ ] Protect private keys via secret stores and least-privilege permissions.
- [ ] Validate format, `notBefore`/`notAfter`, SAN, EKU, key match, and client trust.
- [ ] Run canary full handshakes with hostname verification and ALPN/mTLS checks.
- [ ] Build `SslContext` off the EventLoop and promote atomically.
- [ ] Instantiate a new `SslHandler` per child Channel.
- [ ] Keep generation, release ID, and metadata together in snapshots.
- [ ] Ensure failed candidates never disrupt the active snapshot.
- [ ] Restrict rollback strictly to still-secure material.
- [ ] Enforce deadline-bounded drain policies for existing connections and long-lived streams.
- [ ] Address session resumption/ticket rotation when high security is required.
- [ ] Test native OpenSSL context ownership/release policies (if used).
- [ ] Sequence mTLS trust CA and client identity rollouts with overlap when needed.
- [ ] Ensure TLS versions/ciphers/ALPN do not shift unintentionally.
- [ ] Ensure watchers/pollers do not rely on a single event, with debouncing and revision dedupe.
- [ ] Authenticate/authorize reload triggers, audit changes, and rate-limit.
- [ ] Emit per-instance metrics for generation, expiry, handshake errors, ALPN, and connections per version.
- [ ] Test rollbacks, invalid candidates, concurrent accepts, and memory leaks.
- [ ] Never read secrets or build contexts on pipeline EventLoops.
- [ ] Never write private keys/tokens to logs, metric labels, or client error responses.

## 29. References

- [Netty 4.2 — `SslContext`](https://netty.io/4.2/api/io/netty/handler/ssl/SslContext.html): TLS context factory, `newHandler`, and provider options.
- [Netty 4.2 — `SslContextBuilder`](https://netty.io/4.2/api/io/netty/handler/ssl/SslContextBuilder.html): server/client certificates, private keys, trust managers, protocols, and ALPN.
- [Netty 4.2 — `SslHandler`](https://netty.io/4.2/api/io/netty/handler/ssl/SslHandler.html): handshake Future, timeouts, encrypt/decrypt, and Channel lifecycle.
- [Netty 4.2 — `SslProvider`](https://netty.io/4.2/api/io/netty/handler/ssl/SslProvider.html): JDK/OpenSSL providers and native availability.
- [Netty 4.2 — `ReferenceCountedOpenSslContext`](https://netty.io/4.2/api/io/netty/handler/ssl/ReferenceCountedOpenSslContext.html): native ref-counted context lifetime.
- [Netty 4.2 — `SniHandler`](https://netty.io/4.2/api/io/netty/handler/ssl/SniHandler.html): choosing TLS context via Server Name Indication.
- [Netty 4.2 — `ApplicationProtocolNegotiationHandler`](https://netty.io/4.2/api/io/netty/handler/ssl/ApplicationProtocolNegotiationHandler.html): installing application pipelines after ALPN.
- [Netty 4.2 — `ChannelInitializer`](https://netty.io/4.2/api/io/netty/channel/ChannelInitializer.html) and [`ChannelFuture`](https://netty.io/4.2/api/io/netty/channel/ChannelFuture.html): asynchronous lifecycle and completion.
- [Java 17 — JSSE Reference Guide](https://docs.oracle.com/en/java/javase/17/security/java-secure-socket-extension-jsse-reference-guide.html): `SSLContext`, `SSLEngine`, trust/identity managers, and TLS sessions.
- [RFC 8446 — TLS 1.3](https://www.rfc-editor.org/rfc/rfc8446): handshake, session resumption, KeyUpdate.
- [RFC 6066 — TLS Extensions](https://www.rfc-editor.org/rfc/rfc6066): SNI and TLS extensions.
- [RFC 7301 — TLS ALPN](https://www.rfc-editor.org/rfc/rfc7301): application protocol negotiation.
- [RFC 5280 — Internet X.509 PKI](https://www.rfc-editor.org/rfc/rfc5280): certificate fields and path validation.
- [RFC 8555 — ACME](https://www.rfc-editor.org/rfc/rfc8555): automated certificate issuance and renewal protocol.

> **Takeaway:** Proper rotation in Netty follows **build new `SslContext` → validate thoroughly → publish atomically for new Channels → observe and drain old Channels → reclaim material/native resources safely**. Never mistake overwriting a PEM file for rotating certificates on active connections, and never release an old native context while readers or handlers still use it.
