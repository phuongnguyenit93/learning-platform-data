# Avoiding Local Optimizations That Overload Downstream Systems

## 1. The Problem: Making One Component Faster Can Make the Whole System Slower

In the **RUNTIME_NETWORK_ENGINE_NETTY** module, we build asynchronous clients and servers with Netty using `EventLoop`, `Channel`, `ChannelPipeline`, codecs, and TCP/UDP transports. We also manage `ByteBuf`, reference counting, backpressure, TLS, `EmbeddedChannel` testing, and keeping the EventLoop unblocked. Optimizations at one layer can increase pressure on the next layer if system-wide capacity is ignored.

For instance, a Netty gateway is tuned to accept 10,000 requests/second. The team adds workers, groups requests into large batches, and enables fast retries for transient errors. The gateway achieves higher throughput, yet the database can sustainably handle only 2,000 requests/second. Query queues grow continuously, connection pools exhaust, and wait times exceed timeouts. Clients retry, sending even more requests to the database. As a result, **the gateway looks faster while the overall service becomes slower and more fragile**.

This is local optimization: improving one component by shifting extra work, latency, or cost onto another component.

This lesson focuses on optimizing Netty while respecting downstream capacity:

- Measure throughput and capacity per layer instead of measuring only gateway intake.
- Bound concurrency and queues before dispatching work to backend services.
- Use backpressure, admission control, rate limiting, and load shedding to keep load within budget.
- Tune batching, caching, retries, and connection pools based on end-to-end impact.
- Propagate deadlines, classify errors, and retry only when business semantics allow.
- Test with slow, failing, and recovering downstream services; prove the system never builds unbounded backlogs.

## 2. Viewing the System as a Capacity Chain

A request typically traverses multiple components:

```text
Client
  │
  ▼
Netty accept / TLS / decode
  │
  ▼
Authentication / routing / admission control
  │
  ▼
Business worker / application queue
  │
  ▼
Database / cache / RPC / message broker
  │
  ▼
Response encode / TLS / ChannelOutboundBuffer
  │
  ▼
TCP socket / network / client
```

Each layer has its own processing capacity, connection limits, memory budget, and timeouts. If layer A produces work faster than layer B can process it, the difference must accumulate somewhere: queues, pending futures, connection pools, socket buffers, or application memory.

**Queues do not increase downstream capacity.** Queues only absorb bursts for a finite interval, trading memory for waiting time. If average arrival rate exceeds service rate over an extended period, queues grow until limits are hit or resources run out.

### 2.1. Defining Capacity and Offered Load

- **Offered load:** rate of work sent to a component, e.g., requests/second or bytes/second.
- **Service capacity:** rate a component can sustainably process under a specific load profile and SLA.
- **Concurrency:** number of tasks actively executing or holding a resource at the same instant.
- **Queue depth:** number of items accepted but not yet started or completed at a defined boundary.
- **Latency:** time between a specific start point and end point; always clarify whether measuring queue wait, service time, or end-to-end.

Never compare two numbers whose units or measurement points differ. For example, 5,000 messages/second at the gateway cannot be compared directly to 1,000 transactions/second at the database if each message can trigger multiple queries.

### 2.2. The Bottleneck Determines End-to-End Throughput

Suppose a request calls a database, a cache, and an RPC service. Each component has finite capacity, so end-to-end throughput is governed by the bottleneck and shared resources. Adding gateway workers does not make the database run faster; it may merely increase the number of requests waiting on the database.

A useful evaluation is mapping the dependency flow and documenting:

| Layer | Work Unit | Limits to Measure |
|---|---|---|
| Netty ingress | connection, frame, request | accept rate, EventLoop lag, decode CPU |
| Admission | accepted request | in-flight quota, rejection rate |
| Worker | business task | active workers, queue wait, execution time |
| Database | query/transaction | pool active/pending, query latency, lock wait |
| Downstream RPC | call | concurrent calls, rate limit, timeouts, error rate |
| Netty egress | bytes/message | outbound pending, writability, write failures |

## 3. Using Little's Law to Understand Queues

**Little's Law** describes the relationship in a stable system:

\[
L = \lambda W
\]

Where:

- \(L\): average number of work items inside the system (actively processing and/or waiting, depending on boundary).
- \(\lambda\): average throughput through the system.
- \(W\): average time an item spends in the system.

Example: a downstream service processes 800 requests/second with an average residence time of 40 ms in that layer:

\[
L = 800 \times 0.040 = 32
\]

On average, roughly 32 requests are inside that layer. This is an observed relationship, not a recommendation to hard-set concurrency to 32 at all times.

### 3.1. When Arrival Rate Exceeds Capacity

Suppose a database sustainably handles 800 requests/second, yet the gateway sends 1,200 requests/second. Without rejections, throttling, or queue bounds, the backlog grows by roughly 400 requests each second in this simplified phase.

```text
Time      Arrivals/sec      Processed/sec      Backlog Growth
t0               1,200                800                 400
t1               1,200                800                 800
t2               1,200                800               1,200
t3               1,200                800               1,600
...                ...                ...                 ...
```

As backlog grows, waiting time rises too. Requests can pass their deadlines before ever running; clients time out and retry, pushing offered load even higher. That is how an overloaded system self-amplifies an outage.

### 3.2. Bounded Queues Are a Core Design Element

A queue should specify at least:

- Maximum item count.
- Maximum total bytes if item sizes vary.
- Full-queue policy: reject, drop, coalesce, pause producer, or route to a durable queue.
- Maximum wait time or per-item deadline.
- Metrics for queue depth, queue bytes, queue wait, and rejections.

Do not bound a queue solely by message count if a single message can be megabytes. Do not bound solely by bytes while ignoring millions of tiny objects that create heavy overhead.

## 4. Local Optimizations That Commonly Overload Downstream

| Optimization at Gateway / Netty | Possible Downstream Consequence | Required Control |
|---|---|---|
| Increasing workers / threads | Higher concurrent DB/RPC calls, exhausting pools or quotas | Bulkheads, concurrency limits |
| Virtual threads per request without admission | Vast numbers of tasks waiting on downstream | Bounded admission, semaphores, rate limits |
| Overly large batches | Long DB transactions/locks, load bursts, higher latency | Cap count/bytes/time, bound batch concurrency |
| Enlarging queues to cut rejections | Queue wait and memory grow, requests expire | Queue budgets, deadlines, load shedding |
| Fast retries on errors | Request storms multiplying load while downstream is weak | Backoff, jitter, retry budgets |
| Enlarging connection pools | More concurrent DB queries, higher lock/CPU contention | Size to DB capacity and workload |
| Simultaneous cache misses | Cache stampede hammering origin | Single-flight, TTL jitter, stale-while-revalidate |
| Excessive prefetching | Creates backlog and eats memory before consumers need it | Bounded prefetch/credits |
| Unbounded parallel compression/encryption | Downstream CPU or EventLoop saturation | CPU pools, quotas, profiling |
| Faster flushing / writing | Slow clients/network cause outbound buffers to bloat | Watermarks, bounded output queues |

An optimization is valid only if it improves the stated goal while respecting system constraints: latency, error rate, memory, downstream saturation, and fairness across tenants/clients.

## 5. Setting End-to-End Budgets for Requests

Every important request should carry a **deadline** or overall time budget. If the end-to-end SLA is 500 ms, each layer cannot independently wait 500 ms.

Illustrative request budget:

| Stage | Budget |
|---|---:|
| Frame receipt, decode, validate | 10 ms |
| Admission / worker wait | 20 ms |
| Business logic + database | 300 ms |
| Downstream RPC call | 100 ms |
| Encode and send response | 30 ms |
| Scheduling / network reserve | 40 ms |
| **Total** | **500 ms** |

Numbers must be measured from real distributions; this table is not a default config. If a request already waited 250 ms in a queue, downstream should not be granted another full 500 ms.

### 5.1. Propagate Deadlines Instead of Independent Timeouts

A request context can carry:

```java
record RequestContext(
        String requestId,
        long deadlineNanos,
        String tenantId) {

    long remainingNanos() {
        return Math.max(0L, deadlineNanos - System.nanoTime());
    }

    boolean expired() {
        return remainingNanos() == 0L;
    }
}
```

`System.nanoTime()` is suited for elapsed intervals within the same process; never send `nanoTime` values across hosts as timestamps. Across RPCs, send relative remaining time or synchronized deadline formats with clock-skew handling.

Check remaining budget before enqueuing work, before calling downstream, and before sending responses. If the deadline has expired, reject or cancel per policy rather than burning resources on worthless results.

### 5.2. Queue Wait Also Consumes the Deadline

Do not measure service method duration alone. A request can wait 200 ms in an executor queue and then run a 20 ms query. If dashboards report only fast queries, the system looks healthy while users wait 220 ms.

Separate at least:

- Admission wait / rejections.
- Worker queue wait.
- Downstream execution time.
- Response scheduling delay.
- Outbound write completion.
- End-to-end latency or application ACK latency.

## 6. Bounding Concurrency at the Downstream Boundary

### 6.1. Semaphores and Bulkheads

A **bulkhead** isolates resources so one workload cannot starve another. For instance, database queries, email sending, and partner API calls can each have dedicated quotas.

```java
import java.util.concurrent.Semaphore;

final class DownstreamLimits {
    // Numbers are illustrative only; size against real capacity.
    final Semaphore databaseSlots = new Semaphore(24, true);
    final Semaphore partnerApiSlots = new Semaphore(40, true);
    final Semaphore reportSlots = new Semaphore(4, true);
}
```

Never share one semaphore across workloads with different characteristics and capacities. Short DB queries should not lose all slots to slow report exports.

### 6.2. Never Block the EventLoop When Acquiring

Inside a Netty handler, never call `semaphore.acquire()` on the EventLoop. Use `tryAcquire()` to admit or reject immediately:

```java
if (!limits.databaseSlots.tryAcquire()) {
    ctx.writeAndFlush("BUSY\n");
    return;
}

try {
    workers.execute(() -> {
        try {
            callDatabase();
        } finally {
            limits.databaseSlots.release();
        }
    });
} catch (RejectedExecutionException rejected) {
    limits.databaseSlots.release();
    ctx.writeAndFlush("BUSY\n");
}
```

This is pseudocode illustrating admission; real code must ensure responses traverse encoders, carry request IDs and deadlines, and handle multi-request clients. Once admitted, exactly one branch must release the permit; never double-release or leak permits on executor rejection.

### 6.3. Bound Both Queues and Concurrency

A semaphore bounds admitted tasks if permits are acquired **before submission** and released across all completion/failure paths. The executor still needs a bounded queue. A pool with 32 workers and a 64-slot queue bounds total admitted tasks at that tier; when full, reject per policy.

Never use `CallerRunsPolicy` casually in Netty. When the executor rejects, the caller may be the EventLoop; this policy can run blocking tasks directly on the EventLoop and break the entire architecture.

## 7. Netty Example: Bounded Admission Before Calling a Database

This TCP server accepts command lines like `LOOKUP item-42\n`. Each Channel allows one in-flight request; the whole service caps admitted database tasks. Data is decoded into an immutable `String` before offloading, and results return to the EventLoop to write to the proper Channel.

### 7.1. Service-Level Executor and Quota

```java
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.Semaphore;
import java.util.concurrent.ThreadPoolExecutor;
import java.util.concurrent.TimeUnit;

final class BusinessExecutors {
    // 32 concurrent running tasks, at most 32 queued tasks.
    final ThreadPoolExecutor databaseWorkers = new ThreadPoolExecutor(
            32, 32, 0L, TimeUnit.MILLISECONDS,
            new ArrayBlockingQueue<>(32),
            new ThreadPoolExecutor.AbortPolicy());

    // At most 64 admitted tasks (running + queued).
    final Semaphore databaseAdmission = new Semaphore(64, true);
}
```

Quota 64 matches the 32 running workers plus 32 queue slots in this example. If the semaphore exceeds executor capacity, submissions can be rejected; if smaller, part of the queue goes unused. Either way, **the executor must still enforce its own independent bounds** to protect itself.

### 7.2. Pipeline with Framing and Encoder

```java
import io.netty.channel.ChannelInitializer;
import io.netty.channel.ChannelPipeline;
import io.netty.channel.socket.SocketChannel;
import io.netty.handler.codec.LineBasedFrameDecoder;
import io.netty.handler.codec.string.StringDecoder;
import io.netty.handler.codec.string.StringEncoder;

import java.nio.charset.StandardCharsets;

final class LookupInitializer extends ChannelInitializer<SocketChannel> {
    private final BusinessExecutors executors;
    private final LookupService service;

    LookupInitializer(BusinessExecutors executors, LookupService service) {
        this.executors = executors;
        this.service = service;
    }

    @Override
    protected void initChannel(SocketChannel ch) {
        ChannelPipeline p = ch.pipeline();
        p.addLast("lineFrame", new LineBasedFrameDecoder(4096));
        p.addLast("stringIn", new StringDecoder(StandardCharsets.UTF_8));
        p.addLast("stringOut", new StringEncoder(StandardCharsets.UTF_8));
        p.addLast("lookup", new LookupHandler(executors, service));
    }
}
```

If using TLS, add `SslHandler` before plaintext decoders. `StringEncoder` sits ahead of the business handler in pipeline order so `ctx.writeAndFlush(String)` from downstream handlers passes through the encoder outbound.

### 7.3. Handler with Single-Flight and Admission Control

```java
import io.netty.channel.Channel;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.SimpleChannelInboundHandler;

import java.util.concurrent.RejectedExecutionException;

interface LookupService {
    String find(String key) throws Exception; // May block.
}

final class LookupHandler extends SimpleChannelInboundHandler<String> {
    private final BusinessExecutors executors;
    private final LookupService service;

    // Accessed only on this Channel's EventLoop.
    private boolean requestInFlight;

    LookupHandler(BusinessExecutors executors, LookupService service) {
        this.executors = executors;
        this.service = service;
    }

    @Override
    protected void channelRead0(ChannelHandlerContext ctx, String line) {
        Channel ch = ctx.channel();

        // Example protocol permits only one pending request per Channel.
        if (requestInFlight) {
            ch.close();
            return;
        }

        String prefix = "LOOKUP ";
        if (!line.startsWith(prefix) || line.length() <= prefix.length()) {
            ctx.writeAndFlush("BAD_REQUEST\n");
            return;
        }

        String key = line.substring(prefix.length()).trim();
        if (key.isEmpty() || key.length() > 128) {
            ctx.writeAndFlush("BAD_REQUEST\n");
            return;
        }

        // Single-flight protocol: lock out next request until
        // response (including BUSY) finishes writing.
        requestInFlight = true;

        // Admission runs before submit without blocking the EventLoop.
        if (!executors.databaseAdmission.tryAcquire()) {
            ctx.writeAndFlush("BUSY\n").addListener(future -> {
                if (!future.isSuccess()) {
                    ch.close();
                } else {
                    requestInFlight = false;
                }
            });
            return;
        }

        final String immutableKey = key;

        try {
            executors.databaseWorkers.execute(() -> {
                final String response;
                try {
                    String value = service.find(immutableKey);
                    response = value == null
                            ? "NOT_FOUND\n"
                            : "OK " + sanitize(value) + "\n";
                } catch (Exception failure) {
                    response = "ERROR\n";
                } finally {
                    // Permit protects running/admitted database tasks.
                    executors.databaseAdmission.release();
                }

                try {
                    ch.eventLoop().execute(() -> {
                        if (!ch.isActive()) {
                            return; // Client disconnected; discard result.
                        }

                        if (!ch.isWritable()) {
                            // Illustrative policy for slow-reading clients.
                            ch.close();
                            return;
                        }

                        ctx.writeAndFlush(response).addListener(future -> {
                            if (!future.isSuccess()) {
                                ch.close();
                            } else {
                                requestInFlight = false;
                            }
                        });
                    });
                } catch (RejectedExecutionException eventLoopStopped) {
                    // EventLoop shutting down; response is String, no separate ByteBuf.
                }
            });
        } catch (RejectedExecutionException overloaded) {
            executors.databaseAdmission.release();
            ctx.writeAndFlush("BUSY\n").addListener(future -> {
                if (!future.isSuccess()) {
                    ch.close();
                } else {
                    requestInFlight = false;
                }
            });
        }
    }

    private static String sanitize(String value) {
        // Prevent service data from injecting newlines into line protocol.
        return value.replace('\r', ' ').replace('\n', ' ');
    }
}
```

**How to read the example:**

1. Requests are parsed and size-checked on the EventLoop before any database call.
2. `tryAcquire()` performs non-blocking admission. If slots are exhausted, it returns `BUSY`.
3. The worker pool has 32 threads and a 32-item queue; `AbortPolicy` avoids executing blocking tasks on the EventLoop when full.
4. `String` passed to the worker is immutable, so no inbound `ByteBuf` needs retention after `SimpleChannelInboundHandler` returns.
5. The worker calls the database, then schedules the result back onto `ch.eventLoop()`. Workers never mutate `requestInFlight` or Channel state directly.
6. The callback verifies the Channel is still active and writable before writing. The write future is observed to close on failure.
7. The example protocol allows only one outstanding request per Channel. For pipelining or HTTP/2, maintain request IDs / stream state and separate quotas.

Production systems also need deadlines passed to the database, response size caps, queue-wait/query-time metrics, per-tenant rate limits, auditing, cancellation where drivers support it, and graceful shutdown. `sanitize` only illustrates framing safety; it does not replace real protocol escaping/encoding.

## 8. Backpressure Must Propagate to the Load Source

Netty provides `Channel.isWritable()` and `channelWritabilityChanged(...)` based on the Channel's outbound state. Above the high watermark, the Channel can become unwritable; once pending drops below the low watermark, it can become writable again if nothing else holds the flag.

However, that is backpressure **on the Channel's outbound path**. It does not automatically limit requests sent to databases or RPCs. Connect signals to the right source:

```text
Client input → Netty handler → business queue → database
                                  ▲
                                  │
                    admission / quota / pause
                                  │
                                  └── downstream capacity

Business response → ChannelOutboundBuffer → TCP
                          │
                          └── isWritable / watermark
                                   │
                                   └── pause output producer
```

### 8.1. Do Not Confuse the Two Backpressure Directions

- **Input / business backpressure:** limits requests admitted and sent downstream when workers/databases run out of capacity.
- **Output backpressure:** limits responses/messages written into the Channel when the peer reads slowly.

A Channel can be writable while the database is overloaded. Conversely, the database may be healthy while one specific client stops reading responses, making its outbound Channel unwritable. Track metrics and quotas separately for both directions.

### 8.2. Using `channelWritabilityChanged` Properly

Handlers can pause producers when a Channel turns unwritable and resume when writable again. Never call `Thread.sleep()` or spin-wait inside an EventLoop. If the application maintains a separate response queue, bound it by message count and bytes; when full, apply drop/coalesce/reject/disconnect per semantics.

### 8.3. `AUTO_READ` and Upstream Limits

`channel.config().setAutoRead(false)` pauses automatic socket read requests. It is a tool, not instantaneous backpressure to the remote client application:

- Already-read or already-decoded data may still reside in the pipeline.
- TCP takes time for the receive window to reflect that the server stopped reading.
- TLS/protocol layers may still need to read control messages to make progress.
- WebSocket Ping/Pong/Close and HTTP/2 control/flow-control frames must not be neglected arbitrarily.

For simple TCP request/response protocols, you can pause reads once enough in-flight requests arrive. For HTTP/2, manage stream/connection flow control. For UDP, there is no TCP receive window to slow senders; use rate limits, drops, and protocol-level feedback if needed.

## 9. Optimizing Batching Without Creating Downstream Bursts

Batching cuts round-trip and transaction overhead, yet large batches create bursts and hold locks longer.

Suppose a service receives 1,000 events/second:

- Batch 10: more small transactions, higher overhead, but shorter waits and smaller lock scopes.
- Batch 1,000: fewer transactions, yet one giant transaction can raise lock contention, redo/log pressure, memory, and tail latency.
- Multiple large batches running concurrently: can hit the database with bursts exceeding its capacity.

### 9.1. Bound Batches in Three Dimensions

A batcher should enforce:

1. **Max count:** maximum items.
2. **Max bytes:** maximum total payload.
3. **Max delay:** maximum wait time before flushing/submitting a batch.

Also limit **concurrent in-flight batches**. If one batch runs slow, do not keep launching unbounded new batches whenever timers expire.

### 9.2. Batches Need Deadlines and Error Policies

If one item in a batch fails, specify:

- Does the whole batch roll back, or process partially?
- Can failed items be retried individually?
- Is the operation idempotent?
- Can partial results be reported?
- If the batch missed its deadline, is it still worth executing?

Never retry an entire batch after partial commits without idempotency or clear transaction boundaries. Never batch operations with differing semantics solely because they share a message type.

## 10. Retries Can Amplify Outages

Retries help when errors are genuinely transient and the request still has time left. However, fast retries across many clients create a **retry storm**.

Suppose a downstream with 1,000 requests/second capacity receives 1,200 requests/second. If 20% time out and clients immediately retry, offered load climbs by another 240 requests/second, overloading downstream further. Cascading retries can generate far more traffic than original user actions.

### 10.1. Exponential Backoff and Jitter

A reference policy:

```text
delay(attempt) = min(maxDelay, baseDelay × 2^attempt)
actualDelay    = random(0, delay(attempt))  // full jitter
```

Jitter prevents clients from retrying synchronously in lockstep. Enforce max retry counts, total retry budgets, and deadlines. Never retry validation failures, permission denied, or non-recoverable business errors.

### 10.2. Retry Only When Semantics Allow

| Situation | Decision to Consider |
|---|---|
| Connect failed before sending request | Safe to retry within deadline/backoff |
| Read timeout after sending a write command | Outcome may already be committed; require idempotency/status lookup |
| HTTP 429 / rate limit | Honor `Retry-After` if present, apply jitter and budget |
| Transient HTTP 5xx | Conditional retry, bounded attempts and deadline |
| Authentication/authorization failure | Do not retry automatically like network errors |
| Validation / business conflict | Usually return error; do not retry blindly |
| Database connection reset during commit | Outcome uncertain; require transaction/idempotency strategy |

**A timeout does not prove the operation never happened.** For payments, bookings, or configuration updates, use idempotency keys and state lookups instead of blind retries.

## 11. Caches Can Spike Load on Mass Misses or Expiration

Caches offload databases on hits, yet can trigger stampedes:

1. A hot key's TTL expires.
2. Thousands of requests miss simultaneously.
3. All call the database at once for the same record.
4. The database suffers a burst despite normally high cache hit rates.

Mitigations:

- **Single-flight per key:** only one refresh runs per key; concurrent callers share the in-flight result or stale value per policy.
- **TTL jitter:** spread expiration times so keys do not expire together.
- **Stale-while-revalidate:** where data allows, serve slightly stale values briefly during background refresh.
- **Bounded refresh concurrency:** cap simultaneous key refreshes.
- **Bounded negative caching:** avoid repeated queries for missing keys if semantics permit.
- **Cache size/eviction:** bound memory and avoid retaining sensitive data past policy lifetimes.

Never cache authorization decisions too long if access can be revoked. Partition cache keys by tenant/principal/resource to prevent cross-user data leaks.

## 12. Larger Connection Pools Do Not Make Downstream Faster

Enlarging a connection pool reduces wait time when the pool was undersized, but also increases concurrent queries reaching the database. If the database is already CPU-, disk-, or lock-saturated, extra connections increase contention.

When tuning pools, measure:

- Pool active/idle/pending counts.
- Connection acquisition wait time.
- Query latency and lock waits.
- Database CPU, I/O, and replication lag.
- Active requests and timeouts.
- Total connections across all instances, not just one process.

With 10 instances each holding a pool of 50 connections, the database can receive up to 500 connections from this service alone. Calculate **cluster-wide totals** plus all other clients and workers.

Never hold a database connection while waiting on unrelated tasks like external API calls or file writes. Holding connections idle reduces pool capacity and raises queue wait for others.

## 13. Bulkheads, Circuit Breakers, and Load Shedding

These techniques complement one another while solving distinct problems:

| Technique | Goal | Behavior |
|---|---|---|
| **Bulkhead** | Isolate resources | Bounds concurrency/queues per downstream or task type |
| **Circuit breaker** | Stop calling persistently failing dependencies | Trips open, fails fast; probes half-open after cooldown |
| **Load shedding** | Protect system when load exceeds capacity | Rejects low-priority or expired-deadline work |
| **Rate limit** | Cap request rate | Token bucket / sliding window per client/tenant/route |
| **Admission control** | Accept only work within budget | Checks quota before queuing or calling downstream |

A circuit breaker does not replace timeouts or bulkheads. Without concurrency limits, massive queues can still build up before the breaker trips. Once open, fast-fail error responses still need rate/queue discipline so they do not overwhelm other tiers.

### 13.1. Priority-Based Load Shedding

Example dashboard API task tiers:

- P0: confirming committed transactions.
- P1: critical device state updates.
- P2: interactive report queries.
- P3: retryable background analytics.

Under heavy load, shed P3 first, throttle P2, and preserve capacity for P0/P1. Keep classification strict so requests cannot all claim top priority. Never drop committed work or guaranteed-delivery messages without durable state/ACKs.

### 13.2. Cross-Tenant Fairness

One tenant sending a huge burst must not starve other tenants' slots. Combine global quotas with per-tenant quotas, weighted fair queues, or rate limits keyed by authenticated identity. Watch metric/label cardinality when tenant counts are huge; never create unbounded time series.

## 14. Aligning Parallelism with Workload Type

### 14.1. I/O-Bound vs. CPU-Bound Differ

- **I/O-bound:** mostly waiting on DB/RPC; concurrency is bounded by downstream capacity and connection pools.
- **CPU-bound:** mostly burning CPU on encoding, compression, encryption, or math; excess threads trigger context switching and CPU contention.
- **Mixed:** separate CPU stages from I/O waits or assign distinct pools/quotas.

Virtual threads make blocking waits cheaper in platform threads, yet add zero extra capacity to the database. Netty's EventLoop still drives I/O; never place long CPU-bound or blocking jobs inside its callbacks.

### 14.2. Never Share One Pool for Everything

If report exports occupy every worker, short lookups wait behind them. Split pools by downstream or task class while keeping every pool bounded. Each pool needs its own capacity, queue, timeout, rejection policy, and metrics.

## 15. Measure End-to-End Impact Instead of Gateway Throughput Alone

An optimization experiment should collect:

| Group | Metrics |
|---|---|
| Ingress | request rate, accepted/rejected, frame decode latency |
| Admission | in-flight, permit utilization, rejection rate |
| Worker | active threads, queue depth/bytes, queue wait, task duration |
| Downstream | connection pool pending, query/RPC latency, errors/timeouts, CPU |
| Egress | Channel writable ratio, outbound pending, write failures, response queues |
| User impact | p50/p95/p99 end-to-end latency, timeouts, success rate |
| Stability | heap/direct memory, GC, EventLoop lag, retry rate, recovery time |

Never declare an optimization successful solely because gateway throughput rose. Compare under identical load and check downstream saturation, p99, error rate, and recovery time.

### 15.1. Open-Loop vs. Closed-Loop Load Tests

- **Closed-loop load test:** clients send the next request only after the prior finishes; when the server slows, emission rate drops automatically, masking queue growth.
- **Open-loop load test:** clients emit at a target rate independent of response latency, exposing queue buildup when offered load exceeds capacity.

Use both. Open-loop catches overload and queue growth; closed-loop measures client experience under wait-for-response behavior. Ensure the load generator never becomes the bottleneck.

### 15.2. Controlled Capacity Testing

1. Establish a baseline with healthy downstream.
2. Step up offered load, holding each step long enough for queues/latencies to stabilize.
3. Record goodput, rejections, queue wait, downstream saturation, and p99.
4. Slow or throttle downstream to simulate a bottleneck.
5. Verify admission control keeps backlogs bounded.
6. Stop load and observe queue drain and recovery.
7. Re-run with new retry/cache/batch policies on the exact same workload.

Never run destructive load tests against a production database. Use isolated test environments with quotas and abort at agreed limits.

## 16. Signs of Local Optimization

| Symptom | Interpretation to Check |
|---|---|
| Gateway throughput climbs while downstream latency spikes | Pushing excessive concurrency onto dependencies |
| Threads/virtual threads increase while throughput stays flat | Bottleneck in DB, locks, CPU, or network |
| Queue depth climbs steadily with workers maxed out | Offered load exceeds service capacity |
| Retry rate climbs alongside 5xx/timeouts | Retry storm amplifying overload |
| Pool active stays maxed and pending climbs | Pool/downstream is the bottleneck; enlarging pool requires DB evaluation |
| High cache hit rate yet DB sees bursts | Stampede, key skew, or synchronized expiration refreshes |
| Larger batches cut CPU yet raise p99 | Queue/batch wait or transaction duration increased |
| Outbound Channel writable while DB requests are rejected | Two separate backpressure directions |
| Fast clients slow down when one tenant bursts | Missing fairness/bulkheads |
| System recovers very slowly after load drops | Deep backlogs, lingering retries, or resource leaks |

## 17. Testing with Netty and EmbeddedChannel

`EmbeddedChannel` tests admission handlers and outbound responses without real sockets. It does not model database capacity or TCP congestion; those require controlled fake services and integration/load tests.

### 17.1. Testing Rejection When Permits Are Exhausted

Use a zero-permit `Semaphore` in a test and send a valid request:

```java
import io.netty.buffer.ByteBuf;
import io.netty.channel.embedded.EmbeddedChannel;
import io.netty.handler.codec.string.StringEncoder;
import org.junit.jupiter.api.Test;

import java.nio.charset.StandardCharsets;
import java.util.concurrent.Semaphore;

import static org.junit.jupiter.api.Assertions.*;

@Test
void rejectsWhenDownstreamCapacityIsExhausted() {
    Semaphore noCapacity = new Semaphore(0);
    EmbeddedChannel channel = new EmbeddedChannel(
            new StringEncoder(StandardCharsets.UTF_8),
            new AdmissionProbeHandler(noCapacity));

    try {
        channel.writeInbound("LOOKUP item-42");

        ByteBuf response = channel.readOutbound();
        assertNotNull(response);
        try {
            assertEquals("BUSY\n",
                    response.toString(StandardCharsets.UTF_8));
        } finally {
            response.release();
        }
    } finally {
        channel.finishAndReleaseAll();
    }
}
```

`AdmissionProbeHandler` here is a small test handler built to isolate admission behavior, not the full `LookupHandler` from Section 7. When testing the real handler, inject controllable executors/services to verify downstream is never called when `tryAcquire()` fails.

### 17.2. Required Test Matrix

| Scenario | What Must Be Proven |
|---|---|
| Downstream has quota | Request admitted, service called once |
| Permits exhausted | Fast rejection, task not submitted |
| Worker queue full | Rejection handled, permit released properly |
| Slow service | In-flight never exceeds quota |
| Channel closes before completion | Nothing written to closed Channel |
| Client pipelines past policy | Rejected/closed per protocol |
| Large response | Bounded before bloating outbound queue |
| Channel unwritable | Producer paused or output queue bounded |
| Downstream timeout | No infinite retries, deadlines honored |
| Multi-client retries | Backoff/jitter and retry budgets cap load |
| Simultaneous cache misses | Single-flight/refresh quota stops stampedes |
| Tenant burst | Other tenants retain capacity per fairness policy |
| System recovery | Queues drain on time without duplicate sends |

### 17.3. Integration/Load Testing Slow Downstream

Use a simulated downstream with configurable concurrency caps and latency. Ramp request rate through the Netty server, then slow downstream down. Verify:

- Admitted requests never exceed the quota.
- Queue depth/bytes do not grow unbounded.
- Rejection rate climbs cleanly once capacity is exhausted.
- EventLoop lag remains within budget due to zero blocking waits.
- Fast clients / other tenants are not unduly degraded.
- When downstream recovers, backlogs drain and retries do not trigger a secondary surge.

## 18. Key Takeaways

- **Optimizing one layer can overload the next.** Judge effectiveness by end-to-end throughput, latency, error rates, and resource consumption.
- Use **Little's Law** to relate throughput, latency, and in-flight work; queues never increase capacity.
- Bound concurrency and queues **before submitting** work to databases/RPCs; never block a Netty EventLoop waiting for a permit.
- Isolate bulkheads by downstream, tenant, or task type; apply admission control and priority-based load shedding.
- Batches must bound count, bytes, delay, and concurrent in-flight batches; oversized batches inflate lock times and tail latency.
- Retries require exponential backoff, jitter, retry budgets, deadlines, and proper idempotency; timeouts never prove an operation did not commit.
- Caches must prevent stampedes; connection pools must be sized across all cluster instances and real database capacity.
- `Channel.isWritable()` protects a Channel's outbound path and does not automatically throttle requests heading to the database.
- Test slow, failing, and recovering downstreams; measure queue wait, p99, rejections, retries, EventLoop lag, and drain times.

### References

- [Little's Law — John D. C. Little, A Proof for the Queuing Formula L = λW](https://doi.org/10.1287/opre.9.3.383)
- [Google SRE Book — Addressing Cascading Failures](https://sre.google/sre-book/addressing-cascading-failures/)
- [Google SRE Book — Handling Overload](https://sre.google/sre-book/handling-overload/)
- [Netty 4.1 — Channel](https://netty.io/4.1/api/io/netty/channel/Channel.html)
- [Netty 4.1 — WriteBufferWaterMark](https://netty.io/4.1/api/io/netty/channel/WriteBufferWaterMark.html)
- [Netty 4.1 — ChannelInboundHandler](https://netty.io/4.1/api/io/netty/channel/ChannelInboundHandler.html)
- [Netty 4.1 — EmbeddedChannel](https://netty.io/4.1/api/io/netty/channel/embedded/EmbeddedChannel.html)
