# Connect Timeout and Domain, Routing, or Connection Refused Errors

## 1. A Failed TCP Connection Is Not Always a Timeout

A Netty-based TCP client needs to call a remote server API. In production, developers encounter different error reports:

```text
UnknownHostException: api.internal.example
ConnectTimeoutException: connection timed out
ConnectException: Connection refused
NoRouteToHostException: No route to host
SSLHandshakeException: handshake_failure
```

If all of these are logged generically as "server timeout", the system will retry improperly, diagnose slowly, and potentially trigger a **reconnect storm** during an infrastructure incident. In reality:

- **Domain name (DNS) errors:** the client cannot obtain a valid IP address from the hostname, or the resolution process failed.
- **Routing/reachability errors:** no route exists or a network element rejects/cannot forward packets to the destination.
- **Connection refused:** the endpoint or an intermediary responds by actively rejecting the TCP connection; commonly seen when no process is listening on the destination port.
- **Connect timeout:** the connection establishment operation did not finish before its deadline.
- **TLS handshake failure:** TCP may have connected successfully, but the TLS handshake failed.
- **Read/application timeout:** the connection—and possibly TLS—succeeded, but the application did not receive a response in time.

These are errors occurring at **different stages**. Choose handling strategies based on the stage and actual evidence, not merely the word "timeout".

The lesson **"Connect Timeout and Domain, Routing, or Connection Refused Errors"** belongs to the **TCP client** chapter in module `RUNTIME_NETWORK_ENGINE_NETTY`. The module focuses on building asynchronous network clients/servers with Netty; understanding EventLoop, Channel, pipeline handlers, codecs, and TCP/UDP transports; managing ByteBuf, reference counting, backpressure, and TLS; testing with EmbeddedChannel; and avoiding blocking the event loop.

**Lesson objectives:** distinguish causes of connection failures, configure appropriately scoped timeouts, observe `ChannelFuture`, design controlled retry policies, clean up resources cleanly, and write tests independent of the public Internet.

## 2. Timeline: DNS Differs from Connect, Connect Differs from TLS

To pinpoint the right failure, visualize each stage of a hostname-based connection:

```mermaid
flowchart TD
    A["Client starts attempt"]
    B["Prepare remote address<br/>DNS resolution if needed"]
    C["Create / register Channel on EventLoop"]
    D["TCP connect<br/>SYN and await establishment"]
    E["ConnectFuture success<br/>TCP connected"]
    F["TLS handshake if TLS enabled"]
    G["Protocol authentication / negotiation"]
    H["Send request and await response"]
    I["Business operation completes"]
    A --> B --> C --> D --> E --> F --> G --> H --> I
```

This diagram is a **logical model**; exact ordering of Channel creation/registration and resolution start may vary across Netty APIs, resolvers, and versions. What matters is not lumping DNS, TCP, TLS, authentication, and responses into one ill-defined timeout.

| Stage | Success Signal | Typical Errors |
| --- | --- | --- |
| DNS | Usable IP address obtained | `UnknownHostException`, resolver errors, DNS query timeout |
| TCP connect | Connection established, connect future succeeds | `ConnectTimeoutException`, `ConnectException`, `NoRouteToHostException` |
| TLS | `SslHandler.handshakeFuture()` succeeds | `SSLHandshakeException`, certificate/hostname mismatch, handshake timeout |
| Protocol authentication | Server confirms session or permissions | Invalid token, unsupported version, access denied |
| Request/response | Complete response with matching ID received | Read timeout, application deadline, server error |

A client can pass DNS and TCP and then fail during TLS. Calling that a "TCP connect timeout" leads to the wrong remediation.

### 2.1. TCP Connect Success Does Not Mean the Service Is Ready

`Bootstrap.connect(...).isSuccess()` indicates that the TCP connection has been established according to Netty. It **does not guarantee**:

- The TLS certificate is accepted.
- The server accepts the application protocol.
- Credentials/tokens are authenticated.
- A test request will succeed.
- The server's database or downstream dependencies are healthy.

To report "client ready", define readiness at the application level—which may require completing TLS, authentication, and protocol negotiation.

## 3. DNS: Hostname Is Input, IP Is What Routes

A hostname can map to multiple IPv4/IPv6 addresses. Before connecting by IP, the client needs the target address or must go through an appropriate proxy mechanism.

Example:

```text
api.service.example
    ├── A      → 192.0.2.10
    └── AAAA   → 2001:db8::10

Client resolver → choose address → TCP connect(address, port)
```

Addresses from RFC documentation ranges in examples are illustrative only; they are not Internet endpoints for testing real timeouts.

### 3.1. Many Forms of Domain Errors

- Misspelled or non-existent hostname.
- DNS server unresponsive or queries blocked by firewall.
- DNS record not yet published or propagated.
- Search domains altering resolution unexpectedly.
- Resolver returning NXDOMAIN/SERVFAIL or unusable answers.
- Only IPv6 returned when the client environment lacks working IPv6, or vice versa.
- Caching TTL/negative caching holding stale results for a period.
- Internal DNS unreachable inside containers/VPNs.

`UnknownHostException` generally indicates hostname resolution produced no usable result according to the resolver. However, DNS failures can appear anywhere in a Future's **cause chain** or as resolver-specific exceptions/timeouts. Do not rely solely on a single exception class to categorize all DNS errors.

### 3.2. Resolution Can Occur in Multiple Places

In Netty, how a hostname is resolved depends on:

- How you construct `InetSocketAddress`: resolved vs. unresolved.
- `Bootstrap.resolver(...)` and the type of `AddressResolverGroup`.
- Netty version and which `connect` API overload is called.
- Runtime/JDK, OS, and application-chosen resolver.

Creating an unresolved address:

```java
import java.net.InetSocketAddress;

InetSocketAddress remote =
    InetSocketAddress.createUnresolved("api.service.example", 443);
```

`createUnresolved` does not execute a DNS lookup upon object creation. When this address is used to connect via Bootstrap, the configured resolver must resolve it before TCP can be established. Do not assume every `Bootstrap.connect(host, port)` call is resolved by the JDK or Netty in one fixed manner.

### 3.3. Distinguishing DNS Failure from TCP Failure

If the domain name cannot be resolved, connecting to a target IP has not begun under a direct connection model. A DNS error is **not** proof that the server port is closed.

Once an IP is obtained and TCP connect is refused, do not blame DNS just because the attempt began with a hostname.

Good debugging practice logs the **original hostname**, **actual chosen IP** if known, **port**, **address family**, resolver used, and the failure stage. Do not write tokens or sensitive internal addresses into unprotected logs.

## 4. DNS Timeout Differs from CONNECT_TIMEOUT_MILLIS

Netty provides the option:

```java
bootstrap.option(ChannelOption.CONNECT_TIMEOUT_MILLIS, 3_000);
```

This option governs the **time limit for the TCP connect operation** on the channel, not a guarantee that "hostname lookup + TLS + authentication + response will finish within 3 seconds".

Slow DNS can occur before Netty begins TCP connect. DNS timeouts must be managed by the resolver in use. For example, Netty's DNS resolver has per-query timeouts, yet individual query timeouts do not automatically equal a total deadline covering full resolution, DNS retries, and connect.

**Do not use `CONNECT_TIMEOUT_MILLIS` as a substitute for DNS timeout.**

### 4.1. Three Timeout Levels to Distinguish

| Type | Scope | Example |
| --- | --- | --- |
| DNS query/resolve timeout | Hostname lookup | Depends on resolver and DNS policy |
| TCP connect timeout | TCP socket establishment | `CONNECT_TIMEOUT_MILLIS` |
| Overall connection establishment deadline | From attempt start until usable | Application deadline spanning DNS + TCP + TLS + protocol handshake |

If an SLA requires a client to be usable within at most 8 seconds, manage an **overall deadline** explicitly. Setting a 3-second connect timeout alone cannot bound total time when DNS/TLS have separate timeouts.

### 4.2. Avoid Confusing Connect Timeout with Read Timeout

`ReadTimeoutHandler` triggers when no inbound read occurs within an interval per handler mechanics. It is not a general tool for DNS or TCP connect. `IdleStateHandler` tracks Channel idle state rather than defining which business operation completed.

An application may need all three: connect timeout, TLS handshake timeout, and per-request response timeout.

## 5. Connection Refused: Destination Actively Rejects TCP

When a client tries to connect to an IP and port with no listening process, the OS typically reports a connection error such as:

```text
java.net.ConnectException: Connection refused
```

Common scenarios:

- Service has not started or has crashed.
- Server is listening on a different port.
- Service bound only to loopback `127.0.0.1` while the client connects via another network address.
- Container published the wrong port or service mapping is incorrect.
- Reverse proxy/load balancer has no listener on the expected address/port.
- Firewall or intermediary configured to actively REJECT with an appropriate response.

**Connection refused usually returns quickly**, without waiting for the full connect timeout, because the network/peer sent an explicit rejection. However, exception types and messages depend on OS, Java/Netty, and topology; do not assume every `ConnectException` means "refused".

### 5.1. Comparing Refused vs. Timeout

```mermaid
sequenceDiagram
    participant C as Client
    participant N as Network
    participant S as Server
    C->>N: SYN to IP:port
    N->>S: Forward SYN
    alt No listener, destination refuses
        S-->>C: RST / connection refused
        Note over C: ConnectException typically appears quickly
    else Packet dropped / reply never arrives
        Note over C: Waits for result or timeout
        Note over C: May become ConnectTimeoutException
    end
```

This is a conceptual diagram and does not describe every network case. A load balancer or firewall can actively reject or silently drop packets, producing different outcomes for the same service name and port.

### 5.2. Things to Check on the Server

- Is the process running and listening on the right port?
- Is the port bound on the interface the client accesses?
- Is the service listening on the right IPv4/IPv6 address?
- Is there a proxy/container port mapping or network policy in between?
- Is the client using the right port for TLS vs. plain TCP?
- Did the endpoint just restart?

Avoid high-rate immediate retries if the service is genuinely not ready yet.

## 6. No Route to Host and Network Reachability Errors

`NoRouteToHostException` generally indicates no route to the host is available as reported by the OS/network stack. However, operating systems may surface other network errors as `ConnectException` or socket exceptions with varying messages.

Possible causes include:

- Missing entry in the routing table.
- Default gateway missing or down.
- VPN, network interface, or overlay network unconfigured.
- Network policy/firewall blocking or returning an unreachable response.
- Container/network namespace lacking a route to the destination subnet.
- IPv6 address chosen even though the client lacks a working IPv6 route.
- Intermediate router losing its route to the endpoint.

### 6.1. DNS Success Does Not Imply a Good Route

A hostname may accurately resolve to `10.10.20.30`, yet a client in another subnet has no route to that address. Here DNS did its job; the failure lies in network reachability.

Conversely, having a valid route when the target port is not listening normally yields connection refused.

### 6.2. Do Not Infer Server State from One Exception

A `NoRouteToHostException` does not prove the server process died. It may only show that the client's environment lacks a valid route or is blocked by network policy.

When investigating, test from **the same network namespace/host/container** running the client, rather than merely pinging from a developer laptop.

## 7. TCP Connect Timeout: No Result Within the Deadline

A timeout occurs when the connect operation fails to finish before the connect layer's deadline. For example:

```java
bootstrap.option(ChannelOption.CONNECT_TIMEOUT_MILLIS, 5_000);
```

In Netty 4.x, a timeout in the connect phase is typically `io.netty.channel.ConnectTimeoutException`.

Situations that can cause timeouts:

- SYN packets never reach the destination or replies never return.
- Firewalls/network policies silently drop packets.
- Unstable routes or paths without explicit error responses.
- Endpoint cannot respond in time under overload or degraded network conditions.
- Intermediate topology black-holes traffic.

**Setting a 5-second connect timeout does not make every failure occur at exactly 5,000 ms**; EventLoop scheduling, OS networking behavior, and connect start timing cause observed durations to vary slightly. This is a configured deadline for the connect operation, not a millisecond-exact overall SLA clock.

### 7.1. Do Not Use Random Internet Addresses to "Guarantee a Timeout"

Connecting to a non-existent IP can yield refused, unreachable, timeout, or other errors depending on the path. TEST-NET addresses in documentation are purely examples—**never assert in tests that connecting to them must time out**.

Testing timeouts requires a controlled environment, such as simulated networks, test firewall rules, or injecting a failed future with a simulated error type.

## 8. Failure Differentiation Matrix

| Signal | Likely Stage | Investigation Priority |
| --- | --- | --- |
| `UnknownHostException` | DNS/resolution | Hostname, resolver, DNS records, search domains |
| `UnresolvedAddressException` | Address not resolved | Resolver configuration and connect call path |
| `ConnectTimeoutException` | TCP connect | Firewall drops, network path, connect timeout |
| `ConnectException: Connection refused` | TCP connect | Listening process, port, bind interface, proxy |
| `NoRouteToHostException` | Route/reachability | Route table, VPN, network policy, IPv4/IPv6 |
| `ConnectException` with other message | TCP/OS failure | Cause, OS errno, route/reachability, lifecycle |
| `SSLHandshakeException` | TLS handshake | Truststore, certificate, protocol/cipher, SNI |
| `ReadTimeoutException` | Read/idle | Server processing, network stall, response timeout |
| `ClosedChannelException` | Channel lifecycle | Concurrent close, shutdown, retry/cancellation race |

Exceptions can be wrapped inside other exceptions. Inspect the **cause chain**, redacted messages, chosen address, and attempt timeline.

Some failures can only be distinguished definitively using OS telemetry, network telemetry, or server logs; a standalone Java exception is not a packet trace.

## 9. Configuring Bootstrap for a TCP Client

Netty 4.x example: a client connects to a line-protocol server. The server is assumed to understand `PING` and return a LF/CRLF-terminated line.

```java
import io.netty.bootstrap.Bootstrap;
import io.netty.channel.Channel;
import io.netty.channel.ChannelFuture;
import io.netty.channel.ChannelFutureListener;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInitializer;
import io.netty.channel.ChannelOption;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.channel.nio.NioEventLoopGroup;
import io.netty.channel.socket.SocketChannel;
import io.netty.channel.socket.nio.NioSocketChannel;
import io.netty.handler.codec.LineBasedFrameDecoder;
import io.netty.handler.codec.string.StringDecoder;
import io.netty.handler.codec.string.StringEncoder;
import io.netty.handler.timeout.ReadTimeoutHandler;

import java.nio.charset.StandardCharsets;
import java.util.concurrent.TimeUnit;

public final class TcpClientExample {
    public static void main(String[] args) throws InterruptedException {
        NioEventLoopGroup group = new NioEventLoopGroup(1);

        try {
            Bootstrap bootstrap = new Bootstrap()
                .group(group)
                .channel(NioSocketChannel.class)
                .option(ChannelOption.CONNECT_TIMEOUT_MILLIS, 3_000)
                .option(ChannelOption.TCP_NODELAY, true)
                .option(ChannelOption.SO_KEEPALIVE, true)
                .handler(new ChannelInitializer<SocketChannel>() {
                    @Override
                    protected void initChannel(SocketChannel ch) {
                        ch.pipeline().addLast(
                            new LineBasedFrameDecoder(4_096),
                            new StringDecoder(StandardCharsets.UTF_8),
                            new StringEncoder(StandardCharsets.UTF_8),
                            new ReadTimeoutHandler(10, TimeUnit.SECONDS),
                            new SimpleChannelInboundHandler<String>() {
                                @Override
                                protected void channelRead0(
                                        ChannelHandlerContext ctx,
                                        String line) {
                                    System.out.println("Response: " + line);
                                    ctx.close();
                                }

                                @Override
                                public void exceptionCaught(
                                        ChannelHandlerContext ctx,
                                        Throwable cause) {
                                    System.err.println(
                                        "Channel failed: " + cause);
                                    ctx.close();
                                }
                            }
                        );
                    }
                });

            ChannelFuture connect =
                bootstrap.connect("127.0.0.1", 9_000);

            connect.addListener((ChannelFutureListener) future -> {
                if (!future.isSuccess()) {
                    System.err.println(
                        "Connect failed: " + future.cause());
                    future.channel().close();
                    return;
                }

                Channel channel = future.channel();
                channel.writeAndFlush("PING\r\n")
                    .addListener(ChannelFutureListener.CLOSE_ON_FAILURE);
            });

            // Wait only on the main thread, never call sync inside EventLoop.
            connect.channel().closeFuture().sync();
        } finally {
            group.shutdownGracefully().sync();
        }
    }
}
```

Analysis:

1. `NioEventLoopGroup` provides the EventLoop for I/O.
2. `Bootstrap.channel(NioSocketChannel.class)` chooses the NIO TCP client transport.
3. `CONNECT_TIMEOUT_MILLIS` configures the timeout for TCP connect.
4. `ChannelInitializer` constructs per-channel codecs/handlers.
5. The listener on the connect future handles **success or failure** without blocking the EventLoop.
6. The client sends `PING` only after TCP connect succeeds.
7. `ReadTimeoutHandler` detects periods with no inbound data; it is neither a DNS timeout nor a complete business deadline.
8. `closeFuture().sync()` stays in the main thread to keep the sample program alive; production code typically has a dedicated lifecycle manager.

This example has no TLS; when TLS is enabled, also observe `handshakeFuture()` before treating the session as ready for business traffic. Do not treat `SO_KEEPALIVE` as immediate dead-peer detection: OS keepalive uses its own timers and policies.

### 9.1. Why not send requests before connect success?

Netty can hold pending outbound writes at certain points, but a cleaner flow is waiting until connect succeeds before sending data. For protocols with TLS/authentication, wait until application readiness, not merely TCP connect.

### 9.2. What does the connect ChannelFuture tell us?

`connect.isSuccess()` tells whether the connection was established. `connect.cause()` explains why it failed. `connect.channel()` is the Channel associated with the attempt—**not a usable channel when connect fails**.

Never reuse the Channel of a failed attempt. Retry via a fresh `Bootstrap.connect(...)`, which creates a new Channel per Bootstrap behavior.

## 10. Classifying the Cause Chain Instead of Checking Only Message Strings

A failure may travel through multiple wrapper layers. For instance, an exception from a handler or resolver may wrap an inner `UnknownHostException`.

You can write a classifier to give dashboards stable error labels:

```java
import io.netty.channel.ConnectTimeoutException;

import java.net.ConnectException;
import java.net.NoRouteToHostException;
import java.net.UnknownHostException;
import java.nio.channels.UnresolvedAddressException;

public final class ConnectFailureClassifier {
    public enum Kind {
        DNS_FAILURE,
        UNRESOLVED_ADDRESS,
        CONNECT_TIMEOUT,
        NO_ROUTE,
        OS_CONNECT_ERROR,
        OTHER
    }

    public static Kind classify(Throwable failure) {
        for (Throwable current = failure;
             current != null;
             current = current.getCause()) {

            if (current instanceof UnknownHostException) {
                return Kind.DNS_FAILURE;
            }
            if (current instanceof UnresolvedAddressException) {
                return Kind.UNRESOLVED_ADDRESS;
            }
            if (current instanceof ConnectTimeoutException) {
                return Kind.CONNECT_TIMEOUT;
            }
            if (current instanceof NoRouteToHostException) {
                return Kind.NO_ROUTE;
            }
            if (current instanceof ConnectException) {
                return Kind.OS_CONNECT_ERROR;
            }
        }
        return Kind.OTHER;
    }

    private ConnectFailureClassifier() {}
}
```

`OS_CONNECT_ERROR` is deliberately not named `CONNECTION_REFUSED`. A `java.net.ConnectException` can represent several OS error codes or conditions. When distinguishing refusal accurately, combine OS error codes, sanitized messages, and network telemetry rather than trusting a single class.

### 10.1. Do Not Discard the Original Error

A classifier serves metrics and handling policies, not as a replacement for logging the root exception. Log:

- Target host/port attempted.
- Actual IP address (if known).
- Classifier outcome.
- Root cause type and error category.
- Per-phase latencies and attempt count.
- Correlation ID of the connect attempt.

Do not log passwords, tokens, full payloads containing personal data, or internal info unsuitable for log sinks.

### 10.2. Classifying by Phase Is More Accurate Than by Exception Class Alone

A custom `TimeoutException` from an overall deadline can fire while the client is still in DNS, connect, TLS, or authentication. Track the current phase in a state machine so you know which deadline expired.

## 11. Connect Future, channelActive, and exceptionCaught

Netty exposes multiple points to observe state:

| Signal | What does it mean? |
| --- | --- |
| `connectFuture.isSuccess()` | Attempt's TCP connect succeeded |
| `connectFuture.cause()` | Why the connect attempt failed |
| `channelActive()` | Channel became active |
| `exceptionCaught()` | Exception propagated through the pipeline |
| `channelInactive()` | Channel is no longer active |
| `closeFuture()` | Channel closed |
| `SslHandler.handshakeFuture()` | TLS handshake succeeded/failed |

Do not rely on `exceptionCaught` in a business handler as the **only channel** for detecting DNS/connect failures: an attempt may fail before any inbound message exists, and the cause is already on the connect future. Conversely, post-connect errors like read timeouts and decode failures normally flow through the pipeline.

### 11.1. Listeners Must Not Block

Wrong:

```java
connectFuture.addListener(future -> {
    // Wrong if callback runs on the EventLoop:
    Thread.sleep(3_000);
});
```

Right direction:

```java
connectFuture.addListener(future -> {
    if (!future.isSuccess()) {
        scheduleRetryWithBackoff(future.cause());
        return;
    }

    onTcpConnected(future.channel());
});
```

The two called methods represent illustrative application logic. Listeners must execute quickly and return control to the EventLoop.

## 12. Overall Deadline: DNS + Connect + TLS + Authentication

A service may define an SLO of "client ready within at most 8 seconds". That requires an application-level deadline:

```text
t0: begin attempt
  ├── DNS resolution
  ├── TCP connect
  ├── TLS handshake
  └── authentication / protocol negotiation
t1: READY

deadline = t0 + 8 seconds
```

If DNS takes 4 seconds and connect takes 3 seconds, only about 1 second remains for TLS and authentication. Giving each layer an independent 8-second timeout allows total elapsed time to exceed the SLO.

### 12.1. Use Monotonic Time for Durations

```java
long startedNanos = System.nanoTime();
long budgetNanos = TimeUnit.SECONDS.toNanos(8);

long elapsed = System.nanoTime() - startedNanos;
long remaining = budgetNanos - elapsed;

if (remaining <= 0) {
    // Overall deadline exhausted; cancel/stop further steps per policy.
}
```

Use `System.nanoTime()` for measuring durations rather than `System.currentTimeMillis()`, since wall-clock time can jump.

### 12.2. Cancelling an Attempt When the Deadline Expires

If the application already holds `ChannelFuture connect`:

```java
ScheduledFuture<?> deadlineTask = scheduler.schedule(() -> {
    if (!connect.isDone()) {
        connect.cancel(false);
        connect.channel().close();
    }
}, remainingMillis, TimeUnit.MILLISECONDS);

connect.addListener(ignored -> deadlineTask.cancel(false));
```

This snippet is for an **existing TCP connect future**, where `scheduler` is a lifecycle-managed application executor and `remainingMillis` is the remaining budget. Do not treat future cancellation as guaranteeing immediate release of every DNS query or preventing all late callbacks. To cover DNS and TLS as well, the deadline manager must start before DNS, track phases, and close the attempt if READY is not reached in time.

In particular, if hostname resolution executes **synchronously on the calling thread**, a side scheduled task cannot magically make that call non-blocking. Choose an asynchronous resolver and timeout policy if DNS latency is strictly constrained.

### 12.3. Dedicated TLS Handshake Timeout

When TLS is enabled, `SslHandler` provides a handshake future and configurable handshake timeout in Netty's API. TCP connect success is merely the stage before TLS. Failures caused by truststore/certificate/SNI issues must not be retried infinitely like transient network glitches when the configuration hasn't changed.

## 13. Retries: With Backoff, Jitter, and Bounds

When a connect attempt fails, the decision is not just "retry or not", but also:

- Is the failure likely transient?
- After what delay should we retry?
- What is the maximum attempt count or retry budget?
- Are many clients retrying against one server simultaneously?
- Is the client shutting down?
- Does DNS need to be re-resolved before a new attempt?
- Is there a circuit breaker or service discovery to pick a different endpoint?

### 13.1. Why Reconnect Storms Are Dangerous

If 100,000 devices lose connectivity and immediately retry every 100 ms, a recovering server gets flooded with connections in a short burst. This can keep the server overloaded.

```mermaid
flowchart TB
    A["Connect failure"]
    B{"Retryable error?"}
    C["Record metric + check retry budget"]
    D["Exponential backoff + jitter"]
    E["Create new connect attempt"]
    F["Return error or wait for config / ops"]
    A --> B
    B -->|Yes| C --> D --> E
    B -->|No| F
```

### 13.2. Exponential Backoff with Jitter

An illustrative strategy:

- Base delay: 250 ms.
- Cap: 30 seconds.
- Each failure grows delay exponentially up to the cap.
- Add or pick random jitter so clients do not synchronize retries.
- Stop when the application shuts down or the retry budget runs out.

Helper example:

```java
import java.util.concurrent.ThreadLocalRandom;

public final class Backoff {
    public static long nextDelayMillis(int failures) {
        int exponent = Math.min(Math.max(failures - 1, 0), 10);
        long capped = Math.min(30_000L, 250L << exponent);
        return ThreadLocalRandom.current().nextLong(0, capped + 1);
    }
}
```

This is **full jitter**; values can be near 0 on an attempt. In production, you may enforce a minimum floor delay if you want to avoid instant retries during a mass disconnect. What matters is having a cap, a retry budget, and measuring overall attempt rates.

### 13.3. Do Not Retry All Errors the Same Way

| Error | Policy Direction |
| --- | --- |
| Transient DNS resolver timeout | Retry with backoff and budget; monitor DNS |
| NXDOMAIN from misconfigured hostname | Do not aggressively retry; fix configuration |
| Connection refused while server boots | Can retry with limits/jitter |
| Refused due to permanently wrong port | Fix config; retries will not help |
| No route because VPN is down | Wait for network recovery, do not spam connects |
| Connect timeout from transient packet drops | May retry or engage endpoint fallback |
| TLS certificate/hostname mismatch | Generally do not retry with identical config |
| Authentication denied | Do not retry blindly; refresh credentials per policy |

Netty exception classes do not independently declare "transient/permanent". Decisions also rely on configuration, endpoint history, and service health.

## 14. Reconnect Manager: One Attempt at a Time

A reconnect manager must prevent unintended concurrent connect attempts. The structure below uses one executor owning state and creates a new Channel on every attempt.

```java
import io.netty.bootstrap.Bootstrap;
import io.netty.channel.Channel;
import io.netty.channel.ChannelFuture;
import io.netty.channel.ChannelFutureListener;
import io.netty.util.concurrent.EventExecutor;
import io.netty.util.concurrent.ScheduledFuture;

import java.util.concurrent.TimeUnit;

public final class ReconnectManager {
    private final Bootstrap bootstrap;
    private final EventExecutor owner;
    private final String host;
    private final int port;

    // All fields below are accessed only on owner.
    private boolean stopped;
    private boolean connecting;
    private int failures;
    private Channel active;
    private ScheduledFuture<?> scheduledRetry;

    public ReconnectManager(
            Bootstrap bootstrap, EventExecutor owner,
            String host, int port) {
        this.bootstrap = bootstrap;
        this.owner = owner;
        this.host = host;
        this.port = port;
    }

    public void start() {
        owner.execute(this::connectOnce);
    }

    private void connectOnce() {
        if (stopped || connecting || active != null) {
            return;
        }

        scheduledRetry = null;
        connecting = true;

        ChannelFuture future = bootstrap.connect(host, port);
        future.addListener((ChannelFutureListener) result ->
            owner.execute(() -> onConnectCompleted(result)));
    }

    private void onConnectCompleted(ChannelFuture result) {
        connecting = false;

        if (stopped) {
            result.channel().close();
            return;
        }

        if (!result.isSuccess()) {
            System.err.println("Connect failed: " + result.cause());
            scheduleRetry();
            return;
        }

        failures = 0;
        active = result.channel();

        active.closeFuture().addListener(ignored ->
            owner.execute(() -> {
                if (active == result.channel()) {
                    active = null;
                }
                scheduleRetry();
            }));
    }

    private void scheduleRetry() {
        if (stopped || connecting || active != null) {
            return;
        }
        if (scheduledRetry != null && !scheduledRetry.isDone()) {
            return;
        }

        long delay = Backoff.nextDelayMillis(++failures);
        scheduledRetry = owner.schedule(
            this::connectOnce, delay, TimeUnit.MILLISECONDS);
    }

    public void stop() {
        owner.execute(() -> {
            stopped = true;
            if (scheduledRetry != null) {
                scheduledRetry.cancel(false);
            }
            if (active != null) {
                active.close();
            }
        });
    }
}
```

**Illustrative scope:** this code assumes `Bootstrap` is validly configured and `EventExecutor` is running. Production needs retry budgets, handling synchronous exceptions/rejections from `bootstrap.connect()`, cancelling in-flight connects on stop, handling stop/completion races, circuit breakers, metrics, and ordered shutdown. Auth/TLS errors should decide retries by policy rather than retrying unconditionally.

If sharing an `EventLoopGroup` across multiple clients, do not shut down the group just because one Channel failed; the group's lifecycle belongs to the component that created it.

### 14.1. When to Reset Backoff?

Two common options:

- Reset on TCP connect success.
- Reset after the session reaches READY and operates stably for a sufficient duration.

If a TCP server accepts connections and immediately closes them due to authentication errors, resetting right on TCP connect success can cause rapid retries. For production clients, consider resetting only after handshake/protocol readiness has stabilized.

## 15. IPv4, IPv6, and Multiple DNS Answers

A hostname may return both A and AAAA records. Do not assume the OS/client will always pick a working address or quickly fall back from every failing address to another.

Example:

```text
service.example
    A     192.0.2.20
    AAAA  2001:db8::20

Client environment:
    IPv4 route present
    IPv6 route absent
```

If the client picks IPv6 first without proper fallback, it can encounter routing/timeout errors even though IPv4 works.

### 15.1. Questions to Check

- Which addresses did the resolver return?
- Is the client attempting IPv4 or IPv6?
- Does the OS have a route for that family?
- Is there a proxy/NAT/load balancer along the path?
- When one address fails, does the client try another?
- Is the hostname re-resolved on each reconnect or cached too long?

### 15.2. Happy Eyeballs and Fallback

Happy Eyeballs-style algorithms reduce latency when one address family has issues by trying multiple addresses using an appropriate strategy. Do not assume `Bootstrap.connect(host, port)` automatically provides full Happy Eyeballs behavior across all Netty versions, resolvers, and transports.

If multi-address dialing is needed, design an **overall deadline**, limit concurrent attempts, cancel/close loser channels, and pick only one winner to prevent leaks or duplicate requests.

### 15.3. DNS TTL and Services Changing IPs

Kubernetes/service discovery/load balancers can change backend IPs. An address resolved too early and retained forever becomes stale. Choose an appropriate resolver/caching policy, monitor TTL/negative caching, and never treat DNS records as immutable for the JVM's lifetime.

## 16. TLS, SNI, and Proxies Add Extra Failure Layers

When a client uses TLS, TCP connect to an IP/port does not yet yield a ready application session.

```mermaid
sequenceDiagram
    participant C as TCP Client
    participant N as Network
    participant S as TLS Server
    C->>N: TCP connect
    N->>S: SYN / TCP handshake
    S-->>C: TCP connected
    C->>S: TLS ClientHello (SNI)
    S-->>C: TLS handshake / certificate
    Note over C: Validate certificate + hostname
    C->>S: Auth / application messages
```

Example awaiting the handshake Future (non-blocking):

```java
SslHandler ssl = sslContext.newHandler(
    channel.alloc(), "api.service.example", 443);

channel.pipeline().addFirst("tls", ssl);

ssl.handshakeFuture().addListener(future -> {
    if (!future.isSuccess()) {
        System.err.println("TLS handshake failed: " + future.cause());
        channel.close();
        return;
    }

    onSessionReady(channel);
});
```

This is a conceptual callback example. In real systems, add `SslHandler` **during pipeline initialization before any application data flows**, rather than adding it arbitrarily after plaintext has been written. Configure TLS with the right hostname (SNI/endpoint verification) and client trust policy; never disable certificate validation just to "fix connect".

### 16.1. Proxies Change the Endpoint the Client Actually Connects To

With an HTTP CONNECT proxy or SOCKS proxy, TCP connect may only establish a link to the proxy; a proxy handshake stage follows before reaching the origin. DNS resolution may occur at the proxy or the client depending on configuration. Observe proxy negotiation separately from TCP connect, TLS, and application responses.

Do not conclude "the origin port is open" merely because TCP connect to the proxy succeeded.

## 17. Channel Lifecycle and Cleanup After Connect Failure

Each `Bootstrap.connect(...)` typically creates a new Channel. A failed attempt may leave behind:

- A registered but inactive Channel.
- A scheduled connect timeout task.
- An unfinished DNS lookup or listener.
- Pending application state if the caller pre-created it.
- Logging/tracing scopes and metric timers needing completion.

When an attempt fails:

1. Record the cause and end spans/metrics.
2. Close the attempt's Channel if lifecycle requires it.
3. Cancel unnecessary timeout/deadline tasks.
4. Fail/cancel any application promises tied to the attempt.
5. Release ByteBufs still owned by the application in self-managed outbound queues.
6. Decide whether to retry or return an error per policy.
7. Never reuse the failed Channel.

### 17.1. ByteBuf Ownership When Write Fails

When a caller passes a `ByteBuf` into Netty's outbound pipeline via `writeAndFlush(buf)`, ownership per outbound pipeline contract no longer belongs to the caller as before. Do not immediately call `buf.release()` just because `writeFuture` failed; the framework/handlers that accepted the message are responsible for releasing it.

If the application **has not yet handed off** the buffer to the pipeline (e.g., still held in a private queue when connect fails), the application remains responsible for releasing it upon cancellation.

### 17.2. Never Shut Down EventLoopGroup Inside One Channel's exceptionCaught

One EventLoopGroup can serve many client connections. When one connection fails, close that connection and handle retries; shut down the group only when the component/application itself is stopping.

## 18. Diagnosing Failures in Real Environments

When a client reports `Connection refused` or `No route to host`, check **from where the client actually runs** (host, container, pod, network namespace), not only from a developer workstation.

Sequential checklist:

1. What hostname and port did the client actually use?
2. What A/AAAA records did the hostname resolve to?
3. Which IP and address family were attempted?
4. Is there a route to that subnet?
5. Are firewalls/network policies/security groups blocking it?
6. Is the server/listener bound to the right interface/port?
7. Is there a proxy/load balancer/sidecar in between?
8. Did TCP connect succeed while TLS/auth failed?
9. Are there multiple concurrent attempts or a retry storm?

### 18.1. Diagnostic Commands (Run Manually Per Environment)

Linux examples:

```bash
# DNS, if tools are available:
getent ahosts api.service.example
dig api.service.example A
dig api.service.example AAAA

# Routing; run on host or container with ip tool:
ip route get 192.0.2.10
ip -6 route get 2001:db8::10

# Inspect listeners on the server host:
ss -lnt

# Test TCP connectivity to an authorized endpoint:
nc -vz api.service.example 9000
```

Windows PowerShell examples:

```powershell
Resolve-DnsName api.service.example
Test-NetConnection api.service.example -Port 9000
Get-NetRoute
```

These commands are merely operator examples. Not every environment has `dig`, `nc`, `ss`, or permits raw network checks. Never use ICMP `ping` as sole proof that a TCP port is reachable: ICMP may be blocked while TCP works, or vice versa.

**Do not use illustrative documentation IPs to infer real production network results.**

### 18.2. Checking the Bind Interface

A Netty TCP server bound to `127.0.0.1:9000` only accepts loopback connections on that host. If the client runs on another machine, the server must bind an appropriate interface (e.g., `0.0.0.0` if network policy permits) and firewalls/network policies must allow the flow.

Do not default to binding all interfaces as a quick fix: follow security architecture and service exposure boundaries.

## 19. Observability: Measure by Phase and Outcome

Instead of a single generic `tcp_client_error_total` counter, track metrics like:

| Example Metric | Meaning |
| --- | --- |
| `client_connect_attempts_total` | Attempt count |
| `client_connect_failures_total{kind=...}` | Failure classification |
| `client_dns_duration_seconds` | Resolution duration if instrumented |
| `client_tcp_connect_duration_seconds` | TCP connect duration |
| `client_tls_handshake_duration_seconds` | TLS handshake duration |
| `client_ready_duration_seconds` | Time from attempt start to application READY |
| `client_reconnect_delay_seconds` | Scheduled backoff delay |
| `client_active_connections` | Currently active connections |
| `client_pending_requests` | Requests awaiting responses |
| `client_circuit_breaker_state` | Circuit breaker state |

Notes:

- `kind` should be a low-cardinality label like `DNS_FAILURE`, `CONNECT_TIMEOUT`, `NO_ROUTE`, `CONNECT_OS_ERROR`, `TLS_FAILURE`.
- Do not place arbitrary dynamic hostnames, IPs, exception messages, or user IDs into high-cardinality metric labels.
- Use controlled logs/traces for detailed endpoint information.
- Record attempt ID and phase to distinguish two different connections to the same hostname.
- Do not measure only TCP latency when the real SLA covers time to reach READY.

### 19.1. Reading Graphs by Root Cause

- DNS errors spiking across many services simultaneously → inspect resolvers or network policies.
- Connection refused spiking right after a rollout → inspect server readiness/listeners/ports.
- Connect timeouts spiking within a specific subnet → inspect routes/firewalls/packet loss.
- High TCP connect success but low TLS success → inspect certificates/SNI/ciphers/trust.
- Stable connect success while request timeouts climb → inspect server processing and backpressure.

A graph showing "client timeouts rising" is not enough by itself to justify increasing `CONNECT_TIMEOUT_MILLIS`.

## 20. Testing: EmbeddedChannel Does Not Make Real TCP Connects

`EmbeddedChannel` is great for testing inbound/outbound pipelines, codecs, handlers, exception propagation, and cleanup logic. However, it does not open a real TCP socket to a real hostname; therefore `EmbeddedChannel.writeInbound(...)` cannot reproduce real DNS failures, SYN timeouts, or connection refused.

Split testing into layers:

| Layer | Suitable for Testing |
| --- | --- |
| Unit tests | Failure classifier, retry policy, deadline arithmetic |
| EmbeddedChannel | Handler exception/close, message lifecycle, pipeline behavior |
| Socket integration tests | Connect success/refused, bind/port, TCP channel lifecycle, TLS |
| Controlled network tests | Packet drop, no route, IPv4/IPv6 fallback, DNS outage, proxy failure |

### 20.1. Classifier Unit Test

```java
import io.netty.channel.ConnectTimeoutException;
import org.junit.jupiter.api.Test;

import java.net.ConnectException;
import java.net.NoRouteToHostException;
import java.net.UnknownHostException;

import static org.junit.jupiter.api.Assertions.*;

class ConnectFailureClassifierTest {
    @Test
    void distinguishesCommonCauses() {
        assertEquals(
            ConnectFailureClassifier.Kind.DNS_FAILURE,
            ConnectFailureClassifier.classify(
                new UnknownHostException("missing.invalid")));

        assertEquals(
            ConnectFailureClassifier.Kind.CONNECT_TIMEOUT,
            ConnectFailureClassifier.classify(
                new ConnectTimeoutException("connect timed out")));

        assertEquals(
            ConnectFailureClassifier.Kind.NO_ROUTE,
            ConnectFailureClassifier.classify(
                new NoRouteToHostException("no route")));

        assertEquals(
            ConnectFailureClassifier.Kind.OS_CONNECT_ERROR,
            ConnectFailureClassifier.classify(
                new ConnectException("Connection refused")));
    }

    @Test
    void followsNestedCause() {
        RuntimeException wrapped = new RuntimeException(
            "connect stage failed",
            new UnknownHostException("missing.invalid"));

        assertEquals(
            ConnectFailureClassifier.Kind.DNS_FAILURE,
            ConnectFailureClassifier.classify(wrapped));
    }
}
```

This tests **classification logic**; it performs no DNS lookup and does not prove the same exceptions occur on every OS.

### 20.2. Socket Integration Test Connecting Successfully to Localhost

JUnit 5 example using a Netty server socket bound to an OS-assigned port, then connecting a Netty client to it:

```java
import io.netty.bootstrap.Bootstrap;
import io.netty.bootstrap.ServerBootstrap;
import io.netty.channel.Channel;
import io.netty.channel.ChannelHandler;
import io.netty.channel.ChannelInboundHandlerAdapter;
import io.netty.channel.ChannelOption;
import io.netty.channel.nio.NioEventLoopGroup;
import io.netty.channel.socket.nio.NioServerSocketChannel;
import io.netty.channel.socket.nio.NioSocketChannel;
import org.junit.jupiter.api.Test;

import java.net.InetSocketAddress;

import static org.junit.jupiter.api.Assertions.*;

class TcpConnectIntegrationTest {
    @Test
    void connectsToLocalListeningServer() throws Exception {
        NioEventLoopGroup boss = new NioEventLoopGroup(1);
        NioEventLoopGroup serverWorkers = new NioEventLoopGroup(1);
        NioEventLoopGroup clientWorkers = new NioEventLoopGroup(1);

        Channel server = null;
        Channel client = null;
        try {
            server = new ServerBootstrap()
                .group(boss, serverWorkers)
                .channel(NioServerSocketChannel.class)
                .childHandler(new io.netty.channel.ChannelInitializer<
                        io.netty.channel.socket.SocketChannel>() {
                    @Override
                    protected void initChannel(
                            io.netty.channel.socket.SocketChannel ch) {
                        ch.pipeline().addLast(
                            new ChannelInboundHandlerAdapter());
                    }
                })
                .bind("127.0.0.1", 0).sync().channel();

            int port = ((InetSocketAddress)
                server.localAddress()).getPort();

            client = new Bootstrap()
                .group(clientWorkers)
                .channel(NioSocketChannel.class)
                .option(ChannelOption.CONNECT_TIMEOUT_MILLIS, 2_000)
                .handler(new ChannelInboundHandlerAdapter())
                .connect("127.0.0.1", port)
                .sync().channel();

            assertTrue(client.isActive());
        } finally {
            if (client != null) {
                client.close().sync();
            }
            if (server != null) {
                server.close().sync();
            }
            clientWorkers.shutdownGracefully().sync();
            serverWorkers.shutdownGracefully().sync();
            boss.shutdownGracefully().sync();
        }
    }
}
```

Calling `sync()` on the test thread is acceptable, but never copy that pattern into an EventLoop callback. This test verifies the happy connect path over loopback, not real-world firewalls or network conditions.

### 20.3. How to Test Connection Refused and Connect Timeout

**Connection refused:** you can use a loopback port guaranteed to have no listener in a controlled test environment. However, grabbing an ephemeral port and closing the server socket before connecting is **racy** because another process may reclaim the port. For stable CI, use a dedicated network fixture or controllable server rather than picking a random port and assuming it stays unused.

**Connect timeout:** never use an arbitrary Internet IP to assert deterministic timeouts. Use a test setup with controlled network fault injection/packet drops or test timeout policy using mocks/failed futures. Distinguish the connect future's timeout from the client's overall deadline.

**DNS:** use a resolver stub/fake or dedicated DNS test server to simulate NXDOMAIN, timeouts, and multiple A/AAAA records. Never depend on public DNS state for unit tests.

### 20.4. Testing Post-Connect Failures

With `EmbeddedChannel`, you can test that a handler closes the channel when an exception propagates:

```java
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInboundHandlerAdapter;
import io.netty.channel.embedded.EmbeddedChannel;
import io.netty.handler.timeout.ReadTimeoutException;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.*;

class FailureHandlerTest {
    @Test
    void closesChannelOnReadTimeoutEvent() {
        EmbeddedChannel channel = new EmbeddedChannel(
            new ChannelInboundHandlerAdapter() {
                @Override
                public void exceptionCaught(
                        ChannelHandlerContext ctx,
                        Throwable cause) {
                    ctx.close();
                }
            }
        );

        try {
            channel.pipeline().fireExceptionCaught(
                ReadTimeoutException.INSTANCE);
            channel.runPendingTasks();
            assertFalse(channel.isOpen());
        } finally {
            channel.finishAndReleaseAll();
        }
    }
}
```

This test proves the exception handler closes the Channel in the pipeline; it does **not** simulate DNS, routing, or TCP connect failures.

## 21. Practical Scenario: Connection Failures After Deployment

Suppose a Netty client service connects to `orders-api.service.local:9443`. After a rollout, multiple clients report errors.

### Scenario A — Domain Name Error

- Logs show `UnknownHostException`.
- New pods fail to resolve the service hostname.
- No connect attempt to a specific IP takes place.

Investigation path: DNS service, search domains, name configuration, resolver/caching, and network policies to DNS.

### Scenario B — Connection Refused

- Hostname resolves to a valid IP.
- TCP connect fails fast with `Connection refused`.
- The rolled-out service has not opened a listener on port 9443 or `targetPort` mapping is wrong.

Investigation path: readiness probes, bind interface, service endpoints, container ports, sidecar/proxy.

### Scenario C — No Route or Broken Network Path

- DNS returns an IP.
- Client reports no route / network unreachable, or attempts time out from one subnet.
- Clients in other subnets connect fine.

Investigation path: route tables, VPN, overlay networks, IPv4/IPv6, firewalls/security groups/network policies.

### Scenario D — TLS Fails After Connect Success

- TCP connect succeeds.
- `SslHandler.handshakeFuture()` fails.
- Certificate does not match hostname or truststore lacks the CA.

Investigation path: certificate chain, endpoint verification, SNI, TLS versions, and cipher compatibility. **Never increase TCP connect timeout to fix a certificate mismatch.**

## 22. Production Connection Failure Handling Checklist

1. Are input hostnames and chosen resolved IPs recorded distinctly?
2. Does the failure belong to DNS, TCP connect, TLS, authentication, or request phase?
3. Is the cause from `connectFuture.cause()` preserved?
4. Are nested causes classified rather than checking only top-level exception messages?
5. Is `CONNECT_TIMEOUT_MILLIS` configured per system requirements?
6. Does the DNS resolver have appropriate timeouts, caching, and TTLs?
7. Is there an overall deadline from attempt start to READY?
8. Are failed Channels closed and discarded per lifecycle?
9. Do retries have backoff, jitter, a retry budget, and a circuit breaker?
10. Are fixed configuration errors prevented from retrying nonstop?
11. Are multiple A/AAAA records and appropriate fallback handled?
12. Is the client running in a container/VPN/network namespace different from the debug environment?
13. Is the server listening on the right port/interface and passing readiness?
14. Are TLS certificates/SNI/hostname verification configured properly?
15. When stopping the client, are retry tasks and in-flight connects cancelled?
16. Is `EventLoopGroup` managed by its owning component rather than shut down prematurely?
17. Are metrics broken down by phase and reason with low cardinality?
18. Are there unit, socket integration, and controlled network tests for different failure modes?

## 23. Common Misconceptions and Mistakes

**Mistake 1 — Connect timeout is DNS timeout.** No. You need separate resolution timeouts and an overall deadline if required.

**Mistake 2 — Connect future success means the server is ready for business traffic.** No. TLS and authentication may still be incomplete.

**Mistake 3 — Refused and timed out are the same.** No. Refused is typically an active rejection response; timeout means not finishing within the limit.

**Mistake 4 — No route proves the server is dead.** No. It indicates a reachability issue reported by the network stack.

**Mistake 5 — Every ConnectException is Connection refused.** No. Messages/errno values vary by OS.

**Mistake 6 — Catching exceptionCaught is enough.** No. Connect Future is the direct error source for connect attempts.

**Mistake 7 — Calling sync/await in the EventLoop.** Can block I/O across many channels.

**Mistake 8 — Retrying immediately without bounds.** Causes reconnect storms.

**Mistake 9 — Reusing a failed Channel to retry.** Each new connect attempt needs a new Channel.

**Mistake 10 — DNS TTL does not matter for reconnects.** IPs can change and caches can become stale.

**Mistake 11 — SO_KEEPALIVE replaces application timeouts.** OS keepalive does not guarantee failure detection within application SLAs.

**Mistake 12 — ReadTimeoutHandler replaces connect timeout.** They monitor different conditions.

**Mistake 13 — Disabling certificate checks just to "get connected".** Weakens TLS security without fixing the underlying root cause.

**Mistake 14 — EmbeddedChannel can test SYN timeouts.** It does not open real TCP sockets.

**Mistake 15 — Successful ping means the TCP port is definitely open.** ICMP and TCP follow different handling and policies.

**Mistake 16 — Cancelling a Future immediately cancels all external work.** Cancellation has limits and late callbacks may still run.

## 24. Exercises and Self-Check Questions

1. Distinguish the DNS, TCP connect, TLS handshake, and response timeout stages.
2. Which stage does `CONNECT_TIMEOUT_MILLIS` control, and which stages does it not cover?
3. Why doesn't `UnknownHostException` mean the server port is closed?
4. Why can a successful DNS resolution still produce `NoRouteToHostException`?
5. How does connection refused differ from timeout in network signals and failure timing?
6. Why shouldn't `ConnectException` always be labeled `REFUSED`?
7. How do `connectFuture.cause()` and `exceptionCaught()` differ?
8. When `connectFuture.isSuccess()` is true, what can still fail?
9. If a target has both A and AAAA records, what happens if IPv6 has no route?
10. Why shouldn't you assume every Netty version provides Happy Eyeballs by default?
11. Why can total latency of DNS + TCP + TLS exceed `CONNECT_TIMEOUT_MILLIS`?
12. Why is `System.nanoTime()` better suited than wall-clock time for computing deadlines?
13. Why is immediate retrying dangerous when thousands of clients reconnect?
14. When should you not retry with the same config, e.g., certificate errors?
15. Why shouldn't a failed Channel be reused for a new attempt?
16. Who is responsible for shutting down the EventLoopGroup when one channel fails?
17. Where must a ByteBuf be released if the connection fails before the application hands it off?
18. Which metrics help distinguish a DNS outage from TLS failures?
19. Why doesn't testing a public IP guarantee producing a `ConnectTimeoutException`?
20. What tests suit EmbeddedChannel, and what requires socket integration tests?

**Exercise A — Failure classification:** write unit tests for `ConnectFailureClassifier`, adding nested causes and socket/SSL errors. Ensure classification does not over-rely on OS message text.

**Exercise B — TCP client:** use `Bootstrap` and `NioSocketChannel` with `CONNECT_TIMEOUT_MILLIS`. Connect to a controllable loopback TCP server; observe the connect Future, `channelActive`, `closeFuture`, and resource cleanup.

**Exercise C — Reconnect:** implement backoff + jitter + retry budget, recording attempt rate metrics. Simulate a server restart and verify the client does not launch concurrent connect attempts.

**Exercise D — DNS/IPv6:** use a resolver stub returning multiple A/AAAA records; test address selection, IP fallback, caching TTL, and overall deadlines without relying on public DNS.

**Exercise E — TLS:** connect to a TLS test server using valid and mismatched hostnames. Verify TCP connect can succeed in both cases while handshake/verification determines READY state.

**Exercise F — Fault injection:** in a test environment where you control the firewall, simulate REJECT and DROP and compare elapsed time, exception classes, and metrics. Never alter production network policies for exercises.

## 25. Key Takeaways

**DNS failure, no route, connection refused, connect timeout, and TLS failure are distinct situations.** A Netty TCP client must differentiate them by stage, `ChannelFuture.cause()`, cause chain, and network evidence rather than treating everything as a "timeout". `ChannelOption.CONNECT_TIMEOUT_MILLIS` applies to TCP connect, not as a total deadline covering DNS + TLS + authentication. When connections fail, close Channels per lifecycle, never block the EventLoop, retry using fresh Channels with backoff/jitter/budget, and avoid blindly retrying fixed configuration errors. To evaluate properly, use unit tests for classifiers, EmbeddedChannel for handlers, socket integration for real connects, and controlled network tests for timeouts/routing/DNS. Reliable systems require per-phase timeouts, SLA-aligned overall deadlines, contextual monitoring, and consistent cleanup.
