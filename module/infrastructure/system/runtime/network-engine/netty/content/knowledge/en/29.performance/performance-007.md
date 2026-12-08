# SO_BACKLOG, Socket Buffers, and OS Limits in Netty

## 1. Objectives and Context

In a TCP service built with Netty, a server can experience connection timeouts even while the pipeline handles active clients cleanly. The cause may lie in kernel TCP queues, `accept()` speed, socket buffers, file descriptor (FD) limits, memory, or client-side source ports.

This lesson belongs to the **Performance** chapter in module `RUNTIME_NETWORK_ENGINE_NETTY`, focusing on:

1. **`SO_BACKLOG`:** connections that have completed the TCP handshake and are waiting for the application to retrieve them via `accept()`.
2. **`SO_RCVBUF` and `SO_SNDBUF`:** TCP receive/send buffers managed by the operating system.
3. **Operating system limits:** kernel listen queues, FDs, TCP memory, ephemeral ports, and process/container limits.
4. **Connection to Netty:** parent/child channels, `EventLoop`, `ByteBuf`, write buffer watermarks, and backpressure.

The ultimate goal is knowing how to **measure the right layer, tune the right option, and verify the impact**. Backlog is not a cap on open clients; socket buffers are not Netty `ByteBuf` buffers.

## 2. SO_BACKLOG and Kernel Connection Queues

### 2.1. Two Queues on the TCP Establishment Path

```mermaid
flowchart LR
    C[Client connect] --> S[SYN arrives at TCP stack]
    S --> H[SYN queue: handshake incomplete]
    H --> Q[Accept queue: TCP established]
    Q --> A[Boss EventLoop calls accept]
    A --> N[Child SocketChannel]
    N --> P[Worker EventLoop and pipeline]
```

On modern Linux, the `backlog` argument to `listen()` controls the queue of sockets that **have completed the TCP handshake and await `accept()`**. Incomplete handshakes are handled through a separate SYN queue mechanism.

| Component | What It Holds | Related Parameters (Linux) | Congestion Signals |
|---|---|---|---|
| SYN queue | Incomplete TCP handshake requests | `net.ipv4.tcp_max_syn_backlog`; SYN cookies | Retransmissions, SYN drops/cookies depending on state |
| Accept queue | Established TCP connections awaiting app `accept` | `listen(backlog)` and `net.core.somaxconn` | Queue near full, overflows/drops, client timeouts |
| Child channel | Socket already accepted and handled by Netty | FD, CPU, memory, application limits | Slow reads/writes, backpressure, resource exhaustion |

A server with backlog 512 **can still hold 50,000 accepted connections** if it has sufficient resources. Conversely, a large backlog does not guarantee fast accepts if the boss `EventLoop` is blocked.

### 2.2. Placing SO_BACKLOG Correctly in Netty

With `ServerBootstrap` in Netty 4.x, backlog is an option on the **parent listening channel**:

```java
ServerBootstrap server = new ServerBootstrap()
    .group(bossGroup, workerGroup)
    .channel(NioServerSocketChannel.class)
    .option(ChannelOption.SO_BACKLOG, 1024)
    .childHandler(childInitializer);

ChannelFuture bound = server.bind(8080).sync();
```

This snippet assumes `bossGroup`, `workerGroup`, and `childInitializer` have already been created in the application.

- `option(ChannelOption.SO_BACKLOG, ...)`: applies to the listening socket during `bind/listen`.
- `childHandler(...)`: configures the pipeline for each accepted client socket.
- `childOption(...)`: targets child sockets; **do not use `childOption(SO_BACKLOG)`** because child sockets do not own an accept queue.
- Only after `bind()` succeeds is the server in the listening state. The requested backlog value remains constrained by the OS.

On Linux, the kernel caps the requested backlog with `net.core.somaxconn`. A useful mental model for reading configuration:

```text
effective_backlog ~ min(requested_SO_BACKLOG, somaxconn)
```

This is a bound estimate, not an exact per-slot measurement or guarantee of behavior across every kernel version. For example, `SO_BACKLOG=2048` with `somaxconn=256` will not create a 2048-slot accept queue just because Netty asked for 2048.

### 2.3. When Does Backlog Help?

Backlog lets the kernel hold connections that finished handshaking during a **sudden burst** so Netty can `accept` them smoothly. If 2,000 new connections/second arrive for 0.25 seconds while the boss briefly falls behind, roughly 500 connections may need to queue. This estimate only gives an experimental starting point: accept rate, handshake dynamics, and actual traffic profiles determine real needs.

If the incoming connection rate **sustains higher than** the accept rate, a larger backlog only delays when the queue fills up. At that point, address the root cause: a blocked boss `EventLoop`, CPU throttling, FD exhaustion, heavy channel initialization cost, or upstream network/proxy components.

**Do not confuse** `net.core.netdev_max_backlog` (a packet receive queue at a different layer) with the `listen(backlog)` parameter; they do not substitute for each other.

## 3. SO_RCVBUF, SO_SNDBUF, and Pipeline Data

### 3.1. Different Buffering Regions

```mermaid
flowchart LR
    NIC1[Inbound NIC] --> R[Kernel TCP receive buffer]
    R --> B[Netty ByteBuf]
    B --> H[Inbound/Business handlers]
    H --> W[Netty pending outbound writes]
    W --> S[Kernel TCP send buffer]
    S --> NIC2[Outbound NIC]
```

| Parameter | Managing Layer | Role |
|---|---|---|
| `SO_RCVBUF` | Kernel TCP, per socket | Buffer for TCP data received from the network, tied to receive window |
| `SO_SNDBUF` | Kernel TCP, per socket | Buffer for TCP data sent and awaiting reliable transmission |
| `RCVBUF_ALLOCATOR` | Netty | Strategy choosing `ByteBuf` size for read attempts |
| `ByteBufAllocator` | Netty | Allocates/reuses heap and direct `ByteBuf`s |
| `WRITE_BUFFER_WATER_MARK` | Netty | Thresholds determining `Channel.isWritable()` from pending outbound data |
| `AUTO_READ` | Netty | Enables/disables automatic read requests from the channel |
| `TCP_NODELAY` | TCP | Controls Nagle, not buffer capacity |

Data can exist simultaneously in the kernel and in Netty. Raising `SO_RCVBUF` does not automatically increase `ByteBuf` sizes; raising `WRITE_BUFFER_WATER_MARK` does not alter `SO_SNDBUF`.

### 3.2. Configuring Buffers for the Right Channel Type

Servers use `childOption` for each accepted connection:

```java
server.childOption(ChannelOption.SO_RCVBUF, 256 * 1024)
      .childOption(ChannelOption.SO_SNDBUF, 256 * 1024)
      .childOption(ChannelOption.TCP_NODELAY, true);
```

Netty clients use `Bootstrap.option`:

```java
Bootstrap client = new Bootstrap()
    .group(clientGroup)
    .channel(NioSocketChannel.class)
    .option(ChannelOption.SO_RCVBUF, 256 * 1024)
    .option(ChannelOption.SO_SNDBUF, 256 * 1024)
    .handler(clientInitializer);
```

**256 KiB is only an API example**, not a recommended default. Linux may double the buffer size requested by applications via `setsockopt(SO_RCVBUF/SO_SNDBUF)` to account for overhead and apply kernel limits, so values read back via `getsockopt` can differ from those passed to Netty. Do not generalize Linux behavior to all operating systems.

### 3.3. Autotuning and Bandwidth-Delay Product

TCP needs enough buffer space for in-flight data to utilize high-RTT links. You can roughly estimate this using the **Bandwidth-Delay Product (BDP)**:

```text
BDP (bytes) = bandwidth (bits/sec) / 8 * RTT (sec)

Example: 200 Mbit/s * 0.04 sec / 8
       = 1,000,000 bytes ~ 0.95 MiB
```

BDP is not a mandate to force `SO_RCVBUF` to 1 MB: TCP window scaling, buffer autotuning, congestion control, packet loss, and traffic direction all affect throughput.

Related Linux sysctls: `net.ipv4.tcp_rmem`, `net.ipv4.tcp_wmem`, `net.ipv4.tcp_moderate_rcvbuf`, `net.core.rmem_max`, `net.core.wmem_max`, and `net.ipv4.tcp_window_scaling`. The min/default/max triplets in `tcp_rmem` and `tcp_wmem` govern TCP buffer behavior; `rmem_max/wmem_max` cap application-requested buffer sizes. Do not treat them as a single identical ceiling.

In particular, manually setting `SO_RCVBUF` on Linux can disable receive autotuning for that socket. Test under real workloads and RTT rather than pinning buffers when the OS autotunes well.

### 3.4. Memory Cost Multiplied by Socket Count

Suppose there are 20,000 connections and each socket uses 256 KiB receive buffer plus 256 KiB send buffer:

```text
20,000 * (256 KiB + 256 KiB)
= 10,240,000 KiB ~ 9.77 GiB
```

This is an **estimate if all sockets actually consume the full assumed allocation**, not RAM the kernel always commits immediately upon connect. You must also add TCP metadata, Netty direct memory, heap, TLS, write queues, and business data. A setting that works fine at 100 connections can cause severe RAM pressure at 100,000 connections.

## 4. Backpressure Differs from Socket Send Buffers

Calling `Channel.writeAndFlush()` does not mean data has reached the client. When a peer reads slowly, bytes can accumulate in Netty's write queue and then wait in kernel TCP. `Channel.isWritable()` and `WriteBufferWaterMark` help applications detect when **Netty-side pending writes** cross the high watermark or drop below the low watermark.

```java
server.childOption(
    ChannelOption.WRITE_BUFFER_WATER_MARK,
    new WriteBufferWaterMark(64 * 1024, 256 * 1024)
);
```

A simple echo handler can pause automatic reading when outbound becomes unwritable:

```java
new SimpleChannelInboundHandler<ByteBuf>() {
    @Override
    protected void channelRead0(ChannelHandlerContext ctx, ByteBuf msg) {
        // SimpleChannelInboundHandler auto-releases msg after callback.
        // retainedDuplicate keeps a valid reference for the async write.
        ctx.writeAndFlush(msg.retainedDuplicate());
    }

    @Override
    public void channelWritabilityChanged(ChannelHandlerContext ctx) {
        ctx.channel().config().setAutoRead(ctx.channel().isWritable());
        ctx.fireChannelWritabilityChanged();
    }

    @Override
    public void exceptionCaught(ChannelHandlerContext ctx, Throwable cause) {
        ctx.close();
    }
}
```

This is a **minimal backpressure example**, not a replacement for business queue management. `AUTO_READ=false` does not discard data already read or messages still processing; real systems must design read pause/resume around the workload and ensure the `EventLoop` is never blocked. Merely raising `WRITE_BUFFER_WATER_MARK` can increase memory pressure without creating any extra TCP bandwidth.

## 5. Netty 4.x Example: Server with Backlog and Watermarks

This example illustrates TCP server lifecycle and configuration, not an optimal setup for every system. Assume the application declares Netty 4.x dependencies and wants a simple echo server on port 8080.

```java
import io.netty.bootstrap.ServerBootstrap;
import io.netty.buffer.ByteBuf;
import io.netty.channel.Channel;
import io.netty.channel.ChannelFuture;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInitializer;
import io.netty.channel.ChannelOption;
import io.netty.channel.EventLoopGroup;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.channel.WriteBufferWaterMark;
import io.netty.channel.nio.NioEventLoopGroup;
import io.netty.channel.socket.SocketChannel;
import io.netty.channel.socket.nio.NioServerSocketChannel;

public final class SocketTuningServer {
    public static void main(String[] args) throws InterruptedException {
        EventLoopGroup boss = new NioEventLoopGroup(1);
        EventLoopGroup workers = new NioEventLoopGroup();

        try {
            ServerBootstrap server = new ServerBootstrap();
            server.group(boss, workers)
                .channel(NioServerSocketChannel.class)
                .option(ChannelOption.SO_BACKLOG, 1024)
                .childOption(ChannelOption.TCP_NODELAY, true)
                .childOption(ChannelOption.SO_KEEPALIVE, true)
                // RCVBUF/SNDBUF values are examples: measure before pinning.
                .childOption(ChannelOption.SO_RCVBUF, 256 * 1024)
                .childOption(ChannelOption.SO_SNDBUF, 256 * 1024)
                .childOption(
                    ChannelOption.WRITE_BUFFER_WATER_MARK,
                    new WriteBufferWaterMark(64 * 1024, 256 * 1024))
                .childHandler(new ChannelInitializer<SocketChannel>() {
                    @Override
                    protected void initChannel(SocketChannel ch) {
                        ch.pipeline().addLast(
                            new SimpleChannelInboundHandler<ByteBuf>() {
                                @Override
                                protected void channelRead0(
                                        ChannelHandlerContext ctx,
                                        ByteBuf msg) {
                                    ctx.writeAndFlush(msg.retainedDuplicate());
                                }

                                @Override
                                public void channelWritabilityChanged(
                                        ChannelHandlerContext ctx) {
                                    ctx.channel().config().setAutoRead(
                                        ctx.channel().isWritable());
                                    ctx.fireChannelWritabilityChanged();
                                }

                                @Override
                                public void exceptionCaught(
                                        ChannelHandlerContext ctx,
                                        Throwable cause) {
                                    // Production needs proper metrics/logging.
                                    ctx.close();
                                }
                            });
                    }
                });

            ChannelFuture bindFuture = server.bind(8080).sync();
            Channel listeningChannel = bindFuture.channel();
            listeningChannel.closeFuture().sync();
        } finally {
            boss.shutdownGracefully().sync();
            workers.shutdownGracefully().sync();
        }
    }
}
```

In the example:

- `SO_BACKLOG` is an option on the parent listening socket; TCP buffers and watermarks apply **specifically to child channels**.
- `NioEventLoopGroup(1)` dedicates one event loop to the boss; the worker group serves child channels. Do not put blocking tasks on the `EventLoop`.
- `SO_KEEPALIVE` enables OS-policy TCP keepalive and **does not replace** heartbeats or `IdleStateHandler` for application timeouts.
- `SimpleChannelInboundHandler` auto-releases the incoming `ByteBuf`; `retainedDuplicate()` keeps a valid reference for the async send. If the application stores messages in its own queue, it must release references upon send completion or cancellation.
- `channelWritabilityChanged` reflects Netty's watermark mechanism; real applications must manage producers, queues, and read resumption after state transitions.
- When handlers perform time-consuming business logic, offload blocking work to an appropriate executor rather than stalling the `EventLoop`.

## 6. Operating System and Process Limits

### 6.1. File Descriptors (FD)

On Linux, each open TCP socket typically requires a file descriptor. Processes also use FDs for logs, pipes, epoll, and other resources. When hitting the FD limit, `accept()` can fail with `EMFILE` or related resource errors even with a large configured backlog.

| Name | Scope | Meaning |
|---|---|---|
| `RLIMIT_NOFILE` soft/hard | Process | Process-level FD count limit |
| `ulimit -n` | Current shell and inherited processes | Not necessarily equal to the running service's limit |
| `LimitNOFILE` | systemd service | FD limit granted to the service by systemd |
| `fs.file-max` | Linux system-wide | System-wide kernel file handle ceiling |
| `fs.nr_open` | Linux | Ceiling that can be set for `RLIMIT_NOFILE` |
| Container/cgroup memory limit | Process/cgroup | OOM risk when socket memory and direct memory grow |

Inspect the **actual process**, not just an SSH terminal (substitute PID and service name for your environment):

```bash
ulimit -n
cat /proc/12345/limits
ls /proc/12345/fd | wc -l
systemctl show my-netty.service -p LimitNOFILE
sysctl fs.file-max fs.nr_open
```

If logs report `Too many open files`, measure FD usage and check connection lifecycles and potential resource leaks. Only then raise limits appropriately for available RAM, CPU, and expected sockets. Raising limits will not fix connections that are never closed properly.

### 6.2. Linux TCP Queue Limits

Parameters to cross-check:

```bash
sysctl net.core.somaxconn
sysctl net.ipv4.tcp_max_syn_backlog
sysctl net.ipv4.tcp_syncookies
```

- `somaxconn` caps listening socket backlog.
- `tcp_max_syn_backlog` influences the capacity of incomplete TCP handshake requests remembered by the kernel.
- `tcp_syncookies` defends against SYN queue pressure; it does not replace service capacity or handle abnormal traffic on its own.

For a `LISTEN` socket on Linux, `ss -lnt` generally shows `Recv-Q` as established connections awaiting `accept`, and `Send-Q` as the effective accept backlog limit reflected by the kernel:

```bash
ss -lnt '( sport = :8080 )'
```

Example **hypothetical** output:

```text
State  Recv-Q  Send-Q  Local Address:Port
LISTEN 390     512     0.0.0.0:8080
```

If `Recv-Q` persistently hovers near `Send-Q` and client connects are slow, check accept rate, boss `EventLoop`, FDs, and kernel counters. A normal snapshot does not rule out brief queue saturation during bursts between samples.

```bash
nstat -az | grep -E 'ListenOverflows|ListenDrops|SyncookiesSent'
ss -s
```

`nstat` is typically part of iproute2. Look at **counter deltas over the measurement interval**, not just cumulative totals. Counter names and interpretation depend on the kernel; correlate with client or load balancer errors.

### 6.3. TCP Buffers and Kernel Limits

Linux parameters to inspect before intervening:

```bash
sysctl net.ipv4.tcp_rmem
sysctl net.ipv4.tcp_wmem
sysctl net.ipv4.tcp_moderate_rcvbuf
sysctl net.core.rmem_max
sysctl net.core.wmem_max
sysctl net.ipv4.tcp_window_scaling
```

Actual buffer sizes depend on autotuning, application `setsockopt` calls, and TCP state. You can use `ss -ti` to view detailed TCP info when supported by the kernel. For high throughput / high RTT, compare throughput and memory between defaults and test values; do not blame every slowdown on small buffers.

### 6.4. Ephemeral Ports and Outbound Connections

A Netty client opening many connections to the same backend can exhaust resources on the **connecting host**: FDs, ephemeral source ports, memory, or NAT mappings. Linux exposes:

```bash
sysctl net.ipv4.ip_local_port_range
ss -tan state established
ss -tan state time-wait
```

Source port capacity also depends on the 4-tuple of source/destination IP and port, protocol, and port allocation rules. `TIME_WAIT` entries can persist after the application closes sockets; high `TIME_WAIT` counts do not equal open Java FDs.

If errors occur under rapid reconnect/retry loops, prioritize connection pooling, reasonable persistent connections, exponential backoff, and concurrent connect limits. Inspect client, NAT, and load balancer before concluding the backend cannot handle load.

### 6.5. CPU, Memory, Kernel, and Containers

Sufficient FDs and backlog can still accompany poor performance if boss/worker `EventLoop`s are busy with blocking work, CPU is throttled, GC pauses are long, or network packet drops rise. Total memory can include kernel socket buffers, direct `ByteBuf`s, heap, TLS, and outbound queues.

In container environments, process limits, cgroups, and network namespaces may differ from host assumptions. Verify the **actual limits of the process running Netty**, not just intended config files.

## 7. Symptom-Based Diagnostics

| Symptom | Hypothesis to Test | Verification Data |
|---|---|---|
| Client timeouts during connect bursts while existing connections work fine | Small accept queue or slow accept rate | `ss -lnt`, `ListenOverflows`, `ListenDrops`, accepted/s, boss latency |
| `accept()` fails with `EMFILE` | Process FD exhaustion | `/proc/PID/limits`, FD usage, channel lifecycle |
| Low throughput on high-RTT link despite low CPU | TCP window/buffer constraint | BDP, `ss -ti`, autotuning, packet loss, RTT |
| `isWritable()` often false, direct memory growing | Too many pending outbound bytes | Watermarks, producer rate, queues, `ByteBuf` leaks |
| Accepted/s drops, boss CPU saturated | Blocked/heavy `EventLoop` | CPU profile, blocking handlers, task queues |
| Outbound connect errors on rapid reconnects | Exhausted FDs/source ports, NAT/backend failure | Connect exceptions, ephemeral ports, `TIME_WAIT` |
| TCP connect succeeds but requests fail | TLS or application pipeline failure | Handshake metrics, handler latency, logs/traces |

Do not use accepted client counts to infer exact SYN drops occurring before Netty receives a `Channel`. Likewise, do not treat `Bootstrap.connect()` succeeding as proof that TLS or business logic succeeded.

## 8. Before-and-After Performance Measurement Process

### 8.1. Recommended Metric Set

For a Netty server handling many connections, track simultaneously:

- **Connections:** active child `Channel`s, accepted/s, closed/s, client-observed TCP connect failures.
- **Kernel TCP:** `Recv-Q/Send-Q` on LISTEN sockets, `ListenOverflows`, `ListenDrops`, retransmissions, and SYN cookies if enabled.
- **Memory:** RSS, heap, direct memory, pending outbound bytes, and socket memory where tools support it.
- **Resources:** current/max FDs, CPU, container throttling, GC pauses, and ephemeral ports on the load generator.
- **Experience:** p50/p95/p99 connect latency, TLS handshake latency, request latency, throughput, and error rate.

Child channel count can be high while the accept queue is 0 if the server accepts fast enough. Conversely, even with few active connections, a new burst can fill the queue. Observe **point-in-time state** and **rates of change** together.

### 8.2. Controlled Experimentation

1. **Capture baseline:** record `SO_BACKLOG`, `somaxconn`, FD limit, kernel buffer defaults, p99 connect latency, throughput, and memory.
2. **Generate stepped bursts:** run the client load generator on a separate host, stepping up concurrent connections to avoid confusing generator limits with server errors.
3. **Monitor queues:** record `ss -lnt`, `ListenOverflows/ListenDrops` deltas, boss CPU, accepted/s, and FD counts.
4. **Vary one parameter:** e.g., raise backlog from 256 to 1024 while confirming `somaxconn` is at least as high as the test value.
5. **Repeat the same workload:** compare error rates and connect latency percentiles; monitor memory and CPU over longer runs.
6. **Measure buffers separately:** under specific traffic, RTT, and concurrency, compare autotuning against experimental `SO_RCVBUF/SO_SNDBUF` settings.
7. **Test near resource limits:** find boundaries near FD/RAM/source-port limits on both client and server in an isolated test environment.

Running all clients on the same host can exhaust source ports or FDs on the **load generator** before the Netty server hits its limit. Collect error metrics on both sides to avoid misdiagnosis.

### 8.3. Example Data Analysis

Suppose a test of 800 new connections per second over 20 seconds yields two configurations:

| Observation | Configuration A | Configuration B |
|---|---:|---:|
| `SO_BACKLOG` in Netty | 128 | 1024 |
| Linux `somaxconn` | 4096 | 4096 |
| Client-side connect failures | 90 | 5 |
| `ListenOverflows` increase | 70 | 0 |
| p99 connect latency | 900 ms | 140 ms |
| Server FD peak | 6,200 | 6,300 |

These are **illustrative hypothetical figures**, not real benchmark results. They indicate Configuration B absorbed the burst better, yet do not prove every service should use 1024. Steady-state throughput, CPU, and memory still require verification.

If `somaxconn=128`, raising `SO_BACKLOG` from 128 to 1024 may not increase queue capacity because the kernel cap is lower. If failures stem from FD exhaustion, tuning both backlog and `somaxconn` fails to fix the root cause.

## 9. Common Mistakes

1. **Treating backlog as max concurrent connections:** backlog is only the queue waiting for `accept`.
2. **Setting `SO_BACKLOG` with `childOption`:** child sockets have no accept queue.
3. **Raising backlog while ignoring `somaxconn`:** the kernel may clamp the requested value.
4. **Enlarging queues when the boss EventLoop is blocked:** queues still fill if accept throughput is poor.
5. **Forcing huge socket buffers on every connection:** total socket memory becomes problematic as clients scale.
6. **Confusing `SO_SNDBUF` with Netty outbound watermarks:** the two buffers belong to different layers.
7. **Raising watermarks without backpressure:** lets the app accumulate more bytes without sending faster.
8. **Equating TCP keepalive with application timeouts:** triggers and goals are different.
9. **Assuming terminal `ulimit -n` equals service limits:** systemd/containers can enforce different values.
10. **Blaming every connect failure on the server:** clients, NATs, ephemeral ports, firewalls, and load balancers can also bottleneck.
11. **Using accepted counts to estimate exact SYN failures:** the kernel can drop SYNs before Netty ever sees them.
12. **Ignoring `ByteBuf` management:** larger buffers cannot rescue memory leaks from broken reference counting.

## 10. Practice Exercises and Self-Check Questions

**Exercise 1 — Find the backlog limit.** Netty requests `SO_BACKLOG=2048`, Linux has `somaxconn=256`, and clients report timeouts when opening 1,000 connections simultaneously. Estimate the effective backlog limit, propose three signals to verify accept queue saturation, and explain why raising backlog alone may not solve the problem.

**Exercise 2 — Compute a memory budget.** A system has 40,000 sockets. A team wants to set both `SO_RCVBUF` and `SO_SNDBUF` to 512 KiB. What is the combined buffer size if every socket actually consumes the full assumed amount? Explain why this figure does not reflect immediate RAM allocation and name at least three additional memory categories to track.

**Exercise 3 — Read the symptoms.** Accepted/s drops, `ListenOverflows` rises, FDs are only at 20% of the limit, yet boss CPU hits 100%. What do you inspect first? Would tuning `SO_SNDBUF` directly solve the full accept queue?

**Exercise 4 — Two buffer layers.** A Netty handler generates output faster than clients read. Distinguish `Channel.isWritable()`, `WRITE_BUFFER_WATER_MARK`, `SO_SNDBUF`, and why pipeline backpressure is needed.

Quick questions:

- Does `SO_BACKLOG` belong in `ServerBootstrap.option` or `childOption`?
- What do `Recv-Q` and `Send-Q` on a Linux LISTEN socket usually indicate?
- Why can TCP autotuning outperform fixed buffer values?
- How can a backlog of 512 still serve tens of thousands of accepted connections?
- Why can the load generator skew server benchmark conclusions?

## 11. Key Takeaways

`SO_BACKLOG` controls the queue of **connections that completed the TCP handshake but have not yet been accepted**, capped by `somaxconn` on Linux. `SO_RCVBUF` and `SO_SNDBUF` are kernel TCP buffers, independent of `ByteBuf` and Netty write watermarks. FD limits, memory, CPU, ephemeral ports, NAT, and load balancers can become bottlenecks before the processing pipeline is even stressed.

Netty tuning requires **measuring at the right layer**, from SYN/accept queues through child channels, `EventLoop`s, TCP buffers, and backpressure. Adjust parameters only after capturing a baseline, confirming effective limits, and comparing on identical workloads.
