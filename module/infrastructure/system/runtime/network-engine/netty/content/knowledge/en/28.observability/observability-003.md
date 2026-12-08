# Open Connections, Creation Rate, and Failure Ratio in Netty

## 1. Why Measure These Three Signals?

A Netty service can continue answering some requests even as its ability to accept new connections degrades. Conversely, a rapid rise in open connections might reflect healthy user growth, or it might indicate clients failing to close connections, broken reconnect logic, idle connections lingering too long, or the server approaching resource limits.

In asynchronous client/server operations, three signals must be read together:

1. **Open/active connections:** at the moment of observation, how many connection channels are currently active?
2. **Connection creation/accept rate:** how many new connections per second are being established or accepted by Netty?
3. **Connection failure ratio:** out of an observable set of connection attempts, what percentage ended in failure?

These signals complement latency, throughput, pending task counts, CPU usage, direct memory, and `EventLoop` health. They help pinpoint whether failures happen on the TCP ingress path, during TLS setup, during authentication, or inside business processing.

**Measurement scope must be declared upfront.** A Netty service that both listens for client connections and opens connections to backends has two distinct directions: inbound and outbound. Never add successful server accepts together with failed client `Bootstrap.connect()` attempts and call the result "connection failure ratio."

## 2. Exact Definition of Each Metric

| Logical Metric | Type | When Updated? | Meaning and Limitations |
|---|---|---|---|
| `netty.connections.open` | Gauge | Increment on `channelActive`, decrement on `channelInactive` or if the handler is removed before the channel closes | Number of `Channel` instances recorded as active at sample time; does not imply authenticated or TLS handshake succeeded |
| `netty.connections.accepted` | Counter | Server child channel fires `channelActive` | Inbound connections that reached the active milestone in Netty; does not count SYNs dropped before creating a `Channel` |
| `netty.connect.attempts{result="success"}` | Counter | `ChannelFuture` of a `Bootstrap.connect()` call succeeds | Outbound attempts that succeeded at the TCP stage |
| `netty.connect.attempts{result="failure"}` | Counter | `ChannelFuture` fails or connect call throws synchronously | Outbound attempts that failed at the defined measurement point |
| `netty.tls.handshakes{result="success\|failure"}` | Counter | `SslHandshakeCompletionEvent` is fired | Health of the TLS stage; distinct from TCP connection failure ratio |
| `netty.connections.closed` | Counter, optional | Counted channel transitions to inactive | Analyzes churn and connection lifetime; track close reasons via separate signals if classification is needed |

A **Gauge** can go up or down; a **Counter** only increases and normally resets to 0 on process restart. At any point in time, one `Channel` may contribute at most **one unit** to the gauge. Each outbound attempt may contribute at most **one final outcome** to the `success/failure` counter set.

Do not label `channelRegistered` as "connection established": registration only means the `Channel` has registered with an `EventLoop`. Likewise, `channelActive` marks an active transport state—it does not prove the peer completed TLS, login, or business data exchange.

### 2.1. Which Layers Are Observed?

```mermaid
flowchart LR
    A[Client sends SYN] --> B[TCP kernel / accept queue]
    B --> C[Netty creates and registers child Channel]
    C --> D[channelActive: inbound accepted + open]
    D --> E[TLS handshake if configured]
    E --> F[Authentication / application protocol]
    F --> G[channelInactive: open - 1]
    B -. SYN drop / backlog overflow .-> H[OS / network device metrics]
```

Netty receives events once the socket/channel appears in its runtime. If a TCP handshake is dropped due to a full backlog, firewall, or packet loss prior to accept, standard Netty listeners **have no `Channel` on which to emit a failure event**. To measure those failures, combine kernel metrics, load balancers, reverse proxies, or active client-side connection probes.

## 3. Calculating and Interpreting the Numbers

Let `O(t)` be the number of open connections, `A(t)` the counter of inbound connections reaching active, and `C(t)` the counter of closed connections. Over a measurement interval from `t1` to `t2`:

\[
O(t_2) \approx O(t_1) + \Delta A - \Delta C
\]

The approximation symbol reminds us that samples are not necessarily taken atomically at the exact same instant, connections may close while the pipeline is changing, and the process may restart. When lifecycle tracking is accurate on a single instance, the identity holds across event order.

**Inbound creation rate** over a window of `T` seconds:

\[
r_{accept}(T) = \frac{A(t)-A(t-T)}{T}
\]

The unit is usually **connections/sec**. Multiply by 60 to display connections/min. This measures *successful establishment as seen by Netty*, not raw TCP SYN arrivals at the port.

For outbound connections, use **completed attempts** within the same window:

\[
failure\_ratio(T) =
\frac{F(T)}{S(T)+F(T)}
\times 100\%
\]

Where `S(T)` is the count of successful connect outcomes and `F(T)` is the count of failed outcomes. In-flight pending connect calls are not in the denominator. A separate **failure rate** `F(T)/T` in failures/sec can also be computed; that rate differs from the percentage failure ratio.

For example, an instance starts with 240 open connections. Over one minute, 120 new inbound channels become active and 105 old channels close. At the end of the minute, there are roughly **255 open connections**; the average accept rate is **2 connections/sec**. In the same minute, the Netty client finishes 200 outbound connects—188 succeed and 12 fail—giving an outbound failure ratio of **6%**. Never use the 120 inbound accepts as the denominator for the 12 outbound failures.

In low-traffic systems, 1 failure out of 2 attempts = 50% easily triggers false alerts; always check **sample size and measurement window**. During restarts, counters reset, so use counter-aware functions such as `rate()` or `increase()` instead of subtracting two samples across different process lifetimes.

## 4. Attaching Metrics to the Netty Lifecycle

### 4.1. Inbound Measurement Placement

With `ServerBootstrap`, attach the handler to the **child channel pipeline** via `childHandler`. The listening channel (`ServerChannel`) and each accepted client channel have separate lifecycles. Placing a metric handler only on the listening channel's pipeline will not report connected client counts.

Typical milestones:

- `channelActive`: record that an inbound connection became active.
- `channelInactive`: remove that connection from the open count.
- `exceptionCaught`: an error occurred on the pipeline; an exception after minutes of activity does not mean TCP connection establishment failed.
- `SslHandshakeCompletionEvent`: record TLS outcome if `SslHandler` is present.
- `IdleStateEvent`: signals idle time per `IdleStateHandler` configuration; does not mean the connection is closed until a close operation and its lifecycle event occur.

Because callbacks execute across multiple `EventLoop` threads, shared aggregate counters must be **thread-safe**. Never block an `EventLoop` to ship metrics over the network or file I/O; let the metrics backend collect asynchronously.

### 4.2. Java Example with Netty and Micrometer

The following example uses Netty 4.x and Micrometer. Logical metric names use dots; when exported to Prometheus they typically become `netty_connections_open`, `netty_connections_accepted_total`, and `netty_connect_attempts_total`. A single `ConnectionMetrics` instance is shared across **one application instance**, while each inbound channel receives **its own handler instance** to hold per-channel state.

```java
import io.micrometer.core.instrument.Counter;
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Tags;
import io.netty.bootstrap.Bootstrap;
import io.netty.channel.ChannelFuture;
import io.netty.channel.ChannelFutureListener;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInboundHandlerAdapter;

import java.net.SocketAddress;
import java.util.concurrent.atomic.AtomicInteger;

public final class ConnectionMetrics {
    private final AtomicInteger openConnections;
    private final Counter acceptedConnections;
    private final Counter connectSucceeded;
    private final Counter connectFailed;

    public ConnectionMetrics(MeterRegistry registry) {
        // Keep a strong reference to the object that the Gauge reads.
        openConnections = registry.gauge(
            "netty.connections.open",
            Tags.of("listener", "public"),
            new AtomicInteger()
        );

        acceptedConnections = Counter.builder("netty.connections.accepted")
            .tag("listener", "public")
            .register(registry);

        connectSucceeded = Counter.builder("netty.connect.attempts")
            .tag("target_group", "backend")
            .tag("result", "success")
            .register(registry);

        connectFailed = Counter.builder("netty.connect.attempts")
            .tag("target_group", "backend")
            .tag("result", "failure")
            .register(registry);
    }

    // Create a NEW handler for each server child Channel.
    public ChannelInboundHandlerAdapter inboundHandler() {
        return new ChannelInboundHandlerAdapter() {
            private boolean counted;

            private void removeFromOpenGauge() {
                if (counted) {
                    counted = false;
                    openConnections.decrementAndGet();
                }
            }

            @Override
            public void channelActive(ChannelHandlerContext ctx) {
                if (!counted) {
                    counted = true;
                    openConnections.incrementAndGet();
                    acceptedConnections.increment();
                }
                ctx.fireChannelActive();
            }

            @Override
            public void channelInactive(ChannelHandlerContext ctx) {
                removeFromOpenGauge();
                ctx.fireChannelInactive();
            }

            @Override
            public void handlerRemoved(ChannelHandlerContext ctx)
                    throws Exception {
                // Compensate count if pipeline removes handler while Channel is still active.
                removeFromOpenGauge();
                super.handlerRemoved(ctx);
            }
        };
    }

    // Funnel all outbound connect calls through this single point.
    public ChannelFuture connect(Bootstrap bootstrap, SocketAddress remote) {
        final ChannelFuture future;
        try {
            future = bootstrap.connect(remote);
        } catch (RuntimeException e) {
            connectFailed.increment();
            throw e;
        }

        future.addListener((ChannelFutureListener) completed -> {
            if (completed.isSuccess()) {
                connectSucceeded.increment();
            } else {
                connectFailed.increment();
            }
        });
        return future;
    }
}
```

Install into the server's child pipeline before business logic handlers:

```java
ConnectionMetrics metrics = new ConnectionMetrics(meterRegistry);

serverBootstrap.childHandler(new ChannelInitializer<SocketChannel>() {
    @Override
    protected void initChannel(SocketChannel ch) {
        ch.pipeline().addLast("connectionMetrics", metrics.inboundHandler());

        // TLS, codec, and business handlers are added next here.
        // Do not share the same inboundHandler() instance across multiple Channels.
    }
});
```

The `ChannelInitializer` snippet assumes `serverBootstrap` is already configured with `EventLoopGroup` instances, channel class, and application-provided `meterRegistry`. For outbound connections, call `metrics.connect(bootstrap, remote)` on every connection-creation path you intend to measure, including retries and reconnects; if another path invokes `bootstrap.connect` directly, counters will undercount.

Key implementation details:

- `counted` lives on each `Channel`'s handler, preventing double decrements if `handlerRemoved` runs after `channelInactive`. Lifecycle callbacks for a given channel are serialized by its `EventLoop`; `AtomicInteger` protects the total across concurrent channels.
- `channelActive` is forwarded via `ctx.fireChannelActive()`; omitting propagation can prevent downstream handlers from receiving lifecycle events.
- The gauge retains a strong reference to `AtomicInteger`; registering a temporary object that gets garbage-collected can cause some registries to emit `NaN` or stop updating.
- The example assumes the handler is installed **before the child channel becomes active** and that multiple layers do not increment the same gauge for the same socket. When adding instrumentation to an already-active pipeline, synchronize the initial state accordingly.
- Each outbound connect produces exactly one final outcome. If `connect()` throws synchronously due to invalid configuration/input, the example records it under failure; in practice, you can add a **normalized** error-type tag with a bounded value set to distinguish config errors from network failures.

**Do not update the open-connections gauge in `channelRead` or per message.** A single connection can carry millions of messages; open connection count is a channel-lifecycle property, not packet volume.

### 4.3. When Using TLS

TCP active and TLS handshake success are separate milestones. You can count `SslHandshakeCompletionEvent` in a handler **placed after `SslHandler`**:

```java
@Override
public void userEventTriggered(ChannelHandlerContext ctx, Object event) {
    if (event instanceof SslHandshakeCompletionEvent) {
        SslHandshakeCompletionEvent handshake =
            (SslHandshakeCompletionEvent) event;
        if (handshake.isSuccess()) {
            tlsSucceeded.increment();
        } else {
            tlsFailed.increment();
        }
    }
    ctx.fireUserEventTriggered(event);
}
```

In this snippet, `tlsSucceeded` and `tlsFailed` are pre-registered `Counter` instances; this illustrates extending the setup for TLS. Place a TCP-measuring handler before `SslHandler`, and the TLS-outcome handler after `SslHandler`, to capture both event types cleanly. Compute the handshake failure ratio only over **completed handshakes with a result**; overdue handshakes require explicit timeouts and close handling. Application authentication errors require their own separate counters.

## 5. Querying and Visualizing in Prometheus

Assume the application exports metrics via a Prometheus-compatible registry with `job` and `instance` labels added on scrape. The queries below use standard Micrometer-exported names; verify the actual names on your `/metrics` endpoint in production.

**Open inbound connections across all instances:**

```promql
sum(netty_connections_open{listener="public"})
```

**Inbound connection accept rate in connections/sec over 5 minutes:**

```promql
sum(rate(netty_connections_accepted_total{listener="public"}[5m]))
```

**Accept rate in connections/min:**

```promql
60 * sum(rate(netty_connections_accepted_total{listener="public"}[5m]))
```

**Outbound connect failure ratio to the backend group (0–1):**

```promql
sum(rate(netty_connect_attempts_total{
  target_group="backend", result="failure"
}[5m]))
/
sum(rate(netty_connect_attempts_total{
  target_group="backend", result=~"success|failure"
}[5m]))
```

Multiply by 100 for percentage. **When no attempts have completed**, the denominator is 0 or absent: dashboards should display "insufficient samples" rather than turning it into an artificial 0% or 100%. For ratio-based alerts, add a minimum completed-attempts condition.

**Failed outbound connects over 10 minutes:**

```promql
sum(increase(netty_connect_attempts_total{
  target_group="backend", result="failure"
}[10m]))
```

**Outbound connection failure rate in failures/sec:**

```promql
sum(rate(netty_connect_attempts_total{
  target_group="backend", result="failure"
}[5m]))
```

For counters, `rate()` computes the per-second average rate and `increase()` estimates total increments over the window while handling counter resets. For the open-connections gauge, read the current value, `max_over_time()` for peaks, or `avg_over_time()` for averages; never apply counter `rate()` as if a gauge were a counter.

A clean dashboard places three panels side by side: **Open channels** (gauge), **Accepted/s** (counter rate), and **Outbound connect failure %** (ratio). Separate inbound and outbound via clear names or labels, and cross-reference CPU, file descriptors, direct memory, TLS errors, and reconnect counts.

## 6. Reasoning from Metric Correlations

| Observation | Hypotheses to Check | Next Verification |
|---|---|---|
| Open up, accepted/s up, errors low | Legitimate load growth or many concurrent short-lived connections | Compare actual clients, requests/s, and OS resources |
| Open rising steadily, accepted/s low, few closes | Long-lived connections, missing idle timeout, or clients holding sockets open | Check connection age, idle state, file descriptors, and close counts |
| Open nearly flat yet accepted/s very high | Churn: many channels opening and closing rapidly | Measure closed/s, lifetime, and client retry/backoff behavior |
| Accepted/s drops sharply, client connect errors rise | Server overloaded, accept queue full, or network issue in front of Netty | Inspect backlog, kernel TCP counters, LB, and CPU/GC |
| Outbound failure % up, inbound open normal | Backend unavailable, DNS, routing, or timeout | Break down by target, error type, connect latency, and backend health |
| Outbound TCP failure low yet TLS failure high | TCP connects, but certificate, TLS version, SNI, or handshake fails | Inspect `SslHandshakeCompletionEvent`, timeouts, and redacted logs |
| Open drops abruptly, counters reset to 0 | Process restart, deploy, scrape loss, or network flap | Check uptime/process start, deploy events, and instance status |

A steady gauge does not guarantee system health: 5,000 open connections could correspond to 50,000 accepts and 50,000 closes per minute. That is why **churn** and connection lifetime must be observed alongside current open count.

With multiple instances, first inspect metrics **by `instance`** to spot an outlier node, then examine the cluster aggregate. Averaging per-instance error percentages is misleading if traffic varies across nodes: the cluster failure ratio must be **total failures / total completed attempts**, never the arithmetic mean of per-instance percentages.

## 7. Alerting Tied to Real Traffic

Thresholds depend on system capacity, client behavior, and service objectives. Example experimental alert for the backend group: outbound failure ratio exceeds **5%**, with at least **100 completed connects in 10 minutes**, sustained for **5 minutes**:

```yaml
groups:
  - name: netty-connectivity
    rules:
      - alert: NettyOutboundConnectFailureHigh
        expr: |
          (
            sum(increase(netty_connect_attempts_total{
              target_group="backend",result="failure"
            }[10m]))
            /
            sum(increase(netty_connect_attempts_total{
              target_group="backend",result=~"success|failure"
            }[10m]))
          ) > 0.05
          and
          sum(increase(netty_connect_attempts_total{
            target_group="backend",result=~"success|failure"
          }[10m])) >= 100
        for: 5m
        labels:
          severity: warning
        annotations:
          summary: "High outbound connection failure ratio to backend"
```

This threshold is an illustrative example showing how to avoid paging on tiny sample sizes—not a universal SLO for every service. Other alerting patterns:

- Open channels reach a significant fraction of verified resource limits (file descriptors, direct memory, sockets) while continuing to climb.
- Accepted/s drops abnormally relative to baseline, **accompanied by** client error signals or load balancer drops; do not treat naturally lower user traffic as an outage.
- Churn spikes alongside elevated latency or retry counts, even if the open gauge stays nearly flat.
- TLS handshake failures rise with sufficient sample volume, alerted separately from TCP connect failures.

Alerts should specify a time window, minimum sample threshold, connection-group labels, and links to relevant dashboards, traces, and logs. Consider post-deploy grace periods and ensure terminated instances are excluded from total open connection sums.

## 8. Common Measurement Pitfalls

### 8.1. Wrong Denominator

Never divide `exceptionCaught` by `channelActive`: exceptions can arise during processing on long-lived connections, or multiple exceptions can occur on a single channel. Never divide TLS errors by TCP SYN counts, as those are two different event sets. Define success and failure at the **same stage and over the same attempt set** before computing a ratio.

### 8.2. Double-Counting or Dropping Channels

Incrementing the gauge in both `channelRegistered` and `channelActive` produces wrong counts. Decrementing in `exceptionCaught` and again in `channelInactive` can drive the gauge negative. Handlers added after a channel is already active may miss the initial `channelActive`; dynamically removed handlers that fail to compensate leak the metric. Choose the exact observation points, guard the decrement path, and test pipeline mutations.

### 8.3. High-Cardinality Labels

Never attach `channelId`, arbitrary client IP/port, session ID, or user ID as Prometheus labels: each distinct value creates a new time series, consuming excessive RAM and storage. Stick to bounded value sets such as `listener`, `direction`, `target_group`, `result`, and `protocol`; keep detailed error context in sampled, privacy-controlled logs/traces.

### 8.4. Confusing Reconnects with New Traffic

A single client without exponential backoff can attempt 10 connections in 2 seconds. A surge in creation rate and failures does not necessarily mean more users. Correlate retry counts, backoff, connect latency, and circuit-breaker state. For long-lived connections like WebSockets, open connection count reflects active sessions better than accepted/s; for short-lived RPCs, accepted/s and churn can be more informative.

### 8.5. Confusing Netty Signals with OS Socket State

Active `Channel` count does not fully represent TCP `TIME_WAIT`, `CLOSE_WAIT`, backlog queues, SYN drops, or total host file descriptors. When investigating connection acceptance issues, cross-reference application metrics with `ss -s`, `ss -tan`, `/proc/net/netstat` (on Linux), LB stats, and `ulimit -n` limits. Tools and field names vary by OS; interpret according to the target environment.

## 9. Verifying Instrumentation

Run in a test environment with two or more `EventLoop` threads and controllable traffic:

1. **Single inbound connection:** open one TCP client; open gauge increases by 1, accepted counter increases by 1. Client closes; gauge returns to its prior value.
2. **Concurrent connections:** open `N` clients simultaneously; gauge reaches approximately `N` while all are open and returns to 0 after all close (assuming no other connections).
3. **Close due to error or timeout:** close `Channel` after `IdleStateEvent` or exception; gauge decrements exactly once and never goes negative.
4. **Outbound success and failure:** connect to a listening endpoint and a refusing endpoint; each outcome increments only one counter (`success` or `failure`).
5. **TLS failure:** use a test client with incompatible handshake settings; verify TLS failures increment without being misclassified as TCP connect failures.
6. **Pipeline removal/modification:** modify or remove handlers while a channel is active; open count neither sticks nor double-decrements.
7. **Process restart:** counters reset to 0; charts using `rate`/`increase` do not show resets as negative traffic or bogus spikes.

`EmbeddedChannel` can test lifecycle handlers and event propagation, but remember that `EmbeddedChannel` auto-registers and activates on construction; avoid firing a second synthetic `channelActive` and mistaking it for two real socket opens. Integration tests with real sockets are required to validate `ChannelFuture` completion timing, TCP connect errors, and TLS handshakes.

## 10. Operational Practice Lab

Suppose a Netty gateway runs 3 instances, each accepting TCP connections from users and maintaining outbound connections to backend services.

**Step 1 — Define scope:** name the three core metrics, specify inbound vs. outbound, lifecycle milestones, and allowed labels.

**Step 2 — Instrument:** install the inbound handler in the child pipeline, attach listeners to all outbound `Bootstrap.connect()` calls, and separate TLS metrics if TLS is enabled.

**Step 3 — Dashboard:** display open connections per instance, cluster-wide accepted/s, and outbound connect failure % with denominator. Add closes/sec and file-descriptor charts as needed.

**Step 4 — Simulate scenarios:** ramp up open connections, generate rapid open/close churn, temporarily stop the backend, and trigger TLS failures. Observe which signals change and which stay flat.

**Step 5 — Write a runbook:** when outbound failure % spikes, check the backend group and denominator, then inspect timeouts/DNS/LB; when open rises steadily, check idle timeouts and resources; when accepted/s drops unusually, compare kernel stats and client connectivity.

Self-check questions:

1. Why is `channelActive` insufficient to measure TCP connections rejected before accept?
2. Why shouldn't 20 failures out of 40 outbound connects be combined with 1,000 inbound accepts?
3. Why can an unchanging open gauge alongside a 10× jump in accepted/s still indicate an incident?
4. When all counters reset to 0 during a fresh deploy, which queries accurately compute rates?
5. To compute a "TLS connection failure ratio," which events and denominator are required?

## 11. Key Takeaways

These three metrics capture three distinct perspectives: **open** is state at a point in time, **accepted/s** is inbound establishment throughput, and **failure ratio** is the quality of outbound attempts or a defined handshake stage. Instrumenting the right Netty lifecycle hooks, protecting counts against duplicates or missed events, keeping denominators consistent, and inspecting both per-instance and cluster views build a reliable observability foundation for asynchronous network services.
