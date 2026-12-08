# Sockets, Local Addresses, and Remote Addresses

In the `RUNTIME_NETWORK_ENGINE_NETTY` module, the goal is to build asynchronous network clients/servers with Netty, from `EventLoop`, `Channel`, pipeline handlers, and codecs to TCP/UDP, `ByteBuf`, backpressure, TLS, and `EmbeddedChannel` testing. To accurately read connection logs, configure servers, or diagnose network errors, you first need to distinguish between a **socket**, a **local address**, and a **remote address**.

## 1. Learning Outcomes

After this lesson, you will be able to:

- Explain what a socket is and the roles of an IP address, port, and transport protocol.
- Identify `localAddress()` and `remoteAddress()` from the perspective of each Netty `Channel`.
- Distinguish a listening TCP socket from a TCP socket created after accepting a connection.
- Know when to use `bind()`, `connect()`, loopback addresses, wildcard addresses, and port `0`.
- Read addresses of UDP datagrams and understand the impact of DNS, NAT, proxies, firewalls, and containers.

## 2. What Is a Socket?

A **socket** is a network communication endpoint managed by the operating system. Applications use sockets to send/receive data over a transport protocol such as TCP or UDP. A socket is typically associated with a **socket address** consisting of:

- **IP address**: identifies the network address of an interface/endpoint from the perspective of the network under consideration, such as `192.168.1.10`, `127.0.0.1`, or `::1`.
- **Port**: a number from `0` to `65535` that distinguishes data-receiving endpoints at the transport layer. Port `0` is commonly used during `bind` to ask the operating system to choose an available port automatically; it is not the actual destination port of a service.
- **Protocol**: TCP and UDP have separate port spaces; `192.168.1.10:8080/TCP` and `192.168.1.10:8080/UDP` are two distinct endpoints.

For example, `192.168.1.10:8080` represents an IP–port pair. **A single IP–port pair is not sufficient to uniquely identify a TCP connection**, because a server can serve multiple clients on the same port 8080.

In a TCP connection, the operating system distinguishes streams using both endpoints and the protocol:

```text
(protocol, source IP, source port, destination IP, destination port)
(TCP,      127.0.0.1, 53000,       127.0.0.1,      8080)
```

When the protocol is already known to be TCP, those four IP/port values are commonly called a **4-tuple**; adding the protocol makes it a **5-tuple**. The same server `IP:port` can still receive multiple connections because each client's address/port differs.

> **Key takeaway:** A socket is a communication resource/channel; a socket address is the address bound to it. An IP address does not always correspond to "one machine", and a port is not an immutable process identifier: IPs can belong to multiple interfaces, proxies, or virtual addresses; ports are managed by the operating system according to protocol and bind rules.

## 3. "Local" and "Remote" Depend on the Observing Side

- **Local address**: the endpoint belonging to the **current socket**, on the machine/running in the network namespace that owns the socket.
- **Remote address**: the endpoint on the **opposite side** to which the socket is connected (TCP), or the endpoint set as the default peer (connected UDP).

Suppose the client and server are on the same machine:

- The server listens on `127.0.0.1:8080`.
- The operating system assigns the client an ephemeral port `53000`.
- The client connects to the server.

| Socket/Channel under observation | Local address | Remote address |
|---|---|---|
| Connected TCP client | `127.0.0.1:53000` | `127.0.0.1:8080` |
| TCP server **listening channel** | `127.0.0.1:8080` | Usually `null` (no single peer) |
| TCP server **accepted child channel** serving the client above | `127.0.0.1:8080` | `127.0.0.1:53000` |

`53000` is only an **example port** and must not be hardcoded in a program. Each time a connection is made, the operating system may choose a different port.

```mermaid
flowchart LR
    C["TCP client Channel<br/>local 127.0.0.1:53000<br/>remote 127.0.0.1:8080"]
    S["TCP accepted Channel<br/>local 127.0.0.1:8080<br/>remote 127.0.0.1:53000"]
    C <-->|"One TCP connection"| S
    L["TCP listening Channel<br/>local 127.0.0.1:8080<br/>remote: none"]
    L -. "accept creates child" .-> S
```

There are two easy-to-confuse points:

1. **Local does not mean "localhost".** The local address of a server handling an external network connection may be `10.0.0.5:8080`; a client's local address may be `192.168.1.20:53000`.
2. **A server has a listening channel and multiple accepted channels.** The listening channel only receives connection requests. Each accepted TCP connection has its own channel, sharing the server's local port but with a different remote endpoint.

In Netty, a TCP server typically uses `NioServerSocketChannel` for listening and `SocketChannel` (actually `NioSocketChannel` with the NIO transport) for each accepted connection. A TCP client also uses `NioSocketChannel`.

## 4. What Do `bind`, `connect`, and `accept` Do with Addresses?

### TCP Server

1. The server calls `bind(localAddress)` to ask the operating system to use a local IP–port. For a TCP server, the operating system puts the socket into the listening state.
2. The client calls `connect(remoteAddress)` to the server's IP–port.
3. When a connection arrives, Netty receives a **child channel** from the listening socket; `childHandler` initializes the pipeline for that child channel.
4. The child channel has the `localAddress()`/`remoteAddress()` pair of that specific accepted connection.

```text
ServerBootstrap.bind("127.0.0.1", 8080)
         |
         v
  Listening Channel     remoteAddress = null
         |
Client connects to 127.0.0.1:8080
         |
         v
  Accepted Child Channel
    local  = 127.0.0.1:8080
    remote = 127.0.0.1:<client ephemeral port>
```

### TCP Client

Normally a client only configures the **remote address** when calling `Bootstrap.connect(...)`. The operating system automatically selects an appropriate local IP based on routing and an available ephemeral port. If a machine has multiple network interfaces and you need to control the connection source, Netty allows configuring `Bootstrap.localAddress(...)` before `connect`. The chosen local address must be valid in the client's network environment.

### Address State and Asynchrony

Netty's `bind()` and `connect()` calls return a `ChannelFuture`, because setup may not complete immediately. You should only inspect addresses after the future succeeds or when the channel is active:

- Before `bind`/`connect` completes, `localAddress()` or `remoteAddress()` may be `null` or not yet reflect the intended connection.
- A TCP listening channel normally does not have a `remoteAddress()`; that is expected behavior.
- In a handler running on an `EventLoop`, use a future listener/callback instead of calling `sync()` or `await()` to wait; blocking the event loop affects other connections.
- `bind`/`connect` errors should be handled via `future.cause()`, rather than assuming the operation always succeeds.

Asynchronous waiting example (suitable when on an event loop thread):

```java
ChannelFuture future = bootstrap.connect("127.0.0.1", 8080);
future.addListener((ChannelFutureListener) result -> {
    if (result.isSuccess()) {
        Channel channel = result.channel();
        System.out.println("local  = " + channel.localAddress());
        System.out.println("remote = " + channel.remoteAddress());
    } else {
        System.err.println("Connect failed: " + result.cause());
    }
});
```

This snippet assumes `bootstrap` has already configured `group`, `channel`, and `handler`. Do not use `Thread.sleep()` or synchronous future waiting directly inside a Netty handler.

## 5. Netty TCP Example: Viewing Addresses from Both Sides

The following program opens a TCP server on loopback, lets the operating system pick the server port via `bind(..., 0)`, and then connects a TCP client in the **same process**. This lets you observe addresses without depending on whether port 8080 is already in use.

The example uses the Netty 4.1.x API and can be placed in `SocketAddressDemo.java` in a project with Netty dependencies declared:

```java
import io.netty.bootstrap.Bootstrap;
import io.netty.bootstrap.ServerBootstrap;
import io.netty.channel.Channel;
import io.netty.channel.ChannelFutureListener;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInboundHandlerAdapter;
import io.netty.channel.ChannelInitializer;
import io.netty.channel.EventLoopGroup;
import io.netty.channel.nio.NioEventLoopGroup;
import io.netty.channel.socket.SocketChannel;
import io.netty.channel.socket.nio.NioServerSocketChannel;
import io.netty.channel.socket.nio.NioSocketChannel;

import java.net.InetSocketAddress;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.TimeUnit;

public final class SocketAddressDemo {
    private static void printAddresses(String role, Channel channel) {
        System.out.printf(
            "%s: local=%s, remote=%s%n",
            role, channel.localAddress(), channel.remoteAddress()
        );
    }

    public static void main(String[] args) throws Exception {
        EventLoopGroup boss = new NioEventLoopGroup(1);
        EventLoopGroup workers = new NioEventLoopGroup(1);
        EventLoopGroup clients = new NioEventLoopGroup(1);
        CountDownLatch childAccepted = new CountDownLatch(1);

        Channel listener = null;
        Channel client = null;

        try {
            ServerBootstrap serverBootstrap = new ServerBootstrap()
                .group(boss, workers)
                .channel(NioServerSocketChannel.class)
                .childHandler(new ChannelInitializer<SocketChannel>() {
                    @Override
                    protected void initChannel(SocketChannel child) {
                        child.pipeline().addLast(new ChannelInboundHandlerAdapter() {
                            @Override
                            public void channelActive(ChannelHandlerContext ctx) {
                                printAddresses("server child", ctx.channel());
                                childAccepted.countDown();
                                ctx.fireChannelActive();
                            }
                        });
                    }
                });

            // 127.0.0.1: only allows connections over IPv4 loopback.
            // Port 0: the OS selects an available port.
            listener = serverBootstrap
                .bind(new InetSocketAddress("127.0.0.1", 0))
                .sync()  // Wait only in main; never call in a Netty handler.
                .channel();

            printAddresses("server listener", listener);

            Bootstrap clientBootstrap = new Bootstrap()
                .group(clients)
                .channel(NioSocketChannel.class)
                .handler(new ChannelInboundHandlerAdapter());

            // Connect to the actual server port selected by the OS.
            client = clientBootstrap
                .connect(listener.localAddress())
                .sync()
                .channel();

            printAddresses("client", client);

            // Wait for the accepted child log on the main thread, without blocking EventLoop.
            if (!childAccepted.await(5, TimeUnit.SECONDS)) {
                throw new IllegalStateException("Server did not accept in time");
            }
        } finally {
            if (client != null) {
                client.close().syncUninterruptibly();
            }
            if (listener != null) {
                listener.close().syncUninterruptibly();
            }
            clients.shutdownGracefully().syncUninterruptibly();
            workers.shutdownGracefully().syncUninterruptibly();
            boss.shutdownGracefully().syncUninterruptibly();
        }
    }
}
```

**Illustrative** output (ports may vary; line ordering from the two `EventLoop`s is not guaranteed):

```text
server listener: local=/127.0.0.1:45123, remote=null
client: local=/127.0.0.1:53000, remote=/127.0.0.1:45123
server child: local=/127.0.0.1:45123, remote=/127.0.0.1:53000
```

Compare them:

- `listener.localAddress()` is the actual address the server is listening on; `listener.remoteAddress()` is `null`.
- `client.remoteAddress()` points to server port `45123`, while `client.localAddress()` holds the ephemeral port `53000`.
- `server child.remoteAddress()` reflects the client, while `server child.localAddress()` reflects the server end of the same connection.
- `ChannelInitializer` creates the pipeline for each server connection; this code only logs the `channelActive` event, so it does not need a codec or `ByteBuf` handling yet.

**Limitation of the example:** `.sync()` is called in `main` for step-by-step demonstration. When writing logic inside a `ChannelHandler`, keep it asynchronous with `ChannelFutureListener`. `CountDownLatch.await` is likewise only used on the demo's `main` thread.

## 6. Reading and Representing Socket Addresses in Java/Netty

Netty exposes:

```java
java.net.SocketAddress local  = channel.localAddress();
java.net.SocketAddress remote = channel.remoteAddress();
```

`SocketAddress` is the base class. For TCP/UDP over IP, the instance is typically an `InetSocketAddress`, containing host/IP and port:

```java
SocketAddress address = channel.remoteAddress();

if (address instanceof InetSocketAddress) {
    InetSocketAddress peer = (InetSocketAddress) address;
    System.out.println("Host: " + peer.getHostString());
    System.out.println("Port: " + peer.getPort());

    if (!peer.isUnresolved()) {
        System.out.println("IP: " + peer.getAddress().getHostAddress());
    }
}
```

Some important distinctions:

| API / Type | Meaning |
|---|---|
| `channel.localAddress()` | Current socket's address on the local side; may be `null` |
| `channel.remoteAddress()` | Peer address of a socket with a peer; may be `null` |
| `InetSocketAddress.getPort()` | Numeric port |
| `InetSocketAddress.getHostString()` | Host/IP string, without triggering a reverse DNS lookup for display |
| `InetSocketAddress.getAddress()` | Resolved `InetAddress`, or `null` if unresolved |
| `InetSocketAddress.isUnresolved()` | Indicates whether the hostname has not yet been resolved to an IP |

Do not cast every `SocketAddress` unconditionally: other Netty transports may use different address types. Also do not infer that `remoteAddress() != null` means the protocol has a reliable connection; in UDP, `connect` means something different from TCP.

### IPv4, IPv6, and Hostnames

- IPv4 loopback: `127.0.0.1`; IPv6 loopback: `::1`. They only reach the corresponding system/network namespace and are not addresses for arbitrary external machines to connect to.
- IPv4 wildcard: `0.0.0.0`; IPv6 wildcard: `::`. Used to **bind and listen on appropriate interfaces**, not as a destination address for clients to connect to.
- IPv6 addresses contain `:` characters, so when written in `host:port` form in URIs or logs they usually need square brackets, e.g., `[::1]:8080`. When using Java APIs, pass host `"::1"` and port `8080` as two separate parameters.
- Hostnames like `localhost` or `example.com` require DNS/hosts resolution to find an IP. `localhost` may resolve to IPv4 or IPv6 depending on the machine and configuration; tests that require a specific IP family should explicitly choose `127.0.0.1` or `::1`.

## 7. TCP and UDP Do Not Read Remote Addresses the Same Way

TCP is a connection-oriented protocol. Each Netty TCP child channel is bound to a specific peer; reading `channel.remoteAddress()` on the child is directly meaningful.

UDP is a datagram protocol that does not require establishing a connection before sending/receiving. A `NioDatagramChannel` typically `bind`s to **one local address**, then receives packets from **multiple remote addresses**. In that case:

- `udpChannel.localAddress()` reports the bound UDP IP–port.
- `udpChannel.remoteAddress()` may be `null` because the channel has not selected a default peer.
- Each received `DatagramPacket` has its own `sender()` and `recipient()`. To find out who sent the packet, prefer `packet.sender()`.

Example of a Netty UDP handler:

```java
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.channel.socket.DatagramPacket;

public final class UdpAddressLogger
        extends SimpleChannelInboundHandler<DatagramPacket> {

    @Override
    protected void channelRead0(ChannelHandlerContext ctx,
                                DatagramPacket packet) {
        System.out.println("UDP socket local: " + ctx.channel().localAddress());
        System.out.println("UDP packet sender: " + packet.sender());
        System.out.println("UDP packet recipient: " + packet.recipient());
    }
}
```

Use this handler when configuring `Bootstrap.channel(NioDatagramChannel.class)` and `Bootstrap.bind(...)`. With UDP, calling `connect(remote)` only sets a default peer and restricts datagram flow according to OS mechanisms; **it does not perform a TCP handshake** and does not add delivery guarantees, ordering, or source address spoofing protection.

`SimpleChannelInboundHandler` automatically releases the message after handling by default. If you need to use the packet's `ByteBuf` in an asynchronous task after `channelRead0` finishes, you must manage the data lifecycle properly (e.g., copy or balanced `retain/release`) to avoid holding a released reference.

## 8. Bind Addresses vs. Addresses Clients Can Connect To

| Server binds to | Common meaning | Client should connect to |
|---|---|---|
| `127.0.0.1:8080` | IPv4 loopback only within that network namespace | `127.0.0.1:8080` from the same namespace |
| `192.168.1.10:8080` | A specific IPv4 address of the server | `192.168.1.10:8080` if reachable by route and permitted |
| `0.0.0.0:8080` | Listen on appropriate IPv4 interfaces | The server's **actually reachable IP**, never use `0.0.0.0` as the destination |
| `[::1]:8080` | IPv6 loopback | `[::1]:8080` from the same namespace |
| `[::]:8080` | IPv6 wildcard | An actually reachable IPv6 address; accepting IPv4 as well depends on dual-stack configuration and OS |

`192.168.1.10` and port `8080` in the table are examples; actual configuration must match the interface address and service port.

**A successful bind does not prove the service is externally reachable.** Connectivity also depends on routing, firewalls, network policies, container networking, published ports, and whether the target service is actually listening on the same IP family/protocol.

### Running Inside Containers

`127.0.0.1` inside a container usually refers only to **that container**; `127.0.0.1` from the host machine refers to the host. A service inside a container that needs to accept connections through a published port generally needs to bind to an appropriate container interface (commonly `0.0.0.0` for IPv4), and requires port mapping configured on the container platform. `channel.localAddress()` inside the container may show the **internal** port, which differs from the public host port.

## 9. NAT, Load Balancers, and Reverse Proxies Change the View

The symmetry rule in Section 3 holds for a direct loopback example. In systems with multiple network layers, **the address visible on a socket reflects the endpoint seen by that network layer**.

For example:

```text
Client (192.168.1.20:53000)
       |
       | NAT translates source address
       v
Server sees peer (203.0.113.20:62000)
```

The server may observe `remoteAddress() = 203.0.113.20:62000`, even though the client reports `localAddress() = 192.168.1.20:53000`. The two values do not have to match because NAT rewrites addresses/ports along the path. The `203.0.113.0/24` range in the example is an address block reserved for documentation.

If the server sits behind a reverse proxy or TCP-layer load balancer, Netty may see the **proxy's address** in `remoteAddress()` instead of the end user's IP. To determine the original address:

- In HTTP, proxies may send headers such as `Forwarded` or `X-Forwarded-For`.
- In TCP, some infrastructure supports the **PROXY protocol**, though the application must configure a corresponding parser.
- Only trust forwarded information from proxies in a trusted list with properly established network boundaries. Headers sent directly by a client must not be implicitly treated as verified source addresses.

Such data is **application/proxy-layer information**, distinct from the socket peer returned by `remoteAddress()`.

## 10. Common Errors and How to Check Them

| Symptom | Causes to check | Approach |
|---|---|---|
| `BindException: Address already in use` | IP–port is already occupied or reuse/bind rules disallow it | Check running listeners, bound port/IP; try port `0` for demos |
| `Connection refused` | No TCP listener at that IP–port, or a network device actively rejected it | Verify destination address, port, protocol, and server state |
| Connection timed out | Packets dropped, no route, firewall, or unresponsive destination | Check routing, firewall, destination IP, container/published ports |
| External client cannot connect while local test on server succeeds | Server only bound to `127.0.0.1` or network barrier exists | Check `listener.localAddress()`, interface IPs, firewall rules |
| `remoteAddress() == null` on server | Reading the **listening channel** instead of the child channel | Log on the child in `channelActive` or after connection |
| UDP server has `remoteAddress() == null` | UDP channel only bound without `connect`ing to a peer | Read `DatagramPacket.sender()` |
| Connecting to `localhost` works intermittently | IPv4/IPv6 difference or network namespace mismatch | Use an explicit IP family to isolate the issue |
| Remote IP log shows only the proxy | Proxy/LB opens connections to backend | Distinguish the actual socket peer from metadata forwarded by a trusted proxy |

To investigate, log the **local/remote pair on the exact right channel** at the moment the connection succeeds; for a TCP server, log the listener and accepted child separately. You can inspect listening ports using OS tools (e.g., `ss -ltn` on Linux or `Get-NetTCPConnection` in PowerShell), but do not confuse OS socket state with self-reported data in HTTP headers.

## 11. Practice Exercises: Verify the Two-Endpoint Relationship Yourself

1. Run `SocketAddressDemo`. Record the addresses and ports of the listener, client, and server child. Verify that `client.remoteAddress()` matches `serverChild.localAddress()`, and `client.localAddress()` matches `serverChild.remoteAddress()` in the direct loopback example.
2. Run it multiple times. Observe the port assigned by `bind(..., 0)` to the listener and the client's ephemeral port: they do not stay the same across runs.
3. Change the server to bind `0.0.0.0` and try connecting via the real loopback address `127.0.0.1` instead of using the wildcard as the remote target. Compare `listener.localAddress()` and `serverChild.localAddress()`.
4. If you have a multi-machine or container environment, record the addresses at each end and analyze NAT/port mapping before assuming the two address strings must be identical.
5. Create a UDP server using `NioDatagramChannel` and the handler from Section 7, then send two datagrams from two different clients. Observe that the channel has only one local bind while each datagram has its own `sender()`.

When designing a Netty client/server, always ask these three questions on the **right Channel object**: **has this socket finished binding or connecting, which local endpoint did the OS choose, and what remote endpoint does the socket actually see?** That is the foundation for logging, routing, access control, TLS deployment, and troubleshooting as an application scales from TCP loopback to real networks.
