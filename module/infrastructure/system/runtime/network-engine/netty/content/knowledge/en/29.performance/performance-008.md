# Connection Count, File Descriptor Limits, and Ephemeral Ports in Netty

## 1. Learning Objectives

After this lesson, you can:

- Explain why the number of TCP connections a Netty application can handle depends on multiple resources, even though Netty uses asynchronous I/O and relatively few EventLoops.
- Distinguish **file descriptor (FD)** limits, **ephemeral port** limits, connection queues, and per-connection memory.
- Estimate a preliminary connection budget for TCP servers and TCP clients; recognize when source ports can become the bottleneck.
- Inspect signs of FD exhaustion, ephemeral port exhaustion, `TIME_WAIT` buildup, or `CLOSE_WAIT` accumulation on Linux; select fixes matching the root cause.
- Implement simple connection tracking and limiting in a Netty pipeline, and run capacity tests before deployment.

**Scope:** This lesson focuses on Netty TCP clients/servers using `NioEventLoopGroup` and `Channel`. The inspection commands and most OS examples below apply to **Linux**; limits, parameter names, and port allocation behavior may differ on Windows, macOS, and across Linux versions.

## 2. What Resources Does a Netty Connection Consume?

Netty can manage tens of thousands of TCP connections on a handful of EventLoop threads because waiting for socket readiness uses multiplexing (e.g., `epoll` on Linux, `kqueue` on some other OSes, or Java NIO selectors). However, **asynchronous I/O does not make each connection free**.

An accepted TCP connection typically consumes:

| Resource | Impact |
| --- | --- |
| **FD / socket** | Normally each accepted TCP socket uses one FD in the server process. Listening sockets, selectors/epoll, log files, and other resources also use FDs. |
| **Kernel memory** | TCP state, send/receive buffers, and socket structures; size varies by OS, TCP tuning, and actual traffic. |
| **JVM / Netty memory** | `Channel`, `ChannelPipeline`, handlers, attributes, pending tasks, `ByteBuf`, write queues; TLS adds session state and crypto buffers. |
| **CPU / EventLoop** | Read/write handling, decoding, encoding, TLS, callbacks, timeouts, and offloading tasks to other thread pools. |
| **Bandwidth and buffers** | Many slow clients can accumulate data in outbound buffers, causing memory pressure even when total socket count is modest. |

For example, a reverse proxy accepting a client connection and opening an upstream TCP connection can require **two sockets/FDs per forwarded session**, excluding listeners and other FDs. A Netty server processing requests directly on the incoming socket usually needs roughly one socket/FD per open TCP connection.

~~~text
Client A --TCP--> [FD #101, Channel A] --+
Client B --TCP--> [FD #102, Channel B] --+--> Netty EventLoop(s)
Client C --TCP--> [FD #103, Channel C] --+
                     |
                  JVM + kernel socket memory

The server also uses FDs for listeners, log files, selectors/eventfd...
~~~

**Important distinction:** connection count does not equal thread count, request count, or listening port count. One connection can serve many sequential requests (HTTP/1.1 keep-alive) or concurrent streams (HTTP/2); many connections share the same server listening port.

## 3. File Descriptors: Practical Limits for Servers

### 3.1. Soft Limits and Hard Limits

On Linux, an FD is an integer a process uses to reference an open resource: socket, file, pipe, epoll instance, etc. The `RLIMIT_NOFILE` limit has two values:

- **Soft limit:** the active threshold enforced on the process; allocating FDs at or past this threshold can fail.
- **Hard limit:** the ceiling above which an unprivileged process cannot raise its soft limit.

Running `ulimit -n` in a shell only reflects **the current shell and processes inherited from it**. It does not necessarily reflect the limit of a Netty service launched via systemd, a container runtime, or a deployment tool.

~~~bash
# Limits of the current shell session
ulimit -Sn
ulimit -Hn

# Replace <PID> with the running Java PID; commands below use Linux /proc
grep 'Max open files' /proc/<PID>/limits

# Total open FDs in the process at measurement time
ls -1 /proc/<PID>/fd | wc -l

# Usable if prlimit is installed
prlimit --pid <PID> --nofile
~~~

When a process hits its limit, `accept()`, `socket()`, or opening files can fail with `EMFILE` (**Too many open files**). If the whole system exhausts the kernel file table, `ENFILE` can occur. Do not assume every connection error is caused by ephemeral ports.

### 3.2. Estimating an FD Budget

A preliminary formula can be used:

\[
N_{\text{FD}} \approx \left\lfloor \frac{L_{\text{soft}}-F_{\text{base}}-F_{\text{reserve}}}{F_{\text{per-conn}}}\right\rfloor
\]

Where:

- `L_soft`: actual process soft FD limit.
- `F_base`: baseline FDs (listeners, logs, selectors, libraries, internal connections...).
- `F_reserve`: headroom for spikes and incident management.
- `F_per-conn`: average FDs added by **one business connection**; roughly 1 for a simple TCP server, but potentially higher for proxies.

**Illustrative example:** A process has `L_soft = 65,536`, uses 600 baseline FDs, and reserves 6,553 FDs; each connection adds one FD:

\[
N_{\text{FD}} \approx 65,536-600-6,553=58,383
\]

This is **not yet** a safe limit to configure 58,383 connections. You must also factor in memory, CPU, throughput, TLS overhead, and FD usage during overload; memory may hit its ceiling sooner.

### 3.3. Related Limits

| Component | Meaning |
| --- | --- |
| `RLIMIT_NOFILE` | Per-process FD ceiling; usually the first thing to check on `EMFILE`. |
| `fs.file-max` and `/proc/sys/fs/file-nr` | Linux system-wide file handle parameter and allocation stats; useful when suspecting `ENFILE`. |
| `fs.nr_open` | Kernel ceiling for what `RLIMIT_NOFILE` can be set to, not current open connections. |
| systemd `LimitNOFILE=` | FD limit configured for services started by systemd. |
| Container / host limits | Depends on runtime config, privileges, user namespaces, and host resources; inspect the Netty PID directly. |

Raising `LimitNOFILE` or `ulimit` may be necessary, but does not automatically grant more memory or CPU capacity. Whenever you raise one limit, re-measure the entire system.

## 4. Ephemeral Ports: Understanding the Limit Properly

### 4.1. What Is an Ephemeral Source Port?

TCP identifies a connection by a 4-tuple:

~~~text
(source IP, source port, destination IP, destination port)
~~~

When a **TCP client actively connects outbound** without binding a specific local port, the OS typically chooses an **ephemeral port** as the source port. On Linux, you can inspect the configured range:

~~~bash
cat /proc/sys/net/ipv4/ip_local_port_range
cat /proc/sys/net/ipv4/ip_local_reserved_ports
~~~

For example, if the range is `32768 60999`, there are:

\[
60,999-32,768+1=28,232\ \text{port values}
\]

This is the **number of port values in the example range**, not a guarantee of opening exactly 28,232 connections: some ports may be reserved, already in use, or unavailable due to allocation rules and TCP states. Different systems may use different ranges.

### 4.2. Why Can a Server Accept More Than 28,232 Connections?

Suppose a Netty server listens on `0.0.0.0:8080`. Different clients can connect to the same port 8080:

~~~text
192.0.2.10:51001  -> 203.0.113.20:8080
192.0.2.10:51002  -> 203.0.113.20:8080
198.51.100.8:62001 -> 203.0.113.20:8080
~~~

Their 4-tuples differ, so they do not conflict. **The server machine's ephemeral port range does not impose a 28,232-connection ceiling on inbound connections to port 8080.** The server socket has a fixed local port; the 4-tuple distinguishes incoming sessions. Here, FDs, memory, CPU, network config, and other limits are usually the real bottlenecks.

Conversely, **a Netty client or proxy opening many outbound connections to the same destination IP:port from the same source IP** can exhaust available source ports. Using multiple source IPs, multiple destinations, or appropriate port reuse changes the effective limit. Do not treat `ephemeral ports × destinations` as a guaranteed formula, because bind/connect rules, NAT, and kernel policies can constrain reuse.

### 4.3. Impact of TIME_WAIT and NAT

When closing a TCP connection normally, the side performing the **active close** typically enters `TIME_WAIT` to protect subsequent connections from delayed segments of the old one. In an application continuously opening and closing outbound TCP connections to the same destination, 4-tuples lingering in `TIME_WAIT` can throttle new connection creation. Retention duration depends on the TCP stack and settings.

For instance, a client creating 1,000 new connections/sec to the same backend, sending one request and closing each time: if tuples remain unavailable long enough, closed-but-unreusable connections can outnumber `ESTABLISHED` ones, so watching only active connection count misses the issue. **Connection pooling** and longer-lived connections are generally far more effective than constantly opening new sockets.

If thousands of clients traverse a NAT gateway sharing a few public IPs, the NAT table, mapped port range, and gateway timeouts can also exhaust—distinct from the Netty process's FDs. When troubleshooting, identify **which component** is out of resources.

Note: HTTP keep-alive/connection pooling reuses connections at the application layer. `SO_KEEPALIVE` is a kernel TCP keepalive probe to detect broken connections after idle periods; enabling `SO_KEEPALIVE` **does not** create an HTTP connection pool.

## 5. Combining Limits for Capacity Planning

For a TCP server handling requests on inbound connections, a practical estimate is:

\[
N_{\text{server}} \le \min(N_{\text{FD}}, N_{\text{memory}}, N_{\text{CPU}}, N_{\text{application}})
\]

These thresholds **must be verified under real load**; they are not strictly independent. Per-connection memory includes heap, direct memory, kernel buffers, and load-induced queues. Memory already consumed by JVM/kernel cannot be counted twice.

Continuing the example with an FD budget of roughly **58,383**:

- Suppose remaining memory dedicated to connections and variable buffers is **2 GiB**.
- Measured average total memory growth is **48 KiB/connection** at a representative load level.
- Then `N_memory ≈ 2 GiB / 48 KiB ≈ 43,690 connections`.

The tighter limit here is roughly **43k connections due to memory**, even though FDs allow nearly 58k. If TLS, slow clients, or write queues increase memory per connection, the admission cap must be lowered. Conversely, an app holding mostly idle sockets can sustain a vastly different connection count than one exchanging small packets at high frequency.

For a component both receiving TCP and opening outbound TCP:

\[
N_{\text{outbound}} \le \min(N_{\text{FD,out}},N_{\text{memory,out}},N_{\text{CPU,out}},N_{\text{ports/4-tuple}})
\]

When facing port limits, analyze each **(source IP, destination IP, destination port, protocol)** combination separately—tracking live connections, new connections/sec, and post-close states. Never apply a single port formula to inbound connections.

## 6. Measuring and Identifying Bottlenecks on Linux

The commands below aid observation. `ss` shows sockets in the network namespace where it runs; inside containers, the namespace may differ from the host. Some process inspections require sufficient privileges.

~~~bash
# Summary of TCP sockets and states
ss -s

# ESTABLISHED connections with local TCP port 8080 in current namespace
ss -Htan state established '( sport = :8080 )' | wc -l

# Total TCP sockets in TIME_WAIT (not just this application)
ss -Htan state time-wait | wc -l

# TCP sockets in CLOSE_WAIT state
ss -Htan state close-wait | wc -l

# FD limits and current count for a specific process
grep 'Max open files' /proc/<PID>/limits
ls -1 /proc/<PID>/fd | wc -l

# Ephemeral port range on Linux
cat /proc/sys/net/ipv4/ip_local_port_range
~~~

| Symptom | Possibility to Check | Next Verification Step |
| --- | --- | --- |
| `Too many open files` / `EMFILE` on accept, connect, or file open | Process FD hitting soft limit | Compare FD count in `/proc/<PID>/fd` against `Max open files` and track growth over time. |
| `ENFILE` / system-wide file table overflow | Kernel-level FD/file handle capacity | Check `/proc/sys/fs/file-nr`, `fs.file-max`, and host-wide load. |
| `Cannot assign requested address` (`EADDRNOTAVAIL`) on connect | Possible exhaustion of source ports/addresses for that destination | Check local IPs, ephemeral range, 4-tuples, TCP states, NAT, and connection open rate. |
| Many `TIME_WAIT` sockets after short requests | Connection churn, active-close side, tuple reuse pressure | Measure connection-open rate, pooling, destination count, and connect errors; do not call high `TIME_WAIT` an error by itself. |
| `CLOSE_WAIT` climbing steadily without dropping | Peer closed, yet application has not closed the corresponding socket | Inspect channel lifecycle, error handlers, exception paths, and `close()`. |
| FDs remain moderate while latency/heap/direct memory climb | Buffers, TLS, write queues, slow processing on EventLoop | Monitor allocator, pending outbound bytes, GC, CPU, and event-loop lag. |
| Raising `SO_BACKLOG` fails to increase live connections | Confusing accept backlog with connection capacity | Distinguish pending-`accept` queue from accepted connections and other resource limits. |

**Cross-check metrics across layers:** Netty `channelActive/channelInactive`, PID FDs, OS TCP states, connection errors, CPU, heap and direct memory, latency, queues, accept/connect rate, TLS handshake failures, and NAT/proxy stats if present. Application Channel counters only reflect objects passing through that handler; they do not replace OS metrics.

## 7. Netty Example: Counting and Limiting Inbound Channels

The code below uses a **shared handler** across channels with `@Sharable` and atomic counters. Each accepted channel increments `active`; when it closes, it decrements exactly once. If `maxActive` is exceeded, the handler closes the new connection and records the rejection.

This is an illustrative server that reads data and releases `ByteBuf`s; for a real application, replace the final handler with your codec and business logic. This code bounds **admitted channels** in the pipeline, without guaranteeing the OS process never momentarily accepts an FD just before `channelActive` executes.

~~~java
import io.netty.bootstrap.ServerBootstrap;
import io.netty.channel.ChannelHandler;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInboundHandlerAdapter;
import io.netty.channel.ChannelInitializer;
import io.netty.channel.ChannelOption;
import io.netty.channel.nio.NioEventLoopGroup;
import io.netty.channel.socket.SocketChannel;
import io.netty.channel.socket.nio.NioServerSocketChannel;
import io.netty.util.AttributeKey;
import io.netty.util.ReferenceCountUtil;

import java.util.concurrent.atomic.AtomicInteger;
import java.util.concurrent.atomic.AtomicLong;

public final class LimitedNettyServer {
    @ChannelHandler.Sharable
    static final class ConnectionLimitHandler
            extends ChannelInboundHandlerAdapter {
        private static final AttributeKey<Boolean> ADMITTED =
                AttributeKey.valueOf("example.connection.admitted");

        private final int maxActive;
        private final AtomicInteger active = new AtomicInteger();
        private final AtomicLong rejected = new AtomicLong();

        ConnectionLimitHandler(int maxActive) {
            if (maxActive <= 0) {
                throw new IllegalArgumentException("maxActive must be positive");
            }
            this.maxActive = maxActive;
        }

        @Override
        public void channelActive(ChannelHandlerContext ctx) {
            int count = active.incrementAndGet();
            if (count > maxActive) {
                active.decrementAndGet();
                rejected.incrementAndGet();
                ctx.close();
                return;
            }
            ctx.channel().attr(ADMITTED).set(Boolean.TRUE);
            ctx.fireChannelActive();
        }

        @Override
        public void channelInactive(ChannelHandlerContext ctx) {
            Boolean admitted = ctx.channel().attr(ADMITTED).getAndSet(null);
            if (Boolean.TRUE.equals(admitted)) {
                active.decrementAndGet();
            }
            ctx.fireChannelInactive();
        }

        @Override
        public void exceptionCaught(ChannelHandlerContext ctx,
                                    Throwable cause) {
            // Illustration: log properly in production and close channel on error.
            cause.printStackTrace();
            ctx.close();
        }

        int activeConnections() {
            return active.get();
        }

        long rejectedConnections() {
            return rejected.get();
        }
    }

    public static void main(String[] args) throws Exception {
        NioEventLoopGroup boss = new NioEventLoopGroup(1);
        NioEventLoopGroup workers = new NioEventLoopGroup();
        ConnectionLimitHandler limiter = new ConnectionLimitHandler(20_000);

        try {
            new ServerBootstrap()
                .group(boss, workers)
                .channel(NioServerSocketChannel.class)
                .option(ChannelOption.SO_BACKLOG, 1024)
                .childOption(ChannelOption.SO_KEEPALIVE, true)
                .childHandler(new ChannelInitializer<SocketChannel>() {
                    @Override
                    protected void initChannel(SocketChannel ch) {
                        ch.pipeline().addLast("connectionLimit", limiter);
                        ch.pipeline().addLast("discardInbound",
                            new ChannelInboundHandlerAdapter() {
                                @Override
                                public void channelRead(ChannelHandlerContext ctx,
                                                        Object msg) {
                                    ReferenceCountUtil.release(msg);
                                }
                            });
                    }
                })
                .bind(8080).sync()
                .channel().closeFuture().sync();
        } finally {
            boss.shutdownGracefully().sync();
            workers.shutdownGracefully().sync();
        }
    }
}
~~~

**Explanation of design choices in the code:**

1. `AtomicInteger` ensures different EventLoops increment/decrement the counter consistently. Every pipeline holds the same `limiter` instance, so the handler must be safe across channels.
2. `ADMITTED` marks channels counted in `active`. Rejected channels may still fire `channelInactive`, ensuring they are not decremented a second time.
3. `ctx.close()` causes Netty to close the socket asynchronously. A connection limit is an application-level guard, not a substitute for OS FD budgets; concurrent incoming connections can still briefly consume FDs before closing.
4. `SO_BACKLOG` hints the size of the **pending-accept** queue, constrained by OS limits (e.g., `somaxconn` on Linux). It does not cap active connections.
5. `SO_KEEPALIVE` enables TCP keepalive; applications still need their own idle/timeout policies and write queue controls. The trailing handler merely demonstrates releasing received data references; real protocols must process or forward messages per reference counting rules.
6. Use `activeConnections()` and `rejectedConnections()` to export metrics (e.g., via your metrics system); do not run blocking logging per event on the EventLoop. With TLS, account for handshake costs, place admission control early in the pipeline, and measure rejections across layers.

To remain resilient under connection floods, a production server also needs idle connection eviction (`IdleStateHandler`), frame/request size limits, processing timeouts, backpressure, and graceful shutdown. For Netty clients, use bounded connection pools per backend rather than creating a new TCP connection per request.

## 8. Choosing Remedies by Root Cause

| Confirmed Problem | Remediation Direction |
| --- | --- |
| Hitting `RLIMIT_NOFILE` | Evaluate raising limits at the right service/container and host levels, fix FD leaks, close channels/resources cleanly, keep spike headroom. |
| Ephemeral port exhaustion on client/proxy outbound connects | Prioritize connection reuse, cut connection churn, cap concurrency, distribute across backends/source IPs if architecture permits; verify port ranges and NAT under real conditions. |
| Rising `TIME_WAIT` | Identify who initiates active close, measure connection-open rate and actual impact; use keep-alive/pooling instead of blindly tweaking TCP timers. |
| Rising `CLOSE_WAIT` | Fix paths that fail to close `Channel`s after peer closure or task errors; audit exception propagation and resource ownership. |
| Out of memory with many connections | Measure heap, direct memory, and kernel socket memory; cap pending outbound bytes, apply backpressure, prune idle connections, control TLS buffers and async tasks. |
| CPU / EventLoop overload | Eliminate blocking operations in handlers, profile execution, offload heavy work to suitable executors; test more EventLoop workers if measurements warrant. |
| Accept queue overload | Inspect accept rate, `SO_BACKLOG`, `somaxconn`, SYN queue, and server capacity for incoming connections; distinguish from active connection count. |

**Do not** blindly enable `SO_REUSEADDR`/`SO_REUSEPORT` or tweak `net.ipv4.tcp_tw_reuse` expecting to erase source-port limits. These options have specific purposes, preconditions, and OS/kernel-version differences; test and understand exact behavior before modifying them. `SO_REUSEPORT` primarily allows multiple sockets to bind the same listening address on supported OSes; it does not create extra ephemeral ports for outbound TCP.

## 9. Capacity Testing Process

A meaningful capacity test should follow this sequence:

1. **Define traffic characteristics:** inbound/outbound connection counts, source and destination IPs, requests/sec, payload sizes, TLS vs. plaintext, connection lifetimes, and slow-client ratio.
2. **Capture baseline:** PID `RLIMIT_NOFILE`, FDs in use, ephemeral port ranges and relevant NATs; heap, direct memory, RSS, CPU, active `Channel`s, p95/p99 latency, and rejection/error rates.
3. **Ramp load in a controlled manner:** separate many-idle-socket tests from high-throughput tests. Monitor the load generator too—it can exhaust FDs or ephemeral ports before the server does.
4. **Probe threshold behavior:** push connections past the admission limit; verify the server keeps serving admitted connections, rejects new channels cleanly, counters never go negative, and FDs return near baseline after load drops.
5. **Run soak and recovery checks:** watch for leaks, `CLOSE_WAIT`, `TIME_WAIT`, pending outbound bytes, direct memory, and behavior under abrupt peer disconnects or slow backends.
6. **Set operational thresholds:** pick connection limits and alert thresholds based on where SLAs begin degrading with safety margin, rather than the theoretical FD ceiling.

A minimum result table should record: concurrent connections, opens/closes per second, FD count, RSS/heap/direct memory, CPU, p99 latency, error/reject rate, recovery time, and OS/Netty versions. Only compare tests run under equivalent load and environment conditions.

## 10. Applied Exercises

**Scenario A — TCP server:** A Netty server has a soft limit of 32,768 FDs, uses 500 baseline FDs, reserves 2,000 FDs, and each new client takes one FD. Approximate budget:

\[
32,768 - 500 - 2,000 = 30,268\ \text{connections}
\]

If memory or CPU can sustain only 18,000 connections at the target SLO, set the admission cap below 18,000 with a tested safety margin. Do not conclude the server handles only 28,232 connections because of the earlier ephemeral port example.

**Scenario B — Netty gateway:** A gateway holds 8,000 inbound client connections and opens one dedicated outbound TCP connection per client to the same backend IP:port. Inspect total FDs (which may grow by ~16,000 sockets for these sessions alone), memory, gateway ephemeral source ports, active outbound connections, and `TIME_WAIT`. Then redesign using an upstream pool or multiplexing if the protocol allows.

**Self-check:**

1. Why do two clients connecting to `203.0.113.20:8080` not compete for the same server port?
2. If you raise `ulimit -n` yet supported connections still do not increase, which resources do you measure?
3. What is the difference between `EMFILE`, `EADDRNOTAVAIL`, and `CLOSE_WAIT`?
4. Why does increasing `SO_BACKLOG` not solve FD exhaustion?
5. If the load generator exhausts ephemeral ports, how do you distinguish that from a Netty server failure?

**Answer hints:** (1) Their 4-tuples differ. (2) Kernel/JVM memory, CPU/EventLoop, buffers, TLS, latency, NAT, accept rate, and application limits. (3) Process FD exhaustion; failure to assign source address/port on connect; local socket awaiting close after peer closed. (4) Backlog holds connections awaiting `accept`, and does not increase FD limits. (5) Cross-check generator-side errors, port range, and `TIME_WAIT` against actual FDs/Channels/latency on the server; test with multiple source IPs or connection reuse.

## 11. Key Takeaways

- **FDs are typically a direct constraint on open TCP sockets in a Netty process.** Always check the running service PID's limits, not just a shell session.
- **Ephemeral ports are primarily an outbound connection resource** using OS-assigned source ports; they are not a shared ceiling for inbound connections to one listening port.
- **`TIME_WAIT`, NAT, and connection churn** can cause client/proxy connect failures before FDs hit their ceiling; use pooling and inspect 4-tuples to isolate the cause.
- **Safe capacity** is governed by the minimum across FD, memory, CPU, business requirements, and network resources; lock limits using load-test measurements and incident headroom.
