# Ramp, Spike, and Soak Load Testing for Netty Systems

> **Chapter:** Performance  
> **Module:** RUNTIME_NETWORK_ENGINE_NETTY  
> **Context:** Evaluating asynchronous Netty client/server performance, including TCP/UDP, TLS, `Channel`, `EventLoop`, pipeline handlers, codecs, `ByteBuf`, backpressure, and business executors.

## 1. Learning Objectives

After this lesson, you can:

1. Distinguish ramp/load tests, spike tests, and soak tests; choose the right goal for each.
2. Design workloads with controlled connection counts, arrival rates, in-flight requests, payload sizes, and durations.
3. Distinguish open and closed load models, and understand why closed models can hide overload.
4. Step up load to locate saturation knees, measure burst responses, and catch cumulative degradation over long runs.
5. Measure throughput, p50/p95/p99 latency, errors, EventLoop lag, queues, `ByteBuf` direct memory, GC, and recovery.
6. Detect when the load generator becomes the bottleneck, avoid coordinated omission, and validate output correctness so dropped requests are not mistaken for speed.
7. Design scenarios suited to TCP, TLS, WebSocket, or UDP and define pass/fail criteria tied to SLOs.
8. Produce reproducible reports determining capacity limits and headroom before rollout.

## 2. Three Test Types Answer Three Different Questions

No single test proves a system has sufficient performance. Three primary load patterns complement one another:

| Test Type | Load Pattern | Core Question | Desired Findings |
| --- | --- | --- | --- |
| **Ramp / stepped load** | Increase connections or request rate in steps/ramps | How much load can the system sustain before SLO degrades? | Capacity, saturation knee, headroom |
| **Spike / burst** | Jump load rapidly from low to high peak, hold briefly, then drop | How does the system react to sudden surges? | Burst absorption, queue peak, recovery time |
| **Soak / endurance** | Hold steady load over a long period | Are there cumulative bugs or drift after hours? | Memory leaks, resource leaks, latency drift, connection churn |

```mermaid
flowchart LR
    A[Baseline] --> B[Ramp: step up]
    B --> C[Spike: sudden surge]
    C --> D[Recovery: drop to baseline]
    D --> E[Soak: sustained load]
    E --> F[Cooldown and reconciliation]
```

A **stress test** may keep pushing load past expected capacity to observe failure modes and protective limits. It differs from a load test validating SLOs within the supported region. In real test plans, state clearly which type is running so "already overloaded" results are never reported as operational capacity.

### 2.1. Ramp Test: Finding the Capacity Region

A ramp test increases load deliberately. You can vary:

- Active connected `Channel` count.
- Request arrival rate (requests/s or messages/s).
- In-flight requests per `Channel`.
- Payload sizes or large-message ratio.
- TLS connection ratio, WebSocket rate, or client reconnect rate.

A good ramp test does not raise all variables at once. Raising connection count, payload size, and request rate simultaneously makes it hard to tell which factor saturated the system.

### 2.2. Spike Test: Testing Burst Resilience

For example, baseline 1,000 requests/s jumps to 8,000 requests/s for 10 seconds, then returns to 1,000 requests/s. Observe:

- Which requests succeed and which are rejected or time out.
- Whether queues stay within planned caps.
- Whether `Channel.isWritable()` drops and unwritable duration increases.
- How CPU, EventLoop lag, GC, and direct memory react.
- How long backlogs take to drain back to baseline once the spike ends.

A good spike test measures **recovery**, not just peak throughput during those 10 seconds.

### 2.3. Soak Test: Catching Time-Dependent Issues

A system can run fine for 10 minutes yet fail after 6 hours due to:

- `ByteBuf`s or objects retained without being released.
- Uncleaned `Channel`s, timers, scheduled tasks, or listeners.
- Small queues growing slowly because arrival rate slightly exceeds drain rate.
- Leaked threads, file descriptors, sockets, or connection pools.
- Unbounded caches or growing metric label cardinality.
- Accumulating TLS sessions, reconnects, retries, or log buffers.
- Gradually rising latency due to GC, fragmentation, lock contention, or downstream degradation.

Soak tests must run long enough to span GC cycles, reconnects, rotations, cache expirations, and periodic jobs. A long run with unrepresentative or overly light traffic can still miss issues.

## 3. Define the Workload Before Running

Before starting the load generator, document the load model and units.

| Component | Example | Must Clarify |
| --- | --- | --- |
| Concurrent connections | 20,000 TCP clients | Active `Channel`s or logical users? |
| Arrival rate | 5,000 requests/s | Open arrival rate or VU-paced response rate? |
| In-flight | Max 4 requests/Channel | Is pipelining or multiplexing used? |
| Payload | 128 B, 4 KiB, 64 KiB | Mean size and distribution |
| Response | Echo, JSON, binary, streaming | Does it hit DB or other services? |
| Protocol | TCP line, TLS, WebSocket, UDP | Handshakes, framing, control frames |
| Duration | 20 min ramp, 10s spike, 4 hr soak | Are warm-up, cooldown, and recovery included? |
| Client mix | 80% small messages, 20% large messages | Does it reflect production? |
| Think time | 0–500 ms or none | Do clients wait for responses before sending next? |
| Expected outcome | SLO p99 under 150 ms | Computed over which responses and window? |

### 3.1. Use Realistic Workloads, Not a Single Fixed Payload

A benchmark sending only a 16-byte "hello" string rarely represents real systems. Use anonymized distributions or controlled synthetic models:

- Small, medium, and large payloads in realistic proportions.
- Valid requests, validation failures, and a small expected error-response rate.
- New connections, long-lived connections, reconnects, and abrupt client disconnects.
- TLS handshakes alongside post-handshake traffic.
- WebSocket Ping/Pong, fragments, or large messages if the product uses WebSockets.
- UDP datagrams of realistic sizes and simulated packet loss where applicable.

Never use sensitive production data in test environments. Synthetic payloads should approximate real lengths, structure, entropy, and parsing costs.

### 3.2. Separate Connection Load from Request Load

Two systems can both hold 10,000 `Channel`s under completely different loads:

- 10,000 idle `Channel`s sending a heartbeat every 30 seconds.
- 10,000 `Channel`s continuously sending 20 requests/s each.

Concurrent connections stress per-connection resources: descriptors, per-Channel memory, pipelines, and TLS state. Request rate stresses processing capacity: decoders, EventLoops, workers, databases, and outbound paths. Measure and scale these two axes intentionally.

## 4. Open Workload vs. Closed Workload

Two common load-generation models behave very differently.

### 4.1. Closed Model: Fixed Number of Virtual Users

In a closed model, each virtual user sends a request, awaits the response, and then sends the next request (optionally after think time). When the server slows down, each user naturally slows its request rate.

```text
1000 virtual users
Each user:
    send request
    wait for response
    wait 100 ms
    send next request
```

Advantage: easy to model concurrent users and sequential request-response behavior. Drawback: as soon as the server slows, arrival rate drops; the test may **fail to sustain arrival pressure** matching production systems fed by independent event sources.

### 4.2. Open Model: Pre-Scheduled Arrival Rate

In an open model, the generator schedules requests at a target arrival rate regardless of whether prior requests have completed.

For example, 2,000 requests/s continue being scheduled even as response latency climbs. This exposes queue growth, overload, and tail latency when load sources do not back off.

However, the generator needs its own in-flight cap and overload policy. If the generator fails to emit 2,000 requests/s yet the dashboard still claims "target 2,000," the result is invalid. Report both **target arrival rate** and **achieved arrival rate**.

### 4.3. Choosing the Model by Question

| Question | Suitable Model |
| --- | --- |
| 5,000 connected users acting at realistic human pace | Closed or user/session model |
| Event stream emitting 3,000 events/s independent of responses | Open |
| Finding max requests/s before queues build up | Open ramp |
| Measuring a single user's sequential request-wait experience | Closed |
| Testing overload when downstream slows | Open, with measured arrival rate |
| Testing connection churn | Connection open/close model at defined rate |

Neither model is universally superior. Systems often need both session/connection tests (closed) and arrival-rate tests (open).

## 5. Designing a Stepped Ramp Test

Instead of ramping continuously without observation plateaus, use a staircase:

| Phase | Target Connections | Target Request Rate | Hold Duration |
| --- | ---: | ---: | ---: |
| Baseline | 1,000 | 500/s | 5 min |
| Step 1 | 2,000 | 1,000/s | 5 min |
| Step 2 | 4,000 | 2,000/s | 5 min |
| Step 3 | 6,000 | 3,000/s | 5 min |
| Step 4 | 8,000 | 4,000/s | 5 min |
| Step 5 | 10,000 | 5,000/s | 5 min |
| Cooldown | Ramp down | Ramp down | 5 min |

These numbers merely illustrate planning structure; substitute scales matching your service workload.

At each step:

1. Allow sufficient warm-up for connections, JIT, TLS, and caches to stabilize.
2. Record target rate, achieved rate, and active `Channel` count.
3. Measure p50/p95/p99, throughput, errors, timeouts, queues, and memory.
4. Check whether SLOs hold across the entire step or only part of it.
5. If SLOs breach or resources hit safety caps, stop ramping and mark the saturation point.
6. Reduce load and verify backlogs drain back to normal.

### 5.1. Locating the Saturation Knee

```text
Load rises:
    throughput rises nearly linearly
        ↓
    throughput begins to flatten
        ↓
    p95/p99 latency climbs rapidly
        ↓
    queues / rejections / timeouts rise
        ↓
    system saturates
```

The point where throughput flattens while latency climbs is the key indicator. You do not need to wait for 100% CPU: the bottleneck could be a database pool, lock, NIC, EventLoop, direct memory, or connection limit.

**Operational capacity** should sit below the saturation knee with headroom for bursts, deploys, node loss, and traffic variance. Never pick the "barely error-free" edge as a production target.

### 5.2. Keeping Variables Independent

Run separate passes:

- Hold connections fixed, ramp request rate.
- Hold per-client request rate fixed, ramp connections.
- Hold bytes/s roughly constant, vary message size.
- Hold messages/s constant, vary payload size.
- Hold app load constant, enable TLS or raise TLS handshake rate.
- Hold workload constant, vary EventLoop/worker counts to find the sweet spot.

Changing one variable group per pass makes results far easier to interpret.

## 6. Designing a Spike Test

A spike profile needs at least four phases:

```text
          ┌─────────────── Peak ───────────────┐
Rate      /                                    \
   ↑     /                                      \
   |____/                                        \____
   +--------------------------------------------------> time
       baseline    ramp-up      hold      ramp-down  recovery
```

Example:

| Phase | Load | Duration | What to Observe |
| --- | ---: | ---: | --- |
| Baseline | 1,000/s | 5 min | Confirm steady baseline |
| Spike up | 8,000/s | 1–2s | Tolerance to sudden surge |
| Peak hold | 8,000/s | 10s | Queues, rejections, p99, memory |
| Spike down | 1,000/s | 1–2s | Verify load drop registers properly |
| Recovery | 1,000/s | 5–10 min | Backlog, latency, errors return to baseline |

### 6.1. What Must Be Observed

- Do queues hit the exact configured hard limit?
- Does backpressure reach producers, or merely shift backlogs to another executor?
- Do `Channel`s turn unwritable and later return to writable?
- Do rejection counts match policy?
- After the spike, do EventLoop lag and worker queues subside?
- Do heap and direct memory return to reasonable baselines after GC and cleanup?
- Do clients trigger a retry storm after timeouts?
- Does the server drop large batches of valid connections?

A healthy system may **reject part of the load** during a spike, yet must do so cleanly, preserve semantics for accepted requests, and recover promptly.

### 6.2. Testing Multiple Spike Shapes

- **Short spike:** a few seconds, testing buffers and backpressure.
- **Long spike:** several minutes, testing resource caps and drain behavior.
- **Repeated spikes:** multiple cycles, testing accumulation and cooldown.
- **Connection spike:** opening many TCP/TLS connections in a short burst.
- **Reconnect spike:** simulating server restarts where many clients reconnect simultaneously; verify exponential backoff and jitter spread the load.

## 7. Designing a Soak Test

A soak test sustains a representative workload long enough for slow issues to emerge. Example:

| Phase | Duration | Purpose |
| --- | --- | --- |
| Warm-up | 15 min | Stabilize JIT, TLS, caches, and pools |
| Steady load | 4 hours | Watch for memory/latency/queue drift |
| Periodic bursts | Every 30 min | Simulate recurring load peaks |
| Recovery interval | 2 min post-burst | Verify backlog drain |
| Cooldown | 15 min | Stop load and inspect cleanup |

Duration should reflect real lifecycles. If caches expire after 24 hours or certificates rotate daily, a 4-hour soak cannot exercise those events.

### 7.1. Hunting Memory and Resource Leaks

Do not snapshot heap only at start and finish. Track trends continuously:

- Post-GC heap usage (where observable with appropriate tools).
- Direct memory and `ByteBuf` allocator allocation/deallocation counts.
- Process/container RSS.
- Active `Channel`s, open file descriptors, and sockets.
- Thread counts, scheduled task counts, and executor queues.
- Pending requests, retry queues, timers, and subscriptions.
- TLS sessions/caches, connection pools, and metric time series.
- GC frequency, pause duration, and allocation rate.

If memory climbs during warm-up and then plateaus, caches/pools are warming up. If post-GC memory keeps rising roughly linearly under steady workload, investigate object retention, reference counts, caches, and queues.

### 7.2. Hunting Latency Drift

Plot p50/p95/p99 over 1- or 5-minute windows. Compare:

- Start of soak after warm-up.
- After 30 minutes, 1 hour, 2 hours.
- Before and after periodic spikes.
- Near the end of the soak.

If p99 climbs while throughput stays flat, suspect queue wait, GC, downstream pool saturation, lock contention, or growing connection state. If latency looks flat while error rate rises, the system may be failing fast or dropping requests; inspect success rate alongside achieved rate.

## 8. Designing Netty-Appropriate Scenarios

Because Netty is an asynchronous framework, benchmarks must cover connections, pipelines, and resource lifecycles.

### 8.1. TCP

- Use realistic framing; TCP is a byte stream without request boundaries.
- Measure connection setup separately from steady-state message throughput.
- Test both long-lived connections and connection churn.
- Observe `TCP_NODELAY`, socket buffers, RTT, and retransmissions where observable.
- Include slow-reading peers to exercise outbound watermarks/backpressure.
- Prevent the load generator from accidentally multiplexing requests onto one `Channel` incompatibly with the protocol.

### 8.2. TLS

Separate measurement runs:

1. Plain TCP connects without TLS to establish a transport baseline.
2. TLS handshake rate and handshake latency.
3. TLS steady-state throughput on established connections.
4. Concurrent reconnect/handshake rate after spikes.
5. CPU, allocations, direct memory, and certificate validation.

Do not fold TLS handshake costs into steady-state throughput without explicitly stating the new-connection rate. Test with valid certificates and real hostname verification; never use trust-all to speed up benchmarks.

### 8.3. WebSocket

- Measure active connections and messages/s.
- Separate text vs. binary, message sizes, and fragmentation.
- Include Ping/Pong, Close handshakes, and reconnects if production uses them.
- Measure fan-out/broadcast separately from client→server messages.
- Include slow-reading clients to verify per-client queues and drop/close policies.
- Count logical protocol messages; do not count each continuation frame as a business message.

### 8.4. UDP

- Measure datagrams/s, bytes/s, drops/loss, and reordering.
- UDP senders do not automatically throttle via a TCP receive window; tests must observe packet loss and queue overflows.
- Separate send-call success from application-level receiver confirmation.
- Test multiple payload sizes, bursts, and rates exceeding receiver capacity.
- If delivery guarantees are required, the protocol needs ACKs/sequences/retries; measure that overhead explicitly.

## 9. The Load Generator Must Also Be Verified

A test result is only trustworthy when **the generator has enough capacity to produce the load**.

Signs the generator is bottlenecking:

- Generator host CPU runs high, or client event loops/workers lag.
- Achieved request rate falls below target even though the server has headroom.
- Generator ephemeral ports, file descriptors, or NIC hit limits.
- Generator builds up large pending queues, inflating latency on the client side.
- Generator GC/heap/direct memory spikes.
- A single generator machine lacks network bandwidth or connection capacity.

### 9.1. Using Multiple Generators When Needed

You can distribute load across multiple hosts/instances, provided you:

- Synchronize configuration and workload seeds.
- Record target/achieved rates per generator.
- Merge histograms accurately; never average independently computed percentiles to get cluster-wide percentiles.
- Avoid starting all generators in the exact same second when measuring jitter/connection spikes, unless that herd is intentional.
- Confirm the generator network path matches real clients.

### 9.2. Avoiding Coordinated Omission

If a generator sends the next request only **after** the previous response returns, the generator backs off whenever the server slows down. Intervals during which requests should have arrived never enter the latency samples, understating tail latency under overload.

For open workloads, schedule arrivals independently of responses; record:

- Scheduled arrival time.
- Actual send time.
- Response receipt time.
- Delay caused by generator falling behind.
- Requests skipped/rejected at the generator.

You may use recorders supporting coordinated-omission correction where appropriate, provided you understand its assumptions. Best practice is keeping the arrival schedule on the generator, measuring achieved rate, and reporting generator lag separately.

## 10. Metric Suite to Collect

| Group | Metrics | Why It Matters |
| --- | --- | --- |
| Load | Target and achieved connections/s | Confirms the generator creates connections at rate |
| Load | Target and achieved requests/messages/s | Measures load actually reaching the server |
| Throughput | Inbound/outbound bytes/s | Catches large payloads or network saturation |
| Latency | p50/p95/p99/max by request type | Measures user experience and tail latency |
| Correctness | Success, reject, timeout, protocol errors | Separates successful work from dropped requests |
| Netty | EventLoop task lag/duration | Catches blocking handlers or overloaded I/O threads |
| Netty | Active/unwritable channels | Assesses connection count and outbound pressure |
| Netty | Pending outbound bytes / app queues | Checks whether backlogs stay bounded |
| Executor | Active threads, queue depth, rejections | Checks whether workers are saturated |
| Memory | Heap, direct memory, RSS | Detects leaks and off-heap pressure |
| GC | Allocation rate, pauses, frequency | Quantifies GC-induced latency |
| OS | CPU, run queue, NIC, sockets, FDs | Tracks system-level limits |
| Dependencies | DB pool, downstream latency, timeouts | Locates bottlenecks outside Netty |
| Recovery | Time to drain, time to baseline | Measures resilience after bursts |

Never store averages alone. Use histograms and time series over proper windows while keeping metric label cardinality bounded.

### 10.1. Definitions Must Be Consistent

- **Request accepted:** server acknowledged receipt per policy.
- **Request completed:** business logic finished per contract.
- **Response write success:** Netty write promise completed.
- **Client observed response:** client decoded the correlated response.
- **Failed request:** explicitly define whether it covers timeouts, rejects, protocol errors, business failures, or disconnects.

Never lump these milestones into an ambiguous single "success rate."

## 11. SLO- and Capacity-Based Pass/Fail Criteria

Example criteria for a request-response service (illustrative figures; replace with real SLOs):

| Condition | Sample Criterion |
| --- | --- |
| Ramp at 4,000 requests/s | p95 under 100 ms, p99 under 200 ms |
| Success rate at target load | At least 99.9% |
| Rejections | Occur only when defined admission limits are exceeded |
| Memory | No unbounded growth after warm-up |
| EventLoop | Lag p99 below internal budget |
| 3× baseline spike for 10 seconds | No crashes; queues stay within hard caps |
| Post-spike recovery | Backlog and latency return to baseline within 2 minutes |
| 4-hour soak | Zero memory/FD/thread leaks; p99 does not drift past SLO |
| Correctness | Zero lost/duplicated logical operations beyond published semantics |

Do not treat these sample figures as production defaults. Criteria require an owner, measurement window, minimum sample count, workload type, and environment specification.

### 11.1. Safe Test Termination

Define abort conditions before starting:

- Error rate stays above safety thresholds continuously.
- Memory/FDs/sockets approach hard limits.
- Shared DB/downstream used by other environments is impacted.
- Generator reaches saturation.
- Signs of data loss or uncontrolled side effects appear.
- Testing exceeds approved scope.

Run load tests in controlled environments or with proper authorization; never generate arbitrary spikes/stress against production or third-party systems.

## 12. Complete Example Test Plan

Suppose a Netty gateway receives TCP/TLS messages, decodes JSON, dispatches business tasks to a bounded executor, and returns responses.

### 12.1. Objectives

- Determine requests/s capacity while maintaining 5,000 connected `Channel`s.
- Verify p99 response latency remains under 250 ms at target load.
- Verify a 3× baseline spike keeps queues below hard caps.
- Verify a 4-hour soak exhibits no direct memory, `Channel`, or task leaks.
- Confirm that when downstream slows, backpressure/rejection engages and the gateway recovers.

### 12.2. Profile

| Test | Profile | Duration |
| --- | --- | --- |
| Baseline | 1,000 Channels, 500 requests/s | 10 min |
| Ramp | 1,000 → 5,000 Channels; 500 → 4,000 requests/s in steps | 30 min |
| Spike | 1,000 → 12,000 requests/s in 2s, hold 15s, drop to 1,000 | 5 min including recovery |
| Soak | 5,000 Channels, 2,500 requests/s, 3× burst every 30 min | 4 hours |
| Slow downstream | Hold 2,000 requests/s, inject simulated business latency | 15 min |
| Cooldown | Stop load, wait for pending to hit 0, close clients | 10 min |

### 12.3. Required Report Contents

- Commit/build version, JDK, Netty version, OS/kernel, and JVM flags.
- CPU/RAM/NIC, container limits, node count, and topology.
- TLS provider, cipher policy, certificates, protocol, and codecs.
- Payload distribution, connection model, and open/closed arrival model.
- Target/achieved rates, active `Channel`s, and in-flight limits.
- p50/p95/p99, errors/rejects/timeouts, and throughput.
- EventLoop lag, worker queues, pending bytes, direct memory, heap, GC, and FDs.
- Step timestamps, saturation knee, stop conditions, and recovery duration.
- Any differences between test and production environments must be documented.

Never report solely "server achieves 10,000 requests/s." Include latency, success/error rates, payload, connection count, duration, and resource consumption.

## 13. Interpreting Common Findings

| Finding | Possibilities to Investigate |
| --- | --- |
| Throughput flat, p99 rising fast, high CPU | CPU-bound handlers, encode/decode, TLS, or allocations |
| Throughput flat, p99 rising, low CPU | DB/network waits, locks, pool saturation, EventLoop task queues |
| Active channels increase while requests/s stays flat | Connection overhead, idle clients, or admission/worker bottlenecks |
| Direct memory climbs steadily in soak | `ByteBuf` retain/release, outbound pending, allocators, or buffer queues |
| Heap flat while RSS climbs | Direct/native memory, TLS providers, allocators, socket buffers |
| EventLoop lag spikes alongside business latency | Blocking code leaked onto EventLoop or overly heavy callbacks |
| Post-spike latency fails to return to baseline | Undrained queues, retry storms, leaks, degraded caches/connection pools |
| Client timeouts climb while server completed count stays high | Slow outbound responses, network/slow-reading clients, or misaligned timeout budgets |
| Achieved rate below target while server is idle | Load generator, client scheduler, or generator network bottleneck |
| Soak starts well, p99 degrades near the end | Memory/resource leaks, GC, periodic tasks, downstream drift |

These are hypotheses for investigation, not automatic diagnoses. Use tracing, thread dumps, heap/native memory profiling, and network metrics to establish root cause.

## 14. Common Mistakes When Load Testing Netty

| Mistake | Consequence | Remedy |
| --- | --- | --- |
| Running only a few-second benchmark | Misses JIT, GC, leaks, and latency drift | Include warm-up, ramp, and soak |
| Using closed model for independent load sources | Slow server causes generator to back off | Use open model and measure achieved rate |
| Scaling requests/s without scaling connections | Ignores per-Channel resource costs | Test both axes independently |
| Every payload is a tiny fixed size | Unrealistic results vs. production | Use realistic payload distributions |
| Omitting TLS handshakes | Underestimates connection churn cost | Measure handshakes and steady state separately |
| Measuring throughput alone | Misses tail latency and errors | Collect p95/p99, success/reject/timeout |
| Treating write futures as response delivery | False success reporting | Measure client responses or business ACKs |
| Generator misses target yet target is reported | Wrong capacity figures | Report target, achieved, and generator lag |
| Coordinated omission | Overload latency severely understated | Open schedule; record scheduled and actual send times |
| All clients reconnect simultaneously | Unrealistic or accidental thundering herd | Model jitter if that matches production behavior |
| Skipping correctness verification | High throughput from drops/duplicates | Verify sequences, counts, checksums, or operation IDs |
| Not monitoring direct memory | Off-heap OOM | Track native/direct memory and allocators |
| Not observing queues/backpressure | Blind to where data accumulates | Per-layer metrics, hard caps, and rejections |
| Not testing recovery | Misses wedged states post-burst | Measure drain and time-to-baseline |
| Testing only a single node | Misses load balancing / hot-shard skew | Test multi-node topology and distribution |
| Changing multiple configs at once | Unclear which change drove the difference | Change one factor at a time, save config/version |

## 15. Execution and Reporting Workflow

1. **Lock objectives:** capacity, spike resilience, soak stability, or stress behavior.
2. **Define workload:** connections, request rate, in-flight, payloads, protocol, open/closed model.
3. **Define SLO / pass-fail:** throughput, latency percentiles, error rate, memory, and recovery time.
4. **Validate generator:** sufficient CPU, network, sockets, connections, and achieved rate.
5. **Warm-up / baseline:** verify environment and metrics work properly.
6. **Run ramp:** step up gradually, locate saturation knee and headroom.
7. **Run spike:** inspect peak, hard limits, rejections, and recovery.
8. **Run soak:** sustain load long enough to watch memory/latency/FD/thread drift.
9. **Reconcile correctness:** accepted/completed counts, duplicates, missing items, checksums/sequences, and response correlation.
10. **Analyze:** combine application metrics, Netty, JVM, OS, network, and dependencies.
11. **Repeat under control:** change one variable while holding workload and environment constant.
12. **Report:** archive profile, versions, raw metrics, charts, saturation point, limits, and remaining risks.

## 16. Self-Check Questions

1. Which three distinct questions do ramp, spike, and soak tests answer?
2. Why might a closed-model test fail to maintain pressure once the server slows down?
3. When increasing `Channel` count while holding request rate constant, which aspect are you testing?
4. What throughput/latency/queue signs identify the saturation knee?
5. Why must a spike test measure recovery time after load drops?
6. How does heap rising during warm-up and flattening differ from post-GC heap rising steadily during a soak?
7. Why must target arrival rate and achieved arrival rate be reported separately?
8. In which direction does coordinated omission skew p99?
9. Why measure TLS handshakes separately from steady-state throughput?
10. If p99 climbs while CPU stays low, which queues and dependencies do you inspect?
11. How do you prove high throughput isn't caused by the server silently dropping requests?
12. When should a stress test be aborted for safety?
13. Why can't you average p99 across multiple load generators to compute cluster p99?
14. What kind of bug can a 4-hour soak test miss if certificate rotation happens every 24 hours?

## 17. References

- **Netty 4.1 API:** `Bootstrap`, `ServerBootstrap`, `Channel`, `EventLoop`, `ChannelPipeline`, `WriteBufferWaterMark`, `Channel.isWritable()`, `EmbeddedChannel`.
- **Netty memory management:** `ByteBuf`, reference counting, pooled allocators, and direct memory.
- **JVM observability:** JFR, GC logs, heap/native memory metrics, thread dumps, and process RSS.
- **Load testing:** open/closed workload models, ramp/staircase, spike, soak, stress, coordinated omission, and percentile histograms.
- **Prometheus / OpenTelemetry / Micrometer:** Counter, Gauge, Histogram, rate, latency buckets, and cardinality.

> **Takeaway:** A credible load test must prove simultaneously that **load actually reached the server**, **business results remained correct**, **latency/errors stayed within SLO**, and **the system recovered once load subsided**. Ramp finds limits, spike tests burst response, and soak exposes time-accumulating issues.
