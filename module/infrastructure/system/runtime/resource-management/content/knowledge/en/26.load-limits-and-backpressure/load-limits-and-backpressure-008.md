# Limiting prefetch, concurrency, and buffers in asynchronous operators

Asynchronous pipelines allow multiple pieces of work to progress simultaneously, yet each layer can retain tasks, payloads, and resources while waiting. If a source emits faster than downstream can process, data accumulates in queues; if concurrency is too high, many requests simultaneously occupy connections, threads, direct memory, or dependency quotas; if prefetch is too large, operators request many items upfront and hold them in memory before they are needed.

Prefetch, concurrency, and buffer are three distinct limits. Concurrency caps the number of active operations; prefetch caps the number of items requested ahead from upstream or per inner publisher; buffer caps the number of items waiting between stages. All three must be designed under one end-to-end budget while accounting for payload bytes, cancellation, queue overflow, and replica counts. Limiting threads or task counts alone is insufficient if each task retains a large payload.

## 1. Why do asynchronous pipelines need limits?

A pipeline may include:
- Ingress receiving requests or messages.
- Operators transforming data.
- `flatMap` calling multiple dependencies concurrently.
- Schedulers shifting work to other workers.
- Buffers holding items awaiting downstream.
- Consumers processing results, writing databases, or sending messages.

Every async boundary can introduce queues or retain in-flight operations.

~~~text
Ingress
   |
   v
Source / upstream
   |
   v
Prefetch queue
   |
   v
flatMap (max concurrency = C)
   |        |        |
   v        v        v
 inner 1  inner 2  inner C
   |        |        |
   +--------+--------+
            |
            v
      downstream buffer
            |
            v
       slow consumer
~~~

If upstream generates 10,000 items/second while downstream processes only 2,000 items/second, backlogs grow by roughly 8,000 items/second until queues fill or the process runs out of memory. Raising concurrency can improve throughput when downstream has spare capacity; however, if a dependency is already saturated, higher concurrency merely causes more requests to wait and hold resources.

### 1.1. Three concepts to separate

| Concept | Question answered | Resource constrained |
| --- | --- | --- |
| Concurrency | How many operations are running or in-flight simultaneously? | Connections, streams, threads, remote quotas, CPU |
| Prefetch | How many items are requested upfront from upstream? | Demand and prematurely retained items |
| Buffer | How many items may wait between stages? | Heap, direct memory, queue capacity, latency |

These three values are related but not interchangeable. Low concurrency does not guarantee low memory if each operation holds substantial data. Small prefetch does not guarantee small downstream queues if another operator maintains a large buffer. Finite buffers do not prevent downstream overload if producers repeatedly retry after rejections.

## 2. Backpressure and Reactive Streams demand

Reactive Streams defines a demand mechanism: the Subscriber requests item counts via `Subscription.request(n)`. Compliant Publishers must not emit more `onNext` signals than total requested demand.

~~~java
subscription.request(32);
~~~

This call permits upstream to emit up to 32 items before demand is replenished. Once the consumer finishes processing, it can request more.

### 2.1. Demand is not queue capacity

`request(n)` is a demand credit, not necessarily a queue with exactly `n` slots. An operator may:
- Request upstream ahead of time.
- Hold items in internal queues.
- Split demand across multiple inner publishers.
- Replenish demand in batches.
- Transfer data across scheduler boundaries.

Therefore, read the semantics of each operator and library rather than inferring memory footprint from a single `request` number.

### 2.2. Unbounded demand

`request(Long.MAX_VALUE)` is typically treated as unbounded demand. When downstream requests infinitely, upstream is no longer throttled by demand at that boundary. If upstream or an operator emits fast, data piles up in downstream buffers.

Do not use unbounded demand with uncontrolled-rate sources when downstream can be slow. Some operators or adapters bridging push/hot sources to Reactive Streams may have to buffer or enforce their own overflow policies.

### 2.3. Backpressure does not automatically slow every source

Cold publishers can produce data on demand. Hot sources like event listeners, callback APIs, socket events, or broker callbacks can keep emitting independently of downstream demand.

When connecting a hot source to a pipeline, verify:
- Does the source support pause/resume?
- Can upstream production be throttled?
- Is there an intermediate queue?
- When the queue fills, will it block, drop, reject, or persist?
- Can upstream be asked to redeliver messages?

If a source cannot pause, backpressure must be translated into an explicit policy such as bounded buffers, dropping, latest-only, rejection, or durable queues.

## 3. Concurrency: capping active operations

Concurrency is the number of operations progressing simultaneously. For example, `flatMap` can subscribe to multiple inner publishers; each inner may await an HTTP response, read a socket, or execute a query.

### 3.1. Excessive concurrency

High concurrency can:
- Exhaust connection pools.
- Breach downstream concurrent request limits.
- Multiply sockets and HTTP/2 streams.
- Retain numerous response bodies and buffers.
- Increase context switching or scheduler contention.
- Spawn queries contending for locks.
- Increase operations still running after caller timeouts.

Raising concurrency does not always raise throughput. Once a dependency reaches saturation, rising latency makes every operation hold resources longer; additional in-flight work makes matters worse.

### 3.2. Insufficient concurrency

Low concurrency can:
- Fail to utilize I/O latency overlap.
- Leave connections or workers idle.
- Reduce throughput despite spare dependency capacity.
- Grow upstream backlogs.

Measure actual concurrency and service times rather than guessing a number.

### 3.3. Estimating with Little's Law

In steady state:

~~~text
average in-flight work
    = arrival rate × average time in system
~~~

For example, a dependency receives 120 requests/second with an average processing time of 200 ms:

~~~text
L = 120 requests/second × 0.2 second
  = 24 requests in flight on average
~~~

Concurrency limits may need to exceed the average to handle variance, grounded in p95/p99 latency, dependency capacity, and replica count. If latency rises to 800 ms at constant arrival rate, average in-flight count jumps to roughly 96.

Little's Law describes steady-state averages; it does not determine safe max concurrency by itself and does not replace load testing.

### 3.4. Choosing concurrency by workload type

| Workload | Starting point |
| --- | --- |
| CPU-bound | Near available CPU cores, then measure throughput and contention |
| I/O-bound | Can exceed core count since operations mostly wait on I/O |
| Database | Aligned with connection pool and DB query capacity |
| HTTP dependency | Aligned with quotas, concurrent streams/connections, and latency |
| Native/device context | Aligned with device-permitted contexts/handles |
| File/disk I/O | Aligned with device throughput and queue depth |
| Message consumer | Aligned with partitions, broker prefetch, and downstream capacity |

Application-level concurrency limits must coordinate with underlying pools/dispatchers. For instance, if an HTTP client permits only 50 concurrent requests while `flatMap` launches 500 inner operations, 450 operations sit waiting in internal queues or for connections/streams.

## 4. Prefetch: requesting ahead to hide latency

Prefetch allows an operator to request a batch of items from upstream before downstream immediately needs them. The goal is keeping pipelines busy and hiding latency between requests.

Prefetch can appear:
- At upstream-receiving operators.
- On each inner publisher of `flatMap`.
- At `publishOn` or scheduler boundaries.
- In adapters from callbacks/hot sources.
- In message broker consumers.

### 4.1. Large prefetch

Advantages:
- Reduces gaps waiting for upstream emissions.
- Keeps workers/consumers supplied with data.
- Can raise throughput when upstream latency is high.

Risks:
- Many items held prematurely in queues.
- Higher heap/direct memory consumption.
- Tasks may wait longer before starting.
- Deadlines can expire while items sit in prefetch queues.
- Cancellation must clean up many unprocessed items.

### 4.2. Small prefetch

Advantages:
- Less prematurely retained data.
- Easier control over backlogs and wait times.
- Smaller payload volume to clean up on cancel.

Risks:
- Upstream may be requested too frequently.
- Pipelines may starve when latency is high.
- Lower throughput if batching or network round trips are costly.

### 4.3. Prefetch is not concurrency

A `flatMap` with concurrency 20 and prefetch 8 can maintain up to 20 active inner publisher subscriptions; each inner may carry its own demand/prefetch per operator semantics. This does not mean only 8 operations run or the entire pipeline retains only 8 items.

When budgeting memory, inspect prefetch at the outer source, each inner publisher, and scheduler/operator queues.

### 4.4. "Prefetch" does not mean the same thing across libraries

Never assume a setting named `prefetch` in a broker or client matches Reactive Streams request demand:
- Reactor prefetch typically controls demand requested ahead from upstream or inner publishers.
- `publishOn` prefetch ties to the queue at the scheduler boundary.
- RabbitMQ consumer prefetch/QoS bounds unacknowledged deliveries per configured scope.
- Kafka `max.poll.records` bounds records returned in a single poll; it does not cap total fetched bytes or total consumer backlog.

When configuring, read the exact API, scope (per subscription, consumer, channel, or connection), and units (items, bytes, or demand credits).

## 5. Buffers and queue capacity

Buffers hold items when producers and consumers operate at different speeds. Finite buffers absorb short bursts; they cannot resolve sustained speed mismatches.

### 5.1. Queues grow when arrival rate exceeds service rate

If arrival rate λ exceeds service rate μ for a prolonged interval, queue depth grows:

~~~text
queue growth ≈ arrival rate - service rate
~~~

Example:
- Producer emits 5,000 items/second.
- Consumer processes 3,000 items/second.
- Backlog grows by roughly 2,000 items/second.

A queue capacity of 20,000 items fills in about 10 seconds at constant rates without backpressure/dropping. Once full, the system must pause, reject, drop, persist, or fail per policy.

### 5.2. Finite buffers only absorb bursts

Buffers help when producers emit short bursts without exceeding consumer capacity on average. If producers run persistently faster than consumers, enlarging buffers only delays overload and raises latency.

Never enlarge queue capacities just to make queue-depth dashboards look better. Queue age and processing times matter just as much as item counts.

### 5.3. Bounding by item count and byte count

A queue capped at 1,000 items might retain:
- 1,000 tiny objects, totaling a few MB.
- 1,000 5 MB payloads, totaling nearly 5 GB.
- 1,000 direct-memory `ByteBuf`s, not fully visible in heap metrics.

Track and bound:
- Item count.
- Estimated retained bytes.
- Resource handle/lease counts.
- Age of the oldest item.
- Running and pending task counts.

Approximate budget formula:

~~~text
pending memory
    ≈ sum(queue capacity × average retained bytes per item)
      + in-flight working set
      + operator/scheduler overhead
~~~

For Netty `ByteBuf` or objects holding native resources, use retained capacity / appropriate footprint estimates rather than `readableBytes` alone.

### 5.4. Accounting for queues across the whole pipeline

A pipeline can have queues in many places:
- Source prefetch.
- Outer `flatMap`.
- Inner publisher prefetch.
- `publishOn` scheduler.
- `buffer`/`window`/`groupBy` operators.
- Executor work queues.
- Client connection pending queues.
- Application retry queues.

Do not measure just one queue. A small queue at every layer can sum to a massive backlog across many subscribers or nested concurrency.

## 6. Budgeting nested flatMap

Suppose:
- Outer `flatMap` has concurrency 10.
- Each inner `flatMap` has concurrency 5.
- Each inner operation holds 256 KiB payload on average.
- Additional prefetch and queues exist at other boundaries.

Maximum downstream concurrent operations can approach:

~~~text
10 × 5 = 50 concurrent inner operations
~~~

Preliminary payload working set:

~~~text
50 × 256 KiB = 12.5 MiB
~~~

This covers only running operation payloads; it excludes prefetch queues, response buffers, object overhead, scheduler queues, connection pools, and retry attempts.

### 6.1. Nested concurrency multiplies

If a request fans out across dependencies, per-operator concurrency limits multiply. For example, outer concurrency 40 and inner concurrency 8 can generate up to 320 inner operations, depending on subscription patterns.

Budget per logical request rather than inspecting individual `flatMap` operators in isolation. Cap aggregate per-dependency concurrency via a shared semaphore/bulkhead or common dispatcher when multiple pipelines hit the same dependency.

### 6.2. Do not scope semaphores incorrectly

A semaphore instantiated per request does not bound service-wide concurrency. If each request creates a semaphore of 10 across 100 concurrent requests, total operations can reach 1,000.

Place limiters at the right scope:
- Per dependency within a process.
- Per tenant when fairness is required.
- Fleet-wide when downstreams enforce global quotas.
- Per operation class when one request type is costlier than another.

## 7. Sizing concurrency and prefetch from memory budgets

Start from the pipeline's memory budget:

~~~text
max pending items
    <= pending memory budget / average retained bytes per item
~~~

Then subtract:
- Working set of running operations.
- Buffers managed by HTTP/JDBC/broker clients.
- Scheduler/executor queues.
- Application heap needed for other requests.
- Direct/native memory.
- Safety margin for large payloads and variance.

Example:
- Pipeline allocated 128 MiB for pending data.
- Average retained payload is 256 KiB.
- Theoretical cap is 512 items.

Do not spend all 512 items on one queue; divide the budget across stages and leave margin for items larger than average.

### 7.1. Use worst-case or appropriate percentiles

Average payload size can hide outliers. If p99 payloads are 10x larger than average, count-based queues will breach byte budgets during bursts of large payloads.

Options:
- Cap maximum payload size.
- Reserve budgets using actual size prior to enqueue.
- Use weighted semaphores/byte budgets.
- Partition queues by payload size.
- Reject payloads exceeding capacity.

### 7.2. Concurrency also retains a working set

Every in-flight operation can hold request bodies, response bodies, parser state, tracing contexts, and connection leases. Increasing concurrency from 20 to 200 increases working set even when queue depths stay unchanged.

Account for both active and pending:
~~~text
total retained resources
    = active operation resources + pending queue resources
~~~

## 8. Reactor: flatMap, prefetch, and limitRate

Project Reactor provides operators to control concurrency and demand. Always verify the exact version and overloads in use.

### 8.1. flatMap with concurrency and prefetch

~~~java
Flux<Result> results = ids.flatMap(
        id -> fetch(id)
                .timeout(Duration.ofSeconds(2))
                .map(this::transform),
        24,  // max concurrent inner publishers
        8    // prefetch per inner publisher
);
~~~

In this example:
- Concurrency 24 caps simultaneous inner publisher subscriptions.
- Prefetch 8 controls demand requested ahead from each inner per Reactor semantics.
- `timeout` bounds operation duration per the wrapped publisher's semantics.

This is not a guarantee that the whole pipeline retains only 24 × 8 items. Outer sources, operator queues, scheduler boundaries, downstream demand, and payload sizes still contribute.

### 8.2. limitRate for upstream demand

~~~java
Flux<Item> limited = source.limitRate(64, 48);
~~~

`limitRate` splits downstream demand into batch requests to upstream. `highTide` sets the batch request threshold; `lowTide` controls replenishment timing in the two-argument overload. It helps throttle upstream requests, though it does not replace `flatMap` concurrency caps or queue bounds.

Appropriate values depend on publishers, latency, payload sizes, and consumer throughput. Do not increase `highTide` just to keep upstream busy if memory budgets cannot support it.

### 8.3. flatMapSequential and concatMap

| Operator | Concurrency | Output order | Buffer risk |
| --- | --- | --- | --- |
| `flatMap` | Runs multiple inners concurrently | May interleave / not preserve input order | Fast-completing inners emit immediately |
| `flatMapSequential` | Multiple inners concurrently | Preserves input order | Completed results from later inners wait behind earlier inners |
| `concatMap` | Processes inners sequentially | Preserves order | Few concurrent inners, though throughput may drop |

`flatMapSequential` can buffer many finished results behind one slow inner to preserve ordering. If order is not required, `flatMap` avoids head-of-line blocking. If order is required at moderate throughput, `concatMap` is simpler.

### 8.4. publishOn introduces an async boundary and queue

`publishOn` shifts downstream processing onto a scheduler and maintains an internal prefetch/queue per API. Every boundary can retain items awaiting workers. Adding more `publishOn` operators does not automatically raise throughput; it can add queues, context switches, and memory retention.

Use schedulers matching the work type:
- CPU-bound: parallel scheduler or executor with finite worker count.
- Blocking I/O: bounded elastic or appropriately capped executor.
- Event loop: never run blocking calls or slow cleanup.

Never use unbounded scheduler queues to mask slow downstreams.

## 9. Buffer overflow policies

When buffers fill, explicit policies are required. Common choices:

| Policy | Behavior | Suitable when |
| --- | --- | --- |
| Backpressure/pause | Ask producer to slow down | Upstream supports demand or pause |
| ERROR/reject | Reject incoming item | Data loss is unacceptable |
| DROP | Discard new or selected items | Telemetry/metrics can be lost |
| LATEST | Retain only the newest value | State snapshots, UI progress |
| DROP_OLDEST | Discard oldest item to accept newest | Recent data matters more |
| Durable queue | Write to broker/disk | Data must survive restarts |
| Block producer | Block producer until slot opens | Only on threads allowed to block |

Policy names and which item is discarded vary across libraries. Read the specific contract before choosing.

### 9.1. Dropping is not safe for every message

Safe to drop:
- Repeated metrics.
- Stale UI state.
- Progress updates.
- Reconstructible telemetry.

Never drop indiscriminately:
- Payment commands.
- Audit records.
- Critical offsets/acks.
- Events mutating business state.
- Resource handles without cleanup.

When dropping messages, record metrics and clean up resources owned by dropped messages.

### 9.2. Never block event loops

Blocking producers provides direct backpressure, yet must never occur on Netty event loops or critical callback threads. If an event loop blocks waiting for a queue slot, it cannot read sockets, send responses, or process timeouts for other connections.

On event loops, prefer pause/read control, fast rejection, or bounded handoff queues.

## 10. Reactor example with bounded buffers and cleanup

The following illustrates a pipeline with concurrency, prefetch, and an overflow policy:

~~~java
Flux<ByteBuf> processed = inbound
        .flatMap(this::processAsync, 16, 4)
        .onBackpressureBuffer(
                128,
                dropped -> ReferenceCountUtil.safeRelease(dropped),
                BufferOverflowStrategy.ERROR);
~~~

Note:
- 16 limits concurrent inner publishers.
- 4 is prefetch per inner publisher.
- 128 limits buffered items at this operator per the chosen overload.
- When the overflow callback fires, the dropped item is released because the pipeline owns that reference.
- This buffer does not cap other queues or total bytes across `ByteBuf`s.
- If sources can emit huge `ByteBuf`s, add a byte budget or maximum frame size.

In production pipelines, track clearly which operator owns a `ByteBuf` at overflow time. Never release a reference owned elsewhere.

This example assumes `processAsync` has a clear ownership contract. If it reads the `ByteBuf` synchronously and returns a result `Mono`, the handler must release the reference once the mapper finishes per the source's contract. If it retains the `ByteBuf` for async work, retain or transfer ownership to the inner operation and release when the inner completes. Reactor does not automatically release `ByteBuf`s that have been successfully consumed.

### 10.1. doOnDiscard for items discarded by operators

Operators may discard items on filters, cancellation, prefetch queue cleanup, or errors. For reference-counted payloads, use `doOnDiscard` where operators support discard hooks:

~~~java
Flux<ByteBuf> pipeline = inbound
        .filter(this::isValid)
        .flatMap(this::processAsync, 16, 4)
        .doOnDiscard(ByteBuf.class, ReferenceCountUtil::safeRelease);
~~~

`doOnDiscard` is not a global hook catching every lost object. It applies only to operators supporting discard and follows the placement/contract of your Reactor version. Test cancellation, filtering, overflow, and errors to verify every reference is released once.

### 10.2. onBackpressureLatest can discard older data

When using `LATEST` with `ByteBuf`, each replacement of an old value by a new one must clean up the discarded old item. Check overloads with discard callbacks or use appropriate hooks. Never pick a policy and forget the lifecycle of evicted objects.

## 11. Java Executors and CompletableFuture lack automatic backpressure

`ExecutorService` accepts tasks via `execute`/`submit`, yet its basic API lacks a Reactive Streams demand protocol. With unbounded queues, producers can submit faster than workers process and retain millions of tasks.

### 11.1. Bounded ThreadPoolExecutor

~~~java
ThreadPoolExecutor workers = new ThreadPoolExecutor(
        8,
        8,
        0L,
        TimeUnit.MILLISECONDS,
        new ArrayBlockingQueue<>(256),
        new ThreadPoolExecutor.AbortPolicy());
~~~

In this example:
- At most 8 worker threads.
- Waiting queue capped at 256 tasks.
- When full, new tasks are rejected.
- Callers must catch `RejectedExecutionException` and clean up reserved resources.

Never use unbounded queues just to avoid rejections. Without producer throttling, queues grow until the heap runs out.

### 11.2. CompletableFuture does not self-limit task counts

~~~java
CompletableFuture<Result> future =
        CompletableFuture.supplyAsync(() -> callDependency(), workers);
~~~

Passing a bounded executor to `supplyAsync` caps workers and queues. Yet callers can still instantiate unbounded `CompletableFuture`s before submitting or retain them in collections. Enforce admission control prior to creating/capturing large payloads.

### 11.3. Semaphores to bound in-flight operations

~~~java
if (!dependencyPermits.tryAcquire()) {
    throw new RejectedExecutionException("dependency is busy");
}

try {
    return callDependency();
} finally {
    dependencyPermits.release();
}
~~~

This synchronous example caps active dependency calls. For async operations, do not release permits right when the method returns a `Future`; release when the `Future` truly completes or cancels and the underlying operation has stopped. Permits must release once across all success/failure/cancel paths.

### 11.4. Rejection policies must match thread context

`AbortPolicy` rejects explicitly. `CallerRunsPolicy` creates backpressure by forcing submitters to run tasks, yet if the submitter is an event loop or callback thread, it can block a critical thread.

`DiscardPolicy` and `DiscardOldestPolicy` can silently lose tasks/resource cleanup without hooks. If tasks hold `ByteBuf`s, files, or connection leases, rejections/drops must invoke cleanup.

## 12. Bounded buffers for large payloads: byte budgets

When payload sizes vary, count limits alone fall short. Use a weighted semaphore or byte budget:
1. Determine retained size or max payload size.
2. Reserve bytes before enqueuing.
3. If budget is insufficient, reject/pause.
4. When consumers finish or discard, release the reservation.
5. Never release reservations while buffers are still used by async operations.

Model:

~~~text
available bytes = total budget - reserved bytes

enqueue(payload):
    reserve(payload.retainedBytes)
    if reserve fails:
        reject or pause producer
    else:
        queue(payload, reservation)

complete/discard(payload):
    release resource ownership
    release reservation
~~~

Byte budgets must be atomic and non-negative. When a payload fans out across multiple consumers, count shared memory once if genuinely shared, but count copies/independent retained allocations separately.

### 12.1. Do not use readableBytes as total footprint

For `ByteBuf`, `readableBytes` measures bytes from `readerIndex` to `writerIndex`. Capacity is the underlying buffer size; pooled allocators can pin larger chunks. When estimating memory, account for capacity/retained allocations and slices keeping parents alive.

A tiny slice can keep an entire large allocation alive much longer. Copying small parts into independent buffers sometimes reduces retention despite higher CPU and allocation cost.

## 13. Cancellation and cleanup in pipelines

When downstream cancels a subscription:
- Upstream receives cancel signal per Reactive Streams.
- Operators stop emitting further items when possible.
- Inner publishers may be cancelled.
- Internal queues must discard unprocessed items.
- Resources in discarded items must be cleaned up per contract.

Never assume cancellation halts all background operations immediately. HTTP requests, JDBC queries, or native calls may need explicit cancellation APIs.

### 13.1. Running tasks differ from queued items

For items still queued, operators can discard and clean up if hooks exist. For tasks already claimed by workers, never release payloads while workers still read them. Workers clean up in `finally` after operations stop.

### 13.2. Cancellation does not auto-close every resource

If an element retains:
- Netty `ByteBuf`: release by the right reference owner.
- `InputStream`/`FileChannel`: close when readers stop.
- HTTP response bodies: cancel/close per client API.
- Connection leases: return after exchanges finish.
- Native handles: destroy after native calls stop.
- Semaphore/byte reservations: release exactly once.

Every stage must know whether resources are transferred or borrowed.

### 13.3. Discard hooks and double-release

If an operator auto-discards and the application also releases in `finally`, double-release occurs. Clarify which operator owns elements and which hooks run. Use ownership wrappers or verify `refCnt` in controlled test environments; never rely on `refCnt` checks to paper over lifecycle bugs.

## 14. Nested queues and multi-layer async boundaries

Pipelines often hold queues at many layers. Example:
- Reactor `flatMap` inner queues.
- `publishOn` scheduler queues.
- Executor work queues.
- HTTP client pending acquire queues.
- Retry scheduler delay queues.
- Broker consumer prefetch buffers.

If each queue holds 1,000 items across 10 subscribers, total pending items far exceed 1,000. Calculate capacities per subscription and across instances.

### 14.1. Service-wide buffer budget

Build a budget table:

| Stage | Queue/count limit | Byte limit | Owner |
| --- | ---: | ---: | --- |
| Ingress | 200 requests | 32 MiB | API admission |
| Decode | 64 items | 16 MiB | Decoder |
| `flatMap` inner | 16 concurrent × prefetch 4 | 24 MiB | Reactive operator |
| Worker executor | 128 tasks | 32 MiB | Worker pool |
| HTTP pending | 40 waiters | Payload cap | HTTP client |
| Retry delay queue | 100 tasks | 16 MiB | Retry scheduler |

Numbers are illustrative. Total budgets must fit within memory limits and dependency quotas, leaving safety margins for active working sets, GC, native memory, and bursts.

### 14.2. Queue capacities cannot simply be summed when sharing references

One `ByteBuf` can be referenced by multiple queues/owners while occupying one physical allocation. Conversely, copies or re-encodings create separate allocations. When budgeting memory, distinguish:
- Reference counts.
- Object counts.
- Physical allocations.
- Retained capacity.
- Queues holding references to the same allocation.

One queue holding a reference can prolong an allocation's lifetime even after other queues finish processing.

## 15. Fairness and isolation across tenants/dependencies

One tenant sending huge payloads or one slow dependency can monopolize all concurrency and buffer budgets.

Mitigations:
- Per-tenant queues or quotas.
- Weighted fair scheduling.
- Per-dependency semaphores/bulkheads.
- Payload size limits.
- Per-tenant byte budgets.
- Bounded priority classes.
- Aging to prevent starvation.
- Separate worker pools for latency-sensitive vs. batch workloads.

Never create an unbounded queue per tenant; large tenant counts themselves consume memory. Use global quotas and cap active queues.

## 16. Multi-instance and fleet-wide limits

In-process concurrency limits do not cap fleet-wide load.

Example:
- 10 replicas.
- Each replica `flatMap` concurrency 40.
- Total can reach 400 operations hitting the dependency.

If the dependency supports only 200 concurrent requests:
- Divide local limits by maximum replica count.
- Use distributed rate/concurrency limiters if necessary.
- Account for autoscaling and rollout surges.
- Maintain separate quotas for batch/background traffic.
- Monitor total attempts/in-flight counts at downstream.

During rolling deployments, active replica counts can temporarily exceed desired counts. Capacity planning must include surge and autoscaling maximums.

## 17. Observability for prefetch, concurrency, and buffers

Monitor each stage instead of looking solely at CPU:

| Metric | Meaning |
| --- | --- |
| `active_inner_subscriptions` | Active inner publishers |
| `requested_demand` | Demand requested upstream |
| `prefetch_in_use` | Items requested/retained ahead |
| `queue_depth` | Pending items |
| `queue_bytes` | Total pending retained bytes |
| `oldest_queue_age` | Age of oldest waiting item |
| `in_flight_operations` | Running operations |
| `concurrency_limit` | Configured limit |
| `concurrency_rejections` | Operations rejected for lacking slots |
| `buffer_overflow_total` | Buffer full events |
| `dropped_items_total` | Dropped items |
| `discarded_resource_cleanup_failure` | Cleanup failures during discard |
| `executor_active_threads` | Active workers |
| `executor_queue_remaining` | Remaining queue capacity |
| `pool_pending_acquires` | Callers waiting for connections |
| `downstream_latency` | Dependency latency |
| `cancellation_completion_time` | Time until operations stop post-cancel |
| `pending_payload_bytes` | Bytes held by tasks/queues |

Label by stage, dependency, and workload class. Avoid high-cardinality labels like request IDs, raw URLs, or unbounded tenant IDs.

### 17.1. Queue depth must pair with queue age

A queue depth of 100 may be normal if consumers process fast; a queue depth of 20 can be critical if items wait 30 seconds against a 2-second deadline. Monitor p95/p99 queue wait and oldest age.

### 17.2. Measure both heap and off-heap

Payloads can reside in:
- Java objects/`byte[]` on the heap.
- Netty direct `ByteBuf`s.
- Direct `ByteBuffer`s.
- Native contexts.
- Socket/file handles.
- Connection leases.

Combine heap usage, allocation rates, direct buffer pools, allocator metrics, process RSS, container memory, and open FDs/sockets.

## 18. Tuning workflow

1. Measure arrival rate, service rate, and latency per stage.
2. Identify the slowest dependency or consumer.
3. Measure active concurrency and queue depth/age.
4. Estimate retained bytes per item.
5. Build an aggregate budget for active and pending resources.
6. Set max concurrency aligned with dependency capacity.
7. Set prefetch high enough to hide latency without breaching byte budgets.
8. Set bounded queues and overflow policies matching data semantics.
9. Test normal load, bursts, and downstream degradation.
10. Verify cancellation/discard cleanup.
11. Adjust one parameter at a time and compare p95/p99, throughput, and memory.
12. Validate limits fleet-wide and across autoscaling/rolling deployments.

### 18.1. Tuning when queues grow continuously

If queues grow:
- Compare λ and μ.
- If producers can pause, reduce demand or pause upstream.
- If downstream is saturated, lower concurrency/admission.
- If queues only absorb short bursts, raise capacity within memory budgets.
- If payloads are oversized, shrink byte budgets or cap payload size.
- If consumers block, hunt for blocking calls or event-loop misuse.
- If retries generate extra traffic, cut retry budgets.

### 18.2. Tuning when throughput is low yet queues are empty

Concurrency or prefetch may be too low, or pipelines lack workers. Raise in small increments while watching:
- Does the dependency still have capacity?
- Are connection pools idle?
- Is worker CPU busy?
- Are upstream round trips too frequent?
- Are p99 and memory rising?

Never increase concurrency when downstream is already saturated.

## 19. Common pitfalls

| Pitfall | Consequence | Fix |
| --- | --- | --- |
| Limiting worker threads only | Queues and payloads grow unbounded | Bounded queues and byte budgets |
| Confusing prefetch with concurrency | In-flight operations exceed expectations | Configure and measure each separately |
| Large prefetch for large payloads | Retains excessive heap/direct memory | Lower prefetch or enforce byte budgets |
| Multiplying nested concurrency unbudgeted | Fan-out floods downstreams | Multiply concurrency and use shared bulkheads |
| Adding `publishOn` at every step | Extra queues and context switches | Add async boundaries only where helpful |
| Using unbounded queues to avoid rejects | OOM and rising latency | Bounded queues/admission |
| Large buffers hiding slow consumers | Backlogs are merely delayed | Fix service rate or backpressure |
| Blocking event loops when queues fill | Stalls all connections on loop | Reject/pause or worker handoff |
| Dropping `ByteBuf`s without releasing | Direct memory leaks | Discard cleanup hooks |
| Releasing while workers still use buffers | Use-after-release | Worker cleans up post-completion |
| `CallerRuns` on event loops | Event loop executes heavy tasks | Abort or dedicated executor |
| Local limits ignoring replica counts | Fleet breaches downstream quotas | Fleet budgets |
| Measuring queue count only | Misses payload size and age | Track queue bytes and oldest age |
| Cancelling subscriptions without cancelling I/O | Background ops still hold connections | Propagate cancellation to clients |
| Continuous retries after rejections | Adds queues and load | Backoff/budgets or fail fast |

## 20. Implementation checklist

- [ ] Identify every async boundary and internal queue.
- [ ] Distinguish concurrency, prefetch, and buffer capacity.
- [ ] Understand Reactive Streams demand and hot/push sources.
- [ ] Set max concurrency according to dependency capacity.
- [ ] Account for nested concurrency and fan-out.
- [ ] Choose prefetch based on latency and retained payload sizes.
- [ ] Configure bounded buffers for each stage.
- [ ] Bound both item count and pending bytes.
- [ ] Define appropriate overflow policies: pause, reject, drop, latest, or durable queue.
- [ ] Never block event loops or critical callback threads.
- [ ] Ensure drop/discard/rejection cleans up resources by exact ownership.
- [ ] Cancellation stops background operations and releases only after workers stop using resources.
- [ ] Use bounded executors instead of unbounded queues.
- [ ] Cap semaphores/connections per dependency.
- [ ] Account for local limits across the fleet and rollout surges.
- [ ] Monitor queue depth, bytes, age, concurrency, and downstream latency.
- [ ] Test bursts, slow consumers, queue overflow, cancellation, and shutdown.

Concurrency caps active operations; prefetch caps upstream demand requested ahead; buffers cap waiting items. A safe pipeline accounts for all three across every async boundary, including scheduler, executor, client, and retry queues. Size limits to downstream capacity, latency, payload bytes, and replica counts; use bounded queues, byte budgets, and explicit overflow policies. When cancellation or drops occur, cleanup must follow strict ownership and release resources only after the final operation stops using them.
