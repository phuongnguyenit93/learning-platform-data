# Sustained Load Testing, Slow Consumers, and Mass Disconnects

An RSocket system can pass short benchmarks easily yet degrade after running for hours. Buffers grow steadily, direct memory goes unreleased, streams outlive expectations, slow subscribers stall producers, or a network outage forces thousands of clients to reconnect at once. These issues rarely surface in tests that simply send request-response calls for a few minutes.

Evaluating durability requires combining three test types: **soak tests** running steady load over long durations, **slow-consumer tests** simulating many low-throughput receivers, and **mass-disconnect tests** intentionally dropping many connections and observing recovery. Tests must measure throughput, latency, backpressure, buffers, memory, connection churn, and time to return to steady state.

This lesson focuses on RSocket over TCP or WebSocket with Java and Spring Boot clients/servers. The objective is catching bottlenecks and resource leaks before they become production incidents.

After this lesson, you will be able to:

- Design long-running workloads with realistic emission rates and interaction distributions.
- Distinguish load tests, stress tests, soak tests, and spike tests.
- Simulate multiple slow subscribers and observe backpressure.
- Select bounded buffers, drop, reject, or persist strategies per data semantics.
- Test stream cancellation and resource cleanup when clients leave.
- Simulate mass disconnects, reconnect storms, and RSocket resume.
- Measure memory, direct memory, GC, event loops, sockets, and queues over long durations.
- Define SLOs and pass/fail criteria for throughput, latency, error rates, and recovery.
- Build repeatable test scenarios and analyze results phase by phase.

## 1. Why Sustained Load Testing Matters

Short load tests usually focus on request throughput once the system is warmed up. They rarely expose time-accumulating bugs:

- Buffers growing because producers consistently outpace consumers.
- Hung subscribers or forgotten cancellations leaving streams and state alive indefinitely.
- `ByteBuf`/direct memory not properly released.
- Connection pools creating new connections without disposing old ones.
- Synchronized retries and reconnects amplifying load after every failure.
- Caches, metric labels, or session registries growing without bounds.
- GC pauses lengthening gradually as heap occupancy and allocation rates rise.
- Oversized bounded queues merely delaying failures rather than sustaining load.

A soak test must run long enough for these trends to surface. Duration depends on goals and environment; you might start with 1–2 hours in dev, then run 8–24 hours or longer in a production-like staging environment. Shorter runs can catch early defects, yet should not be treated as sufficient proof of long-term durability.

~~~mermaid
flowchart LR
    A[Warm-up] --> B[Steady soak load]
    B --> C[Increase slow consumers]
    C --> D[Mass disconnect]
    D --> E[Reconnect / resume]
    E --> F[Recovery steady state]
    F --> G[Drain and inspect]
~~~

Each phase answers a distinct question:

| Phase | Question |
|---|---|
| Warm-up | Have JVM, JIT, connection pools, and caches stabilized? |
| Steady soak | Does normal load remain stable over time? |
| Slow consumers | Are backpressure and buffering controlled? |
| Mass disconnect | Can the system withstand a large wave of departing connections? |
| Reconnect/resume | Do returning clients trigger a reconnect storm or lose state? |
| Recovery | After disruption, do latency and resources return to baseline? |
| Drain | Do any streams, sockets, buffers, or tasks remain behind? |

## 2. Distinguishing Performance Test Types

| Test type | Purpose | Load pattern |
|---|---|---|
| Load test | Validate SLOs at expected load | Load ramps to target production level |
| Stress test | Find limits and overload behavior | Load pushes past capacity |
| Soak test | Detect degradation/leaks over time | Steady load for many hours |
| Spike test | Check response to bursts | Sudden load surge then drop |
| Slow-consumer test | Check backpressure and queues | Subset of subscribers process slowly |
| Connection-churn test | Check socket open/close cost | Connections created and torn down continuously |
| Mass-disconnect test | Check widespread disconnect events | Large percentage of clients dropped simultaneously |
| Recovery test | Measure return-to-normal time | Restore network/servers after fault |

Do not lump everything into one test and inspect only average throughput. If throughput drops after a mass disconnect, you need to know whether the cause is handshakes, TLS, SETUP, resume buffers, CPU, event loops, or the database.

## 3. Building a Realistic Workload Model

Before running tests, define the traffic profile:

- Concurrent client count.
- RSocket connections per client.
- Concurrent interactions per connection.
- Mix of request-response, fire-and-forget, request-stream, and request-channel.
- Producer rate and payload sizes.
- Subscriber count and processing-speed distribution.
- Rate of subscriber stream cancellations or network drops.
- Normal reconnect frequency.
- Average connection and stream lifetimes.
- Request cost and processing-time distribution.

Example profile for a realtime pricing system:

| Component | Sample profile |
|---|---:|
| Concurrent clients | 5,000 |
| RSocket connections/client | 1 |
| Price subscribers | 4,000 |
| Slow subscribers | 10% of subscribers |
| Very slow subscribers | 2% of subscribers |
| Event producer | 2,000 events/second |
| Average payload | 512 bytes |
| Steady-state soak | 8 hours |
| Mass disconnect | 50% of clients within 30 seconds |
| Recovery target | Return within SLO in 5 minutes |

This is only a workload-shaping example. Production figures must come from live traffic, target capacity, and system SLOs.

### Closed Workloads vs. Open Workloads

Closed workloads keep a fixed number of virtual users: a client finishes one request before sending the next. When latency rises, request send rate drops automatically. This model can mask overload because clients slow down whenever the server stalls.

Open workloads generate requests at a predetermined arrival rate independent of prior response latencies. This is suited for checking whether the system handles production arrival rates.

| Model | Behavior | When appropriate |
|---|---|---|
| Closed | Fixed client count, clients wait for responses | Interactive clients and sequential request-response |
| Open | Fixed or scheduled arrival rate | Event ingestion, telemetry, broadcast |
| Hybrid | Fixed clients plus independent arrival-rate streams | Mixed realtime workloads |

With open workloads, bound pending requests and track backlogs. If the generator fails to sustain the target rate because it ran out of resources itself, the test no longer reflects intended load. Monitor generator CPU, network, and queues separately from the server.

## 4. Preparing the Test Environment and Test Data

Test environments must match production on factors affecting performance:

- JDK, Spring, Reactor, RSocket, and Netty versions.
- CPU, RAM, container limits, and JVM flags.
- Replica counts and connection pool configurations.
- TCP backlog, file descriptors, and socket buffers.
- TLS/WSS, proxies, and idle timeouts if used in production.
- Databases, brokers, and dependencies invoked by handlers.
- Payload sizes, metadata sizes, and route distributions.
- Logging, tracing, and metrics enabled at near-production levels.

Do not use mock servers for the entire soak test if your goal is measuring direct memory, TCP sockets, WebSocket, TLS, or Netty event loops. Mocks can isolate selective logic, yet integration testing over real transports is essential.

### Test Data

Generate payloads whose sizes and distributions resemble production:

- Frequent small payloads.
- Medium payloads.
- A small fraction of large payloads.
- Route, tenant, and correlation metadata.
- Sequenced events to detect loss/duplication.
- Request IDs to correlate logs and measure end-to-end latency.

Avoid heavy random payload generation on the load generator's hot path. Pre-generate fixtures or use fixed seeds so generator CPU does not become the bottleneck.

## 5. Designing Soak Test Phases

A soak scenario should include warm-up, steady state, intentional fault/change phases, and drain.

Example 8-hour schedule:

| Phase | Duration | Load |
|---|---:|---|
| Warm-up | 15 minutes | 20% of target load |
| Ramp-up | 15 minutes | Ramp from 20% to 100% |
| Steady 1 | 2 hours | 100% of target load |
| Slow-consumer phase | 1 hour | 10% slow subscribers |
| Steady 2 | 2 hours | Return to normal profile |
| Disconnect phase | 30 minutes | Disconnect 50% of clients in waves |
| Recovery phase | 1 hour | Reconnect/resume and stabilize |
| Final soak | 1 hour | 100% of target load |
| Drain | 15 minutes | Cancel streams, close connections, gather stats |

This schedule is illustrative. Longer tests should align with connection lifetimes, batch cycles, GC behavior, and periodic application jobs.

Do not record only aggregate totals. Save metrics per phase for comparison:

- Baseline before fault injection.
- During slow consumers.
- During disconnects.
- During reconnect/resume.
- After load recovers.

## 6. Simulating Multiple Slow Consumers

Slow consumers occur when the server emits data faster than subscribers can process it. In RSocket request-stream, requesters signal demand via `REQUEST_N`; responders must respect demand and must not push responses past protocol bounds.

However, an imperative source inside the server may keep producing events. If the application bridges that source into Reactor `Sinks` or a queue, the speed gap accumulates in buffers.

~~~mermaid
flowchart LR
    A[Fast event producer] --> B[Publisher / Sink]
    B --> C[Buffer]
    C --> D[RSocket responder]
    D --> E[Fast client]
    D --> F[Slow client]
    D --> G[Very slow client]
    F --> H[Demand falls behind]
    H --> C
    G --> H
~~~

A test should create multiple consumer tiers:

| Group | Processing speed | Purpose |
|---|---|---|
| Fast | Faster than average emit rate | Baseline |
| Normal | Roughly matches emit rate | Common workload |
| Slow | Slower than producer | Test buffers/backpressure |
| Very slow | Barely requesting or extremely slow | Test limits and timeouts |
| Disconnecting | Cancels streams mid-flight | Test cleanup |

Do not slow down every client uniformly. Production usually follows a distribution: most clients normal, some slow due to network or devices, some stalled, and some disconnecting.

### Example Slow Subscriber in Reactor

A subscriber can process items sequentially with intentional delay:

~~~java
Flux<PriceTick> consumeSlowly(
        RSocketRequester requester) {

    return requester
        .route("prices.watch")
        .retrieveFlux(PriceTick.class)
        .concatMap(tick ->
            processTick(tick)
                .then(Mono.delay(Duration.ofMillis(50)))
                .thenReturn(tick),
            1
        );
}
~~~

`concatMap` processes one inner publisher at a time; parameter `1` sets prefetch, limiting upstream items pulled ahead. `Mono.delay` adds simulated delay per item. Measure demand, queues, and latency to confirm the subscriber genuinely lags the producer.

Never use `Thread.sleep` on the event loop to simulate slow consumers. Doing so blocks threads and distorts the entire system. Use reactive delays or controlled CPU/I/O workloads.

## 7. Backpressure and Buffers Must Be Bounded

Backpressure paces emissions to downstream demand. Yet if a producer cannot slow down or a pipeline stage buffers into a queue, the queue must have a cap.

Example multicast sink with a bounded backpressure buffer:

~~~java
Sinks.Many<PriceTick> ticks =
    Sinks.many()
        .multicast()
        .onBackpressureBuffer(256, false);

Flux<PriceTick> stream = ticks.asFlux();

Sinks.EmitResult result = ticks.tryEmitNext(tick);

if (result != Sinks.EmitResult.OK) {
    handleEmitFailure(result, tick);
}
~~~

With multicast backpressure buffering, a slow subscriber can fill the buffer. `tryEmitNext` may then return `FAIL_OVERFLOW`. The producer must enforce an explicit policy instead of ignoring the result.

Common policies:

| Policy | Behavior | When appropriate |
|---|---|---|
| Bounded buffer | Retains events up to a limit | Short bursts needing complete delivery within bounds |
| Drop latest | Drops incoming events under overload | Newer events matter less than queued ones |
| Drop oldest | Drops oldest events, keeping latest state | Snapshots/state updates |
| Coalesce | Merges multiple events into one | Latest values, aggregatable telemetry |
| Reject | Returns overload error to producer/caller | Commands needing explicit feedback |
| Persist | Writes to broker/store for replay | Zero-loss events |

Never use unbounded queues to hide speed mismatches. If a producer emits 2,000 events/second while consumers process 1,000 events/second, backlog grows by roughly 1,000 events/second. Unbounded buffers merely postpone memory exhaustion.

### Calculating Buffer Capacity

\[
B \approx \lambda \times T \times S
\]

Where:

- \(B\): buffer capacity in bytes.
- \(\lambda\): events per second requiring retention.
- \(T\): duration of rate mismatch to absorb.
- \(S\): average size per event including estimated overhead.

Example: 1,000 events/second retained for 10 seconds at ~1 KB each:

\[
B \approx 1000 \times 10 \times 1024
= 10{,}240{,}000 \text{ bytes}
\]

This estimates payload bytes only. Object headers, references, queue nodes, `DataBuffer`/`ByteBuf`, and metadata raise real memory footprint. Measure heap/direct memory in tests instead of relying solely on formulas.

## 8. Slow Consumers Across Sink Types

Reactor `Sinks` variants have distinct semantics. Tests must confirm the chosen policy matches data requirements.

| Sink | Under slow subscribers |
|---|---|
| `multicast().onBackpressureBuffer()` | Buffers per slow demand; can overflow when bounded cap fills |
| `multicast().directBestEffort()` | Subscribers without demand may miss items; others still receive |
| `multicast().directAllOrNothing()` | If one subscriber lacks demand, emission can fail for all |
| `replay().limit(n)` | Retains bounded history for late/new subscribers |
| `unicast().onBackpressureBuffer()` | Single subscriber, queue buffers for the consumer |

Do not compare throughput across sinks with different semantics. A direct sink may show higher throughput by dropping events for slow subscribers; that does not mean it satisfies the same delivery guarantees as a buffered sink.

In tests, record explicitly:

- How many events were emitted.
- How many each subscriber received.
- How many events were dropped.
- How many emit failures occurred.
- Peak buffer depth.
- Which subscribers lagged or cancelled.
- Whether events were persisted or replayed.

## 9. Stream Cancellation and Resource Cleanup

When a client actively cancels a subscription, the requester sends a cancel signal for that interaction. If a client abruptly loses network connectivity, the server only detects it once transport/`KEEPALIVE`/session timeouts trigger; with `RESUME`-enabled sessions, state may stay retained during the recovery window. Once an interaction genuinely terminates, the server must release resources tied to that subscription.

Example tracking a stream's lifecycle:

~~~java
@MessageMapping("prices.watch")
public Flux<PriceTick> watch() {
    return priceFeed.flux()
        .doOnSubscribe(subscription ->
            activeStreams.increment()
        )
        .doFinally(signalType -> {
            activeStreams.decrement();
            log.debug("Price stream ended: {}", signalType);
        });
}
~~~

`doFinally` runs on stream complete, error, or cancel. Cleanup logic must be idempotent and must not block the event loop.

If a handler registers an imperative listener onto an external source, deregister that listener when the subscription ends. Otherwise, the client leaves while callbacks continue holding references to the subscriber and associated objects.

### Resources to Verify After Cancellation

- Active stream count returns to baseline.
- Listeners/callbacks are deregistered.
- Subscriptions and `Disposable` handles are disposed.
- Per-client queues are freed.
- Buffers no longer hold payloads for departed clients.
- Connection pools no longer retain closed requesters/sessions.
- Timers/retry tasks stop running.
- No unintended references retain session or user contexts.

Do not count only open streams. Also verify streams that were cancelled yet have not finished cleanup.

## 10. How Mass Disconnects Differ from High Request Load

Mass disconnects create a distinct load pattern. When many clients lose network or the server closes connections, the system must handle:

- Detecting lost connections.
- Cancelling or terminating streams.
- Releasing sockets, buffers, sessions, and state.
- Re-establishing TCP/WebSocket connections.
- Performing TLS handshakes if TLS is enabled.
- Sending RSocket SETUP.
- Resuming sessions via RESUME if supported.
- Restoring application subscriptions or cursors.
- Re-issuing pending requests per idempotency policy.

~~~mermaid
sequenceDiagram
    participant C as Many clients
    participant N as Network / Proxy
    participant S as RSocket server
    C->>N: Thousands of active connections
    N--xC: Network interruption
    Note over C,S: Connections close or time out
    C->>N: Reconnect attempts
    N->>S: TCP/TLS/WebSocket handshakes
    C->>S: SETUP or RESUME
    S-->>C: SETUP accepted / RESUME_OK
    C->>S: Re-subscribe / resume application work
~~~

If 10,000 clients reconnect in the same second, handshake load can far exceed steady-state traffic. TLS, authentication, SETUP processing, discovery, and subscription restoration can all spike simultaneously.

A test that slowly closes clients one by one will miss reconnect storms. Test multiple disconnect rates and timing distributions.

## 11. Designing Mass-Disconnect Tests

You can structure scenarios like:

| Scenario | Rate/context | Goal |
|---|---|---|
| Small churn | 1–5% of clients per minute | Verify routine cleanup |
| Rolling disconnect | 10% of clients every 30 seconds | Verify phased recovery |
| Large wave | 50% of clients within 30 seconds | Test burst reconnects |
| Full outage | 100% of clients lose transport | Test full-scale recovery |
| Server instance loss | Kill one replica | Verify routing and reconnects |
| Proxy restart | Close WebSocket tunnels | Test browser clients |
| Network partition | Clients unreachable for a period | Verify timeouts and retries |
| Repeated flap | Repeated disconnect/reconnect cycles | Detect resource leaks and retry state bugs |

Do not start with a full outage before knowing test-environment limits. Ramp disconnect percentages up to locate capacity and degradation points.

### Controlled Connection Disruption

A test harness can randomly select clients, dispose RSocket requesters, or close transports on schedule. For network-level tests, use proxy/fault injection to reset or drop connections. Each technique models different behavior:

- Client disposes requester: models graceful application shutdown.
- Server closes connection: models deploy/drain or server restart.
- TCP reset: abrupt connection drop.
- Packet drop/partition: connection hangs until timeout.
- Proxy idle close: tests middlebox timeout interactions.

Record the fault mechanism so graceful-close results are not confused with network partitions.

## 12. Reconnect Storms and Backoff with Jitter

If all clients use the exact same fixed retry delay, they reconnect in lockstep, creating a synchronized thundering herd.

Use exponential backoff with jitter:

\[
d_n = \min(d_{max}, d_0 \times 2^n) \times J
\]

Where \(J\) is a random factor in a chosen range, e.g., 0.5 to 1.5. Full jitter can also be used:

\[
d_n = random(0, \min(d_{max}, d_0 \times 2^n))
\]

Example Reactor retry:

~~~java
Retry reconnectPolicy =
    Retry.backoff(8, Duration.ofMillis(200))
        .maxBackoff(Duration.ofSeconds(15))
        .jitter(0.5)
        .filter(this::isTransientConnectionFailure);
~~~

This illustrates a retry policy for transient connection errors. In production, coordinate reconnects in a single connection supervisor so multiple independent subscriptions do not spin up parallel retry loops against the same peer. Enforce deadlines, attempt limits, cancellation, and shutdown handling.

### Measuring Jitter Effectiveness

In mass-disconnect tests, compare:

- Reconnect attempts per second.
- Peak connection establishment rate.
- Peak TLS handshake rate.
- SETUP accepted/rejected rates.
- Time until 50%, 90%, and 99% of clients return.
- Server CPU and event-loop utilization during recovery.
- Rejected or timed-out retries.

A good policy does more than eventually reconnect every client; it spreads recovery load so the server does not suffer a secondary overload.

## 13. Resume and Reconnect in Tests

If RSocket resumption is enabled, test both successful resume and rejected resume cases.

Resume can avoid rebuilding interactions from scratch, yet still incurs cost:

- A new transport connection must be established.
- Server must look up session by resume token.
- Resume state and frame buffers must still be intact.
- Missing frames may need retransmission by the protocol's implied byte position. This position is computed from encoded frame lengths after fragmentation, excluding the frame-length field; it is neither a stream ID nor a request count.
- Leases must be reissued under the new connection's semantics.
- The selected instance must hold the resume state or share state appropriately.

A test suite should cover two groups:

| Group | Behavior | Outcome |
|---|---|---|
| Resume-capable | Brief transport drop, state still valid | `RESUME_OK`, streams continue |
| Resume-rejected | Server restart or expired state | `REJECTED_RESUME`, application recovery |

Never assume `RESUME_OK` guarantees exactly-once business processing. For side-effecting commands, idempotency is still mandatory. Resume recovers protocol-level session/frame sequences; it does not replace transactions or business deduplication.

## 14. Measuring Connection Churn and Resource Cleanup

When connections open and close continuously, sockets and associated objects create substantial pressure.

Track:

| Resource | Suggested metrics |
|---|---|
| TCP sockets | Established, time-wait, close/reset |
| WebSocket | Active, upgrade failures, close codes |
| RSocket connections | Active, created, closed |
| Streams | Active, completed, errored, cancelled |
| Sessions/resume | Active sessions, resume successes/rejections |
| JVM heap | Used, committed, allocation rate |
| Direct memory | Used/max if exposed by runtime |
| Netty `ByteBuf` | Allocations, releases, leak detection |
| Event loop | Task queue, execution delay, busy time |
| Threads | Count, blocked, runnable |
| Connection pools | Active, idle, pending acquire |
| Retry scheduler | Active retries, scheduled task count |

### Heap and Direct Memory

Netty commonly uses pooled/direct `ByteBuf`s for I/O. Heap may stay flat while direct memory climbs. Conversely, rising heap can stem from queues, session state, or retained subscriber references.

Monitor both:

- JVM heap used and old generation.
- GC counts, pause times, and allocation rates.
- Direct buffer pools.
- Container memory/RSS.
- Object/queue counts if instrumented.
- Native memory if off-heap components are heavily used.

Do not inspect only post-GC heap. In soak tests, plot trends over time and compare under identical workloads.

### Leak Detection

You can set Netty `ResourceLeakDetector` to an appropriate test level:

~~~java
ResourceLeakDetector.setLevel(
    ResourceLeakDetector.Level.PARANOID
);
~~~

`PARANOID` carries considerable overhead, suited only for targeted tests or short runs. For long performance soak tests, use a lower level and run a separate pass dedicated to leak hunting. Never leave high-overhead modes enabled in throughput comparison benchmarks.

## 15. Inspecting Buffers, Queues, and Memory Slope

A healthy system usually sees memory oscillate with load without climbing endlessly under steady workload.

~~~text
Memory
  ^
  |       /\/\/\/\/\   Stable with bounded variation
  |      /          \_/\/\
  |
  |  /--------------------  Unbounded growth
  | /
  +----------------------------------> Time
       Warm-up      Soak      Recovery
~~~

Metrics to observe:

- Current buffer occupancy and high-water marks.
- Buffer overflow counts.
- Queue wait times.
- Pending item counts.
- Average/p95 payload sizes.
- Direct memory and heap slopes.
- Slow subscriber counts.
- Dropped or persisted event counts.
- Time for buffers to return to baseline once consumers catch up.

If direct buffer metrics are unavailable, instrument at the application layer where queues are created. Never infer buffer sizes from total heap, as heap holds many other object types.

## 16. Event-Loop and Thread Starvation

RSocket Java generally relies on Reactor Netty/Netty. Event loops handle I/O and callbacks. Blocking code running on event loops impacts many connections simultaneously.

Signs:

- Latency climbs even though CPU is low.
- Multiple connections time out together.
- `KEEPALIVE` frames are delayed.
- Event-loop task queues grow.
- Thread dumps show event loops blocked in JDBC, file I/O, or `Thread.sleep`.
- Slow consumers grow operator queues without being CPU-bound.

In tests, deliberately include handlers with slow I/O or heavy CPU to verify schedulers are wired properly. Never invoke `block()` or synchronous I/O on event loops.

If a handler relies on blocking JDBC, offload to `boundedElastic` or switch to a reactive driver. For CPU-heavy work, consider a CPU scheduler and cap concurrency.

## 17. Example Stream Server for Soak Testing

A test endpoint can emit sequenced events with timestamps so clients detect latency and gaps/duplicates:

~~~java
public record LoadEvent(
    long sequence,
    Instant emittedAt,
    String partition
) {}

@Controller
public class LoadTestController {

    private final AtomicLong sequence = new AtomicLong();

    @MessageMapping("load.events")
    public Flux<LoadEvent> events() {
        return Flux.interval(Duration.ofMillis(10))
            .map(index ->
                new LoadEvent(
                    sequence.incrementAndGet(),
                    Instant.now(),
                    "partition-a"
                )
            );
    }
}
~~~

This is a simple test source. In real systems, sequences should be scoped per publisher/partition rather than sharing one contended global counter at scale. When multiple clients subscribe, decide whether subscribers share the same sequence or each subscription creates its own stream.

Client recording latency and sequence:

~~~java
requester
    .route("load.events")
    .retrieveFlux(LoadEvent.class)
    .doOnNext(event -> {
        long latencyNanos =
            Duration.between(
                event.emittedAt(),
                Instant.now()
            ).toNanos();

        latencyRecorder.record(latencyNanos);
        sequenceTracker.accept(event.sequence());
    })
    .subscribe();
~~~

This snippet illustrates the measurement. In real tests, client and server clocks must be synchronized when using absolute timestamps. You can use monotonic clocks within a single process for local durations; for multi-host end-to-end checks, account for clock skew or use synchronized trace timestamps.

Never leave subscriptions untracked/undisposed. The load harness must retain `Disposable` handles and dispose them at the end of test phases.

## 18. Example Slow-Consumer Client and Disconnect

A harness can separate client groups:

~~~java
Disposable fast = fastRequester
    .route("load.events")
    .retrieveFlux(LoadEvent.class)
    .subscribe(this::recordFastEvent, this::recordError);

Disposable slow = slowRequester
    .route("load.events")
    .retrieveFlux(LoadEvent.class)
    .concatMap(event ->
        processSlowly(event).thenReturn(event),
        1
    )
    .subscribe(this::recordSlowEvent, this::recordError);
~~~

When entering the disconnect phase, cancel a fraction of subscriptions and dispose a fraction of requesters on schedule:

~~~java
slow.dispose();
slowRequester.dispose();
~~~

Exact connection-closing APIs depend on the Spring `RSocketRequester` version and how requesters are constructed/managed. This example uses separate requesters per group so disposing `slowRequester` does not close `fastRequester`'s connection. In a real harness, each virtual client should clearly own its requester/session or use a reference/lifecycle-managed pool.

After disposal, verify the server observes cancel/close and active stream/connection counts drop. Do not equate `dispose` with a network partition; to test abrupt network loss, inject faults at the transport/proxy layer.

## 19. Defining Pass/Fail Criteria

Tests require quantitative criteria before execution. For example:

| Area | Metric | Sample criterion |
|---|---|---|
| Throughput | Events/s or requests/s | Reaches at least 95% of target |
| Latency | p95/p99 | Within defined SLO |
| Errors | Transport/protocol/application errors | Within acceptable threshold |
| Slow consumers | Buffer overflow/drop | Follows policy, within bounds |
| Memory | Heap/direct memory slope | No continuous growth post warm-up |
| GC | Pause p99 | Within latency budget |
| Stream cleanup | Active streams post-cancel | Returns to baseline |
| Reconnect | Client recovery | 99% within recovery deadline |
| Setup | SETUP success rate | Meets threshold post-burst |
| Resume | Resume acceptance | Expected ratio when state intact |
| Resources | Sockets/threads/event loops | No unbounded growth |
| Data correctness | Sequence/duplicates | No loss/duplication outside defined semantics |

Replace table figures with your system's real SLOs and business rules. Never apply one generic percentage threshold to all applications.

### Defining Recovery Time

Recovery time can be defined as the interval from fault onset until all stability criteria hold:

- Connection establishment rate returns to baseline.
- Error rate returns within threshold.
- Throughput reaches target level.
- p95/p99 latency returns within SLO.
- Active streams and buffers stop growing.
- Clients have restored subscriptions or required business state.

Do not declare recovery complete merely because sockets reopened.

## 20. Test Scenario Matrix

| Scenario | How to generate | What to verify |
|---|---|---|
| 8-hour soak | Steady load per profile | Memory/latency/throughput stay flat |
| 10% slow consumers | Delay processing on a client subset | Buffers and backpressure follow policy |
| 2% very slow | Reduce demand or process very slowly | Controlled overflow/drop/reject |
| Consumer cancel | Cancel subscriptions randomly | Listeners, streams, and buffers freed |
| 10% disconnect | Close connections in waves | Pool and server cleanup |
| 50% disconnect | Fault injection over 30 seconds | Reconnect storm stays within capacity |
| Full disconnect | Total transport loss | Recovery uses backoff/jitter |
| Resume success | Brief drop while state intact | `RESUME_OK` and streams continue |
| Resume rejected | Node restart or expired state | Application recovery without duplicates |
| Repeated flap | Multiple disconnect/reconnect rounds | No session/socket/task leaks |
| Large payloads | Ramp payload sizes per distribution | Direct memory and network pressure |
| Long streams | Keep streams open for hours | No unbounded resource growth |

A strong test plan persists both workload settings and random seeds. When failures occur, you can replay the exact disconnect distribution and consumer speeds.

## 21. Analyzing Results and Finding Root Causes

Never compare average latency alone. Averages can hide a severely degraded group of slow subscribers.

Analyze across:

- p50, p90, p95, p99, and max latency.
- Throughput over time windows.
- Error rates split by transport/protocol/application.
- Buffer high-water marks and overflows.
- Pre-/post-GC memory slopes.
- Reconnect attempts per second.
- SETUP success latency.
- Resume successes/rejections.
- Active streams and cancel rates.
- Server CPU, event-loop delay, and dependency latency.

Common diagnostic patterns:

| Symptom | Likely cause | What to check next |
|---|---|---|
| Heap/direct memory climbs steadily | Queue/session/buffer leak | Heap dumps, direct memory, subscriber cleanup |
| Throughput steady while p99 climbs | Queueing or slow consumers | Demand, buffer waits, event loop |
| CPU spikes after reconnects | TLS/SETUP/auth burst | Handshake rate, crypto, authentication |
| Active streams fail to drop after cancel | Missing cleanup | `doFinally`, listener disposal, subscriptions |
| Repeated reconnect loops | Health flapping or timeouts | Backoff, proxy idle, readiness |
| Resume rejections jump after deploy | Session state missing on new nodes | Affinity, shared state, buffer lifetime |
| Overflows hit only one group | Slow consumer or mismatched policy | Consumer profile and queue bounds |
| Server fine while generator overloads | Load generator is bottleneck | Generator CPU/network/GC |

## 22. Reporting Soak Test Results

Reports must convey configuration and run conditions, not just a single throughput figure.

Report template:

~~~text
Test: RSocket soak + slow consumer + mass disconnect
Build: <commit-or-version>
Transport: TCP / WebSocket
JDK / Spring / Reactor: <versions>
Server replicas: <count>
Client generators: <count>
Duration: <hours>
Target connections: <count>
Interaction mix: <percentages>
Payload profile: <sizes>
Slow consumers: <percentages>
Disconnect profile: <schedule>
Reconnect policy: <backoff/jitter>
Resume: enabled/disabled

Steady-state:
  throughput:
  p95 / p99 latency:
  error rate:
  active streams:
  heap/direct memory:
  buffer high-water mark:

Fault phase:
  disconnect rate:
  peak reconnect attempts/s:
  setup success rate:
  resume success/rejection:
  recovery time:

Final state:
  active connections:
  active streams:
  heap/direct memory:
  pending tasks:
  resource leaks:
  pass/fail:
~~~

Save metric time series, representative error logs, test config, and phase start/end timestamps. Never store tokens, credentials, or sensitive payloads in test artifacts.

## 23. Common Testing Mistakes

| Practice | Why insufficient | How to improve |
|---|---|---|
| Running a 5-minute test and declaring stability | Misses leaks and slow accumulation | Soak for hours and measure slopes |
| Using only fast consumers | Hides queueing and backpressure | Mix multiple consumer speed tiers |
| Using unbounded buffers | Masks producer-consumer mismatch | Use bounded buffers and explicit policies |
| Blocking event loops to slow clients | Distorts the entire system | Use reactive delays or controlled processing |
| Closing clients only gracefully | Misses partitions and resets | Use fault injection |
| Reconnecting all immediately | Creates unrealistic or extreme bursts | Test multiple profiles, with/without jitter |
| Counting only sockets | Ignores interactions and streams | Track active streams, throughput, latency |
| Checking only heap | Misses direct/native memory | Track heap, direct, RSS, and container memory |
| Ignoring load generator health | Generator can become bottleneck | Monitor generators separately |
| Using average latency | Hides tail latency | Track p95/p99 |
| Skipping post-reconnect data checks | Can miss dropped/duplicated events | Verify sequences, event IDs, and idempotency |
| Testing only successful resume | Misses fallback behavior | Test `RESUME` rejection and application recovery |

## 24. RSocket Performance Testing Workflow

1. Choose workload profile and SLOs based on production.
2. Verify load generators have sufficient capacity.
3. Capture baseline connections, interactions, heap/direct memory, and latency.
4. Warm up and ramp to target load.
5. Run steady soak long enough.
6. Gradually raise slow-consumer percentage and measure buffers/backpressure.
7. Cancel a fraction of streams to verify cleanup.
8. Disconnect connections across profiles from small to large.
9. Monitor reconnects, SETUP, RESUME, TLS, and connection churn.
10. Run post-fault recovery steady state.
11. Drain all clients and confirm resources return to baseline.
12. Compare time series, logs, and SLOs to determine pass/fail.

When repeating runs, keep application build, JVM flags, payloads, generator counts, and random seeds constant if comparing builds. If workloads change, document changes clearly to avoid invalid comparisons.

## Key Takeaways

- Soak tests uncover time-accumulating bugs; short load tests cannot replace them.
- Slow consumers reduce demand and can grow queues/buffers.
- Buffers must be bounded; overflows require explicit policies like drop, reject, coalesce, or persist.
- Request-stream binds to one interaction; `REQUEST_N` throttles response demand.
- Cancelling subscriptions must release listeners, queues, buffers, and stream-scoped state.
- Mass disconnects generate handshake, TLS, SETUP, RESUME, and subscription-recovery load.
- Exponential backoff with jitter mitigates reconnect storms.
- RESUME restores sessions only when peers retain sufficient state; fallback requires cursors/idempotency.
- Monitor heap and direct memory, GC, event loops, sockets, active streams, and queues.
- Measure p95/p99, throughput, error rate, and recovery time—not averages alone.
- Load generators also require monitoring so they do not become the bottleneck.
- Declare pass only when load, data integrity, and resources all return to expected states after faults.

## References

- [Project Reactor — Backpressure](https://projectreactor.io/docs/core/release/reference/coreFeatures/backpressure.html)
- [Project Reactor — Sinks](https://projectreactor.io/docs/core/release/reference/coreFeatures/sinks.html)
- [Project Reactor — Sinks API](https://projectreactor.io/docs/core/release/api/reactor/core/publisher/Sinks.html)
- [RSocket Protocol](https://rsocket.io/about/protocol/)
- [Spring Framework — RSocket](https://docs.spring.io/spring-framework/reference/rsocket.html)
- [Reactor Netty — Reference Guide](https://projectreactor.io/docs/netty/release/reference/index.html)
- [Netty — Reference-counted objects](https://netty.io/wiki/reference-counted-objects.html)
- [Micrometer — JVM metrics](https://docs.micrometer.io/micrometer/reference/reference/jvm.html)
- [OpenTelemetry — Metrics](https://opentelemetry.io/docs/concepts/signals/metrics/)
