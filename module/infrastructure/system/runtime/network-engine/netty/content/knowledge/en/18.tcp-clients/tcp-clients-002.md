# DNS Resolution and Resolver Lifecycle Management

> **Chapter:** TCP client  
> **Module:** `RUNTIME_NETWORK_ENGINE_NETTY` — build asynchronous network clients/servers with Netty; understand EventLoop, Channel, pipeline handlers, codecs, and TCP/UDP transports; practice ByteBuf management, reference counting, backpressure, TLS, EmbeddedChannel testing, and avoiding EventLoop blocking.

When a TCP client calls `connect("api.example.net", 443)`, the system cannot send packets to a domain name at the IP layer. It must translate the hostname into one or more IP addresses before attempting to establish a TCP socket. This makes DNS part of the **asynchronous connection path**, rather than merely an initialization step at application startup.

DNS can be slow, have expired cache entries, change addresses after failover, return both IPv4/IPv6, or fail when nameservers stop responding. Furthermore, Netty's own resolver may own UDP/TCP channels, caches, and in-flight queries. Creating resolvers repeatedly, running blocking lookups on an EventLoop, or forgetting to close a resolver when a service stops can cause even a seemingly simple client to suffer latency spikes, resource exhaustion, and reconnect failures.

This lesson explains **DNS resolution in `Bootstrap`, how to use `DnsAddressResolverGroup`, resolver and EventLoop lifecycles**, along with decisions around caching, timeouts, retries, TLS, security, and testing.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish a hostname, an unresolved address, and a resolved `InetSocketAddress`.
2. Diagram the flow: DNS → TCP connect → TLS handshake → application handshake.
3. Understand the roles of `Bootstrap.resolver`, `AddressResolverGroup`, `AddressResolver`, `DnsNameResolverBuilder`, and `DnsAddressResolverGroup`.
4. Configure asynchronous DNS resolution without blocking the EventLoop.
5. Choose the proper owner and lifecycle for a resolver group shared across multiple connections.
6. Understand cache TTL, negative TTL, DNS query timeouts, and IP family preference.
7. Distinguish DNS errors from TCP connect, TLS, and application protocol errors.
8. Design retries, reconnects, and DNS freshness without causing reconnect storms.
9. Handle multiple A/AAAA addresses and avoid confusing address selection with Happy Eyeballs.
10. Manage hostnames when using TLS, verify certificates, and defend against SSRF/DNS rebinding.
11. Test handlers with `EmbeddedChannel` and real DNS behavior with controlled fixtures.
12. Know the shutdown sequence so no DNS Channels, queries, or EventLoops are left behind.

## 2. The Path from Hostname to TCP Connection

Suppose a client wants to connect to `orders.internal.example:8443`:

```mermaid
flowchart LR
    H["Hostname + port"] --> D["DNS resolution"]
    D --> I["IP address candidate"]
    I --> C["TCP connect"]
    C --> T["TLS handshake if enabled"]
    T --> P["Application ready / request-response"]
```

Distinguish the outcomes of these phases:

| Phase | What does success mean? | What is NOT guaranteed? |
| --- | --- | --- |
| DNS | Obtained an address matching the name via the resolver | Whether the TCP port is open or the IP is reachable |
| TCP connect | Completed connect to an address/port | Whether TLS/certificates and application protocol are valid |
| TLS handshake | Established TLS channel and verified per policy | Whether the server has processed business requests |
| Application readiness | Completed initial protocol handshake/request | Whether future requests will all succeed |

**DNS success does not equal TCP success.** DNS may return the right IP while the server's port is closed. Conversely, a TCP socket may connect to the IP while the TLS certificate does not match the hostname.

### One connect does not necessarily mean one new network lookup

If the hostname is already in a valid DNS cache, the resolver may not send a new network query. If the application already holds a resolved `InetSocketAddress`, the connect path may skip lookup altogether. Thus `connect attempts` and `DNS network queries` metrics do not necessarily share the same counts.

## 3. Hostname, InetAddress, and InetSocketAddress

Java/Netty typically work with these types:

- `String`: hostname or IP literal from configuration.
- `InetAddress`: an IP address represented as an object.
- `InetSocketAddress`: host/IP address plus port; may be unresolved.
- `SocketAddress`: superclass for transport addresses.

### Creating an unresolved address without a lookup

```java
String host = "api.example.net";
int port = 443;

InetSocketAddress remote =
    InetSocketAddress.createUnresolved(host, port);

assert remote.isUnresolved();
```

`createUnresolved` preserves the hostname and port for the configured resolver to resolve later. It does not trigger a DNS lookup when constructing the object.

### A commonly misunderstood constructor

```java
// May invoke the JDK's name resolution mechanism upon construction.
InetSocketAddress remote =
    new InetSocketAddress("api.example.net", 443);
```

Do not construct this object inside an EventLoop callback if the goal is to guarantee no blocking lookup occurs. With Netty, prefer `InetSocketAddress.createUnresolved` or call `Bootstrap.connect(String, int)` with an appropriate resolver configured.

### Do not confuse an IP literal with a hostname

If the configuration is `192.0.2.10`, the application may not need DNS. However, with TLS, the target hostname used for SNI/hostname verification can differ from the IP address used for routing. Resolving to an IP does not permit skipping certificate verification.

## 4. Bootstrap.connect and the Resolver

`Bootstrap` is the entry point for a Netty 4.x TCP client:

```java
Bootstrap bootstrap = new Bootstrap()
    .group(eventLoopGroup)
    .channel(NioSocketChannel.class)
    .handler(channelInitializer);

ChannelFuture future = bootstrap.connect("api.example.net", 443);
```

Netty 4.1's `Bootstrap.connect(String, int)` builds an unresolved address and runs a `resolve-and-connect` path. When a custom DNS policy is required, register:

```java
bootstrap.resolver(addressResolverGroup);
```

Netty queries `AddressResolverGroup` when the remote address is unresolved; the result is used for the TCP connection attempt.

### If you want to use an already-resolved address

The application can also perform a lookup through the resolver, pick a resolved `InetSocketAddress`, and call `bootstrap.connect(chosen)`. This is necessary when filtering addresses per security policy or orchestrating custom IPv4/IPv6 fallback. Do not resolve once to inspect and then let Bootstrap **resolve the name a second time**, because the new result might differ.

### `disableResolver` does not turn a name into an IP

`bootstrap.disableResolver()` turns off automatic resolution. It only makes sense when the caller passes an address usable directly by the transport or manages resolution itself. Never use it as an "optimization" for an unresolved hostname.

## 5. Netty Resolver Abstractions

| API | Role |
| --- | --- |
| `AddressResolverGroup<T>` | Creates, reuses, and closes resolvers for EventExecutors |
| `AddressResolver<InetSocketAddress>` | Returns a future for `resolve` or `resolveAll` of a socket address |
| `NameResolver<InetAddress>` | Resolves a hostname into an IP |
| `DnsAddressResolverGroup` | Group using Netty's DNS resolver |
| `DnsNameResolver` | Concrete DNS resolver with queries/cache/transport |
| `DnsNameResolverBuilder` | Configures DNS sockets, timeouts, TTLs, address family, and nameservers |
| `DefaultAddressResolverGroup` | Default resolver mechanism backed by JDK |
| `NoopAddressResolverGroup` | Performs no resolution; for cases where addresses are already handled |

Per Netty's API, `AddressResolverGroup.getResolver(EventExecutor)` supplies a resolver bound to that executor; subsequent calls on the same executor can reuse the resolver. The group exposes `close()` to close the resolvers it created.

### DefaultNameResolver can be blocking

`DefaultNameResolver` uses the JDK's name lookup, and Netty's API documentation explicitly states this is a **blocking lookup on the calling thread**. Hence `Bootstrap.connect` returning a `ChannelFuture` does not automatically ensure every underlying DNS implementation is non-blocking.

When you need to guarantee DNS follows an asynchronous design suitable for Netty EventLoops, use `DnsAddressResolverGroup` or a verified asynchronous resolver implementation.

## 6. Async DNS and Two Different Futures

```java
// When interacting with the resolver directly:
Future<InetSocketAddress> resolveFuture =
    resolver.resolve(unresolvedAddress);

// When using Bootstrap to connect:
ChannelFuture connectFuture =
    bootstrap.connect(unresolvedAddress);
```

- `Future<InetSocketAddress>` indicates whether **resolution** succeeded or failed.
- The `ChannelFuture` returned from connect reflects the **TCP connection attempt**, which may include the prior resolution step.
- `SslHandler.handshakeFuture()` reflects the **TLS handshake** and certificate policy.
- Application request futures reflect yet another layer, such as a response matching a request ID.

Do not conflate these futures into a single metric or use an earlier phase's success to conclude a later phase succeeded.

### Listeners instead of synchronous waiting

```java
ChannelFuture future =
    bootstrap.connect("api.example.net", 443);

future.addListener((ChannelFutureListener) result -> {
    if (result.isSuccess()) {
        Channel connected = result.channel();
        // TCP connect succeeded: proceed with TLS/application.
    } else {
        Throwable cause = result.cause();
        // Record connect failure metric, retry within bounds.
    }
});
```

Listeners should be short and non-blocking. Never call `sync()`, `await()`, or `Future.get()` from an I/O EventLoop; if a demo client needs to wait to avoid exiting early, wait on `main` or a lifecycle management thread.

## 7. Creating DnsAddressResolverGroup with a Builder

Netty 4.1.x example:

```java
import io.netty.channel.socket.nio.NioDatagramChannel;
import io.netty.channel.socket.nio.NioSocketChannel;
import io.netty.resolver.ResolvedAddressTypes;
import io.netty.resolver.dns.DnsAddressResolverGroup;
import io.netty.resolver.dns.DnsNameResolverBuilder;

DnsNameResolverBuilder options = new DnsNameResolverBuilder()
    .datagramChannelType(NioDatagramChannel.class)
    .socketChannelType(NioSocketChannel.class)
    .queryTimeoutMillis(2000)
    .ttl(0, 60)
    .negativeTtl(5)
    .resolvedAddressTypes(ResolvedAddressTypes.IPV4_PREFERRED);

DnsAddressResolverGroup dnsGroup =
    new DnsAddressResolverGroup(options);
```

Explanation:

- `datagramChannelType`: UDP Channel for sending DNS queries. Some older Netty 4.1 versions used the API name `channelType`.
- `socketChannelType`: TCP fallback **to the DNS server** when needed, not the TCP connection to the application.
- `queryTimeoutMillis(2000)`: per-DNS-query timeout in the resolver; not the overall deadline for the entire connect.
- `ttl(0, 60)`: clamps positive answer TTLs to the 0–60 second range; does not force every answer to live 60 seconds.
- `negativeTtl(5)`: duration to cache certain failed resolution results.
- `IPV4_PREFERRED`: prefers IPv4 per policy; does not mean all IPv6 addresses are discarded or that every connect tries all addresses.

Numbers in this example are illustrative choices. Measure DNS latency, cache hit/miss ratios, failover latency, and dual-stack needs before applying in production.

### Why not call `options.build()` directly?

`DnsNameResolverBuilder.build()` constructs a standalone `DnsNameResolver` requiring a specific EventLoop. When using `DnsAddressResolverGroup(options)`, the group binds the builder appropriately to each created resolver's EventLoop. Do not configure an arbitrary EventLoop on a shared builder unless you genuinely need it and understand its impact.

## 8. Complete Netty 4.x TCP Client Example

This client accepts a hostname/port from the command line and speaks a line-based protocol. When the Channel becomes active, it sends `PING\n`, waits for one response line, and closes. The key highlight is that **the resolver group outlives individual connections** and is closed alongside the service, rather than being created inside each handler.

**Example file:** `DnsTcpClient.java`. Requires Netty 4.x with the DNS resolver module and Java 8+.

```java
import io.netty.bootstrap.Bootstrap;
import io.netty.channel.Channel;
import io.netty.channel.ChannelFuture;
import io.netty.channel.ChannelFutureListener;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInitializer;
import io.netty.channel.ChannelOption;
import io.netty.channel.EventLoopGroup;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.channel.nio.NioEventLoopGroup;
import io.netty.channel.socket.SocketChannel;
import io.netty.channel.socket.nio.NioDatagramChannel;
import io.netty.channel.socket.nio.NioSocketChannel;
import io.netty.handler.codec.LineBasedFrameDecoder;
import io.netty.handler.codec.string.StringDecoder;
import io.netty.handler.codec.string.StringEncoder;
import io.netty.resolver.ResolvedAddressTypes;
import io.netty.resolver.dns.DnsAddressResolverGroup;
import io.netty.resolver.dns.DnsNameResolverBuilder;

import java.net.InetSocketAddress;
import java.nio.charset.StandardCharsets;

public final class DnsTcpClient {
    private static final int MAX_LINE_BYTES = 4096;

    public static void main(String[] args) throws Exception {
        String host = args.length > 0 ? args[0] : "localhost";
        int port = args.length > 1
            ? Integer.parseInt(args[1]) : 9000;

        EventLoopGroup ioGroup = new NioEventLoopGroup(1);
        DnsAddressResolverGroup dnsGroup =
            new DnsAddressResolverGroup(
                new DnsNameResolverBuilder()
                    .datagramChannelType(NioDatagramChannel.class)
                    .socketChannelType(NioSocketChannel.class)
                    .queryTimeoutMillis(2000)
                    .ttl(0, 60)
                    .negativeTtl(5)
                    .resolvedAddressTypes(
                        ResolvedAddressTypes.IPV4_PREFERRED));

        try {
            Bootstrap bootstrap = new Bootstrap()
                .group(ioGroup)
                .channel(NioSocketChannel.class)
                .resolver(dnsGroup)
                .option(ChannelOption.TCP_NODELAY, true)
                .option(ChannelOption.CONNECT_TIMEOUT_MILLIS, 3000)
                .handler(new ChannelInitializer<SocketChannel>() {
                    @Override
                    protected void initChannel(SocketChannel ch) {
                        ch.pipeline()
                          .addLast("frame",
                              new LineBasedFrameDecoder(MAX_LINE_BYTES))
                          .addLast("decoder",
                              new StringDecoder(StandardCharsets.UTF_8))
                          .addLast("encoder",
                              new StringEncoder(StandardCharsets.UTF_8))
                          .addLast("business", new ProbeHandler());
                    }
                });

            // Does not perform JDK lookup in this factory call.
            InetSocketAddress target =
                InetSocketAddress.createUnresolved(host, port);

            ChannelFuture connectFuture = bootstrap.connect(target);
            connectFuture.addListener((ChannelFutureListener) future -> {
                if (future.isSuccess()) {
                    System.out.println("TCP connected: " +
                        future.channel().remoteAddress());
                } else {
                    System.err.println("Connect failed: " + future.cause());
                    future.channel().close();
                }
            });

            // Demo main thread waits until the Channel closes.
            // Never place sync() inside a Netty EventLoop callback.
            connectFuture.channel().closeFuture().sync();
        } finally {
            // No new connects/queries will be issued; owner closes groups.
            dnsGroup.close();
            ioGroup.shutdownGracefully().sync();
        }
    }

    static final class ProbeHandler
            extends SimpleChannelInboundHandler<String> {

        @Override
        public void channelActive(ChannelHandlerContext ctx) {
            ctx.writeAndFlush("PING\n")
               .addListener(ChannelFutureListener.CLOSE_ON_FAILURE);
            ctx.fireChannelActive();
        }

        @Override
        protected void channelRead0(ChannelHandlerContext ctx, String line) {
            System.out.println("Received: " + line);
            ctx.close();
        }

        @Override
        public void exceptionCaught(ChannelHandlerContext ctx,
                                    Throwable cause) {
            System.err.println("Protocol error: " + cause);
            ctx.close();
        }
    }
}
```

### Lifecycle Walkthrough of the Example

1. `main` creates the EventLoopGroup and the DNS resolver group, both with a clear owner.
2. `Bootstrap.resolver(dnsGroup)` attaches async DNS to connects using unresolved addresses.
3. `createUnresolved(host, port)` preserves the hostname to be resolved later.
4. `connectFuture` represents the connect attempt; the callback only logs/records status.
5. Once TCP is active, `ProbeHandler` sends `PING\n` outbound in reverse through `StringEncoder`.
6. `LineBasedFrameDecoder` ensures a complete response line is ready before passing it to `StringDecoder` and the business handler.
7. When the response arrives, the Channel closes.
8. The `main` thread unblocks from `closeFuture().sync()`, and `finally` closes `dnsGroup`, then shuts down `ioGroup`.

### Limitations of the Demo

- No deadline waiting for `PONG`; a server that never responds can make the demo wait indefinitely. Production needs `ReadTimeoutHandler` or an application request deadline.
- No automatic connection retries.
- `localhost` may resolve from the hosts file/loopback without sending a DNS query to an external nameserver.
- The demo lacks TLS; adding TLS requires SNI/hostname verification.
- With multiple open Channels, you must not close `dnsGroup` just because one Channel closes.

## 9. Ownership: How Long Should a Resolver Group Live?

A proper design:

```text
TcpClientService (owner)
   ├── EventLoopGroup
   │     ├── EventLoop A
   │     └── EventLoop B
   ├── DnsAddressResolverGroup
   │     ├── Resolver A
   │     └── Resolver B
   └── Bootstrap(s) using the groups above
         ├── Channel 1
         ├── Channel 2
         └── Connect attempt 3
```

The group manages resolver instances per EventExecutor. These instances may own DNS channels, query state, and caches; their lifecycle must be at least as long as any DNS work using them.

### Ownership Rules

- **Service/application creates the resolver group** → service/application is responsible for `close()`.
- **Bootstrap is passed the group** → Bootstrap uses the group without taking over ownership.
- **An individual Channel closes** → must not automatically close the shared group.
- **Group is closed** → do not reuse that group for a newly connected service.
- **Resolver obtained via `getResolver`** → do not close the child resolver directly while the group is still in use.

### Why not create a group per request?

If code creates a group for every request, it may allocate separate DNS sockets, caches, timers, and resources each time. This increases query volume, negates caching benefits, complicates shutdown, and makes forgetting `close()` easy.

Create the group for the **client instance/service** lifecycle, reuse it across many `Bootstrap.connect` calls, and when the service restarts with a new EventLoopGroup, create a corresponding new resolver group.

## 10. Safe Ordered Shutdown

An appropriate sequence when stopping a TCP client service:

1. Mark state as `stopping` to reject new requests/connects.
2. Stop retry timers, connection-creating health checks, and request sources.
3. Fail/cancel any still-pending application requests; close open Channels within a deadline.
4. Wait for or cancel in-flight connect attempts and DNS queries according to a bounded policy.
5. Call `dnsGroup.close()` to release the resolvers/DNS channels managed by the group.
6. Call `ioGroup.shutdownGracefully()` and await completion **on a lifecycle thread**, without blocking the EventLoop.
7. Close any other worker pools/resources the application owns and clean up ByteBufs per ownership.

**Closing the resolver group before the EventLoopGroup is completely shut down** ensures DNS resources/callbacks still have an executor to complete cleanup. However, closing it too early while clients are still attempting to resolve will also cause errors. Ownership must align with the stop-new-work policy.

### A Single Owner Is Required

If multiple Bootstraps share `dnsGroup`, a single Bootstrap must not close the group when its connect finishes. To ensure the service manager closes it at the right time, store the group in a field of a dependency-injected component and use that component's lifecycle hook to invoke `close()`.

Never attach `dnsGroup.close()` to an individual Channel's `channelInactive`, because one Channel can end normally while the application still needs resolution for new connections.

## 11. DNS Cache: Positive TTL and Negative TTL

Resolvers normally cache results to reduce DNS query volume and latency.

### Positive Cache

For example, `api.example.net` has an A record with a 30-second TTL. With `ttl(0, 60)`, the effective TTL can follow the server's TTL (30 seconds) rather than automatically becoming 60 seconds.

`DnsNameResolverBuilder.ttl(minTtl, maxTtl)` clamps TTLs within a range. This affects the freshness of addresses seen by **new resolutions**, and does not cause an already-connected socket to switch IPs.

### Negative Cache

When a lookup fails to find a valid answer or hits an error cached by policy, `negativeTtl(seconds)` determines how long failures are retained. Too long a negative TTL can prolong an outage after records are restored or nameservers recover.

Do not conflate all DNS errors: NXDOMAIN (non-existent name), SERVFAIL, and query timeout carry distinct operational meanings, even though they may all surface as future failures.

### TTL vs. Connection Lifetime

```text
t=0s    DNS: service → IP A
t=1s    TCP connection C1 to IP A
t=30s   TTL expires, DNS may return IP B
t=31s   New TCP connection C2 to IP B
t=32s   C1 remains connected to IP A if not closed
```

**TTL expiration does not migrate socket C1 to IP B.** Connection pools need age/health/rotation policies to gradually shift traffic onto new IPs if the system requires it.

| Setting | Benefit | Trade-off |
| --- | --- | --- |
| Short TTL | Detects record changes faster | Higher DNS query volume |
| Long TTL | Fewer queries, lower DNS latency | Risk of stale addresses |
| Short negative TTL | Faster recovery after transient errors | May re-query failing names repeatedly |
| Caching disabled | Can obtain fresh results per lookup | Easily increases load and latency |

Do not force `ttl(0, 0)` across all of production merely to refresh IPs: if many clients reconnect simultaneously, DNS servers can be overwhelmed.

## 12. Three Timeouts to Distinguish

| Phase | Mechanism | Scope |
| --- | --- | --- |
| DNS query | `queryTimeoutMillis` on DNS builder | Individual query per resolver |
| TCP connect | `ChannelOption.CONNECT_TIMEOUT_MILLIS` | TCP connection attempt |
| Overall connect | Application-managed deadline | DNS + TCP + TLS + application handshake |

Do not assume `CONNECT_TIMEOUT_MILLIS=3000` means the resolver must finish within 3 seconds. A single lookup can involve multiple queries/search domains/candidate types; query timeout differs from total lookup deadline.

### End-to-End Deadline

If the requirement is "client ready within 5 seconds", compute a monotonic deadline:

```java
long deadlineNanos = System.nanoTime()
    + TimeUnit.SECONDS.toNanos(5);

long remainingNanos =
    deadlineNanos - System.nanoTime();

if (remainingNanos <= 0) {
    // Fail attempt, clean up pending.
}
```

At each phase, apply the remaining budget rather than restarting the full budget. Also cancel/clean up losing or expired attempts; a timeout does not make late results vanish from every callback automatically.

### Retry Differs from Timeout

One query timeout does not prove every nameserver/IP is down. Retries may be needed, but must include backoff, jitter, and caps on total attempts/deadline. Do not retry in a tight loop on the EventLoop or call `Thread.sleep` inside callbacks.

## 13. Manual Resolution with AddressResolver.resolveAll

To observe DNS separately or try multiple IPs, use the resolver directly:

```java
import io.netty.channel.EventLoop;
import io.netty.resolver.AddressResolver;
import io.netty.util.concurrent.Future;

import java.net.InetSocketAddress;
import java.util.List;

EventLoop loop = ioGroup.next();
AddressResolver<InetSocketAddress> resolver =
    dnsGroup.getResolver(loop);

InetSocketAddress unresolved =
    InetSocketAddress.createUnresolved("api.example.net", 443);

Future<List<InetSocketAddress>> candidates =
    resolver.resolveAll(unresolved);

candidates.addListener(done -> {
    if (done.isSuccess()) {
        List<InetSocketAddress> addresses = candidates.getNow();
        // Pick IP/connect path, apply deadline and
        // backpressure, never block inside the listener.
    } else {
        Throwable error = candidates.cause();
        // Report DNS failure, do not attempt TCP connect to a dummy IP.
    }
});
```

`resolveAll` returns a **list of addresses**, and does not automatically try TCP connects to each IP. If the goal is simply connecting to a standard endpoint, letting `Bootstrap.connect(unresolved)` go through the resolver is shorter and easier to maintain.

### Do Not Close Child Resolvers

`dnsGroup.getResolver(loop)` returns a resolver owned by the group. Calling `resolver.close()` directly while another Bootstrap still relies on the group can disrupt lookups on the same executor. The owner service should close **the entire group** during shutdown.

## 14. IPv4, IPv6, and Happy Eyeballs

A domain may publish both:

```text
api.example.net A     → 192.0.2.10
api.example.net AAAA  → 2001:db8::10
```

Policies like `ResolvedAddressTypes.IPV4_ONLY`, `IPV6_ONLY`, `IPV4_PREFERRED`, and `IPV6_PREFERRED` can be chosen per environment. However, a preferred family is not necessarily reachable.

**`IPV4_PREFERRED` is not automatically Happy Eyeballs.** Never assume every `Bootstrap.connect(host, port)` tries all IPs when the first address fails. When fallback or racing between IPv4/IPv6 is required, the application needs a bounded dial strategy.

### Sample Dial Strategy

```text
1. resolveAll(host)
2. filter addresses per security/routing policy
3. order IPv4/IPv6 candidates
4. attempt connect under a shared deadline
5. failure → try next candidate or bounded parallel attempts
6. success → close/cancel remaining attempts
7. budget exhausted → fail caller and clean up all pending Channels
```

With multiple A/AAAA records, round-robin or health-aware selection needs metrics. Do not treat one single DNS/connect result as proof that the entire service is down.

## 15. DNS Rotation, Reconnect, and Connection Pools

DNS is often used for failover or load balancing. When records change:

- New connections may pick the new IP when the resolver returns updated answers.
- Old connections keep their original remote IP.
- Pools need idle timeouts/health checks/maximum age or connection rotation policies.
- Avoid closing all connections at the exact moment TTL expires; this can cause reconnect spikes.

### Avoiding Reconnect Storms

When DNS servers are slow or all IPs fail, immediate retries across thousands of clients can worsen the incident. Apply:

- Exponential backoff with jitter;
- Per-client/per-process limits on in-flight connects;
- Per-dial deadlines and total retry caps;
- Circuit breakers during prolonged failures;
- Reusing valid cached results where appropriate instead of uncontrolled re-querying;
- Monitoring cache/lookup/connection rates.

### Reconnect Policy Must Not Depend on a Stale Future

When a connect `ChannelFuture` fails, initiate a new connect attempt per retry policy. Never attempt to reuse a failed Channel as if it could self-heal. When using a shared `Bootstrap`, avoid adding stateful handlers improperly shared across Channels.

## 16. Failure Paths: DNS Differs from TCP/TLS/Application

| Symptom | Possible Cause | Investigation Layer |
| --- | --- | --- |
| Unknown host / NXDOMAIN | Wrong name, missing record | DNS |
| SERVFAIL / DNS query timeout | Nameserver or DNS network path failure | DNS |
| IP resolved, connection refused | Server not listening on port | TCP |
| IP resolved, connect timeout | Routing/firewall/peer | TCP |
| TCP succeeded, TLS certificate invalid | Trust/hostname mismatch | TLS |
| TLS handshake timeout | TLS connection stalled | TLS |
| TCP/TLS succeeded, no PONG | Framing/application protocol logic | Application |
| Fails only after service failover | Stale IP cache/connection pool | DNS + pool |
| Fails only under high load | DNS sockets, EventLoop blocking, rate/queues | Runtime/resources |

Separate metrics for `dns.lookup.duration`, `tcp.connect.duration`, `tls.handshake.duration`, and `application.response.duration`. A stale DNS answer is not a `ByteBuf` or `ChannelPipeline` bug.

### Do Not Hide the Root Cause

A generic `Connection failed` log does not tell whether the failure occurred in DNS, TCP, or TLS. Record the exception class/cause, service hostname, chosen address if valid, per-phase durations, and retry state—while avoiding dumping sensitive payloads.

## 17. TLS and Hostnames: Never Replace Service Names with IPs

DNS returns an IP for socket routing, while TLS SNI and certificate verification typically rely on the original hostname. If a client targets `api.example.net` and DNS returns `203.0.113.10`, the certificate may be valid for `api.example.net` but invalid for the IP literal.

Illustrative snippet:

```java
import io.netty.handler.ssl.SslHandler;
import javax.net.ssl.SSLParameters;

// sslContext created with appropriate trust policy.
// hostname preserved from service configuration.
SslHandler sslHandler = sslContext.newHandler(
    channel.alloc(), hostname, port);

SSLParameters sslParams =
    sslHandler.engine().getSSLParameters();
sslParams.setEndpointIdentificationAlgorithm("HTTPS");
sslHandler.engine().setSSLParameters(sslParams);

channel.pipeline().addFirst("tls", sslHandler);
```

This illustrative snippet assumes `sslContext`, `channel`, `hostname`, and `port` exist. TLS APIs/providers may vary; verify hostname verification, SNI, trust stores, and actual pipeline ordering in the application.

Never disable TLS verification to work around DNS errors. Distinguish DNS errors from certificate errors.

## 18. DNS Rebinding and SSRF

If a hostname is user-supplied, DNS can return an internal IP or change its IP after an initial check. This is a critical security risk for TCP clients with access to private networks.

```text
user-supplied hostname
      ↓ lookup #1
203.0.113.10 (allowed)
      ↓ lookup #2 after TTL
127.0.0.1 / 10.0.0.5 / 169.254.169.254 (sensitive)
```

### Defenses

- Prefer application-managed allowlists of hostnames/services.
- When allowing untrusted hostnames, inspect **the final IP address** the socket will connect to: loopback, link-local, private, multicast, special-purpose addresses, and IPv6 equivalents per policy.
- Resolve and validate **all candidate IPs**; do not inspect only the hostname string.
- Once an allowed IP is chosen, connect to **that exact verified address**, avoiding time-of-check/time-of-use bugs from re-resolving.
- Account for redirects/CNAMEs, DNS changes, and tenant scoping.
- Still keep the original hostname for TLS identity; IP checks do not replace TLS authentication.
- Do not treat request IDs or DNS caches as SSRF defenses.

Specific rules depend on the threat model, internal network layout, and permitted destinations. A naive "block 127.0.0.1 only" filter is insufficient.

## 19. DNS Servers and Deployment Environments

Resolver results can depend on:

- OS/container/network DNS servers;
- hosts files;
- search domains and `ndots`;
- split-horizon enterprise DNS;
- IPv4/IPv6 policies and routes;
- upstream recursive DNS caches;
- Kubernetes service discovery or service meshes.

A short hostname like `orders` may be valid inside one Kubernetes namespace but meaningless in another environment. Do not apply identical `searchDomains`/`ndots` across every environment without testing.

### Nameserver Providers

`DnsNameResolverBuilder.nameServerProvider(...)` lets you specify DNS server sources. Use only when required by enterprise policy or test fixtures. Hard-coding public DNS servers may fail to resolve internal zones, leak privacy data, or violate network configurations.

### DNS over UDP/TCP Is Not Application TCP

Resolvers typically query DNS via UDP, with TCP fallback under appropriate conditions when configured. A TCP channel inside the DNS resolver connects to the **DNS server**, not the application socket opened to `api.example.net:443`. Nor does an `SslHandler` in the application pipeline turn DNS queries into DNS-over-TLS/HTTPS.

## 20. Which Tests Should Use EmbeddedChannel?

`EmbeddedChannel` runs pipeline handlers in memory and **does not execute real DNS lookups**. It is suitable for verifying protocol and handler lifecycles after connect, and cannot replace resolver integration tests.

Appropriate test cases:

- When the Channel becomes active, the handler sends `PING\n` through `StringEncoder`.
- When response bytes arrive fragmented, `LineBasedFrameDecoder` emits a single complete line.
- When a response arrives, the handler closes the Channel.
- The handler does not mistakenly release a `ByteBuf` already handled by a decoder.
- The handler does not block in `channelActive` or `channelRead0`.

Cases requiring DNS fixtures/integration tests:

- A/AAAA, NXDOMAIN, SERVFAIL, CNAME, timeouts, truncated UDP responses;
- Positive cache TTL / negative TTL;
- IP changes after cache expiration;
- Connecting to multiple candidate addresses;
- DNS query cancellation and resolver shutdown;
- Real TLS handshakes and IPv4/IPv6 connectivity.

## 21. EmbeddedChannel Test for the Client Pipeline

The test below reuses the example handler without creating a DNS resolver.

```java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;
import io.netty.channel.embedded.EmbeddedChannel;
import io.netty.handler.codec.LineBasedFrameDecoder;
import io.netty.handler.codec.string.StringDecoder;
import io.netty.handler.codec.string.StringEncoder;
import org.junit.jupiter.api.Test;

import java.nio.charset.StandardCharsets;

import static org.junit.jupiter.api.Assertions.*;

class DnsTcpClientPipelineTest {
    @Test
    void sendsPingAndClosesWhenPongArrives() {
        EmbeddedChannel ch = new EmbeddedChannel(
            new LineBasedFrameDecoder(4096),
            new StringDecoder(StandardCharsets.UTF_8),
            new StringEncoder(StandardCharsets.UTF_8),
            new DnsTcpClient.ProbeHandler()
        );

        try {
            // EmbeddedChannel is registered/active in its constructor.
            ByteBuf outbound = ch.readOutbound();
            try {
                assertNotNull(outbound);
                assertEquals("PING\n",
                    outbound.toString(StandardCharsets.UTF_8));
            } finally {
                if (outbound != null) outbound.release();
            }

            ch.writeInbound(Unpooled.copiedBuffer(
                "PO", StandardCharsets.UTF_8));
            assertTrue(ch.isActive());

            ch.writeInbound(Unpooled.copiedBuffer(
                "NG\n", StandardCharsets.UTF_8));
            assertFalse(ch.isActive());
            assertNull(ch.readInbound());
        } finally {
            ch.finishAndReleaseAll();
        }
    }
}
```

This test shows post-connect pipeline processing works, but **does not prove the DNS resolver ran**. Never name an `EmbeddedChannel`-only test `dnsLookupPasses`.

## 22. DNS Integration Tests and Lifecycle Tests

Use a dedicated DNS test fixture in CI (a local UDP/TCP DNS server or stub resolver providing deterministic answers) rather than depending on external Internet hostnames.

| Scenario | Fixture | What to Prove |
| --- | --- | --- |
| A record | `test.example → 127.0.0.1` | DNS success, TCP connects to exact IP/port |
| AAAA only | IPv6 address only | IPv6 resolution and family selection |
| Multiple A/AAAA | 2–4 addresses | `resolveAll`, selection/fallback |
| NXDOMAIN | Missing record | DNS Future fails, no bogus TCP connect |
| SERVFAIL | Failing DNS server | Error classification, bounded retry |
| Blackhole | Unanswered queries | Timeout, attempt cleanup |
| TTL 1s | IP A then IP B | Cache freshness after TTL |
| Negative TTL | Failing lookup then fixed record | Failure not cached too long |
| Truncated response | UDP with TC bit | TCP fallback when configured |
| Shutdown mid-query | Unfinished query | No new reconnects/leaks |

### Lifecycle Verification

1. Create `NioEventLoopGroup` and `DnsAddressResolverGroup` once.
2. Perform multiple lookups/connections to confirm resolver reuse.
3. Initiate an incomplete lookup.
4. Transition client to `stopping`, stop submitting new connects.
5. Wait for or cancel pending work within a deadline.
6. `close()` the resolver group and shut down event loops.
7. Verify no stray DNS sockets, pending callbacks, or unexpected threads remain outside expected lifecycles.
8. Repeat start/stop cycles to uncover resource retention.

Leak detectors and allocator metrics help, but do not assume every socket in `TIME_WAIT` or every pooled memory cache is a Netty leak. Verify against ownership and valid retention durations.

## 23. Common Mistakes

| Mistake | Why is it wrong? | Fix |
| --- | --- | --- |
| `InetAddress.getByName` in EventLoop | May block I/O thread | Async resolver |
| `new InetSocketAddress(host, port)` in callback | May perform synchronous lookup | `createUnresolved` |
| Assuming `Bootstrap.connect` makes all DNS non-blocking | Default resolver may use JDK lookup | Configure `DnsAddressResolverGroup` |
| Treating `CONNECT_TIMEOUT_MILLIS` as total DNS deadline | Applies only to TCP connect timeout | End-to-end deadline |
| Not closing resolver group | Retains DNS channels/queries/caches | `close()` in service owner |
| Closing resolver on `channelInactive` | Other Channels still share the group | Close during service shutdown |
| Creating a group per request | Resource churn and lost cache | Create one group per client service |
| Reusing a closed group | Lifetime has ended | Create a new group on restart |
| Shutting down EventLoop before closing resolver | Can impede DNS cleanup | Stop work → close resolver → shut down loops |
| Setting overly long TTLs | Stale IPs after DNS failover | TTL policy, connection age |
| Thinking expired TTL migrates existing sockets | TCP connections stay on old IP | Reconnect/rotate pool |
| `IPV4_PREFERRED` = automatic Happy Eyeballs | Does not ensure all IPs are tried | `resolveAll` + bounded dial |
| No backoff/jitter | Reconnect storm, DNS overload | Bounded retry policy |
| Hard-coding public DNS | Cannot resolve internal zones | Approved nameserver provider |
| Using resolved IP as TLS hostname | Certificate validation may fail | Keep original service name |
| Letting users supply hosts without IP filtering | SSRF/DNS rebinding | Validate final resolved address |
| Calling `sync()` inside listeners | Blocks EventLoop | Async callbacks |
| Testing only with EmbeddedChannel | Does not simulate DNS/sockets | DNS fixture + TCP integration |
| Combining DNS/TCP/TLS errors into one metric | Hides which phase failed | Separate latency/error metrics |
| Treating DNS query timeout as application timeout | Different scopes | Distinguish each deadline |

## 24. Exercises and Review Questions

### Exercise A — Spot DNS Blocking

Inside a `channelActive` handler, list calls that risk blocking the EventLoop. Replace `InetAddress.getByName` with an async resolver and attach a listener; explain the case where the callback runs after the Channel has already closed.

### Exercise B — Connecting with a Custom Resolver

Use `DnsAddressResolverGroup` and `Bootstrap.resolver` to connect to a hostname resolved by a local DNS fixture. Measure DNS, TCP, and application response durations with separate metrics.

### Exercise C — Two Deadlines

Create a scenario where DNS does not answer while the local TCP server is alive. Prove that `CONNECT_TIMEOUT_MILLIS` does not substitute for DNS query timeout. Add an end-to-end deadline and pending cleanup.

### Exercise D — TTL and Failover

Have a DNS fixture return IP A with a 1-second TTL, then IP B. Keep one socket open to A, then create a new socket after the TTL expires. Explain why the two sockets can point to different IPs.

### Exercise E — Dual-Stack

Have a DNS fixture return both A and AAAA records. Test `IPV4_PREFERRED` and then `IPV6_PREFERRED`. When one family is unreachable, build a bounded fallback sharing a single deadline; do not assume Bootstrap automatically tries all addresses.

### Exercise F — Shutdown

Open multiple Channels with a slow DNS query in flight. Trigger service stop: halt retries, close Channels, clean up pending work, close the group, and shut down the EventLoop. Verify no stray resources or callbacks retain unexpected references.

### Exercise G — TLS and SSRF

An application accepts user-provided hostnames. Design allowlisting, filtering of all final IP addresses, and TLS hostname verification. Simulate DNS rebinding to prove the policy cannot be bypassed via re-resolution.

### Self-Assessment Questions

1. How does `InetSocketAddress.createUnresolved` differ from the regular constructor?
2. How does `Bootstrap.connect(String, int)` perform resolution?
3. What type of object does `Bootstrap.resolver(...)` accept?
4. Why can `DefaultNameResolver` introduce latency on an EventLoop?
5. Per what object does `DnsAddressResolverGroup` create resolvers?
6. Why should a resolver group live per TCP client service rather than per request?
7. When should the group be closed during service shutdown?
8. Do `queryTimeoutMillis` and `CONNECT_TIMEOUT_MILLIS` share the same scope?
9. What do positive TTL and negative TTL do?
10. Does TTL expiration cause an open TCP socket to switch IPs?
11. Does `resolveAll` automatically try connecting to every IP?
12. Does `IPV4_PREFERRED` automatically implement Happy Eyeballs?
13. Why do reconnects need backoff and jitter?
14. Does DNS success guarantee a valid TLS certificate?
15. When connecting using a resolved IP, why is the original hostname still required?
16. How does DNS rebinding make SSRF dangerous?
17. What can `EmbeddedChannel` test, and where does it fall short for DNS?
18. Why shouldn't public DNS be arbitrarily used for internal services?
19. If a client pool keeps old connections after DNS failover, what should be done?
20. Why shouldn't a failed connect callback block the EventLoop to retry?

## 25. Key Takeaways

**DNS resolution and TCP connect are two distinct phases in a Netty TCP client's lifecycle.** When using hostnames, supply unresolved addresses and `Bootstrap.resolver(DnsAddressResolverGroup)` to manage DNS asynchronously and avoid blocking lookups. Create the resolver group **once per client service**, reuse it across connect attempts, and close it after stopping work and before shutting down the EventLoopGroup.

DNS query timeout differs from TCP connect timeout, and both differ from application deadlines. Cache TTLs govern subsequent resolutions and **do not migrate already-connected sockets**. IPv4/IPv6 preferences do not replace an actual dial strategy, nor does DNS success prove TCP/TLS/application success. When endpoints come from untrusted sources, validate final IP addresses and preserve original hostnames for TLS authentication. Test handlers with `EmbeddedChannel`, DNS with local fixtures, and always verify resource lifecycles.

## 26. Official API References

- Netty `Bootstrap`: https://netty.io/4.1/api/io/netty/bootstrap/Bootstrap.html
- Netty `AddressResolverGroup`: https://netty.io/4.1/api/io/netty/resolver/AddressResolverGroup.html
- Netty `DnsAddressResolverGroup`: https://netty.io/4.1/api/io/netty/resolver/dns/DnsAddressResolverGroup.html
- Netty `DnsNameResolverBuilder`: https://netty.io/4.1/api/io/netty/resolver/dns/DnsNameResolverBuilder.html
- Netty `DefaultNameResolver`: https://netty.io/4.1/api/io/netty/resolver/DefaultNameResolver.html

Examples use the Netty **4.1.x** API family. Cross-check JavaDocs for your exact dependency version during project integration, as method names or DNS configuration details can vary across patch releases.
