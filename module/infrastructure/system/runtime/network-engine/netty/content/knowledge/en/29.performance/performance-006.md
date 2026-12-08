# TCP_NODELAY, SO_KEEPALIVE, and Workload-Driven Socket Options in Netty

## 1. Why Do Socket Configurations Matter for Performance?

When building asynchronous network clients and servers with **Netty**, connection latency and stability depend not only on `EventLoop`s or codecs. The OS also manages TCP send/receive buffers, ACKs, retransmissions, keepalives, and connection queues. Netty provides `ChannelOption` to configure parts of that behavior on a `Channel`.

Two of the most frequently suggested options are:

- `TCP_NODELAY`: decides whether to disable Nagle's algorithm when sending small TCP segments.
- `SO_KEEPALIVE`: enables the OS TCP keepalive mechanism to probe connections that have been silent for a period of time.

There is no single optimal setting for every system. A game server sending frequent small packets differs from a batch data sync service; short-lived HTTP connections differ from MQTT/WebSocket connections lasting hours. Option selection must start from **latency targets, throughput, concurrent connections, and dead-connection detection requirements**.

This lesson belongs to the **Performance** chapter of module `RUNTIME_NETWORK_ENGINE_NETTY`, connecting socket choices with how Netty operates `Channel`, `ChannelPipeline`, `ByteBuf`, backpressure, TLS, and `EventLoop`.

### Learning Outcomes

After this lesson, you can:

1. Explain the exact effect and limits of `TCP_NODELAY`, `SO_KEEPALIVE`, `SO_SNDBUF`, `SO_RCVBUF`, `SO_BACKLOG`, and related options.
2. Apply options on the right target: server listener, accepted channels, and client channels.
3. Distinguish `TCP_NODELAY` from `flush()`, TCP keepalive from application heartbeats, and socket buffers from Netty buffers.
4. Design experiments measuring p95/p99 latency, throughput, and resource usage before changing settings.
5. Avoid misconfigurations that hurt throughput, bloat outbound queues, or mask dead connections.

## 2. Three Layers Affecting the Transmission Path

A simplified write flow can be pictured as follows:

~~~text
Business handler / encoder
          |
    ctx.write(msg)
          v
Netty outbound buffer (awaiting flush / awaiting writable)
          |
    ctx.flush() / writeAndFlush()
          v
OS socket send buffer
          |
       TCP stack <------ ACK, congestion control, retransmission
          |
     Network / TCP peer
~~~

On the receive side:

~~~text
Network / TCP stack -> Socket receive buffer
                           |
                     Netty transport
                           |
                     ChannelPipeline
                           |
                 frame decoder / handler
~~~

Distinguish clearly:

| Layer | Controls | Must Not Be Mistaken For |
| --- | --- | --- |
| Netty `write` / `flush` | When an outbound message is pushed down to the transport | Proof that the TCP peer received and processed it |
| `ChannelOption.TCP_NODELAY` | How TCP handles waiting to coalesce small segments per Nagle | A flush command, or disabling all TCP packet coalescing |
| `ChannelOption.SO_SNDBUF` / `SO_RCVBUF` | Kernel-side socket buffer size | `ByteBuf`s allocated in JVM or Netty's outbound buffer |
| `WriteBufferWaterMark` | Thresholds for `Channel.isWritable()` reflecting pending outbound data | The TCP receive window on the wire |
| `SO_KEEPALIVE` | Kernel TCP probing of idle connections | Application-level heartbeats or request timeouts |

Therefore, even with `TCP_NODELAY=true`, calling `ctx.write(msg)` without `flush()` can still leave data waiting inside Netty. Conversely, calling `writeAndFlush()` does not guarantee each message becomes exactly one TCP packet: TCP still obeys MSS, congestion window, OS scheduling, TLS records, and driver/NIC behavior.

## 3. `TCP_NODELAY`: Reducing Waiting from Nagle's Algorithm

### 3.1. What Problem Does Nagle's Algorithm Solve?

TCP transmits a **byte stream**, not application message boundaries. If every single character or small status update is sent in its own TCP packet, the header-to-useful-bytes ratio rises, increasing network and CPU load.

When Nagle is enabled, TCP may delay sending small segments while prior data remains unACKed, coalescing them into larger segments. The side effect is **unwanted latency** for interactive applications, especially when combined with peer delayed ACKs and frequent small writes.

Meaning of `TCP_NODELAY`:

- `true`: disables Nagle on the TCP socket; eligible small data does not wait to coalesce for Nagle.
- `false`: enables Nagle; may reduce small TCP segments but can increase latency.

**Note:** `TCP_NODELAY=true` does not disable receiver delayed ACKs, does not turn off TCP congestion control, does not guarantee zero latency, and does not replace a sensible application batching/flushing strategy.

### 3.2. When Is It Appropriate?

| Workload | Initial Suggestion | What Must Be Measured |
| --- | --- | --- |
| Interactive RPC, real-time games, device control, small messages | Try `TCP_NODELAY=true` | p95/p99 latency, packets/s, CPU, and retransmissions |
| Bulk file transfers / streaming with good encoder batching | Test both settings | Throughput, bytes/packet, CPU, TCP send queue |
| Frequent small messages that can be batched at application layer | Consider app-level batching then measure `TCP_NODELAY` | `write`/`flush` counts, queue latency, network utilization |
| Mixed short requests and long streams | Split workload cohorts for testing | Tail latency and throughput per cohort |

In many Netty applications, `TCP_NODELAY=true` is a **reasonable starting point** for low-latency requirements. However, do not assume it is universally optimal, and do not rely on assumed defaults across every Netty, JDK, or transport version. **Set the option explicitly or read it back** when consistency matters.

### 3.3. `TCP_NODELAY` Does Not Fix Missing Flushes

Example:

~~~java
// Only queues the message onto the outbound path; not yet flushed.
ctx.write(encodedMessage);

// Flush when the batch is ready.
ctx.flush();

// If it needs to go through the outbound pipeline immediately:
ctx.writeAndFlush(otherMessage);
~~~

A `ctx.writeAndFlush(...)` future completing successfully means Netty/transport finished the write operation per the channel contract; it is **not an application-layer ACK**. Do not use it to confirm that remote business logic executed.

An encoder emitting 10,000 small messages per second and calling `writeAndFlush` on every single one still incurs heavy overhead even with `TCP_NODELAY` enabled. You can form batches with short deadlines compatible with the SLA, use combined `ByteBuf`s, and flush at a sensible cadence; evaluate latency vs. throughput empirically.

## 4. `SO_KEEPALIVE`: Probing Idle TCP Connections

TCP does not automatically report immediately when a peer loses power, the network drops silently, or a NAT/firewall expires state. Without traffic, a server can keep a connection looking "alive" for a long time.

`SO_KEEPALIVE=true` asks the **kernel to enable TCP keepalive** on the connected socket. After an idle interval defined by the TCP stack, the kernel can send keepalive probes and error/close the connection if the peer does not respond per OS policy.

This differs from a requirement like "the server must detect within 30 seconds if a client stops responding":

- Idle wait before probes, probe interval, and retry count depend on the OS, sysctl/socket settings, and transport.
- Defaults on some systems can be **hours**; `SO_KEEPALIVE=true` alone does not enforce a short timeout.
- Probes check the **TCP endpoint**, not whether the remote application processed requests or is healthy.
- An open connection responding to TCP keepalive can still have a wedged business handler or protocol error.
- Even with keepalive, connection closure can still be delayed depending on network and kernel state.

### 4.1. Compared with Application Heartbeats and Timeouts

| Mechanism | What Does It Detect? | Application Example |
| --- | --- | --- |
| `SO_KEEPALIVE` | TCP peer unresponsive to probes after OS idle duration and retries | Reaping long-dead TCP connections |
| `IdleStateHandler` | No read, write, or either for an app-defined interval on the Netty channel | Detecting silent channels and triggering checks |
| Protocol-level Ping/Pong | Peer application can receive and reply to probe messages | WebSocket/MQTT/custom protocols |
| Request deadline / timeout | A business operation fails to finish within its budget | RPC timeouts, policy-based retry/cancel |

`IdleStateHandler` only emits **idle events** based on activity observed in the pipeline. It **does not send heartbeats automatically**, does not prove peer liveness, and does not close connections unless the application handles `IdleStateEvent`. To verify application liveness, send a valid ping and await a pong per the protocol before deciding to close the channel. If the `EventLoop` is blocked, idle checks themselves can be delayed.

### 4.2. When to Enable It?

`SO_KEEPALIVE` fits long-lived TCP connections that may sit idle for minutes or hours and need dead-socket cleanup. For short-lived connections or request-response flows with explicit deadlines, its benefit is usually smaller.

Do not set keepalive intervals overly aggressively on a whim: many concurrent connections generate extra probes; NATs, mobile devices, and unstable networks can cause false positives or battery drain. Cross-check dead-peer detection SLAs, load balancer/NAT idle timeouts, connection counts, and application heartbeat policies.

**Timing tuning options:** `ChannelOption.SO_KEEPALIVE` is a boolean and does not specify idle time, interval, or probe count. On Linux with the native epoll transport, Netty exposes specific options like `EpollChannelOption.TCP_KEEPIDLE`, `TCP_KEEPINTVL`, and `TCP_KEEPCNT`; availability depends on Netty version, kernel, and transport. Do not set them on `NioSocketChannel` expecting them to take effect. In other environments, rely on OS settings or platform APIs and verify actual support.

## 5. Applying Options to the Right Channel Type

Netty has three common configuration points:

~~~text
ServerBootstrap
  .option(...)       -> listening server channel (e.g., NioServerSocketChannel)
  .childOption(...)  -> each accepted SocketChannel
  .childHandler(...) -> pipeline for accepted channels

Bootstrap
  .option(...)       -> outgoing client SocketChannel
  .handler(...)      -> client pipeline
~~~

Option placement table:

| Option | Typical Placement | Primary Effect |
| --- | --- | --- |
| `TCP_NODELAY` | Server `childOption`; client `option` | Enable/disable Nagle on connected TCP sockets |
| `SO_KEEPALIVE` | Server `childOption`; client `option` | Enable TCP keepalive on connected TCP sockets |
| `SO_SNDBUF` | Server `childOption`; client `option` | Kernel socket send buffer size |
| `SO_RCVBUF` | Server `childOption`; client `option` | Kernel socket receive buffer size |
| `SO_BACKLOG` | `ServerBootstrap.option` | Pending-accept connection queue; bounded by OS |
| `SO_REUSEADDR` | Usually server `option` before `bind` (per transport/OS support) | Permits certain address/port reuse patterns on bind |
| `CONNECT_TIMEOUT_MILLIS` | Client `option` | Netty-managed connection establishment timeout |
| `WRITE_BUFFER_WATER_MARK` | Server `childOption`; client `option` | Netty outbound buffer thresholds for writable/unwritable |

Putting `TCP_NODELAY` in `ServerBootstrap.option(...)` targets the listening `NioServerSocketChannel`—the wrong object, since the listener is not a connected TCP data socket. Depending on version, Netty may warn about unsupported options; never treat a configuration call in source code as proof it took effect.

For `SO_RCVBUF`, some OSes have specific inheritance rules between listening sockets and child sockets. When sizing affects TCP window scaling or connection setup, verify effective behavior on the target OS and transport rather than assuming `childOption` covers every case.

## 6. Netty Server Example: Deliberate Configuration

This small TCP echo server demonstrates attaching options; it is a lab-environment demo and omits framing, authentication, rate limiting, and production timeout policies.

~~~java
import io.netty.bootstrap.ServerBootstrap;
import io.netty.buffer.ByteBuf;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInitializer;
import io.netty.channel.ChannelOption;
import io.netty.channel.EventLoopGroup;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.channel.WriteBufferWaterMark;
import io.netty.channel.nio.NioEventLoopGroup;
import io.netty.channel.socket.SocketChannel;
import io.netty.channel.socket.nio.NioServerSocketChannel;

public final class SocketOptionServer {
    public static void main(String[] args) throws InterruptedException {
        EventLoopGroup boss = new NioEventLoopGroup(1);
        EventLoopGroup workers = new NioEventLoopGroup();

        try {
            ServerBootstrap bootstrap = new ServerBootstrap()
                .group(boss, workers)
                .channel(NioServerSocketChannel.class)
                .option(ChannelOption.SO_BACKLOG, 128) // Listener
                .childOption(ChannelOption.TCP_NODELAY, true)
                .childOption(ChannelOption.SO_KEEPALIVE, true)
                .childOption(
                    ChannelOption.WRITE_BUFFER_WATER_MARK,
                    new WriteBufferWaterMark(32 * 1024, 64 * 1024)
                )
                .childHandler(new ChannelInitializer<SocketChannel>() {
                    @Override
                    protected void initChannel(SocketChannel ch) {
                        ch.pipeline().addLast(
                            new SimpleChannelInboundHandler<ByteBuf>() {
                                @Override
                                protected void channelRead0(
                                    ChannelHandlerContext ctx, ByteBuf msg) {
                                    // Handler auto-releases inbound msg;
                                    // retain to transfer ownership to outbound.
                                    ctx.writeAndFlush(msg.retain());
                                }

                                @Override
                                public void exceptionCaught(
                                    ChannelHandlerContext ctx,
                                    Throwable cause) {
                                    ctx.close();
                                }
                            }
                        );
                    }
                });

            bootstrap.bind(9000).sync().channel().closeFuture().sync();
        } finally {
            boss.shutdownGracefully().sync();
            workers.shutdownGracefully().sync();
        }
    }
}
~~~

Key points to understand:

1. `SO_BACKLOG` applies to the server listener before `bind`; effective capacity also depends on OS and kernel backlog limits.
2. `TCP_NODELAY` and `SO_KEEPALIVE` apply to **accepted sockets** via `childOption`.
3. `WriteBufferWaterMark(32 KiB, 64 KiB)` sets low/high thresholds on the **Netty outbound buffer**, not kernel `SO_SNDBUF`. It drives `isWritable()`, without automatically throttling application data generation.
4. `SimpleChannelInboundHandler<ByteBuf>` auto-releases inbound messages after the callback. `msg.retain()` in this echo demo is required so the buffer stays alive during the async outbound write; real apps using different ownership handlers must manage reference counting per their contract.
5. An echo server does not delimit requests/frames because TCP is a byte stream. Real apps should add `LengthFieldBasedFrameDecoder` or an appropriate codec rather than assuming one `channelRead` equals one complete message.
6. Avoid heavy/blocking work inside `EventLoop` callbacks; offload blocking operations to an appropriate executor when business logic requires it.

Brief client example:

~~~java
Bootstrap client = new Bootstrap()
    .group(clientGroup)
    .channel(NioSocketChannel.class)
    .option(ChannelOption.TCP_NODELAY, true)
    .option(ChannelOption.SO_KEEPALIVE, true)
    .option(ChannelOption.CONNECT_TIMEOUT_MILLIS, 5000)
    .handler(clientInitializer);

// Once clientGroup and clientInitializer are created appropriately:
// ChannelFuture connect = client.connect("127.0.0.1", 9000);
~~~

In the client snippet, `CONNECT_TIMEOUT_MILLIS=5000` bounds connection establishment; it is not a response read timeout or an idle detector. The snippet assumes `clientGroup` and `clientInitializer` are already initialized in the application and is not a standalone Java program.

### 6.1. Verifying Applied Options

Once a channel is created, you can read options back from the **actual channel's** config:

~~~java
Boolean noDelay = channel.config().getOption(ChannelOption.TCP_NODELAY);
Boolean keepAlive = channel.config().getOption(ChannelOption.SO_KEEPALIVE);
Integer sendBuffer = channel.config().getOption(ChannelOption.SO_SNDBUF);
~~~

This assumes `channel` is a TCP `SocketChannel`, not a server listener. `getOption` can return `null` for unsupported options; observed buffer values may differ from requested values because the kernel adjusts, caps, or doubles them per platform rules. Cross-check actual results with the OS and runtime, especially across multiple transports.

## 7. `SO_SNDBUF`, `SO_RCVBUF`: Do Not Confuse Buffer Sizes

`SO_SNDBUF` and `SO_RCVBUF` control OS-level socket buffer settings. They can affect throughput and outstanding data volume, but enlarging buffers does not automatically make the network faster.

A rough guide when analyzing links with a bandwidth-delay product (BDP):

`BDP (bytes) = bandwidth (bits/s) × RTT (s) / 8`

For example, a `100 Mbit/s` link with `RTT = 40 ms`:

`100,000,000 × 0.04 / 8 = 500,000 bytes`, roughly `488 KiB` of in-flight data needed to fill the pipe in a simplified model.

BDP is **not** a hard rule forcing `SO_SNDBUF/SO_RCVBUF` to that exact number. Kernel TCP has window scaling, congestion control, autotuning, resource limits, memory overhead, and application behavior. OS-reported values may also differ from configured ones. Inspect effective buffers, throughput, and TCP windows before tuning.

| Symptom | Where to Inspect | What Not to Rush Into |
| --- | --- | --- |
| Poor throughput on high-RTT links | Bandwidth, RTT, congestion window, receive window, socket buffers, app flushes | Immediately setting huge buffers |
| RAM scales up with connection count | Socket count, kernel buffers, Netty outbound queue, pooled `ByteBuf`s | Giving maximum buffers to every socket |
| Writes pile up when peer is slow | `Channel.isWritable()`, pending outbound bytes, app queues, backpressure | Raising `SO_SNDBUF` just to mask congestion |
| Delayed message receipt | Frame decoder, `AUTO_READ`, blocking handlers, EventLoop lag, TCP behavior | Blaming everything on `SO_RCVBUF` |

**Distinguish three concepts:**

- Socket send/receive buffers are kernel TCP resources.
- `ByteBuf`s and allocators (pooled/direct memory) belong to Netty/JVM.
- `ChannelOutboundBuffer` and watermarks reflect data waiting to be written in the Netty pipeline.

They interact, but do not share the same memory pool and cannot substitute for one another.

## 8. Other Useful Options

### 8.1. `SO_BACKLOG`

`SO_BACKLOG` hints the length of the listening socket's pending-accept queue; the kernel may cap or interpret it per its own queuing model. It helps during connection bursts, but cannot compensate for a blocked boss `EventLoop`, file descriptor limits, SYN floods, or insufficient processing capacity.

Observe rejected connections, accept rate, and saturation before raising backlog. Avoid concluding that bigger backlogs are always better, as they can keep connections waiting longer without improving actual processing time.

### 8.2. `SO_REUSEADDR`

`SO_REUSEADDR` can assist rebinding an address/port across certain socket states or during dev/service restarts, though exact semantics differ across Linux, Windows, and transports. Do not rely on it as a guaranteed way for two independent servers to listen on the same address/port. `SO_REUSEPORT` (where supported) is a separate mechanism requiring separate evaluation.

### 8.3. `SO_LINGER` and Closing Connections

`SO_LINGER` governs how the kernel handles unsent data upon closing a socket; some modes can cause `close` to block or send a reset instead of a graceful close, depending on OS and timing. Do not use `SO_LINGER` as a generic "speedup." For a clean shutdown: stop accepting new work, drain pending outbound writes, wait on promises or a bounded deadline, and close channels per protocol.

### 8.4. `AUTO_READ` and `WRITE_BUFFER_WATER_MARK`

These are **Netty** options/settings, not Nagle's algorithm or TCP buffers:

- `AUTO_READ=false` requires the application to issue `ctx.read()`/`channel.read()` explicitly per transport mechanics to receive further read events; usable for backpressure when designed properly.
- `WRITE_BUFFER_WATER_MARK` only drives `isWritable()` from Netty's pending byte count. Above the high watermark, the channel typically becomes unwritable; once below the low watermark, it becomes writable again.

Neither automatically prevents business code from pushing infinite messages into queues. For example, in `channelWritabilityChanged`, a data producer can pause/resume based on `isWritable()` while avoiding creating new messages when upstream remains blocked.

## 9. Common Anti-Patterns

| Mistake | Consequence | Better Practice |
| --- | --- | --- |
| `ServerBootstrap.option(TCP_NODELAY, true)` to configure accepted clients | Wrong channel target, may be ignored | Use `childOption` and read back effective config |
| Enabling `SO_KEEPALIVE` expecting dead-peer detection in 15 seconds | Broken connections can linger far longer | Use protocol ping/pong, deadlines, and OS tuning where appropriate |
| Setting `TCP_NODELAY=true` instead of `flush()` | Bytes still sit in Netty's outbound buffer | Choose `write`/`flush`/`writeAndFlush` explicitly per batch and SLA |
| Calling `writeAndFlush` per byte thinking it optimizes latency | Excessive syscalls, tiny packets, higher CPU | Batch sensibly, measure p99 latency alongside throughput |
| Raising `SO_SNDBUF`/`SO_RCVBUF` on every socket | Kernel memory surges with connection count | Measure workload and total resource budget |
| Measuring only average throughput | Misses tail latency and queuing | Track p50/p95/p99, errors, timeouts, and resource saturation |
| Benchmarking only on localhost | Misses RTT, packet loss, NAT, load balancers, TCP congestion | Test over networks with production-like RTT/jitter/loss |
| Looking only at write `ChannelFuture` results | Unclear whether peer application processed it | Use protocol-level ACKs/responses |

## 10. Real-World Scenarios: Picking Options by Workload

### Scenario A — Game Server Sending Position Updates 20 Times/Second

Messages are typically small; time from input to update is critical. Start by testing `TCP_NODELAY=true`, flushing per tick/suitable batch; measure p99 latency and packets/s on a realistic-RTT network. Enable `SO_KEEPALIVE` only if cleaning up long-idle sockets; to detect disconnected players quickly, use protocol heartbeats/deadlines.

### Scenario B — Large-File / Bulk Upload Service

Messages are large or streaming, where throughput and CPU matter more than a few milliseconds per write. Test chunk sizes, write batching, and flow control first; evaluate `SO_SNDBUF`/`SO_RCVBUF` against RTT, bandwidth, and kernel autotuning. `TCP_NODELAY` can still be tested, but any benefit for large writes must be proven by measurements.

### Scenario C — Long-Lived IoT Connections Sending Rarely

`SO_KEEPALIVE` helps detect TCP sockets whose link dropped silently after OS idle periods. If gateways or load balancers drop idle connections earlier, check intermediary policies and design bounded heartbeats without waking devices too often. `IdleStateHandler` can schedule pings and watch for protocol pongs; not all devices support identical ping mechanisms.

## 11. Benchmarking Process Before Changing Options

A repeatable evaluation process:

1. **Record baseline.** Confirm Netty version, transport (NIO/epoll/kqueue), JDK, kernel, network RTT, TLS on/off, connection count, message sizes, request rate, codecs, flush style, and effective socket settings.
2. **Define SLOs.** E.g., end-to-end p99 latency at target load, error/timeout rate, minimum throughput, and CPU/RAM budgets. Never optimize a single number.
3. **Change one variable at a time.** Run A/B tests for `TCP_NODELAY=true/false` holding all else fixed; then evaluate keepalive/timeouts and socket buffers if warranted.
4. **Generate representative load.** Include multiple connections, small/large messages, bursts, slow clients, and networks with delay/loss. Warm up the JVM; repeat runs and rule out system noise.
5. **Measure across layers.** Track request p50/p95/p99, timeouts, throughput, packets/s, retransmissions, send/receive queues, CPU, GC, direct memory, `EventLoop` lag, `isWritable()`, and pending writes.
6. **Verify results and rollback.** Keep a change only if target metrics improve consistently without major regressions; document scope of validity and monitor post-deploy.

Example test matrix:

| Case | `TCP_NODELAY` | Payload | Simulated RTT | Focus Metrics |
| --- | --- | --- | --- | --- |
| A | false | 64 bytes | 1 ms | Baseline p99, packets/s |
| B | true | 64 bytes | 1 ms | Change in p99 and CPU |
| C | false | 64 bytes | 60 ms | Nagle/delayed ACK interaction |
| D | true | 64 bytes | 60 ms | Latency, packets/s, retransmissions |
| E | true/false | 64 KiB | 60 ms | Throughput, CPU, queues, and TCP window |

Keep flushing logic identical between A and B when isolating Nagle's effect. Test batch/flush changes afterward. For keepalive, run a separate test creating **idle TCP connections**, simulating a silent link drop, and measuring detection time; graceful FIN closes do not test that scenario.

**Supporting tools:** application metrics, Netty `ChannelFuture` and `channelWritabilityChanged`, profiler/JFR, OS counters (e.g., `ss -ti` on Linux), packet captures with synthetic data, and traffic shaping in lab environments. Never infer behavior solely from `WRITE` logs.

## 12. Practice Exercises

### Exercise 1 — Reading Applied Options Correctly

Create a server with `SO_BACKLOG=128`, `TCP_NODELAY=true`, and `SO_KEEPALIVE=true` on accepted channels. In `channelActive` of an accepted channel, call `config().getOption(...)` to verify the two client socket options. Misconfigure `TCP_NODELAY` via `ServerBootstrap.option(...)` in a separate experiment and compare warnings/effective values with the proper approach. Do not assume from configuration statements alone.

### Exercise 2 — Nagle and Flush

Build a client sending 100 synthetic messages, 16–64 bytes each, with deadlines and identical load patterns. Measure p99 end-to-end response time across four combinations: `TCP_NODELAY=false/true` × `writeAndFlush per message`/`small batch + flush`. Repeat across networks with different RTTs. Explain why results may contradict the intuition that "enabling NODELAY is always better."

### Exercise 3 — Keepalive vs. Heartbeat

Create idle connections with `SO_KEEPALIVE=true` and measure detection time when the link is silently dropped (using network simulation). Then add `IdleStateHandler` and protocol ping/pong, measuring detection latency against the SLA. Compare overhead and false-positive rates.

### Exercise 4 — Backpressure and Socket Buffers

Have a client read slowly while the server emits data steadily. Observe `isWritable()` and pending outbound data when varying `SO_SNDBUF`, `WriteBufferWaterMark`, and producer throttling rules. Answer: which option is a kernel buffer, which limits Netty's writable signal, and when must the application actively slow down?

## 13. Pre-Deployment Checklist

- [ ] Are workload, SLOs, and target transport defined?
- [ ] Is `TCP_NODELAY` configured on the **connected socket** in the right place?
- [ ] Do `write`/`flush` have a batching policy aligned with target latency?
- [ ] Is `SO_KEEPALIVE` used only to assist TCP liveness, paired with business heartbeats/deadlines where needed?
- [ ] Have kernel defaults, option support, and effective values been verified?
- [ ] Are `SO_SNDBUF`/`SO_RCVBUF` evaluated alongside RTT, windows, autotuning, and overall RAM?
- [ ] Does `WRITE_BUFFER_WATER_MARK` come with `isWritable()`/backpressure handling?
- [ ] Do tests include realistic traffic, tail latency, packet metrics, and slow-client scenarios?
- [ ] Is there a rollback plan if an option raises timeouts, CPU, or queues?

## 14. Key Takeaways

- `TCP_NODELAY=true` **disables Nagle**: it can improve latency for small messages at the cost of higher packets/s and overhead; it does not replace `flush`.
- `SO_KEEPALIVE=true` enables **OS TCP keepalive**, without guaranteeing fast dead-peer detection or confirming application processing.
- Netty servers use `option` for the listener and `childOption` for accepted sockets; clients use `Bootstrap.option`.
- `SO_SNDBUF`/`SO_RCVBUF` are **kernel** socket buffers; `ByteBuf` and `WRITE_BUFFER_WATER_MARK` live at the Netty/JVM layer.
- Real SLO-driven benchmarks measuring p99, throughput, and resources beat cargo-culted "optimal" configurations.

## References

- Netty 4.1 API: `ChannelOption` — https://netty.io/4.1/api/io/netty/channel/ChannelOption.html
- Netty 4.1 API: `ServerBootstrap` — https://netty.io/4.1/api/io/netty/bootstrap/ServerBootstrap.html
- Netty 4.1 API: `Bootstrap` — https://netty.io/4.1/api/io/netty/bootstrap/Bootstrap.html
- Netty 4.1 API: `WriteBufferWaterMark` — https://netty.io/4.1/api/io/netty/channel/WriteBufferWaterMark.html
- Netty 4.1 API: `IdleStateHandler` — https://netty.io/4.1/api/io/netty/handler/timeout/IdleStateHandler.html
- Linux manual: `tcp(7)` — https://man7.org/linux/man-pages/man7/tcp.7.html
- Linux manual: `socket(7)` — https://man7.org/linux/man-pages/man7/socket.7.html
