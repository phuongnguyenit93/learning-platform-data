# Rejection, Load Shedding, and Work Prioritization Policies

## 1. Problem: The System Accepts Connections Yet Is Out of Serving Capacity

A Netty server can read and decode data rapidly via its `EventLoop`s, while business processing, database queries, or writing responses run much slower. Accepting every request causes work queues and write buffers to grow, tail latency for **all** requests degrades, and the system can run out of memory or stop responding. This requires an explicit **load-control policy** beyond backpressure signaling alone.

For example: a cluster sustains roughly 100 requests/second while receiving 140 requests/second. Every second, around 40 requests pile into the queue. A bounded queue only delays overload; it creates zero extra processing capacity. If all requests wait indiscriminately, critical requests can easily expire before execution even starts.

Three distinct decisions must be separated:

1. **Rejection (admission control):** refuse new work when safe serving capacity is gone; return an error signal or close the connection per protocol.
2. **Load shedding:** proactively drop, cancel, or degrade low-value, expired, or optional work to protect core functionality.
3. **Work prioritization (scheduling):** decide which work gets resources first and how much capacity each tier receives when busy.

In the `RUNTIME_NETWORK_ENGINE_NETTY` module, these decisions must integrate with `EventLoop`, `Channel`, pipeline handlers, write buffers, `ByteBuf`, TCP/UDP, and TLS while avoiding any blocking on I/O threads.

**After this lesson**, learners will be able to choose policies matching overload types, design concurrency limits and bounded queues, implement fair priority tiers, build rejection gates inside Netty pipelines, and verify behavior via latency, rejection counts, memory, pending task counts, and fairness metrics.

## 2. Identifying Exactly Where Overload Occurs

Backpressure is how you **slow down the sender or work source** when downstream cannot keep up. Rejection and load shedding answer a different question: once service commitments can no longer be met, which work do we drop and how do we inform the sender?

| Bottleneck | Observable Signals | Appropriate Policy | Netty Caveats |
| --- | --- | --- | --- |
| Network ingress / decoding | Incoming frames exceed processing capacity; decoder accumulates data | Cap frame size, rate-limit per client, pause reads with a resume path | Bound frames before allocating/retaining large buffers; pausing reads does not discard already-decoded messages |
| Business queue | `queueDepth`, queued task age, and active tasks climb | Cap `inFlight`, bounded queue, reject early, drop expired tasks | Never run heavy work inside `channelRead`; never use `CallerRunsPolicy` on an EventLoop |
| External dependencies | Connection pool/DB/APIs exhausted; timeouts rise | Bulkheads, timeouts, circuit breakers, per-downstream concurrency caps | Do not let tasks waiting on one dependency tie up resources for unrelated request types |
| Outbound to slow client | `Channel.isWritable()` flips `false`; write buffer swells | Reduce response emission, cap generated data, stop queuing replies, close slow clients per policy | Write-buffer watermarks reflect only part of `Channel` write pressure, not total work limits |
| Whole service overloaded | p99 latency and timeout rates climb across client groups | Global admission control + per-tenant quotas + priority shedding | Reserve capacity for critical requests; curb retry storms |

Never conclude `channel.isWritable() == true` means the server has spare CPU, memory, or workers. Conversely, idle workers do not mean responses can push out to slow clients. You need **multiple load-control gates**, each protecting a specific resource.

```mermaid
flowchart TD
    A[Client / TCP / HTTP] --> B[Netty decoder + frame limit check]
    B --> C{Client / tenant quota and in-flight limit?}
    C -- No --> R[Controlled rejection]
    C -- Yes --> D{Remaining deadline and capacity sufficient?}
    D -- No --> S[Load shedding / drop expired request]
    D -- Yes --> E[Bounded queue per priority tier]
    E --> F[Bounded worker / downstream]
    F --> G{Channel still able to accept response?}
    G -- Yes --> H[writeAndFlush + observe ChannelFuture]
    G -- No --> I[Close/cancel per protocol and free resources]
    H --> J[Release permit / update metrics]
    R --> J
    S --> J
    I --> J
```

## 3. Rejection Policy: Admit Conditionally, Reject as Early as Possible

A request should be admitted **only when** the system holds sufficient budget for the work it promises to execute. Budgets usually span: running tasks, queued tasks, max wait time, memory capacity, client/tenant quotas, and downstream health. Start with simple limits and calibrate from measurements.

### 3.1. Limit Layers

- **Global limit:** stops total running and waiting requests from growing unboundedly; the final line of defense.
- **Per-client/tenant limit:** prevents one heavy client from exhausting capacity for others. Multi-tenant services should enforce quotas per authenticated tenant identity.
- **Per-work-type/downstream limit:** heavy queries, DB writes, or external API calls need separate budgets so one slow dependency does not drag down all others.
- **Deadline-based limit:** do not enqueue a request if estimated queue wait plus execution time already exceeds its remaining `deadline`.

A simple design defines `inFlight = running + queued + awaitingResponse`; increment upon admission and decrement **exactly once** when the task finishes, cancels, or response completes. Add a bounded queue to cap memory and wait time. `inFlight` is accurate only for its defined scope; if you count only CPU work and exclude responses pending write, add a separate egress limit.

### 3.2. Protocol-Appropriate Rejection Responses

| Protocol / Scenario | Recommended Behavior | What to Avoid |
| --- | --- | --- |
| HTTP: specific client/tenant quota exceeded | `429 Too Many Requests`, optionally with `Retry-After` when a reasonable retry time is known | Returning `200` and silently dropping work; promising ungrounded recovery times |
| HTTP: whole service or downstream temporarily overloaded | `503 Service Unavailable`, optionally with `Retry-After` if reliable info exists | Letting all clients retry immediately, simultaneously, and unboundedly |
| Custom TCP protocol | `BUSY` / rejection message with `request-id`, or close connection if unable to respond safely | Writing errors exceeding connection write capacity; dropping messages leaving clients hanging forever |
| UDP | Drop datagram or send short error code where appropriate; per-source quotas and anti-amplification | Sending rejection replies many times larger than incoming datagrams |
| Slow client / unwritable channel | Stop generating data; consider closing per timeout/policy | Spamming `writeAndFlush` assuming Netty automatically caps replies |

Rejection is an expected outcome under overload, so track it via dedicated logs/metrics distinct from application bugs. In HTTP, retry only safe or idempotent operations with exponential backoff + jitter and a bounded retry budget. Emitting too many error responses also costs CPU and bandwidth: closing connections or throttling reads is sometimes safer protection.

### 3.3. Why Bigger Queues Do Not Solve the Problem

By Little's Law near steady state, `L ≈ λ × W` (average work in system equals completion throughput times average residence time). Larger queues primarily inflate `W`. For instance, a 4-thread worker pool averaging 50 ms per job yields ideal capacity around `4 / 0.05 = 80 jobs/second` without overhead or contention. Under 150 jobs/second, backlog grows ~70 jobs/second; a 64-slot queue fills in under a second. Shrinking `queueCapacity` to protect target latency usually helps far more than growing queues to thousands of items.

## 4. Intentional Load Shedding

Load shedding should rely on **business value and deadlines**, not treat every request identically at random. Common techniques:

| Technique | Example | Safety Precondition |
| --- | --- | --- |
| Drop before execution | Skip non-critical telemetry updates when queue nears full | Data is loss-tolerant and drop rate is metered |
| Coalescing / keep latest only | Collapse 10 status updates for the same device into the last update | Logic needs only latest state, not intermediates |
| Sampling | Emit only 10% of debug events under high load | Never use for audit, transactions, or mandatory safety data |
| Cancel expired work | Discard queries whose `deadline` passed before a worker starts | Release permits, memory, and emit clear timeout outcome |
| Degraded fallback | Serve time-bounded cached data instead of calling recommender service | Indicate staleness if it affects user decisions |
| Shed secondary features | Skip secondary analytics after committing the core transaction | Clear separation between mandatory and optional actions |

Never arbitrarily drop transactions, payment commands, audits, or delivery-guaranteed messages: protocols must support rejection/retry, deduplication, idempotency, and/or durable persistence. Cancelling an already-acknowledged command inside a queue can violate commitments; define clearly **when the system confirms responsibility**. Cancelling a `Future` also does not guarantee downstream I/O stopped; handle timeouts, late results, and permit release cleanly.

### 4.1. Hysteresis-Based Shedding Modes

Example three-tier policy; thresholds are illustrative and must be tuned to SLOs, real load, and hardware:

| Mode | Entry Signal (example) | Action |
| --- | --- | --- |
| `NORMAL` | Queue under 50%, healthy deadline headroom | Admit under standard quotas; collect baseline metrics |
| `DEGRADED` | Queue above 60% or p99 nearing budget | Cut background task quotas, shed expired work, pause optional features |
| `CRITICAL` | Queue above 85% or oldest wait approaching deadline | Early-reject low-priority tiers; reserve budget for core business |
| `RECOVERY` | Queue drops below 40% and latency stays stable, e.g., 30 seconds | Raise quotas **stepwise**, then return to `NORMAL` |

Separate entry/exit thresholds and hold durations prevent rapid oscillation. Never rely on CPU alone: when a DB slows down, Netty CPU can stay low while `inFlight` and wait times climb. Combine queue depth, task age, active permits, error rate, and end-to-end latency.

## 5. Prioritizing Work Without Starving Other Groups

**Priority levels only matter when tied to resource allocation policies.** Classify by business criticality and deadlines, for example:

| Tier | Sample Work | Policy Under High Load |
| --- | --- | --- |
| `P0` — critical | Essential control heartbeats, operational safety tasks | Reserved minimum quota, short execution cap, still load-controlled |
| `P1` — interactive | Direct user requests, business commands needing prompt replies | Gets most available capacity; bounded per tenant |
| `P2` — background | Secondary syncs, reporting, sampleable telemetry | Throttled, coalesced, or shed before impacting P0/P1 |

**Strict priority** (always draining P0 first) risks starving P1/P2 completely if P0 arrives continuously. Instead, use **weighted round robin** or **deficit round robin**: for instance, grant up to 6 turns for P0, 3 for P1, and 1 for P2 per cycle, allowing tiers with remaining work to borrow unused capacity. If execution times vary widely across requests, schedule by **estimated cost/tokens** rather than raw request counts; `deficit round robin` avoids favoring tiny or huge jobs unfairly.

Practical scheduler rules:

1. **Bound item counts and ages** for *each* queue as well as the total. Default `PriorityBlockingQueue` is **unbounded**; sorting by priority alone does not prevent OOM.
2. **Protect minimum capacity** for critical tasks while capping P0 so it cannot consume infinite capacity. Lend unused capacity to other tiers.
3. **Per-tenant fairness inside each tier** so one tenant cannot monopolize P1's quota. Priority must be authenticated/classified server-side; never trust client-supplied `priority=critical` headers.
4. **Deadline-aware admission:** reject already-expired jobs at entry; use bounded aging for long-waiting tasks to prevent starvation without reviving expired jobs.
5. **Preserve protocol ordering if required:** a single TCP connection may send pipelined requests processed in parallel out of order. Use `request-id`s, or a serial scheduler for protocols requiring strict sequence.

Example: a cluster handles 100 jobs/second while arrivals are P0=10, P1=70, P2=60. If jobs have equal cost and P0/P1 SLOs must be protected, process all 10 P0 + 70 P1, leave ~20 slots for P2, and shed 40 P2 jobs. If P0/P1 rise further, quotas and fairness rules dictate what gets rejected; no tier gets an unlimited guarantee.

## 6. Implementing a Bounded Admission Gate with Netty 4.x

The example below shows a **one-request-per-line** TCP server replying `OK`, `ERROR`, or `BUSY`. `LineBasedFrameDecoder` caps incoming frames; `StringDecoder` turns `ByteBuf` into `String` before worker handoff. A shared `CapacityGate` caps total active/queued requests across channels; `ThreadPoolExecutor` uses a bounded queue and `AbortPolicy` to reject when full.

```java
import io.netty.channel.ChannelFuture;
import io.netty.channel.ChannelFutureListener;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.SimpleChannelInboundHandler;
import java.util.concurrent.RejectedExecutionException;
import java.util.concurrent.ThreadPoolExecutor;
import java.util.concurrent.atomic.AtomicInteger;

// Share one instance across Channels of the same service.
final class CapacityGate {
    private final AtomicInteger inFlight = new AtomicInteger();
    private final int limit;

    CapacityGate(int limit) {
        if (limit <= 0) throw new IllegalArgumentException("limit must be positive");
        this.limit = limit;
    }

    boolean tryAcquire() {
        for (;;) {
            int current = inFlight.get();
            if (current >= limit) return false;
            if (inFlight.compareAndSet(current, current + 1)) return true;
        }
    }

    void release() {
        inFlight.decrementAndGet(); // Once per successful tryAcquire().
    }

    int used() { return inFlight.get(); }
}

// Instantiate one handler per Channel; gate and pool are shared.
final class AdmissionHandler extends SimpleChannelInboundHandler<String> {
    private final CapacityGate gate;
    private final ThreadPoolExecutor workers;

    AdmissionHandler(CapacityGate gate, ThreadPoolExecutor workers) {
        this.gate = gate;
        this.workers = workers;
    }

    @Override
    protected void channelRead0(ChannelHandlerContext ctx, String request) {
        // isWritable() reflects Channel write pressure, not a substitute for gate.
        if (!ctx.channel().isWritable() || !gate.tryAcquire()) {
            reject(ctx);
            return;
        }

        try {
            workers.execute(() -> {
                String reply;
                try {
                    reply = processBusinessRequest(request);
                } catch (Exception failure) {
                    reply = "ERROR";
                }

                // Netty allows write from other threads; outbound work
                // dispatches to the proper EventLoop. Permit held until write finishes.
                try {
                    if (!ctx.channel().isActive() || !ctx.channel().isWritable()) {
                        gate.release();
                        ctx.close();
                        return;
                    }
                    ChannelFuture write = ctx.writeAndFlush(reply + "\n");
                    write.addListener((ChannelFutureListener) future -> {
                        gate.release();
                        if (!future.isSuccess()) ctx.close();
                    });
                } catch (RuntimeException writeFailure) {
                    gate.release();
                    ctx.close();
                }
            });
        } catch (RejectedExecutionException fullOrShuttingDown) {
            gate.release(); // Acquired permit, yet pool rejected work.
            reject(ctx);
        }
    }

    private static String processBusinessRequest(String request) {
        // Replace with real business logic; never run heavy work on EventLoop.
        return "OK";
    }

    private static void reject(ChannelHandlerContext ctx) {
        if (!ctx.channel().isActive()) return;
        if (!ctx.channel().isWritable()) {
            ctx.close(); // Avoid adding errors to an already full outbound buffer.
            return;
        }
        ctx.writeAndFlush("BUSY\n");
        // Production: rate-limit BUSY per client; optionally close Channel
        // after repeated rejections to prevent error-reply storms.
    }
}
```

Corresponding pool and pipeline setup (placed in server initialization, shutting down the pool on stop):

```java
ThreadPoolExecutor workers = new ThreadPoolExecutor(
    4, 4, 0L, java.util.concurrent.TimeUnit.MILLISECONDS,
    new java.util.concurrent.ArrayBlockingQueue<>(64),
    new ThreadPoolExecutor.AbortPolicy()
);
CapacityGate sharedGate = new CapacityGate(68); // 4 running + max 64 queued.

// In ServerBootstrap:
bootstrap.childOption(
    io.netty.channel.ChannelOption.WRITE_BUFFER_WATER_MARK,
    new io.netty.channel.WriteBufferWaterMark(32 * 1024, 128 * 1024)
);
bootstrap.childHandler(new io.netty.channel.ChannelInitializer<io.netty.channel.socket.SocketChannel>() {
    @Override
    protected void initChannel(io.netty.channel.socket.SocketChannel ch) {
        ch.pipeline().addLast(new io.netty.handler.codec.LineBasedFrameDecoder(4096));
        ch.pipeline().addLast(new io.netty.handler.codec.string.StringDecoder(
            java.nio.charset.StandardCharsets.UTF_8));
        ch.pipeline().addLast(new io.netty.handler.codec.string.StringEncoder(
            java.nio.charset.StandardCharsets.UTF_8));
        ch.pipeline().addLast(new AdmissionHandler(sharedGate, workers));
    }
});
```

**Limitations of the example:** this minimal gate demonstrates a single priority level; real deployments need per-tenant quotas, deadlines, metrics, job timeouts, `request-id` for multiplexing/pipelining, explicit exception policies, and pool lifecycle management. If passing `ByteBuf` instead of `String` to workers, `retain()`/copy before leaving the handler and `release()` on every exit path: `SimpleChannelInboundHandler` normally auto-releases inbound messages after `channelRead0`. Never hold references to a released `ByteBuf` inside an asynchronous task.

The snippet intentionally uses `AbortPolicy`. `CallerRunsPolicy` executes rejected tasks directly on the calling thread; if that thread is Netty's `EventLoop`, heavy work blocks I/O, heartbeats, and every Channel sharing that EventLoop. Queues must be bounded; never rely on unbounded defaults from thread-pool factories unchecked.

### 6.1. Watermarks and Read Control

Netty supports `WriteBufferWaterMark(low, high)`: when pending outbound bytes exceed `high`, `Channel.isWritable()` can turn `false`; when draining below `low`, it can return `true` and fire `channelWritabilityChanged`. This provides hysteresis for **each channel's write buffer**, not a server-wide throttle command.

```java
@Override
public void channelWritabilityChanged(ChannelHandlerContext ctx) {
    if (ctx.channel().isWritable()) {
        // Opportunity to resume emitting from a bounded producer.
        // E.g., scheduleNextChunk() if demand and quota remain.
    } else {
        // Stop generating/pushing outbound data for this slow Channel.
    }
    ctx.fireChannelWritabilityChanged();
}
```

`AUTO_READ=false` or manual `ctx.read()` can curb inbound data on a channel, provided you include a **resume path** once pressure drops. It does not recall messages already past the decoder, does not replace queue bounds, and can interfere with handshakes/protocol handlers if misplaced. For HTTP/2, many streams share one connection: prefer per-stream/request flow control and quotas before freezing reads across the whole connection. For TLS, keep handshakes and close events progressing cleanly when changing read modes.

## 7. Combining Admission Control, Shedding, and Priority Scheduling

In multi-priority systems, a bare `AdmissionHandler` is not enough. Separate `AdmissionController` from queues and workers using this conceptual API:

```text
onRequest(request):
    validate_frame_auth_and_request(request)
    tenant = authenticatedTenant(request)
    priority = serverClassifies(request, tenant)  // never trust self-declared priority

    if expired(request.deadline) or estimatedCostExceedsBudget(request):
        reject_or_timeout(request); return
    if not globalPermit.tryAcquire()
       or not tenantPermit.tryAcquire(tenant)
       or not downstreamPermit.tryAcquire(request.type):
        releaseAnyPermitsAlreadyAcquired()
        reject_busy(request); return

    if not boundedPriorityQueue[priority].offer(request):
        releaseAllPermits()
        reject_busy(request); return

dispatcherLoop():
    select_queue_by_weight_and_tenant_fairness()
    if expired(task.deadline):
        report_timeout(task); releaseAllPermits(); continue
    execute_async_with_timeout(task)
    on_completion_or_cancel:
        send_response_if_channel_can_accept_it()
        releaseAllPermitsExactlyOnce()
```

This is **policy pseudocode**, not compilable Netty code. In real implementations, wrap acquired permits in an object with an idempotent `close()` (`AtomicBoolean.compareAndSet`) to guard against concurrent completion, cancellation, timeout, and channel close. For async tasks with late callbacks, check request state before writing replies. Under load, the scheduler should pull work in small chunks and yield the EventLoop; heavy dispatchers belong on a dedicated executor, never spinning long loops on the EventLoop.

Split decisions across two moments: **admission upon request arrival** to protect memory and work count; **scheduling right before execution** to protect deadlines, priorities, and worker resources. When work is cancelled while still queued, dequeue it or mark it skipped and release permits so `inFlight` never leaks.

## 8. Measurement, Testing, and Operations

Minimum metrics should include low-cardinality `reason`, `priority`, and `tenant` labels:

- `admission_accepted_total` and `admission_rejected_total{reason=global_limit|tenant_limit|pool_full|expired|unwritable}`; measure reject rates per priority tier.
- `inflight_requests`, `worker_active_count`, `worker_queue_depth`, `oldest_queue_wait_ms`, and queue wait percentiles.
- p50/p95/p99 latency from receipt to response completion, timeouts, and error rate; track **goodput** (useful requests completed within deadline), not just raw throughput.
- Unwritable channel counts, unwritable duration, pending bytes, slow-closed connections; direct/off-heap and heap memory.
- Shed/drop/coalesce rates; execution share across P0/P1/P2 and across tenants to detect starvation.

Verify handler logic with `EmbeddedChannel`, plus real TCP/HTTP load tests:

| Scenario | Verifiable Expectation |
| --- | --- |
| `inFlight` below limit, queue has space | Admits request; after write succeeds or fails, permits return to baseline |
| `inFlight` full or pool throws `RejectedExecutionException` | Rejects immediately; skips business execution; zero permit leaks |
| Write buffer exceeds high watermark | Stops queuing bulk responses; handles/closes slow connection per policy; recovers below low watermark |
| One tenant floods requests | That tenant hits its quota before hurting other tenants' minimum quotas |
| Heavy P2 burst while P0/P1 arrive steadily | Timely P0/P1 goodput stays protected; P2 either gets its share or sheds cleanly without unbounded queue growth |
| Task times out before starting | Never executes expired work, never sends late success, releases all permits |
| Client keeps retrying on `BUSY`/503 | Retry rate bounded; server avoids amplifying overload via error replies |
| Channel closes mid-task | Callback never writes to closed connection; all `ByteBuf`/permits owned by task release |

For fairness/priority tests, apply concurrent multi-tier load and count requests **completing within deadline** over a sufficient window. Checking queue length or dequeue order alone does not prove P0 is truly protected. Inject downstream errors, slow readers, and timely channel closes to catch resource-release bugs.

### Common Design Pitfalls

1. **Simply increasing queue size when timeouts rise:** bigger backlogs usually worsen tail latency.
2. **Using `Channel.isWritable()` as a CPU load cap:** tracks only channel outbound pressure, missing workers and downstreams.
3. **Using `CallerRunsPolicy` in `channelRead`:** shifts heavy work onto the EventLoop and stalls all channels on that thread.
4. **Strict priority without quotas/fairness:** one tier or tenant starves others indefinitely.
5. **Dropping work without releasing resources:** leaks `ByteBuf`, permits, completion futures, or queue memory.
6. **Using blind retries for 429/503:** synchronized retries turn brief spikes into prolonged retry storms.
7. **Pausing reads without a resume path:** channels hang forever; or pausing at the wrong layer breaks TLS/HTTP/2.

## 9. Design Exercise

A Netty service has 8 business workers and 3 tiers: `P0` (control), `P1` (interactive), and `P2` (background sync). During peak hours P2 spikes sharply while several TCP clients read responses very slowly. Propose limits for `inFlight`, per-tier queues, tenant quotas, watermarks, `deadline`, rejection codes, and metrics to keep P0/P1 p99 within SLO. Explain how to stop P2 from filling the whole queue and how to stop P0 from starving P1/P2.

A sound proposal demonstrates **two independent budgets**: a processing budget (workers, concurrency, downstream) and an egress budget (channel buffers, response size, client read time). Bounded queues plus admission control cap backlog growth; priority tiers with quotas/fairness protect critical work; shedding drops P2 or expired tasks; controlled `BUSY`/429/503 replies help clients back off; and measuring goodput plus p99 proves the policy meets its goals.
