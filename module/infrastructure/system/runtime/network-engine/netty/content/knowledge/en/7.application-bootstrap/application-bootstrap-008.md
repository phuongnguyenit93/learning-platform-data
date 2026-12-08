# Bind Addresses, Connect Addresses, and Name Resolution

## 1. A Server Can Listen on the Right Port Yet Clients Still Fail to Connect

Suppose a Netty TCP server successfully calls `bind(9000)`. An app on the same machine connects to `127.0.0.1:9000` cleanly, yet another machine on the LAN gets connection refused. Another scenario: a server runs inside a container listening on port 9000, but a client on the host cannot reach it via `localhost:9000`. Or a client connects by hostname and intermittently fails even though connecting directly by IP works.

To solve these, separate three independent concepts:

1. **Local bind address:** the IP address and port a local socket uses to listen or send/receive.
2. **Remote destination address:** the peer IP address and port a client intends to reach.
3. **Name resolution:** the process of translating a hostname or service name into one or more usable network addresses.

This is part of the **Application Bootstrap** chapter in the `RUNTIME_NETWORK_ENGINE_NETTY` module. When building asynchronous clients/servers in Netty, choosing the right `Bootstrap`, `ServerBootstrap`, `Channel`, and `EventLoopGroup` is only half the story: you must also understand which interface a socket actually binds to, where clients route connections, when DNS resolves, and how this affects TLS, TCP/UDP, timeouts, backpressure, and testing.

**First principle:** *Bind specifies the local endpoint; connect specifies the remote endpoint. A hostname is a name to resolve, not automatically an IP owned by an application's local interface.*

## 2. Reading a Socket Address Properly

A network endpoint is typically represented by an **IP address + port** pair. In Java/Netty, the standard class is `java.net.InetSocketAddress`.

```text
                 IP                Port
                 │                  │
             192.168.1.20 :       9000
                   └──── Socket endpoint ────┘

TCP connection (client view):
  Local:  192.168.1.50:53124
  Remote: 192.168.1.20:9000

TCP connection (server view):
  Local:  192.168.1.20:9000
  Remote: 192.168.1.50:53124
```

With TCP, concurrent connections are distinguished by both endpoints (source IP/port and destination IP/port) along with the transport protocol. Therefore, **a single server listening on port 9000 can serve thousands of connections**: each connection gets its own child channel/socket, while the server channel keeps accepting new ones.

Ways to construct addresses:

```java
import java.net.InetSocketAddress;

// IPv4 loopback of the current machine.
InetSocketAddress loopback = new InetSocketAddress("127.0.0.1", 9000);

// Explicit IPv4 address of an interface on the machine.
InetSocketAddress lan = new InetSocketAddress("192.168.1.20", 9000);

// IPv4 wildcard: primarily used to bind a listening socket.
InetSocketAddress allIpv4Interfaces =
    new InetSocketAddress("0.0.0.0", 9000);

// Unresolved hostname, suitable for async resolvers.
InetSocketAddress remote =
    InetSocketAddress.createUnresolved("api.example.com", 443);
```

**Port `0`** has special meaning when *binding*: it asks the OS to pick an available ephemeral port. It is not an application service port to connect to remotely.

### Local and Remote Addresses Flip Depending on Perspective

On the client:

- `channel.localAddress()` is the socket's source endpoint after bind/connect.
- `channel.remoteAddress()` is the target endpoint the socket is connected to.

On a server-side child channel, `localAddress()` is the server's side of the connection, while `remoteAddress()` is the client endpoint **as observed on the socket by the server**. Behind NAT or a proxy, that is not necessarily the end user's original device IP.

On the **server listening channel**, `remoteAddress()` has no meaning comparable to an accepted TCP connection; never use it to look up client addresses.

## 3. Bind: Which Interface Does the Server Listen On?

`ServerBootstrap.bind(...)` operates on a **local** address. The OS validates bind permissions, interface ownership, port availability, and socket policies. If successful, the server channel begins listening on that endpoint.

### 3.1. `127.0.0.1`, `0.0.0.0`, and Interface IPs

| Bind Address | Meaning | How Can Clients Reach It? |
| --- | --- | --- |
| `127.0.0.1:9000` | Listens only on IPv4 loopback | Normally only processes in the same host/network namespace via loopback |
| `0.0.0.0:9000` | IPv4 wildcard: listens on matching local IPv4 interfaces | Clients use a **real routable IP** of the host, if network/firewall allows |
| `192.168.1.20:9000` | Binds to one specific IPv4 address on the host | Clients with network routing to that IP, if policy permits |
| `[::1]:9000` | IPv6 loopback | Apps in the same network namespace using IPv6 loopback |
| `[::]:9000` | IPv6 wildcard | IPv6 scope; whether IPv4-mapped addresses are accepted depends on OS and socket config |

Important notes:

- `0.0.0.0` is a **bind wildcard**, not an IP address to hand to clients for connecting. External clients must use a routable IP or hostname pointing to the server.
- Binding `0.0.0.0` **does not automatically open firewalls, security groups, routers, or port mappings**. It only controls which local addresses the socket accepts traffic on.
- Binding an IP not owned by the host usually fails, unless special OS nonlocal-bind settings are enabled.
- Wildcard binding widens the exposed surface; bind a specific interface when only internal/admin access is intended.

Example:

```java
// Allows IPv4 clients across reachable interfaces.
ChannelFuture future = serverBootstrap.bind(
    new InetSocketAddress("0.0.0.0", 9000)
);

// Serves only local clients over IPv4 loopback.
ChannelFuture localOnly = serverBootstrap.bind(
    new InetSocketAddress("127.0.0.1", 9000)
);
```

These two calls are **alternative configuration options**, not code to run simultaneously on the same server and port. In an application, pick the one matching your requirements and handle the bind `ChannelFuture`.

### 3.2. Binding by Hostname Can Cause Confusion

For example, `new InetSocketAddress("localhost", 9000)` may resolve to either IPv4 or IPv6 loopback depending on name resolution and system config. Never use `localhost` when you intend to listen on all interfaces.

To target IPv4 loopback explicitly, use `127.0.0.1`; for IPv6 loopback, use `::1`. For public hostnames, resolving a name to an IP **does not prove that IP resides on an interface of the machine running the server**. Never bind a public domain name merely because its DNS points to a load balancer IP.

### 3.3. Binding Port `0` in Tests

In integration tests, you can ask the OS to pick an open port:

```java
Channel server = serverBootstrap.bind(
    new InetSocketAddress("127.0.0.1", 0)
).sync().channel();

InetSocketAddress actual =
    (InetSocketAddress) server.localAddress();

int allocatedPort = actual.getPort();
System.out.println("Testing on port " + allocatedPort);
```

This reduces port collisions between parallel test suites. **Read the port from `channel.localAddress()` after bind succeeds**, rather than guessing or probing for a "free port" beforehand and hoping it remains free when binding.

## 4. Connect: Client Must Know the Destination, While Source Can Be OS-Selected

`Bootstrap.connect(...)` initiates connection setup for a client channel. For TCP, the remote address must identify the **real destination**: the server's IP or hostname plus listening port.

```java
Bootstrap clientBootstrap = new Bootstrap()
    .group(clientGroup)
    .channel(NioSocketChannel.class)
    .handler(clientInitializer);

ChannelFuture connectFuture =
    clientBootstrap.connect("192.168.1.20", 9000);
```

This is asynchronous: the call returns a `ChannelFuture`. Handlers or orchestration code observe the outcome via listeners or await it on an appropriate management thread; **never block an event loop with `sync()`/`await()`**.

### 4.1. Client Local Bind Is a Separate Matter

Clients normally **do not need to choose a source port**. The OS picks a source IP based on routing and allocates an ephemeral port when establishing the connection. Still, Netty allows specifying both local and remote addresses:

```java
InetSocketAddress remote = new InetSocketAddress("192.168.1.20", 9000);
InetSocketAddress local  = new InetSocketAddress("192.168.1.50", 0);

// Local IP must exist/be valid in the client's environment.
// Port 0 asks the kernel to assign a source port.
ChannelFuture future = clientBootstrap.connect(remote, local);
```

Use this only when you must force a specific source interface/address. Binding an invalid source IP can throw `BindException` or cause unexpected routing. For most typical clients, omitting the local address lets the OS pick properly.

### 4.2. Connect Is Not Bind

| Scenario | Action Required |
| --- | --- |
| TCP server serving port 9000 | `ServerBootstrap.bind(localAddress)` |
| TCP client calling a server | `Bootstrap.connect(remoteAddress)` |
| TCP client forced to use a specific source IP | `Bootstrap.connect(remoteAddress, localAddress)` |
| UDP endpoint wanting to receive datagrams | `Bootstrap.bind(localAddress)` with DatagramChannel |
| UDP selecting a default peer | `connect` works on DatagramChannel, **no TCP handshake** |

Never call `connect("0.0.0.0", 9000)` or `connect("::", 9000)` thinking it means "any server." Wildcards belong to binding; outbound connections require a concrete destination address.

## 5. Netty TCP Server Example: Binding at the Right Scope

This server example uses **Netty 4.x** with Java NIO transport and a UTF-8 line-based text protocol. The server reads each line and replies `ACK: <line>`. The configuration can swap to native epoll/kqueue using matching channel/event-loop pairs on supported platforms.

```java
import io.netty.bootstrap.ServerBootstrap;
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
import io.netty.channel.socket.nio.NioServerSocketChannel;
import io.netty.handler.codec.LineBasedFrameDecoder;
import io.netty.handler.codec.string.StringDecoder;
import io.netty.handler.codec.string.StringEncoder;

import java.net.InetSocketAddress;
import java.nio.charset.StandardCharsets;

public final class BoundEchoServer {
    public static void main(String[] args) throws InterruptedException {
        EventLoopGroup boss = new NioEventLoopGroup(1);
        EventLoopGroup workers = new NioEventLoopGroup();

        try {
            ServerBootstrap bootstrap = new ServerBootstrap()
                .group(boss, workers)
                .channel(NioServerSocketChannel.class)
                .option(ChannelOption.SO_BACKLOG, 128)
                .childOption(ChannelOption.SO_KEEPALIVE, true)
                .childHandler(new ChannelInitializer<SocketChannel>() {
                    @Override
                    protected void initChannel(SocketChannel ch) {
                        ch.pipeline().addLast(
                            new LineBasedFrameDecoder(8192),
                            new StringDecoder(StandardCharsets.UTF_8),
                            new StringEncoder(StandardCharsets.UTF_8),
                            new SimpleChannelInboundHandler<String>() {
                                @Override
                                protected void channelRead0(
                                        ChannelHandlerContext ctx,
                                        String line) {
                                    ctx.writeAndFlush("ACK: " + line + "\n")
                                        .addListener(
                                            ChannelFutureListener.CLOSE_ON_FAILURE);
                                }

                                @Override
                                public void exceptionCaught(
                                        ChannelHandlerContext ctx,
                                        Throwable cause) {
                                    cause.printStackTrace();
                                    ctx.close();
                                }
                            }
                        );
                    }
                });

            // Change to 127.0.0.1 if only same-host clients are desired.
            InetSocketAddress bindAddress =
                new InetSocketAddress("0.0.0.0", 9000);

            ChannelFuture bound = bootstrap.bind(bindAddress).sync();
            Channel listener = bound.channel();

            System.out.println("Listening on " + listener.localAddress());
            listener.closeFuture().sync();
        } finally {
            boss.shutdownGracefully();
            workers.shutdownGracefully();
        }
    }
}
```

**Meaning of each part:**

- `.channel(NioServerSocketChannel.class)` chooses the Java NIO TCP server channel.
- `.group(boss, workers)` specifies the boss event loop for accepting connections and the worker group for handling child channels.
- `.childHandler(...)` attaches codecs/handlers **for each accepted connection**, not for the listening socket itself.
- `LineBasedFrameDecoder` handles TCP's byte-stream nature: multiple reads may build one frame, or one read may hold multiple frames.
- `.sync()` here runs on the **main thread** to orchestrate server lifecycle; Netty handlers never call `sync()`.
- Printing `listener.localAddress()` outputs the bound address, which is **not necessarily the address to hand external clients**. If it shows `0.0.0.0:9000`, clients must use a reachable IP or hostname.

Even when a server binds successfully, it may still be unreachable remotely due to firewalls, NAT, wrong interface, missing port mappings, or missing network routes. Those factors lie outside the bind `ChannelFuture`.

## 6. Netty TCP Client Example: Connecting to a Specific Destination

This client calls the echo server on the **same machine** via IPv4 loopback. It sends one line and receives the reply.

```java
import io.netty.bootstrap.Bootstrap;
import io.netty.channel.Channel;
import io.netty.channel.ChannelFutureListener;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInitializer;
import io.netty.channel.ChannelOption;
import io.netty.channel.EventLoopGroup;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.channel.nio.NioEventLoopGroup;
import io.netty.channel.socket.SocketChannel;
import io.netty.channel.socket.nio.NioSocketChannel;
import io.netty.handler.codec.LineBasedFrameDecoder;
import io.netty.handler.codec.string.StringDecoder;
import io.netty.handler.codec.string.StringEncoder;

import java.net.InetSocketAddress;
import java.nio.charset.StandardCharsets;

public final class EchoClient {
    public static void main(String[] args) throws InterruptedException {
        EventLoopGroup group = new NioEventLoopGroup(1);

        try {
            Bootstrap bootstrap = new Bootstrap()
                .group(group)
                .channel(NioSocketChannel.class)
                .option(ChannelOption.CONNECT_TIMEOUT_MILLIS, 5000)
                .handler(new ChannelInitializer<SocketChannel>() {
                    @Override
                    protected void initChannel(SocketChannel ch) {
                        ch.pipeline().addLast(
                            new LineBasedFrameDecoder(8192),
                            new StringDecoder(StandardCharsets.UTF_8),
                            new StringEncoder(StandardCharsets.UTF_8),
                            new SimpleChannelInboundHandler<String>() {
                                @Override
                                public void channelActive(ChannelHandlerContext ctx) {
                                    System.out.println(
                                        "Local: " + ctx.channel().localAddress());
                                    System.out.println(
                                        "Remote: " + ctx.channel().remoteAddress());

                                    ctx.writeAndFlush("HELLO\n")
                                        .addListener(
                                            ChannelFutureListener.CLOSE_ON_FAILURE);
                                }

                                @Override
                                protected void channelRead0(
                                        ChannelHandlerContext ctx,
                                        String response) {
                                    System.out.println("Reply: " + response);
                                    ctx.close();
                                }

                                @Override
                                public void exceptionCaught(
                                        ChannelHandlerContext ctx,
                                        Throwable cause) {
                                    cause.printStackTrace();
                                    ctx.close();
                                }
                            }
                        );
                    }
                });

            Channel ch = bootstrap.connect(
                new InetSocketAddress("127.0.0.1", 9000)
            ).sync().channel();

            ch.closeFuture().sync();
        } finally {
            group.shutdownGracefully();
        }
    }
}
```

When the server is running and the client connects cleanly, expected output is:

```text
Reply: ACK: HELLO
```

By using numeric address `127.0.0.1`, the example avoids ambiguity from `localhost` resolving to IPv4 vs. IPv6. When running the client on another machine, replace the remote address with the **server's LAN IP or DNS name routable from the client**, not the client's own loopback address.

## 7. DNS: A Hostname Is Not a Fixed IP Address

A hostname, such as `api.example.com`, is a logical name. DNS or the environment's name resolution translates that name into IP addresses. Common records/mechanisms include:

| Record / Mechanism | Role | Example |
| --- | --- | --- |
| `A` | Name → IPv4 address | `api.example.com` → an IPv4 |
| `AAAA` | Name → IPv6 address | `api.example.com` → an IPv6 |
| `CNAME` | Alias to another name | `api.example.com` → another canonical name |
| Local hosts file | Host-configured name mapping, resolver-dependent | `localhost` or test names |
| Search domains / internal DNS | Short-name expansion in org environments | `orders` to full service name |

**DNS tells you where a name points; it does not prove the target host has that port open.** Even after successful resolution, you can still hit `Connection refused`, timeouts, or TLS errors.

### 7.1. One Hostname Can Return Multiple IPs

A service may publish multiple `A`/`AAAA` records for load balancing, failover, or multi-region routing. Address order, caching, and IPv4/IPv6 preference vary across resolvers, JDKs, and network configs.

Never assume by default that:

- A hostname always maps to **one** IP address.
- Two consecutive resolutions always return the exact same IP.
- A single Netty connect call **automatically tries every returned address** in optimal order.
- DNS TTL is a fixed constant controlled by Java code.

If highly resilient connections are needed, implement address selection policies, bounded retries, overall deadlines, retry-storm prevention, and test across both IPv4 and IPv6. Features like Happy Eyeballs must be verified on your **exact client/resolver version** rather than assuming `Bootstrap.connect(host, port)` implements them.

### 7.2. Eager Resolution vs. Unresolved Addresses

In Java, constructing:

```java
new InetSocketAddress("api.example.com", 443);
```

can resolve the hostname immediately during address construction. That may block and invoke the JVM/OS resolver. Never trigger potentially blocking resolution inside `channelRead` or on an event loop.

To **defer resolution** to Netty's configured resolver:

```java
InetSocketAddress target =
    InetSocketAddress.createUnresolved("api.example.com", 443);
```

An unresolved address holds the name and port without picking an IP yet. Passing it to a `Bootstrap` configured with an `AddressResolverGroup` resolves the name inside the asynchronous connect workflow.

When calling `connect("api.example.com", 443)`, understand how your Netty version and configured resolver handle hostnames; to explicitly control resolution timing and prevent accidental eager lookups, `createUnresolved(...)` makes intent unmistakable.

## 8. Asynchronous Resolvers in Netty

Netty provides `AddressResolverGroup` to integrate remote address resolution into bootstrap. For DNS, the `netty-resolver-dns` module supplies `DnsAddressResolverGroup` and related classes; matching Netty runtime dependencies (such as DNS codecs pulled via dependency management) must be present.

Configuration example (**Netty 4.x + Java NIO**):

```java
import io.netty.bootstrap.Bootstrap;
import io.netty.channel.Channel;
import io.netty.channel.ChannelFuture;
import io.netty.channel.EventLoopGroup;
import io.netty.channel.nio.NioEventLoopGroup;
import io.netty.channel.socket.nio.NioDatagramChannel;
import io.netty.channel.socket.nio.NioSocketChannel;
import io.netty.resolver.dns.DnsAddressResolverGroup;
import io.netty.resolver.dns.DnsNameResolverBuilder;
import io.netty.resolver.dns.DnsServerAddressStreamProviders;

import java.net.InetSocketAddress;

// Configuration snippet executed inside client bootstrap setup.
EventLoopGroup group = new NioEventLoopGroup();

DnsAddressResolverGroup dnsResolver = new DnsAddressResolverGroup(
    new DnsNameResolverBuilder()
        .channelType(NioDatagramChannel.class)
        .nameServerProvider(DnsServerAddressStreamProviders.platformDefault())
);

try {
    Bootstrap bootstrap = new Bootstrap()
        .group(group)
        .channel(NioSocketChannel.class)
        .resolver(dnsResolver)
        .handler(clientChannelInitializer); // Application-provided pipeline init.

    InetSocketAddress remote =
        InetSocketAddress.createUnresolved("api.example.com", 443);

    // Connect result is reported via ChannelFuture (including resolve + connect).
    ChannelFuture connection = bootstrap.connect(remote);
    connection.addListener(future -> {
        if (future.isSuccess()) {
            System.out.println("Connected");
        } else {
            future.cause().printStackTrace();
        }
    });

    // Only call sync() on a coordination thread (e.g., main),
    // never inside an event loop callback.
    Channel connected = connection.sync().channel();
    connected.closeFuture().sync();
} finally {
    // Cleanup after connection finishes/closes or fails during startup.
    dnsResolver.close();
    group.shutdownGracefully();
}
```

**Notes on the snippet:** `clientChannelInitializer` is application-defined, `sync()` calls belong in a coordination method declaring `InterruptedException`, and the snippet assumes the channel will be closed after finishing work. This is a configuration/lifecycle excerpt, **not a complete client program**. Do not close `dnsResolver` and `group` immediately after registering a listener while connections are still pending; tie their lifecycles to the entire active duration of the client.

The DNS resolver above uses `NioDatagramChannel` for DNS queries. When using native transports, verify that the datagram channel and event loop match the resolver. Never perform blocking name lookups on the event loop merely because a handler has the hostname.

### 8.1. Setting Only a Connect Timeout Is Not Enough

Going from name to connection spans several phases:

```mermaid
sequenceDiagram
    participant A as App / Bootstrap
    participant D as Resolver
    participant N as DNS / Name System
    participant K as TCP socket
    participant S as Server
    A->>D: Unresolved remote hostname
    D->>N: Query A / AAAA
    N-->>D: One or more IPs
    D-->>A: Chosen IP / result list
    A->>K: Start connect to IP:port
    K->>S: TCP SYN / handshake
    S-->>K: TCP setup result
    K-->>A: ChannelFuture success/failure
```

A DNS error or DNS query timeout differs from a TCP connect timeout. `CONNECT_TIMEOUT_MILLIS` governs the connect timeout enforced by Netty during the connect phase—it is **not an end-to-end deadline** covering DNS, retries, TLS handshake, and business processing.

For RPC clients needing an overall deadline, budget time across the entire chain: resolve → TCP connect → TLS handshake → send request → await response. When the overall deadline expires, cancel pending work appropriately, close the connection if needed, and ensure each request reaches a single terminal state.

## 9. DNS Caching, TTL, and Address Changes

A hostname can change IPs during scaling, failover, or migration. However, applications may not see changes right away because resolution results can be cached by:

- The OS DNS resolver.
- Java/JDK's name service cache, if using Java's built-in resolver.
- Netty's own resolver, when configured with a DNS resolver group.
- DNS forwarders, recursive resolvers, or corporate network layers.

Caches enforce their own TTL policies or minimum/maximum TTL bounds. Never assume clearing a cache in one layer clears caches in all other layers.

### What Happens to Existing TCP Connections When DNS Changes?

An established TCP connection to a specific IP **does not automatically migrate** to a new IP just because DNS updated. DNS mainly affects **new connections or reconnects**. Hence, long-lived clients need reconnect policies, fresh address selection, and handling for in-flight requests.

Distinguish clearly:

- **DNS TTL:** governs how long resolved results can be reused.
- **Connection lifetime:** specifies how long a connected socket is kept open.
- **Retry/backoff:** how a client retries after an endpoint fails.
- **Service discovery:** mechanism determining currently healthy endpoints; DNS can be part of it but may be insufficient alone for health/routing needs.

Never treat "DNS returned an IP" as a guarantee that the endpoint speaks your application protocol properly.

## 10. IPv4, IPv6, and Dual-Stack

### 10.1. IPv6 Literals Differ from URL Syntax

IPv6 addresses contain colons, like `::1`. In URLs or `host:port` strings, IPv6 literals must usually be bracketed: `[::1]:9000`. However, when constructing `InetSocketAddress` with separate host and port arguments, pass the host without brackets:

```java
new InetSocketAddress("::1", 9000);
```

Do not naively concatenate `host + ":" + port` and re-parse it if `host` might be IPv6.

### 10.2. Does Binding `::` Accept IPv4?

A socket bound to IPv6 wildcard `::` may accept IPv4-mapped addresses under some OS configurations; in other environments, IPv4 and IPv6 require separate sockets or depend on `IPV6_V6ONLY` policy. **Never assume IPv6 wildcard always means "all IPv4 and IPv6."**

If your system requires dual-stack support, test every case empirically:

1. Client connects via `127.0.0.1`.
2. Client connects via `::1`.
3. Client from another host connects to LAN IPv4.
4. Client from another host connects to routable IPv6.
5. Client connects via hostname having both `A` and `AAAA` records.

Preference order and support depend on JDK, OS, and DNS/network configuration.

## 11. Docker, Kubernetes, and NAT: Properly Bound Yet Unreachable

### 11.1. Loopback Lives Inside a Network Namespace

Inside a typical container:

- `127.0.0.1` inside the container refers to **that container/network namespace itself**.
- `127.0.0.1` on the host refers to **the host**.
- `127.0.0.1` in another container is not the server container.

If Netty binds `127.0.0.1:9000` **inside a container**, publishing the port on the host will not let external connections reach the service over the container's interface address. In standard deployments, container servers bind `0.0.0.0:9000` (or the appropriate container interface), then configure port mapping / service networking.

Conceptual view:

```text
Client outside host
    |
    v
Host IP:19000
    |  port mapping / NAT
    v
Container IP:9000
    |
    v
Netty binds 0.0.0.0:9000 inside container
```

The address logged by the server via `localAddress()` is its address **inside its own namespace**. It need not match the public IP or port used by clients after NAT or a load balancer.

### 11.2. Kubernetes Services and Internal DNS

In Kubernetes, a pod can run Netty listening on `0.0.0.0:9000`; a Service gets an internal DNS name pointing to the pod group per cluster routing rules. Clients connect via **Service DNS and Service port**, rather than deriving IPs from the server's bind address.

If a pod is replaced, DNS/Service routes new client connections to another endpoint. Existing TCP connections do not seamlessly move to the new pod. Applications must still manage reconnects, retries, and idempotency.

### 11.3. Proxies Can Change the Peer Address Observed by the Server

When traffic traverses a TCP proxy or load balancer, `childChannel.remoteAddress()` usually reflects the direct TCP peer (e.g., the proxy). The original client IP can only be conveyed via a **controlled forwarding protocol**, such as the PROXY protocol on TCP or HTTP forwarding headers.

Never trust a "client IP" supplied inside payloads from unverified peers without authenticating the proxy layer and path. This is a critical security boundary when rate-limiting or auditing by IP.

## 12. UDP Bind Differs from TCP Connect

With UDP, use `Bootstrap` and `NioDatagramChannel` to open a datagram-receiving endpoint:

```java
EventLoopGroup group = new NioEventLoopGroup();

Bootstrap udp = new Bootstrap()
    .group(group)
    .channel(NioDatagramChannel.class)
    .handler(new SimpleChannelInboundHandler<DatagramPacket>() {
        @Override
        protected void channelRead0(
                ChannelHandlerContext ctx, DatagramPacket packet) {
            System.out.println("From " + packet.sender()
                + ", bytes=" + packet.content().readableBytes());
        }
    });

Channel udpChannel = udp.bind(
    new InetSocketAddress("0.0.0.0", 9001)
).sync().channel();

// Manage closeFuture and group shutdown in the application lifecycle.
```

This is a **snippet**, assuming Netty and Java classes are imported. With `SimpleChannelInboundHandler<DatagramPacket>`, Netty auto-releases inbound packets by default; if keeping payloads beyond the callback, manage `retain()`/`release()`.

Differences from TCP:

- Binding an address/port lets the datagram socket receive packets sent to that endpoint.
- UDP can call `connect(remote)` to set a default peer/filter per socket semantics, **but performs no TCP handshake** and creates no reliable stream.
- Each datagram preserves message boundaries; packets can still be lost, duplicated, reordered, exceed MTU, or be truncated by buffer/API limits.
- UDP packets from multiple addresses can be handled on the same channel rather than spawning a child channel per peer like a TCP server.

Do not confuse a UDP server's bind address with the remote datagram destination address a client sends to.

## 13. TLS, SNI, and Hostname Identity

When a client connects via an IP obtained from DNS, the remote socket address creates the TCP connection; **the hostname still carries distinct meaning** for TLS verification and SNI.

Suppose a user wants to connect to `api.example.com:443`. DNS might return `203.0.113.10` (illustrative IP). The client opens TCP to that IP yet must verify the server certificate against **the service name `api.example.com`**, not casually accept any IP DNS returned.

In Netty:

```java
// sslContext is a client SslContext configured with proper trust.
// host is the original DNS name the user intends to connect to.
String host = "api.example.com";
int port = 443;

SslHandler sslHandler =
    sslContext.newHandler(channel.alloc(), host, port);

// Example with JSSE engine: enable HTTPS-style hostname verification.
// Adapt to your TLS provider/Netty version and security policy.
SSLParameters parameters = sslHandler.engine().getSSLParameters();
parameters.setEndpointIdentificationAlgorithm("HTTPS");
sslHandler.engine().setSSLParameters(parameters);

channel.pipeline().addFirst("tls", sslHandler);
```

This is an illustrative snippet requiring `SslHandler`/`SSLParameters` imports and client `SslContext` setup. When using other providers or frameworks managing TLS, verify that hostname verification and SNI are configured properly per provider/API. Never disable hostname verification to mask errors from connecting to the wrong address.

**Distinguish three elements:**

1. **DNS hostname:** name resolved to pick a target IP.
2. **TCP remote IP:** socket address actually receiving traffic.
3. **TLS server identity:** identity the client must verify per hostname/security policy.

If a gateway connects directly by IP while the certificate is issued only for a hostname, decide how to represent the **authoritative service name** in TLS configuration; never fix the mismatch by disabling verification.

## 14. Timeouts and Startup Errors

| Symptom | Layer Likely Failing | Diagnostic Hints |
| --- | --- | --- |
| `UnknownHostException` or DNS query failure | Name resolution | Check hostname, DNS servers, search domains, network policy, caches |
| `BindException: Address already in use` | Local bind | Port occupied, stale listener unclosed, or bind config conflict |
| `BindException: Cannot assign requested address` | Local bind | Bind IP does not belong to an interface or namespace differs from expected |
| `ConnectException: Connection refused` | TCP connect | Destination reachable yet no matching listener or actively rejected |
| `ConnectTimeoutException` | TCP connect | Firewall dropping packets, missing route, or handshake didn't finish in timeout |
| `NoRouteToHostException` | Network routing | Bad route, unreachable network, or routing policy |
| TLS handshake/hostname error | TLS post-connect | Certificate, trust store, SNI, hostname, system clock |
| Connects by IP yet fails by hostname | DNS or IPv4/IPv6 selection | Inspect A/AAAA records, resolver, and selected address |
| Client outside container cannot reach | Namespace/NAT/firewall | Check inner bind interface, port publish, Service, and policies |
| Connect succeeds yet no response | Protocol/handler | Framing, codecs, blocked event loop, backpressure, downstream issues |

Remember: **a DNS query timeout is not automatically a TCP connect timeout**. Setting `CONNECT_TIMEOUT_MILLIS` does not replace an end-to-end transaction deadline. For SLAs, track per-stage timings and enforce an end-to-end timeout.

### When Can `localAddress`/`remoteAddress` Be Read?

Channel addresses may be incomplete before bind/connect completes. Never log or pass them to business logic as confirmed endpoints while merely constructing a `Bootstrap`. Read them after the `ChannelFuture` succeeds or inside an appropriate lifecycle event.

## 15. Testing and Operational Checklist

### 15.1. Same-Host TCP Tests

1. Start the server bound to `127.0.0.1:0` and read back the allocated port.
2. Connect the client to `127.0.0.1:<allocatedPort>`.
3. Send one line split across multiple writes; verify the decoder emits one message and replies accurately.
4. Verify `localAddress()` and `remoteAddress()` on both sides match the TCP endpoint pair.
5. Close client/server and shut down event loop groups, verifying no leaked threads or sockets.

### 15.2. Reachability Matrix

| Server Bind | Client Target | What to Verify |
| --- | --- | --- |
| `127.0.0.1:9000` | Same host to `127.0.0.1:9000` | Local connection succeeds |
| `127.0.0.1:9000` | Another machine to LAN IP | Do not expect a loopback listener to accept LAN connections |
| `0.0.0.0:9000` | Same host to `127.0.0.1:9000` | Works via IPv4 loopback |
| `0.0.0.0:9000` | Another machine to LAN IP | Depends on firewall/routing and access policies |
| `::1:9000` | Same host to IPv6 `::1` | Confirm IPv6 loopback is available |
| Container binds `0.0.0.0:9000` | Host to published port | Check port mapping and namespace |
| Pod binds `0.0.0.0:9000` | Another pod to Service DNS | Check service name/port, endpoints, and policies |

### 15.3. Separate Pipeline Tests from Network Tests

`EmbeddedChannel` is ideal for testing codecs, `ChannelHandler`s, framing, `ByteBuf` ownership, and inbound/outbound logic **without opening sockets**. Yet it **cannot prove** the server bound the right interface, what IP DNS returned, or whether a firewall permits traffic.

Use real-socket integration tests (TCP/UDP) and test inside target containers/clusters for those concerns. DNS tests can inject mock resolvers or controlled internal DNS servers rather than relying solely on public DNS in unit tests.

### 15.4. Minimum Deployment Observability

Logs/metrics should capture:

- Actual bound address after listener startup succeeds; allocated port when binding `0`.
- Chosen remote address after resolve/connect; DNS resolution duration, connect duration, and failure causes.
- Active connection count, reconnect count, TLS handshake duration, and hostname verification outcomes.
- Event loop latency, decoder error rates, write buffer watermarks, `isWritable()`, and pending write bytes.
- Network environment: host/container/pod, IPv4/IPv6 protocol, observable route/firewall status.

Avoid logging sensitive payloads and never treat source IP as proof of identity when traffic passes through unauthenticated proxies.

## 16. Common Misconceptions

**Misconception 1 — Bind `0.0.0.0` then tell clients to connect to `0.0.0.0`.** The wildcard address is for binding, not a valid routable remote destination. Clients must use an actual IP or hostname.

**Misconception 2 — Binding `localhost` equals binding all interfaces.** `localhost` usually points to loopback; it does not expose the port to other machines.

**Misconception 3 — If the server has a public hostname, it can bind directly to that hostname.** The public name's IP may belong to a load balancer or NAT, not a local address of the process.

**Misconception 4 — Enabling port mapping is enough even if the server listens on loopback inside a container.** Understand network namespaces, NAT paths, and which interface the listener actually binds.

**Misconception 5 — `connect()` returning a future means the socket is already connected.** The future represents an async operation; check completion/success or use a listener.

**Misconception 6 — Having DNS A/AAAA records guarantees the endpoint is ready.** DNS does not check whether an app bound that port or TLS works.

**Misconception 7 — `CONNECT_TIMEOUT_MILLIS` covers all of DNS/TLS/RPC.** It is not an end-to-end transaction deadline; enforce per-stage budgets.

**Misconception 8 — Changing DNS IPs moves existing connections to the new IP.** A TCP connection lives between the already-chosen endpoints; reconnecting is required to reach a new endpoint.

**Misconception 9 — Any `remoteAddress()` is always the user's true origin IP.** Behind proxies/NAT, the observed address can differ. Secure forwarding metadata sources.

**Misconception 10 — Getting an IP from DNS means you can turn off TLS hostname verification.** DNS resolution and TLS identity are separate layers; certificate verification remains mandatory in secure connections.

## 17. Self-Check Questions and Exercises

1. A server binds `127.0.0.1:9000`. Why can't a client on another machine connect using the server's LAN IP even though the port is 9000?
2. What is the difference between `ServerBootstrap.bind(local)` and `Bootstrap.connect(remote, local)`?
3. If a client omits the local address, what selects the source IP and source port?
4. Why is `0.0.0.0` a valid bind address yet not a remote address to pass to clients?
5. What problem does `InetSocketAddress.createUnresolved(host, port)` solve compared to eager hostname construction?
6. Can the same hostname have two `A` records and one `AAAA` record? How does that affect client address selection?
7. Why might connecting by IP succeed while connecting by hostname fails due to DNS or IPv4/IPv6 selection?
8. An app inside Docker binds `0.0.0.0:9000` with host port mapping `19000`. Which address/port should a client outside the host connect to?
9. When a service's DNS changes IPs, do open TCP connections switch targets automatically? Why or why not?
10. Under what circumstances can `channel.remoteAddress()` show a proxy's address rather than the original device?
11. When a client connects to an IP returned by DNS, which hostname identity must TLS verify?
12. Why is `EmbeddedChannel` unsuitable for verifying IPv6 binding or firewall reachability?

**Practice exercise:** Build a TCP echo server using `ServerBootstrap` that accepts the bind address as a command-line argument; test `127.0.0.1`, `0.0.0.0`, and port `0`. Build a `Bootstrap` client logging local/remote endpoints; add a mode connecting to an unresolved hostname using `DnsAddressResolverGroup`. Time DNS and TCP connect separately, test inside Docker with port mapping, and add an integration test verifying your environment's IPv4/IPv6 behavior.

## 18. Key Takeaways

In Netty, **bind specifies the local socket, connect specifies the connection destination, and DNS translates hostnames into IP addresses**. `ServerBootstrap` typically binds server channels; `Bootstrap` typically connects TCP clients or binds UDP endpoints. Choose `127.0.0.1` to restrict to loopback, `0.0.0.0` for IPv4 wildcard, and specific interface IPs when scoping exposure; **never use wildcards as destination addresses**. When connecting by hostname, manage resolution, IPv4/IPv6, caching, timeouts, and retries. In container/Kubernetes environments, distinguish internal socket addresses from client-facing service addresses; with TLS, always verify the authoritative service name. A properly configured bootstrap is only the beginning: pipelines, TCP/UDP framing, `ByteBuf`, event loops, and backpressure continue to determine application correctness and stability.
