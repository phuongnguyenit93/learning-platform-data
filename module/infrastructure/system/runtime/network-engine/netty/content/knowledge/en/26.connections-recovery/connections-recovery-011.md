# Connection Lifetime Limits and Connection Rotation

## 1. Why Might an Active Connection Still Need Replacement?

A Netty server can hold thousands of TCP connections open for hours or days. `Channel.isActive()` returning `true` only indicates that the Channel is considered active at the transport layer at the moment of inspection; it does not guarantee that the application session is still valid, configuration is up to date, or the connection is being served on the right instance after a deployment.

For example: a chat application maintains 20,000 long-lived WebSocket clients. During a new version rollout, the load balancer starts sending new connections to the new cluster, yet existing clients remain pinned to the old cluster. Waiting for them to disconnect on their own may keep the old cluster from draining. Closing all of them immediately cuts active sessions mid-flight and causes clients to reconnect simultaneously, spiking TLS handshakes.

A **connection lifetime limit** (*maximum connection lifetime*) is a policy that proactively transitions connections into a phase where they stop accepting new work after a period of time. **Connection rotation** (*connection rotation*) is the process of shifting traffic onto replacement connections or instances, letting in-flight work finish, and then closing old connections in a controlled manner.

In the **RUNTIME_NETWORK_ENGINE_NETTY** module, this connects directly to EventLoop, Channel, pipelines, codecs, backpressure, TLS, and connection recovery: rotation steps must be asynchronous, never stall the EventLoop with blocking waits, and preserve application request/response semantics.

## 2. Distinguishing Connection Lifetime from Other Timeout Types

The concepts below measure **different things**, even though they often coexist in the same server:

| Policy | Where Measurement Starts | Trigger Condition | Purpose |
|---|---|---|---|
| **Maximum connection age** | From when TCP Channel becomes active, or when handshake/auth completes per convention | Reaching a configured age even while traffic continues | Periodically refresh connections |
| **Idle timeout** | From the last read/write or matching application activity | No activity for a period of time | Reclaim underused connections |
| **Read/write idle** | From inbound/outbound activity observed by the handler | Lack of reads or writes past threshold | Detect silence, optionally trigger heartbeats |
| **Heartbeat timeout** | From sending a PING expecting a reply | No valid PONG before deadline | Suspect loss of liveness |
| **Request deadline** | From starting/receiving a request | Request unfinished by cutoff | Bound business execution duration |
| **Drain grace period** | From when the connection stops accepting new work | Wait time for old tasks to finish expires | Bound retirement hang time |
| **Session/token expiry** | Per auth/session rules | Session or credential becomes invalid | Protect authenticated state |

For example, a connection receiving data every second will not hit a 30-second **read idle**, yet will still reach its **maximum age** after 60 minutes. Conversely, a newly opened connection can close due to idle after 5 minutes long before reaching max age.

Do not confuse TCP's `ChannelOption.SO_KEEPALIVE` with a lifetime limit: TCP keepalive checks socket reachability while idle, and does not impose a maximum age on a Channel. `IdleStateHandler` also does not set maximum age or rotate connections by itself.

### Two Lifecycle Milestones: Soft vs. Hard

For systems requiring draining, separate clearly:

- **Soft retirement time:** stop accepting new requests and notify relevant components; the old connection continues finishing previously accepted requests.
- **Hard close deadline:** close the connection after a finite grace window even if unfinished requests remain. Affected requests must be handled via the application's retry/idempotency mechanisms.

Suppose a connection opens at 10:00, starts draining at 10:55, with a maximum drain window of 30 seconds. The forced close time is 10:55:30, unless it closes earlier once all work completes. If a safety requirement states **no connection may live longer than 60 minutes**, draining must start early enough that the grace period fits inside that bound. Never write "max age 60 minutes" and then allow an unbounded drain on top.

## 3. Practical Reasons to Limit Connection Age

1. **Rolling deployments and load balancing:** long-lived connections can stay pinned to old instances, causing load skew or blocking graceful shutdown. Rotation gradually shifts them onto current infrastructure.
2. **Syncing configuration and auth lifecycles:** a long-lived session can hold state from when it opened. If the protocol requires re-handshaking to pick up config/policy changes, new connections enable that. Rotating a server certificate does not automatically switch already-established TLS connections to the new certificate.
3. **Bounding per-Channel resource accumulation:** buffers, subscriptions, state, or counters may grow over session age. Rotation caps how long such state persists, though it **does not replace fixing memory leaks or reference-counting bugs**.
4. **Limiting impact of anomalous connections:** enables planned resets of sessions stuck in awkward states after topology shifts. Still, logic bugs stalling Channels require dedicated timeouts and monitoring.
5. **Operational policies:** some services enforce session age limits, node affinity durations, or scheduled infrastructure maintenance windows.

Rotation also carries **cost**: TCP connects, TLS handshakes, authentication, reloading metadata, re-registering subscriptions, higher CPU, and potential latency spikes. Never pick an overly short max age on intuition; measure connection-creation cost and SLA impact.

## 4. State Model for a `Channel`

~~~mermaid
stateDiagram-v2
    [*] --> CONNECTING
    CONNECTING --> READY: TCP / TLS / auth succeeds
    CONNECTING --> CLOSED: error or timeout
    READY --> DRAINING: max age / deploy / rebalance
    READY --> CLOSED: error or peer closed
    DRAINING --> CLOSED: in-flight empty and flushed
    DRAINING --> CLOSED: hard deadline reached
    CLOSED --> [*]
~~~

In the `READY` state, the Channel accepts new requests. Upon transitioning to `DRAINING`, the application marks the session as retiring and routes new requests elsewhere or rejects them per protocol, while still **reading and writing frames needed to finish existing work**. Draining ends once in-flight work reaches zero and final data is handled per protocol, or closes at the hard deadline.

An ideal lifecycle flow:

~~~text
Create Channel --> TCP/TLS/auth --> READY -------> DRAINING -------> CLOSED
                                     |                 |  ^
                             receives req A/B      replies A/B
                                     |                 |  |
                               reaches soft mark   rejects req C
                                                          
Client pool: creates replacement Channel --> READY --> routes new requests to it
~~~

**Important principle:** closing a socket abruptly at max age can drop responses currently in transit. For business correctness, the receiver must know which requests were accepted, which completed, and whether retrying is safe. TCP does not provide "exactly once" semantics at the application layer.

## 5. Setting Connection Age and Spreading Expiration with Jitter

Suppose 10,000 connections open during the same startup wave and all share an exact 1-hour lifetime. If they all close together, server/client can trigger a **reconnect storm**: TLS handshakes, authentication, and session-recovery queries spike abruptly.

Spread out drain start times with an independent **jitter** window per Channel:

~~~text
softRetireDelay = baseAge + random(0, jitterWindow)
hardCloseDeadline = softRetireTime + maxDrainGrace

Illustrative example:
baseAge = 50 minutes
jitterWindow = 5 minutes
maxDrainGrace = 30 seconds

=> Draining starts spread across minute 50 to minute 55.
=> Forced close occurs at latest around minute 55:30.
~~~

Jitter must be chosen together with hard policy limits. If connection age must **strictly** never exceed 60 minutes, guarantee `baseAge + jitterWindow + maxDrainGrace <= 60 minutes`. In multi-node systems, both client and server may run rotation policies; designate **the primary coordinator** to avoid two overlapping reconnect waves.

Factors when choosing parameters:

| Factor | Effect on Selection |
|---|---|
| Concurrent connection count | More connections demand wider reconnect spread |
| TCP/TLS handshake and auth cost | High cost makes short max age expensive |
| Typical request/stream duration | Grace must let normal requests finish |
| SLA for vacating old instances | Max age + drain window govern evacuation speed |
| LB, NAT, proxy idle timeouts | Understand the real network path and per-hop timeouts |
| Mobile networks, battery-saving devices | Overly frequent rotation drains battery and increases false failures |
| Downstream rate limits | Mass reconnects can overload session restoration |

Never rely on adjustable wall-clock time such as `System.currentTimeMillis()` as the primary deadline source. Netty's `EventLoop.schedule(..., delay, ...)` uses relative delays suited for scheduling; when measuring elapsed age yourself, prefer a monotonic clock like `System.nanoTime()`.

## 6. Implementing Channel Age Limits in Netty

The example below is a **TCP Channel age-management handler**. It is codec-agnostic and instantiated **once per connection**. The handler only emits a drain-start event, marks state on the Channel, schedules the hard deadline, and cleans up timers. Downstream business logic decides when to reject new requests and when to close early.

~~~java
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInboundHandlerAdapter;
import io.netty.util.AttributeKey;
import java.util.concurrent.ScheduledFuture;
import java.util.concurrent.ThreadLocalRandom;
import java.util.concurrent.TimeUnit;

final class ConnectionAgeHandler extends ChannelInboundHandlerAdapter {
    // Other handlers on the same Channel can read this flag.
    static final AttributeKey<Boolean> RETIRING =
        AttributeKey.valueOf("lesson.netty.connection.retiring");

    static final class RetireRequested {
        static final RetireRequested INSTANCE = new RetireRequested();
        private RetireRequested() {}
    }

    private final long baseAgeSeconds;
    private final long jitterSeconds;
    private final long drainGraceSeconds;
    private ScheduledFuture<?> ageTask;
    private ScheduledFuture<?> hardCloseTask;
    private boolean retiring;

    ConnectionAgeHandler(long baseAgeSeconds, long jitterSeconds,
                         long drainGraceSeconds) {
        if (baseAgeSeconds <= 0 || jitterSeconds < 0 ||
            drainGraceSeconds < 0) {
            throw new IllegalArgumentException("Invalid age policy");
        }
        this.baseAgeSeconds = baseAgeSeconds;
        this.jitterSeconds = jitterSeconds;
        this.drainGraceSeconds = drainGraceSeconds;
    }

    @Override
    public void channelActive(ChannelHandlerContext ctx) throws Exception {
        ctx.channel().attr(RETIRING).set(Boolean.FALSE);
        long jitter = jitterSeconds == 0 ? 0
            : ThreadLocalRandom.current().nextLong(jitterSeconds + 1);
        long delay = baseAgeSeconds + jitter;
        ageTask = ctx.channel().eventLoop().schedule(
            () -> beginDrain(ctx), delay, TimeUnit.SECONDS);
        super.channelActive(ctx);
    }

    private void beginDrain(ChannelHandlerContext ctx) {
        if (retiring || !ctx.channel().isActive()) {
            return;
        }
        retiring = true;
        ctx.channel().attr(RETIRING).set(Boolean.TRUE);

        // Downstream protocol layer decides how to signal DRAINING,
        // GOAWAY, reject new requests, and close early once in-flight hits 0.
        ctx.fireUserEventTriggered(RetireRequested.INSTANCE);

        // Guard against hung old work preventing the Channel from closing.
        if (ctx.channel().isActive()) {
            hardCloseTask = ctx.channel().eventLoop().schedule(
                () -> ctx.close(), drainGraceSeconds, TimeUnit.SECONDS);
        }
    }

    private void cancelTimers() {
        if (ageTask != null) {
            ageTask.cancel(false);
            ageTask = null;
        }
        if (hardCloseTask != null) {
            hardCloseTask.cancel(false);
            hardCloseTask = null;
        }
    }

    @Override
    public void channelInactive(ChannelHandlerContext ctx) throws Exception {
        cancelTimers();
        super.channelInactive(ctx);
    }

    @Override
    public void handlerRemoved(ChannelHandlerContext ctx) throws Exception {
        cancelTimers();
        super.handlerRemoved(ctx);
    }
}
~~~

Pipeline attachment example:

~~~java
pipeline.addLast("age", new ConnectionAgeHandler(
    50 * 60,  // start considering retirement after 50 minutes
    5 * 60,   // add jitter between 0 and 5 minutes
    30        // max drain grace of 30 seconds
));
pipeline.addLast("decoder", protocolDecoder);
pipeline.addLast("encoder", protocolEncoder);
pipeline.addLast("business", businessHandler);
~~~

`protocolDecoder`, `protocolEncoder`, and `businessHandler` stand for application handlers; instantiate and order them for your real protocol. The example starts counting age from **TCP `channelActive`**. If policy counts only from **TLS handshake and authentication success**, move scheduling to an application-defined "session ready" event. `channelActive` does not automatically imply TLS is established.

### Coordinating Business Handlers for Genuine Draining

In the business handler, track accepted and unconfirmed requests, e.g., `inFlight` per Channel. Perform all related state updates on `Channel.eventLoop()`. Typical handling logic looks like:

~~~text
On receiving request:
    if RETIRING = true:
        reject/redirect per protocol (accept no more work)
    else:
        inFlight++
        start async processing

When processing finishes:
    marshal callback to channel.eventLoop()
    write response via ctx.writeAndFlush(...)
    when response ChannelFuture completes:
        inFlight--
        if RETIRING and inFlight == 0: close Channel per protocol

On receiving userEvent RetireRequested:
    emit protocol graceful-drain signal if supported
    if inFlight == 0: close Channel once signal has flushed

On reaching hard deadline:
    close Channel even if inFlight > 0
    business layer handles interrupted jobs and unconfirmed results
~~~

Do not treat `writeAndFlush` completion as meaning the response reached the peer. A successful `ChannelFuture` only confirms Netty write/flush completed at the transport and pipeline layers; **it does not prove the remote application processed or committed the operation**. If the protocol requires peer acknowledgement, `inFlight` must hold state until the proper ACK arrives.

In the example, the age handler does not call `setAutoRead(false)` itself: blindly disabling reads can block ACKs, PONGs, or frames needed to finish old requests. Accepting/rejecting new requests belongs at the **protocol layer**, alongside queue limits and backpressure. Storing a `Boolean` in `AttributeKey` is only an illustrative state-sharing mechanism, not a complete rotation protocol.

**Sample code limitations:** omits per-request timeouts, overflow protection if unreasonable `baseAgeSeconds + jitterSeconds` values are configured, protocol ACK semantics, and a reconnect scheduler. Before production use, validate configs, align deadlines with SLAs, and design failure handling. If the connection closes early due to an error, the handler cancels timers in `channelInactive`. If removed from a still-active pipeline, `handlerRemoved` also cancels timers.

## 7. Server-Side Draining and Client Pool Rotation

### 7.1. Server Proactively Retiring a Channel

A server typically needs to:

1. Mark the Channel **DRAINING** and emit a closing-soon signal if supported by the protocol.
2. Refuse new work on the draining Channel; previously accepted requests keep running.
3. Let required responses, ACKs, or control frames flow through the pipeline.
4. Once `inFlight` reaches zero and flushing completes, close per the protocol's shutdown handshake.
5. At the hard deadline, close forcefully and record metrics for interrupted tasks.

To support rolling deployments, an instance must also stop accepting **new connections** at its listener or load balancer, adjust readiness/endpoint routing, and drain existing connections. Per-Channel age limits and **instance-wide graceful shutdown** share similar goals, but are distinct mechanisms.

### 7.2. Client Maintaining a Connection Pool

With a pooled client, the way to minimize disruption is **creating a replacement connection before retiring the old one**, provided connection budgets allow:

~~~mermaid
sequenceDiagram
    participant App as Client business
    participant Pool as Connection pool
    participant Old as Old Channel
    participant New as New Channel
    App->>Pool: Request A
    Pool->>Old: Send A
    Note over Pool,Old: Old reaches soft retirement age
    Pool->>New: TCP connect + TLS + auth
    New-->>Pool: READY
    Pool->>Old: Mark DRAINING
    App->>Pool: Request B
    Pool->>New: Send B
    Old-->>Pool: Response A / ACK
    Pool->>Old: Close after drain
~~~

During handoff, the pool may temporarily hold `N + 1` connections, so enforce **limits on total open connections** and concurrent handshakes. If only a single connection is allowed and a new one cannot open right away, define policies for pausing new requests, max wait time, and error responses if replacement fails.

Key points to get right in a pool:

- Mark a new connection **READY** only after required handshakes and authentication finish. `connect()` succeeding does not mean the service is ready to process traffic.
- Never dispatch new requests onto a Channel marked DRAINING, even while `isActive()` stays true.
- Close the old Channel only after in-flight requests are safely done, or at the hard deadline. Never leave new requests stranded on a retiring Channel.
- After closing, free state caches, timeout tasks, subscriptions, buffers, and Channel-bound resources.
- Use backoff/jitter when connects fail; avoid tight reconnect loops causing overload.

If the client both receives a server-retiring signal and runs a local max-age timer, route both through the same **connection manager** to avoid double rotation or concurrent reconnects.

## 8. Protocol-Dependent Rotation

You cannot apply one uniform "send CLOSE and drop TCP" pattern across every protocol. Each protocol has its own way to accept and finish work:

| Protocol | Appropriate Drain Method | What to Avoid |
|---|---|---|
| Custom TCP request/response | Define `DRAINING` / `GOAWAY` messages, request IDs, ACKs, and cutoff for new requests | Closing without knowing which requests the server already accepted |
| HTTP/1.1 keep-alive | Stop reusing the connection; server can send `Connection: close` on the final response and close after sending | Closing mid-response; cutting pipelined requests without a policy |
| HTTP/2 or gRPC over HTTP/2 | Use `GOAWAY` and stream IDs to stop new streams while letting accepted streams complete | Treating `GOAWAY` as immediate TCP close |
| WebSocket | Notify application if needed, send WebSocket Close frame, and await close handshake within reasonable timeout | Abruptly dropping socket before migrating recoverable session state |
| TCP/TLS | Close cleanly through TLS pipeline, sending `close_notify` per supported mechanism | Skipping flush time, assuming TCP close guarantees the peer received all replies |
| UDP | UDP has no TCP connection; logical session age is application-managed | Directly applying `SO_KEEPALIVE` or TCP Channel lifecycle |

In Netty, use the matching handlers/codecs: `HttpServerCodec`, HTTP/2 frame handlers, `WebSocketServerProtocolHandler`, `SslHandler`, or custom codecs. Control frames must follow the protocol specification; an arbitrary `"GOAWAY"` string does not constitute a valid HTTP/2 GOAWAY frame.

Specifically, HTTP/2 multiplexes multiple streams over one connection; older streams can finish while refusing new streams. WebSockets can also maintain application state outliving a socket; after reconnecting, clients must restore authentication, subscriptions, and event ordering.

## 9. Rotation, TLS, and Business Correctness

### New Connections May Carry New Security State

Connection rotation provides an opportunity to re-run TCP/TLS handshakes and re-authenticate, picking up updated certificates/configs along the deployment path. However:

- Rotation does not automatically refresh tokens unless the application checks or reissues them.
- TLS session resumption can carry different semantics and settings from a full handshake; understand actual security policy requirements.
- TLS 1.3 supports key updates; cycling the TCP connection is not the only way to rotate keys.
- Opening too many new connections at once increases crypto cost and can overload EventLoops or TLS workers.

### In-Flight Work, Retries, and Idempotency

Suppose a client sends a "transfer money" command right before the old Channel closes. The server may have committed the transaction while the response never reached the client. After reconnecting, the client **must not blindly resend the command as a new operation**, or it risks a duplicate transfer.

Distinguish clearly:

| Request State | Action Allowed? |
|---|---|
| Not yet sent and not received by server | Can re-dispatch if guaranteed unsent |
| Sent without business ACK | **Uncertain** state; query outcome or retry with idempotency key if protocol supports it |
| Final business ACK received | Record result; do not re-execute |
| Mid-stream | Resume via protocol-supported offset/checkpoint/resume token |

Without idempotency, sequence/ACKs, or status lookups, there is **no general way** for rotation to guarantee exactly-once over unreliable networks. Define business semantics before automatically replaying requests.

## 10. Limiting Load When Many Connections Hit Retirement Together

Beyond jitter, real-world operations also need:

1. **Limit concurrent `DRAINING` Channels:** avoid thousands of unfinished requests competing for resources during migration.
2. **Rate-limit connects/handshakes:** a rotation wave must not exhaust CPU, DB connection pools, or upstream quotas.
3. **Backpressure while replacement connections are not READY:** use a small bounded queue, return retryable errors, or pause intake. Never queue unboundedly in RAM.
4. **Bound outbound buffers:** watch `channel.isWritable()` and watermarks; avoid generating more replies on congested Channels.
5. **Manage TLS and `ByteBuf`:** do not hold old `ByteBuf` instances after Channel close; use explicit `retain()/release()` during async processing. Closing many Channels with unreleased buffers leaks direct memory.
6. **Single reconnect coordinator:** heartbeat timeouts, age limits, peer closes, and I/O errors can collide; use a state machine so only one replacement path executes.

**Never block the EventLoop** with `Thread.sleep`, `Future.get`, `ChannelFuture.sync()`, or busy-waiting for `inFlight == 0`. Use scheduled tasks, listeners, and callbacks on `Channel.eventLoop()` to advance state. If draining waits on a database or external API, offload blocking work to a bounded executor or async client; keep the EventLoop strictly for coordination and I/O.

## 11. Monitoring and Tuning Appropriate Thresholds

Track rotation effectiveness and client impact separately:

| Metric | How to Read |
|---|---|
| Connection age distribution at close | Verify age policy and actual jitter spread |
| Counts of READY / DRAINING / CONNECTING | Spot stuck old connections or shortage of ready ones |
| Drain duration p50/p95/p99 and hard closes | Identify too-short grace periods or hung tasks |
| In-flight count at drain start and end | Measure risk of mid-flight request interruption |
| Reconnect rate, TLS handshake latency, auth errors | Detect reconnect storms or misconfiguration |
| Replacement failures and pool handoff time | Assess replacement quality prior to cutover |
| Retries, duplicate rejections, unknown-outcome requests | Track business risk from lost responses |
| EventLoop lag, executor queues, direct memory, writability | Spot resource bottlenecks during migration |

Example diagnosis: if `hard_close_count` is high, `in_flight_at_retire` is large, and p99 response time approaches the grace limit, retire earlier, lengthen grace appropriately, shorten long requests, or support resume. If hard closes are low yet TLS CPU spikes periodically, widen jitter or cap handshake concurrency.

Distinguish close reasons: `AGE_LIMIT`, `IDLE_TIMEOUT`, `HEARTBEAT_TIMEOUT`, `PEER_CLOSE`, `SERVER_SHUTDOWN`, `IO_ERROR`. Lumping everything into "connection closed" hides whether rotation works cleanly or is causing errors.

## 12. Testing Strategy

### Unit Tests with `EmbeddedChannel`

`EmbeddedChannel` lets you test handler logic across event milestones without opening real sockets. Key cases:

1. Create a Channel, verify the handler schedules one age timer on `channelActive`, with `RETIRING` initially false.
2. Trigger the soft-retirement scheduled task via time control or a short test age; verify only one `RetireRequested` fires and `RETIRING` flips true.
3. When `inFlight == 0`, the business handler closes the Channel after finishing control frames; the hard-close timer is cancelled.
4. When requests remain in progress, the Channel does not close immediately at soft retirement, yet closes at the hard deadline.
5. Send a new request after entering `DRAINING` and verify the protocol responds per policy without incrementing `inFlight`.
6. Close the Channel early or remove the handler; verify timers cancel and callbacks do not affect retired Channels.
7. Test multiple Channels with different jitter and verify handlers keep isolated state without cross-connection leaks.

With `EmbeddedChannel`'s scheduler, choose the API to run pending/scheduled tasks matching your Netty version and test time-control setup. Never use `Thread.sleep` to wait real minutes in unit tests. The sample code is not shown as a standalone executable program here; tests must wire real codecs, business handlers, and protocol state machines.

### Integration / Load Tests

Test with real sockets when verifying:

- Simulating 1,000–10,000 clients connecting near-simultaneously to observe jitter spreading reconnects and handshake throughput.
- Running a rolling restart with LB/draining, verifying old instances evacuate connections on schedule.
- Running a long request past `drainGrace`, observing hard close, retries, and data correctness.
- Routing clients through TLS, proxies, NAT, and packet loss; observing real `channelInactive` events and recovery times.
- Injecting unauthenticatable new connections or exhausted upstream quotas, verifying the pool never routes traffic onto unready Channels.
- Simulating abrupt peer closure mid-drain, checking buffer, timer, and subscription cleanup.

Unit tests prove state-machine logic; only integration tests confirm true TCP/TLS timing, LB behavior, and real-world load resilience.

## 13. Common Implementation Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Setting `IdleStateHandler(60m, ...)` and calling it max age | Active Channels with traffic never rotate | Use a timer measured from active/ready |
| Expiring all Channels at the exact same time | Reconnect and TLS spikes | Add jitter, cap concurrent handshakes |
| Calling `ctx.close()` immediately at max age | Drops responses still in flight | Soft drain + hard deadline |
| Marking DRAINING while still dispatching new requests | Old Channel never drains in-flight to zero | Block new requests at pool/protocol level |
| Disabling `autoRead` on all draining Channels | Can block needed ACKs/PONGs | Classify frames and stop admission at app layer |
| Checking only `isActive()` when picking pool connections | Picks an aging retiring Channel | Check READY state, health, and capacity |
| Failing to cancel `ScheduledFuture` on Channel close | Task retains references and runs late | Cancel in `channelInactive` and `handlerRemoved` |
| Retrying every interrupted request | Duplicates side-effecting operations | Request IDs, idempotency, status queries |
| Rotating rapidly to mask leaks | Hides `ByteBuf`/resource bugs | Profile memory and fix root retain/release |
| Waiting for drain via `Future.get()` on EventLoop | EventLoop stalls, delaying many Channels | Use async callbacks/listeners and deadlines |

## 14. Scenario Exercise

A Netty gateway serves 8,000 devices over TCP/TLS, each holding a Channel for 24 hours, receiving control commands and sending telemetry. The gateway must perform a rolling deploy within 15 minutes without cutting already-accepted control commands. Some control commands can take up to 90 seconds to finish.

Design the rotation policy addressing these questions:

1. How would you pick soft age, jitter, and hard deadline to spread reconnects evenly while finishing evacuation from the old instance?
2. Once the gateway starts draining, how do telemetry/ACKs for in-flight commands continue flowing without accepting new control commands?
3. If a new Channel completed TLS handshake but has not re-subscribed yet, is it READY for new requests?
4. If a client missed the ACK of an old command before hard close, under what conditions may it replay the command after reconnecting?
5. Which metrics and tests prove the plan avoids a reconnect storm and does not increase duplicate commands?

**Hints:** design via state machine; stop dispatching new requests before closing; choose grace based on max allowed processing time or move work to resumable mechanisms; emit protocol drain signals; cap connects/handshakes; protect side-effecting commands with idempotency keys; never equate TLS connect completion with business session recovery. Specifically, a 15-minute rolling shutdown requires coordinating LB/readiness with Channel-level draining—setting a multi-hour max age alone is not enough.

## 15. Summary of Key Concepts

Connection lifetime limits proactively refresh long-lived Channels, while connection rotation shifts load from old Channels to new ones in a controlled order. In Netty, schedule **soft retirement**, mark **DRAINING**, stop accepting new work, track **in-flight** work, close early once finished, or enforce closure at a **hard deadline**. Combine jitter, backoff, backpressure, TLS/session recovery, and observability metrics to prevent reconnect storms.

Success depends not merely on closing sockets on schedule, but on **preserving request/response semantics and avoiding fault amplification as new connections replace old ones**. Therefore, all waits must be asynchronous on the EventLoop, while retries, acknowledgements, and session restoration must be explicitly defined at the protocol and business layers.
