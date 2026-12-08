# Tracking Handshake, DNS, Connect, and Reconnect

## 1. Observing the Full Netty Connection Lifecycle

A Netty client might report "unable to connect" while the true failure lies in entirely different stages: DNS fails to resolve the hostname, TCP connect is refused, TLS handshake fails due to a certificate, or the connection becomes ready yet repeatedly drops and reconnects. Logging only `channelActive()` and `channelInactive()` makes it hard to tell which stage failed, how long it took, and how many sessions were affected.

In the `RUNTIME_NETWORK_ENGINE_NETTY` module, Netty provides asynchronous building blocks such as `Bootstrap`, `EventLoop`, `Channel`, and `ChannelPipeline`. Observability requires timing each async step separately, capturing outcomes and failure reasons, and linking them into a traceable connection attempt. Crucially, **TCP connect success does not mean the TLS handshake or application authentication succeeded**.

Typical lifecycle for a TLS-enabled TCP client:

```mermaid
flowchart LR
    A["Start attempt"] --> B["DNS lookup"]
    B -->|"resolve OK"| C["TCP connect"]
    C -->|"connect OK"| D["TLS handshake"]
    D -->|"handshake OK"| E["Application ready"]
    E --> F["Network drop / peer close / shutdown"]
    B -->|"fail"| G["Classify error"]
    C -->|"fail"| G
    D -->|"fail"| G
    F --> G
    G --> H["Backoff + jitter"]
    H --> I["New reconnect attempt"]
    I --> B
```

If the application adds login, protocol version negotiation, or a greeting after TLS, model **application handshake** as its own phase. Transition to `READY` only after every required step succeeds.

### Learning Objectives

After this lesson, you will be able to:

1. Measure and interpret DNS, TCP connect, TLS handshake, time-to-`READY`, and reconnect durations.
2. Attach logs, metrics, and traces to the right Netty hooks without blocking the `EventLoop`.
3. Separate DNS/TCP/TLS/application startup failures from disconnects occurring after `READY`.
4. Manage attempt IDs, timers, and callbacks during reconnects to avoid double-counting.
5. Design dashboards, alerts, and tests covering the entire connection cycle.

## 2. Defining Boundaries for Each Phase

| Phase | Start Milestone | Observable End Milestone | Measurements to Record |
| --- | --- | --- | --- |
| DNS | Async resolve API called | DNS `Future` succeeds or fails | `dns.lookup.duration`, outcome, error type |
| TCP connect | `Bootstrap.connect(...)` called with resolved address | Connect `ChannelFuture` completes | `tcp.connect.duration`, outcome |
| TLS handshake | TCP connected and `SslHandler` begins handshake | `SslHandler.handshakeFuture()` completes or `SslHandshakeCompletionEvent` | `tls.handshake.duration`, outcome |
| Application handshake | Auth/protocol negotiation sent | Peer confirms protocol readiness | `app.handshake.duration`, outcome |
| Ready/session | All required phases complete | Channel closes or app stops | `session.duration`, active session count |
| Reconnect | Decision to retry after error/close | Next attempt starts; or `READY` restored per goal | `reconnect.delay`, attempts, time-to-recover |

Phase duration is the **elapsed difference between two milestones**; compute it with `System.nanoTime()` because it is monotonic. Use UTC timestamps (such as `Instant.now()`) in logs for cross-system correlation, never subtracting two wall-clock timestamps to compute latency since NTP can adjust system clocks.

Key distinctions:

- `CONNECT_TIMEOUT_MILLIS` bounds a single TCP connect operation; it does **not** bound preceding DNS resolution or the subsequent TLS handshake.
- An already-resolved `InetSocketAddress` skips DNS during TCP connect. Constructing `InetSocketAddress(host, port)` synchronously in the wrong place runs DNS before connect measurement starts and can block the calling thread.
- `dns.resolve` duration can reflect cache hits or internal queueing; **not every measurement represents a network DNS query**.
- `channelActive()` typically corresponds to TCP channel activation. With `SslHandler`, this state does not guarantee the TLS session is authenticated.
- TLS handshake completion likewise does not prove the business service is ready. Application auth failures need their own error labels.

## 3. Standardizing Event Names and Identities

An observability record should capture:

| Field | Meaning | Example |
| --- | --- | --- |
| `endpoint` | Logical upstream name, low-cardinality | `orders-primary` |
| `attempt_id` | Unique ID within the process/connection manager | `7642` |
| `channel_id` | `Channel` ID once created | `8fd21a9e` |
| `phase` | `dns`, `tcp_connect`, `tls_handshake`, `ready`, `closed`, `reconnect` | `tls_handshake` |
| `outcome` | `success`, `failure`, `timeout`, `cancelled` | `timeout` |
| `duration_ms` | Elapsed phase duration with unit | `125` |
| `error_type` | Exception class or normalized error category | `ConnectTimeoutException` |
| `retry_index` | Retry counter for the current disconnect streak | `3` |
| `retry_delay_ms` | Scheduled backoff delay | `2085` |
| `tls_protocol`, `tls_cipher` | Negotiated TLS details after handshake, if needed operationally | `TLSv1.3` |

Example structured log from a failed attempt:

```json
{
  "timestamp": "2026-11-30T04:00:00Z",
  "level": "WARN",
  "endpoint": "orders-primary",
  "attempt_id": 7642,
  "phase": "tcp_connect",
  "outcome": "timeout",
  "duration_ms": 5001,
  "error_type": "ConnectTimeoutException"
}
```

This is a **formatting example**, not real measured data. An attempt can fail before any usable Channel exists (such as a DNS failure), so `attempt_id` must be allocated **before** resolution. `Channel.id()` helps correlate logs within one session, but should not serve as an identity across reconnects.

**Cardinality limits:** `attempt_id`, `channel_id`, IPs, dynamic hostnames, request IDs, and raw exception messages vary wildly. Keep them in logs or trace attributes where appropriate; **never** make them standard Prometheus metric labels. Metrics should use bounded label sets such as `endpoint_group`, `phase`, `outcome`, and `error_category`.

## 4. Which Metrics Actually Help Diagnose Problems?

| Suggested Metric | Type | Meaning |
| --- | --- | --- |
| `netty_dns_lookup_duration_seconds` | Histogram | DNS duration distribution by endpoint and outcome |
| `netty_tcp_connect_duration_seconds` | Histogram | Slow connects or timeouts |
| `netty_tls_handshake_duration_seconds` | Histogram | Slow TLS handshakes and failures by error group |
| `netty_connection_attempts_total` | Counter | Initiated attempts grouped by outcome |
| `netty_connection_ready_total` | Counter | Transitions to `READY` |
| `netty_connection_active` | Gauge | Sessions currently in `READY` state |
| `netty_connection_session_duration_seconds` | Histogram | How long sessions stay open before closing |
| `netty_reconnect_attempts_total` | Counter | Retry pressure by upstream and reason |
| `netty_reconnect_delay_seconds` | Histogram | Actual scheduled backoff delays |
| `netty_time_to_recover_seconds` | Histogram | Duration from losing `READY` until `READY` returns |

These names form an **illustrative schema**; if your system has existing conventions, standardize prefixes, units, metric types, and labels before implementation. Duration histograms yield p50/p95/p99 and SLO compliance; counters compute error ratios over windows; gauges show active session counts.

Never look only at averages. DNS p50 of 10 ms alongside p99 of 4 seconds can explain waves of timeouts. A 1% failure rate at massive volume can be far more severe than 50% over 2 attempts. Always read **sample counts, ratios, and latencies together**.

## 5. Netty 4.1 Java Example: Instrumenting DNS, Connect, TLS, and Retry

The example below builds a TLS client connecting to an upstream. It clearly separates the phases:

- Resolves hostnames asynchronously on an `EventLoop` via `DnsNameResolver`.
- Passes the resolved IP address to measure `Bootstrap.connect(...)` independently.
- Tracks `SslHandler.handshakeFuture()` for TLS.
- Attaches a `closeFuture` listener to schedule reconnects when the channel closes.
- Uses `attempt_id` and state guards so one attempt never schedules two retries.
- Logs each phase while mutating all manager state on a single `EventLoop`.

The code requires the Netty 4.1 modules for transport, handlers, DNS resolver, and TLS. The upstream must accept TLS on the configured port; `example.org:443` merely illustrates connection and handshake without sending an HTTP request.

```java
import io.netty.bootstrap.Bootstrap;
import io.netty.channel.Channel;
import io.netty.channel.ChannelFuture;
import io.netty.channel.ChannelFutureListener;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInboundHandlerAdapter;
import io.netty.channel.ChannelInitializer;
import io.netty.channel.ChannelOption;
import io.netty.channel.EventLoop;
import io.netty.channel.EventLoopGroup;
import io.netty.channel.nio.NioEventLoopGroup;
import io.netty.channel.socket.SocketChannel;
import io.netty.channel.socket.nio.NioDatagramChannel;
import io.netty.channel.socket.nio.NioSocketChannel;
import io.netty.handler.ssl.SslContext;
import io.netty.handler.ssl.SslContextBuilder;
import io.netty.handler.ssl.SslHandler;
import io.netty.resolver.dns.DnsNameResolver;
import io.netty.resolver.dns.DnsNameResolverBuilder;
import io.netty.util.concurrent.Future;
import io.netty.util.concurrent.ScheduledFuture;

import javax.net.ssl.SSLParameters;
import java.io.BufferedReader;
import java.io.InputStreamReader;
import java.net.InetAddress;
import java.net.InetSocketAddress;
import java.nio.charset.StandardCharsets;
import java.util.concurrent.ThreadLocalRandom;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicBoolean;

public final class ObservableTlsClient {
    private final EventLoopGroup group = new NioEventLoopGroup(1);
    private final EventLoop loop = group.next();
    private final AtomicBoolean running = new AtomicBoolean(true);
    private final String host;
    private final int port;
    private final DnsNameResolver dns;
    private final SslContext tlsContext;
    private final Bootstrap bootstrap;

    // Following fields are mutated only on loop.
    private long nextAttemptId;
    private int consecutiveFailures;
    private Attempt current;
    private ScheduledFuture<?> retryTimer;

    public ObservableTlsClient(String host, int port) throws Exception {
        this.host = host;
        this.port = port;
        this.dns = new DnsNameResolverBuilder(loop)
            .channelType(NioDatagramChannel.class)
            .queryTimeoutMillis(3_000)
            .build();
        this.tlsContext = SslContextBuilder.forClient().build();

        this.bootstrap = new Bootstrap()
            .group(group)
            .channel(NioSocketChannel.class)
            .option(ChannelOption.CONNECT_TIMEOUT_MILLIS, 5_000)
            .handler(new ChannelInitializer<SocketChannel>() {
                @Override
                protected void initChannel(SocketChannel ch) {
                    SslHandler ssl = tlsContext.newHandler(ch.alloc(), host, port);

                    // Enable certificate hostname verification.
                    SSLParameters params = ssl.engine().getSSLParameters();
                    params.setEndpointIdentificationAlgorithm("HTTPS");
                    ssl.engine().setSSLParameters(params);
                    ssl.setHandshakeTimeoutMillis(8_000);

                    ch.pipeline().addLast("tls", ssl);
                    ch.pipeline().addLast("transportErrors",
                        new ChannelInboundHandlerAdapter() {
                            @Override
                            public void exceptionCaught(
                                    ChannelHandlerContext ctx, Throwable cause) {
                                System.err.println(
                                    "transport_error=" + cause.getClass().getSimpleName());
                                ctx.close();
                            }
                        });
                }
            });
    }

    public void start() {
        loop.execute(this::beginAttempt);
    }

    private void beginAttempt() {
        if (!running.get()) {
            return;
        }

        final Attempt attempt = new Attempt(++nextAttemptId);
        current = attempt;
        final long dnsStart = System.nanoTime();

        Future<InetAddress> resolution = dns.resolve(host);
        resolution.addListener(resolved -> {
            if (current != attempt || !running.get()) {
                return; // Stale attempt result or shutdown.
            }

            logDuration(attempt, "dns", dnsStart, resolved.cause());
            if (!resolved.isSuccess()) {
                scheduleRetry(attempt, "dns_failed");
                return;
            }

            InetAddress ip = (InetAddress) resolved.getNow();
            connectTcp(attempt, ip);
        });
    }

    private void connectTcp(Attempt attempt, InetAddress ip) {
        final long connectStart = System.nanoTime();
        // Address already resolved: connect excludes DNS latency.
        ChannelFuture connect = bootstrap.connect(new InetSocketAddress(ip, port));

        connect.addListener((ChannelFutureListener) established -> {
            if (current != attempt || !running.get()) {
                if (established.isSuccess()) {
                    established.channel().close();
                }
                return;
            }

            logDuration(attempt, "tcp_connect", connectStart,
                established.cause());
            if (!established.isSuccess()) {
                scheduleRetry(attempt, "tcp_connect_failed");
                return;
            }

            Channel channel = established.channel();
            attempt.channel = channel;

            // Centralize reconnect scheduling in a single close listener.
            channel.closeFuture().addListener((ChannelFutureListener) closed -> {
                if (attempt.ready) {
                    logDuration(attempt, "session", attempt.readyNanos, null);
                }
                scheduleRetry(attempt, "channel_closed");
            });

            // TCP is up; TLS may already be starting asynchronously.
            final long tlsStart = System.nanoTime();
            SslHandler ssl = channel.pipeline().get(SslHandler.class);
            ssl.handshakeFuture().addListener(handshake -> {
                if (current != attempt || !running.get()) {
                    channel.close();
                    return;
                }

                logDuration(attempt, "tls_handshake",
                    tlsStart, handshake.cause());
                if (!handshake.isSuccess()) {
                    channel.close(); // closeFuture schedules retry once.
                    return;
                }

                // Do not report READY if session closed or retry scheduled
                // while TLS callback completed.
                if (attempt.retryScheduled || !channel.isActive()) {
                    return;
                }

                attempt.ready = true;
                attempt.readyNanos = System.nanoTime();
                consecutiveFailures = 0;
                logDuration(attempt, "attempt_to_ready",
                    attempt.startedNanos, null);
                System.out.printf("attempt=%d phase=ready outcome=success%n",
                    attempt.id);
            });
        });
    }

    private void scheduleRetry(Attempt attempt, String reason) {
        if (!running.get() || current != attempt || attempt.retryScheduled) {
            return;
        }

        attempt.retryScheduled = true;
        consecutiveFailures = Math.min(consecutiveFailures + 1, 6);
        long baseMs = Math.min(30_000L,
            1_000L << Math.min(consecutiveFailures - 1, 5));
        long delayMs = ThreadLocalRandom.current()
            .nextLong(baseMs / 2, baseMs + 1);

        System.out.printf(
            "attempt=%d phase=reconnect reason=%s retry=%d delay_ms=%d%n",
            attempt.id, reason, consecutiveFailures, delayMs);

        retryTimer = loop.schedule(
            this::beginAttempt, delayMs, TimeUnit.MILLISECONDS);
    }

    private static void logDuration(
            Attempt attempt, String phase, long startNanos, Throwable error) {
        long durationMs = TimeUnit.NANOSECONDS.toMillis(
            System.nanoTime() - startNanos);
        String outcome = error == null ? "success" : "failure";
        String errorType = error == null ? "none"
            : error.getClass().getSimpleName();

        System.out.printf(
            "attempt=%d phase=%s outcome=%s duration_ms=%d error_type=%s%n",
            attempt.id, phase, outcome, durationMs, errorType);
    }

    // Call only from management/main thread, never from the EventLoop.
    public void stop() {
        running.set(false);
        loop.submit(() -> {
            if (retryTimer != null) {
                retryTimer.cancel(false);
                retryTimer = null;
            }
            if (current != null && current.channel != null) {
                current.channel.close();
            }
            dns.close();
        }).syncUninterruptibly();

        group.shutdownGracefully().syncUninterruptibly();
    }

    private static final class Attempt {
        final long id;
        final long startedNanos = System.nanoTime();
        Channel channel;
        boolean ready;
        boolean retryScheduled;
        long readyNanos;

        Attempt(long id) {
            this.id = id;
        }
    }

    public static void main(String[] args) throws Exception {
        ObservableTlsClient client = new ObservableTlsClient("example.org", 443);
        try {
            client.start();
            System.out.println("Press Enter to stop.");
            new BufferedReader(
                new InputStreamReader(System.in, StandardCharsets.UTF_8))
                .readLine();
        } finally {
            client.stop();
        }
    }
}
```

### Understanding the Example's Scope

This is a minimal instrumentation sample using `System.out.printf` so learners can see phase timings and transitions; in production, replace it with structured loggers, histograms/counters, and tracing. Never emit raw payloads, tokens, or huge stack traces on every retry. Avoid heavy synchronous logging on the EventLoop under high load.

**Separate DNS:** `DnsNameResolver` runs asynchronously, calling `connectTcp` only after resolution succeeds. The demo picks one `InetAddress`; production clients may need multiple A/AAAA records, fallback addresses, IPv6/IPv4 handling, DNS caching/TTL, and multi-address connection policies. A successful DNS lookup does not guarantee TCP to that IP will succeed.

**Verified TLS:** `SslContextBuilder.forClient()` uses the environment's default trust store. The example also enables `HTTPS` endpoint identification on `SSLEngine` to verify hostnames against certificates and passes the host to `newHandler` for SNI when applicable. Never disable certificate verification just to "fix" handshake failure metrics. For mTLS upstreams, configure client certificates and categorize failures by cause.

**TLS milestone:** the demo starts timing right after `connectFuture` succeeds. TLS may have kicked off very close to that instant; the measurement represents *connect-complete to handshake-complete*, which is suitable for illustration. For stricter handshake timing, capture the start timestamp when `SslHandler` actually begins handshaking and stop on `handshakeFuture` or `SslHandshakeCompletionEvent`. Never roll DNS + connect into `tls_handshake_duration`.

**Exactly-once retry:** DNS failures and TCP connect failures call `scheduleRetry()` directly. Once TCP connects, TLS failures and peer closes close the channel and let `closeFuture` call `scheduleRetry()`. `retryScheduled` prevents duplicate scheduling. `current != attempt` and `running=false` ignore late callbacks from old sessions after shutdown. `group` uses one `EventLoop` to serialize manager fields; scaling across multiple EventLoops requires a dedicated management executor or proper synchronization.

**Important limitation:** the example retries even on TLS failures to demonstrate phase tracking, yet production systems must **classify permanent errors** such as invalid certificates, hostname mismatches, or misconfigured auth. Those errors should halt or switch retry policy per operations. Moreover, the demo does not yet track outage recovery time or run an application handshake/health check; add those if your app defines `READY` beyond TLS.

## 6. When to Use Pipeline Events, Futures, and Callbacks

Netty provides several hooks for observing one connection, each answering a different question:

| Hook | Question Answered | Pitfall |
| --- | --- | --- |
| `Bootstrap.connect(...).addListener(...)` | Did TCP connect succeed or fail? | Excludes DNS time if DNS is measured separately |
| `channelActive()` | Is the Channel active at transport layer? | Fires before TLS authentication finishes |
| `SslHandler.handshakeFuture()` | Did TLS handshake complete or error? | Not a business request result |
| `SslHandshakeCompletionEvent` | Observe handshake completion inside pipeline | Place handler properly; avoid double-counting with handshake future |
| `channelInactive()` | Is the Channel no longer active? | Does not always explain root cause |
| `channel.closeFuture()` | Did the Channel close so manager may retry? | Never schedule retries from multiple hooks |
| `exceptionCaught(ctx, cause)` | Which exception hit the pipeline? | Not every disconnect triggers this callback |
| `IdleStateHandler` / `IdleStateEvent` | How long with no read/write activity? | Idle does not prove peer death; pair with heartbeat/timeout |

**Never double-count a failure.** When a TLS connection fails, you may observe `handshakeFuture` failure, `exceptionCaught`, and `channelInactive`. All are useful events, yet the "TLS handshake failure" counter must increment **once per attempt**, while close is a separate transition. Model a state machine (DNS → TCP → TLS → READY → CLOSED) with a single place recording phase outcomes.

When using `SslHandshakeCompletionEvent`, ensure the handler is positioned where `userEventTriggered()` actually arrives rather than being swallowed upstream. Observing handlers should forward via `ctx.fireUserEventTriggered(evt)` unless the protocol explicitly intends to consume the event.

## 7. Error Classification Points to the Right Fix

| Symptom | Possible Error Group | Verification Steps |
| --- | --- | --- |
| `UnknownHostException`, NXDOMAIN, DNS query timeout | DNS, naming config, resolver, cache | Check hostname, DNS servers, TTL, and query logs |
| `ConnectTimeoutException` | TCP failed to complete before deadline | Check routing, firewall, upstream load, packet loss |
| `ConnectException: Connection refused` | No listener, closed port, or peer rejected | Check port, deployment, and upstream readiness |
| TLS `SSLHandshakeException` | Certificate chain, trust, hostname, protocol, or cipher mismatch | Inspect chain, expiry, hostname, SNI, mTLS, TLS policy |
| TCP succeeds, TLS times out | Peer ignores handshake, network/CPU/overload | Inspect TLS stage, peer status, and event-loop lag |
| TLS succeeds, app handshake fails | Authentication, version, protocol framing | Log explicit app error codes, timeouts, and correlation ID |
| `channelInactive` minutes after `READY` | Peer close, idle timeout, network drop, app timeout | Correlate heartbeats, read/write logs, timeouts, prior errors |
| Repeatedly reconnects to READY then drops | Unstable upstream, idle policy, auth/health failure | Check session lifetimes and reconnect rates |

Exceptions are signals for **classification**, not proof of root cause. For example, a TCP timeout might reflect a firewall, routing, upstream saturation, or a stalled local EventLoop. An `SSLHandshakeException` wraps various causes; log normalized error groups and correlate with server logs while keeping private keys, raw certificates, and sensitive data out of logs.

Systems talking to many upstreams should separate **pre-READY failures** from **post-READY closes** on dashboards, distinguishing deployment/certificate breaks from mid-session network instability.

## 8. Tracing an Attempt and a Reconnect Cycle

Metrics reveal trends; logs explain specific events; distributed traces map execution across components. For a Netty client, spans can look like:

```text
connection.attempt  [attempt_id=7642, endpoint=orders-primary]
  dns.resolve       [status=OK, duration=12ms]
  tcp.connect       [status=OK, duration=38ms]
  tls.handshake     [status=OK, duration=71ms]
  app.handshake     [status=OK, duration=25ms]
  ready             [event]
... session active ...
connection.closed   [event, reason=peer_close]
reconnect.delay     [retry_index=1, delay_ms=850]
connection.attempt  [attempt_id=7643, ...]
```

This illustrates structure only. Make each attempt its own span and connect retries from the same outage using **span links** or a `recovery_group_id` attribute rather than keeping one span open across days. Business requests sent over a `READY` connection need their own trace contexts; never treat all requests sharing one TCP connection as one business trace.

Key practices:

- Start the attempt span **before DNS**; end it upon `READY` or failure. Record retry delays as separate metrics/logs/events.
- When both TLS and app auth exist, record them as two distinct steps.
- Sampling: retain failed/slow attempts at reasonable rates; avoid flooding traces/logs during an upstream retry storm.
- Keep raw IPs, random hostnames, tokens, credentials, and sensitive certificate contents out of span attributes.
- If context starts on another thread, propagate it across async callbacks via your tracing library's context propagation rather than expecting `ThreadLocal` to follow onto another `EventLoop`.

## 9. Practical Dashboards and Alerts

A practical dashboard can organize these rows:

| Group | Charts / Questions | Action When Abnormal |
| --- | --- | --- |
| DNS | Query count, failure rate, p95/p99 latency | Inspect resolver, cache misses, upstream DNS, domain config |
| TCP | Connect success rate, refused/timeout counts, latency | Check network, ports, deploys, upstream saturation |
| TLS | Handshake success rate, latency, error category | Check certificates, SNI, TLS versions, mTLS |
| Session | `READY` gauge, session lifetime, close causes | Check network drops, idle policies, restarts, churn |
| Recovery | Reconnect rate, retry index, delays, time-to-recover | Check retry storms, backoff, outages, circuit breakers |
| Runtime | Event-loop lag, task queues, direct memory, pending writes | Catch internal stalls before blaming the network |

Alert thresholds must reflect SLAs and traffic volume. A *hypothetical* example is paging when TCP connect failure ratio exceeds 5% over 5 minutes **with** at least 100 attempts, or when p99 TLS handshake breaches an SLO threshold. Minimum sample conditions avoid noisy pages on low traffic.

For clients holding a single long-lived connection, "connect success rate" lacks sample volume to measure availability. Track **time in `READY`**, **time offline**, **time-to-recover**, and impact on actual requests. Also, when an endpoint fails, simultaneous client reconnects create secondary thundering herds; monitor jitter/backoff and consider global reconnect rate limits.

## 10. Testing Instrumentation and Failure Cases

| Scenario | Events / Metrics Expected |
| --- | --- |
| DNS resolves cleanly | `dns` success, DNS duration; proceeds to `tcp_connect` |
| DNS fails/times out | `dns` failure/timeout counted once, no fake TCP success, retry scheduled |
| Port refused | `tcp_connect` failure, matching error category, no TLS success |
| TCP timeout | Connect duration near configured timeout; retry backs off |
| Untrusted cert or wrong hostname | `tls_handshake` failure; does not enter `READY` |
| Slow TLS server | TLS timeout recorded separately; does not inflate DNS or TCP latency |
| TLS succeeds | Single `READY` transition, `attempt_to_ready` metric |
| Peer closes after `READY` | Session duration and close event; retry scheduled once |
| TLS callback and close race | No duplicate retries or duplicate handshake failures |
| A/AAAA changes, cache hits/misses | Metrics do not misrepresent every lookup as a wire DNS query |
| `stop()` called during retry | Timer cancelled, no new attempts, `EventLoopGroup` closed |
| 100 clients drop together | Reconnect delays spread via jitter instead of synchronizing |
| EventLoop blocked by handler | Event-loop lag climbs; phase latencies may also climb |

At unit scale, verify the state machine and retry logic using fake resolvers/connect futures, or `EmbeddedChannel` for pipeline events like `SslHandshakeCompletionEvent`. Remember `EmbeddedChannel` does not simulate real DNS/TCP/TLS or advance clocks to deadlines; write integration tests against a real test TLS server with valid/invalid certs and controlled network faults to prove phase ordering, timeouts, and cleanup.

In tests, assert not just that "connect failed" was logged, but that **each attempt is counted once per phase**, late callbacks never mutate newer attempts, listeners/timers are released after `stop()`, and no `sync()/await()/Thread.sleep()` runs on EventLoop callbacks.

## 11. Common Observability Pitfalls

| Implementation Mistake | Consequence | Fix |
| --- | --- | --- |
| Timing only `connect()` to `channelActive()` | Misses DNS, TLS, and app handshake | Define and time every phase |
| Subtracting `currentTimeMillis()` for latency | System clock adjustments corrupt durations | Use `System.nanoTime()` for elapsed intervals |
| Putting `attempt_id`, IP, or channel ID in metric labels | Cardinality explodes, inflating RAM/cost | Put IDs in logs/traces; keep metric labels bounded |
| Counting exception, TLS fail, and close as 3 connect failures | Inflates failure ratios | Per-phase counters and consistent state transitions |
| Treating `channelActive()` as a secure connection | Reports `READY` before TLS authentication | Wait for `handshakeFuture()` and app handshake |
| Retrying in both `exceptionCaught` and `closeFuture` | Parallel connects and retry storms | Single connection manager owns retries |
| Immediate reconnect without backoff | Hammers failing upstream | Exponential backoff with jitter and cap |
| Logging full stack traces per retry | Stalls EventLoop and floods logging | Categorize errors, rate-limit logs, sample traces |
| Failing to track offline duration | Looks healthy if fast retries hide lack of `READY` | Measure `READY` availability and time-to-recover |

## 12. Self-Assessment Questions

1. Why does a successful `ChannelFuture` from `Bootstrap.connect(...)` not prove the TLS handshake succeeded?
2. If DNS takes 2 seconds, TCP connect takes 10 ms, and TLS takes 200 ms, how must timestamps be placed so DNS is not folded into TCP latency?
3. When `SslHandler.handshakeFuture()` fails and `channelInactive()` also fires, which metrics should increment and how do you avoid double-counting?
4. Why does `attempt_id` belong in logs and traces rather than histogram labels?
5. Why measure `time-to-recover` and time in `READY` for clients with long-lived connections?
6. How do you verify that backoff and jitter actually spread out retry storms when many clients lose connectivity together?
7. In what situations should an application handshake after TLS be instrumented as a distinct phase?

**Key takeaway:** Effective Netty connection observability measures each step—**DNS → TCP connect → TLS handshake → application READY → session close → reconnect**—correlating events with an attempt identity and consistent callback management. Metrics show trends, logs explain specific errors, and traces join the phases; all must use monotonic timing, keep cardinality low, and never stall the EventLoop.
