# Backpressure, Page Size, and Concurrency Limits

## 1. Why Can Asynchronous NoSQL Access Still Overload?

In the **DATA_PERSISTENCE_NON_RELATIONAL_ACCESS** module, Java accesses multiple NoSQL models: MongoDB (document), Redis (key-value), Cassandra (wide-column), Neo4j (graph), plus specialized stores or DynamoDB as needed. Within the **Asynchronous and Reactive** chapter, this lesson focuses on three operational parameters that are often conflated: **backpressure**, **page size**, and **concurrency limit**.

Suppose an endpoint returns a customer's activity history:

~~~text
GET /tenants/tenant-a/customers/cust-01/activities?limit=1000
~~~

Data is fetched from a NoSQL store via a reactive API. An HTTP client may read slowly; the database returns multiple pages; 500 HTTP requests arrive simultaneously. Without throttling:

- Slow consumers pile thousands of records onto the heap.
- Queries read millions of records even though the client only needs one page.
- Each HTTP request fires hundreds of subqueries, overloading connection pools or hot partitions.
- The driver prefetches multiple pages before the client is ready.
- Coordinated retries amplify load when the database is throttled.
- Clients disconnect while remote queries keep running or writes have already committed.

**Returning <code>Flux</code> or <code>Mono</code> does not mean load is under control.** You must control *consumer demand*, *fetch granularity per trip*, and *active concurrent operations* together.

### Learning Objectives

After this lesson, learners will be able to:

1. Explain Reactive Streams <code>request(n)</code>, demand, cancellation, and terminal signals.
2. Distinguish `Publisher` backpressure from driver flow control and database capacity.
3. Choose page sizes according to item size, memory budget, latency, and round-trip cost.
4. Use Reactor <code>flatMap</code>, <code>concatMap</code>, <code>limitRate</code>, prefetch, and bounded buffers properly.
5. Limit in-flight queries, prefetched pages, and per-tenant resources.
6. Understand the specifics of MongoDB cursors, Redis SCAN/Streams, Cassandra paging, Neo4j records, and DynamoDB paginators.
7. Handle cancellation, timeouts, retries, unknown write outcomes, and idempotency.
8. Write Java pipelines with deadlines, per-request limits, metrics, and bulkheads.
9. Write tests proving queries do not fan out unboundedly, business data is not lost, and cancellation is respected.
10. Measure throughput, queue depth, in-flight operations, p95/p99, and memory before optimizing.

## 2. Three Throttling Layers That Must Not Be Confused

~~~mermaid
flowchart LR
    A["HTTP client"] -->|reads slowly or fast| B["Reactive Publisher"]
    B -->|request n| C["Java operators"]
    C -->|pageSize + cursor| D["NoSQL driver"]
    D -->|requests| E["Database"]
    F["In-flight bulkhead"] -.-> C
    G["Memory & deadline budget"] -.-> C
    H["Retry + backoff"] -.-> D
~~~

| Mechanism | Question Answered | Does Not Guarantee |
|---|---|---|
| Backpressure/demand | How many more elements does the subscriber want? | DB is never overloaded |
| Page size | How many rows/items can one fetch bring back? | Total items per request are bounded |
| Concurrency limit | How many queries run simultaneously? | Every query is cheap |
| Rate limit | At most how many requests per second? | Few operations are currently in flight |
| Timeout/deadline | How long before stopping waiting? | DB rolls back or stops immediately |
| Buffer cap | At most how many items can queue up? | No events lost on overflow |
| Retry budget | At most how many attempts can errors spawn? | Side effects are idempotent |
| Tenant quota | How many resources may a tenant consume? | Physical partitions are evenly balanced |

Illustrative budget example:

~~~text
pageSize = 100 items
maxConcurrentQueries = 8
maxOutputItems = 500
maxPagesPerRequest = 10
requestDeadline = 2 seconds
~~~

With 8 concurrent queries each fetching 100 items, the heap can hold hundreds of items simultaneously. <code>pageSize=100</code> does not mean memory holds only 100 items.

## 3. Reactive Streams: Publisher, Subscriber, and Demand

Reactive Streams consists of **Publisher**, **Subscriber**, **Subscription**, and optionally **Processor** (both subscribing and publishing).

~~~mermaid
sequenceDiagram
    participant S as Subscriber
    participant P as Publisher
    S->>P: subscribe()
    P-->>S: onSubscribe(subscription)
    S->>P: request(2)
    P-->>S: onNext(item 1)
    P-->>S: onNext(item 2)
    S->>P: request(1)
    P-->>S: onNext(item 3)
    P-->>S: onComplete()
~~~

A positive <code>n</code> in <code>request(n)</code> permits the `Publisher` to emit up to the cumulative requested yet unfulfilled <code>onNext</code> count. The `Subscriber` can request more. <code>cancel()</code> signals no further continuation is needed.

### 3.1. Java-Side Demand Does Not Equal Network Request Count

A `Publisher` may obey downstream demand while the driver still fetches **a batch/page** from the server before emitting the first item, maintaining internal buffers and prefetch. <code>request(1)</code> **does not prove** the server read only one record. How demand maps to remote I/O depends on the driver, protocol, fetch size, and implementation.

### 3.2. Demand Changes Units Across Operators

~~~text
Flux<Page<Order>>
    -> flatten pages
Flux<Order>
~~~

Downstream <code>request(1)</code> refers to **one Order**. Upstream may hold a `Publisher` emitting a **Page** of 100 Orders. Operators translate demand between levels; measure fetched pages instead of inferring from `request(n)` at the tail of the pipeline.

### 3.3. Completion, Errors, and Cancellation

A `Publisher` emits <code>onComplete</code> or <code>onError</code> to terminate. Error handling is a separate contract, not solved automatically by backpressure. Upon cancellation, the driver may stop the next fetch or close the cursor, yet an already-sent remote request may keep running; **timeout/cancel does not prove a write did not commit**.

## 4. Cold vs Hot Sources and Why Reactive Is Not Automatically Non-Blocking

A **Cold Publisher** typically initiates data production per subscription:

~~~java
Mono<Order> source = Mono.defer(
    () -> repository.findById("ord-101"));
~~~

Two subscriptions can trigger two query calls; <code>retry</code> can also create a new subscription. For reads, this is sometimes acceptable; for writes/increments, retries require stable operation IDs or conditional updates.

A **Hot Publisher** can emit continuously regardless of downstream speed, such as Redis Pub/Sub or live telemetry. When a producer emits 100,000 events/s while the subscriber handles 1,000 events/s, the remaining 99,000 events/s must be throttled, buffered, dropped by policy, or routed to a durable broker. No operator can keep every event while using bounded memory under an unbounded rate mismatch.

### 4.1. Wrapping a Blocking API in `Mono` Is Not Enough

~~~java
Mono.fromCallable(() -> blockingClient.getItem(key))
~~~

This code still executes **blocking I/O**. If subscribed on the Netty event loop, it can block the event loop. You can temporarily offload it onto <code>Schedulers.boundedElastic()</code> with bulkheads/deadlines, yet never call it a true non-blocking driver. Prefer suitable async/reactive SDKs when workload demands it.

### 4.2. Important Data Must Not Be Dropped Arbitrarily

Operators like <code>onBackpressureDrop</code> or <code>onBackpressureLatest</code> help for ephemeral UI state where only the newest value matters, yet are **unsuitable** for payments, outbox, audit logs, transaction events, or counters requiring every sample. Allowing data loss must itself be an explicit business contract.

## 5. Page Size: Granularity of a Single Fetch

Drivers expose similar parameters:

~~~text
MongoDB cursor batchSize
Cassandra pageSize / fetchSize
DynamoDB Query Limit and service page limits
Neo4j driver/protocol fetchSize
Redis SCAN COUNT (hint only)
~~~

No universal rule says page size 100 always means 100 rows per network round-trip or 100 items in heap. Byte limits, driver-level prefetch, server-side cursors, or API continuation-token pagination may apply.

### 5.1. Page Size Too Small

- Increases round trips and request overhead.
- Increases total latency when page fetches are sequential.
- Reduces throughput when network RTT is high.
- May lower burst memory yet forces the backend to process many RPCs.

### 5.2. Page Size Too Large

- Consumes heap deserializing many records.
- Can increase time-to-first-item.
- Increases wasted downloaded bytes if the client cancels early.
- Extends cursor/connection hold time in some implementations.
- More likely to hit request/payload limits.
- Amplifies memory across concurrent requests.

### 5.3. Page Size Differs from Total Limit

An HTTP API requesting at most 30 Orders can use a DB page size of 100 to reduce round trips while **still stopping at 30 items returned over HTTP**. Conversely, page size 30 does not stop the query after 30 if the subscriber keeps requesting.

### 5.4. Estimating Page Memory

An approximation:

\[
M_{\text{pages}} \approx C \times P \times B \times K
\]

Where <code>C</code> is concurrent fetching queries, <code>P</code> is items/page, <code>B</code> is **decoded** bytes per item, and <code>K</code> is pages resident concurrently per query from prefetch/buffering. For example, with <code>C=16, P=200, B=8 KiB, K=2</code>:

~~~text
16 × 200 × 8 KiB × 2 = 50 MiB
~~~

This figure **excludes** HTTP buffers, object overhead, mapping, thread stacks, retry queues, caches, and GC. A 2 KiB item on the wire can occupy much more in the JVM; measure under realistic load.

## 6. Concurrency Limit Is Active Operations in Flight

Concurrency is the number of **unfinished** queries/I/O operations, not rows per page or requests per second.

~~~text
maxConcurrentQueries = 8
average query latency = 100 ms

Ideal approximate throughput:
8 / 0.1s ≈ 80 queries/second
~~~

If latency rises from 100 ms to 500 ms, concurrency=8 can sustain only around 16 queries/s. Increasing concurrency tenfold can slow the backend further due to contention. The goal is finding the **sustainable operating point** across throughput, p99, queue size, and load.

### 6.1. Little's Law

In a stable system:

\[
L = \lambda \times W
\]

- <code>L</code>: average number of work items in the system;
- <code>λ</code>: sustainable throughput/arrival rate;
- <code>W</code>: average time one work item stays in the system.

If 100 requests/s take 0.5 s, roughly 50 requests exist in flight on average. If the database sustains only 60/s while ingress is 100/s, queues grow indefinitely without admission control.

### 6.2. Concurrency Needs Multiple Scopes

| Scope | Example | Protects |
|---|---|---|
| Per request | 4 child queries | Prevents one HTTP request from exhausting the pool |
| Per route | 32 active large reads | Heavy routes do not starve light routes |
| Per tenant | 8 active reads | Fair share |
| Per backend | 64 active operations | Database/connection pool |
| Per partition key | 2 hot-key writes | Prevents piling onto one logical partition |
| Background jobs | 4 backfill workers | Avoids choking online traffic |

Illustrative thresholds must be benchmarked. With nested bulkheads, standardize acquisition order, wait timeouts, and release on complete/error/cancel to prevent deadlocks or permit leaks.

## 7. Rate Limit, Bulkhead, and Backpressure Differ

**Rate limits** cap initiation frequency (e.g., 100 requests/s). **Concurrency limits/bulkheads** cap active running requests (e.g., 8 active). A rate limit of 100/s can still build 1,000 in-flight requests if responses take 10 seconds. Per-stream HTTP backpressure does not stop 200 independent streams from opening 200 database cursors simultaneously.

**Circuit breakers** trip on backend failures per policy; they do not replace rate limits, request deadlines, or retry budgets. Production systems usually coordinate all of them.

### 7.1. Admission Control Instead of Unbounded Queues

When a slot cannot be acquired within the allowed wait window, return a controlled overload error such as HTTP 429/503 per contract, with `Retry-After` when appropriate. Never accumulate unbounded pending requests leading to OOM and crashing the service.

### 7.2. Work Fairness

A high-volume tenant must not consume all slots and starve others. Use per-tenant quotas, bounded queues, and weighted fair scheduling. Monitor by tenant tier/operation without using raw tenant IDs as unbounded high-cardinality metric labels.

## 8. Ten Design Invariants Before Writing Reactor Code

1. Never lose business events when downstream slows down, unless the contract permits dropping.
2. In-flight DB operations stay within per-backend and per-tenant limits.
3. Buffer/page memory has an upper bound and is measured.
4. Never read unboundedly when an endpoint only needs 100 items.
5. Page tokens/cursors bind strictly to tenant, query shape, and sort order.
6. Cancellation frees resources and stops dispatching work as early as possible.
7. Write timeouts never automatically imply rollback.
8. Retries never duplicate side effects.
9. Hot tenants never starve all other tenants.
10. Load tests/metrics prove bounds, rather than trusting a `Flux` return type.

Illustrative configuration:

~~~text
requestedItems = 100
pageSize = 50
maxPages = 5
queryTimeout = 2s
maxInFlightDbCalls = 2
maxBufferedItems = 100
tenantQueueWait = 50ms
~~~

If a continuation token still exists after 5 pages, the API must return the cursor to continue or report budget exhausted, rather than silently claiming history ended.

## 9. Reactor: Demand, `request(n)`, and How to Observe It

Project Reactor provides <code>Flux</code> (0..n elements) and <code>Mono</code> (0..1 elements) under Reactive Streams. A database-free example to observe demand:

~~~java
import org.reactivestreams.Subscription;
import reactor.core.publisher.BaseSubscriber;
import reactor.core.publisher.Flux;

Flux.range(1, 5)
    .doOnRequest(n -> System.out.println("requested=" + n))
    .doOnNext(n -> System.out.println("emitted=" + n))
    .subscribe(new BaseSubscriber<Integer>() {
        @Override
        protected void hookOnSubscribe(Subscription subscription) {
            request(1);
        }

        @Override
        protected void hookOnNext(Integer value) {
            System.out.println("consumed=" + value);
            request(1);
        }
    });
~~~

At this level, downstream requests one element at a time. When replacing <code>Flux.range</code> with a <code>Flux</code> from a MongoDB/Cassandra/Neo4j driver, the driver may fetch a batch over the network. This example demonstrates <code>request(n)</code> flow only; it **does not measure backend bytes or round trips**.

### 9.1. `doOnRequest` Is for Observation, Not Quotas

~~~java
return source
    .doOnRequest(n -> metrics.recordDemand(n))
    .doOnCancel(() -> metrics.incrementCancel())
    .doFinally(signal -> metrics.incrementTerminal(signal));
~~~

These hooks reveal subscription lifetime; they do not pause producers or cap DB operations. <code>doFinally</code> executes on complete, error, or cancel per Reactor's contract and fits cleanup/metrics, yet logging hooks must not host critical non-idempotent database writes.

### 9.2. `request(Long.MAX_VALUE)` Is Unbounded Demand

A subscriber may request a huge count (effectively unbounded demand). Many terminal collectors or `subscribe` consumers propagate unbounded demand upstream. If the source streams millions of rows, you still need <code>take</code>, pagination bounds, timeouts, and memory budgets; never assume every downstream requests small chunks.

### 9.3. `limitRate` Reshapes Request Batches in the Pipeline

~~~java
Flux<Order> regulated = orders
    .limitRate(64);
~~~

<code>limitRate</code> shapes how **demand is requested from upstream in batches**. It is **not**:

- a DB page size of 64;
- a hard upper bound on all objects inside the driver;
- a global cap of 64 queries;
- a limit on total records returned over HTTP;
- a rate limiter of 64 requests/second.

Reactor uses high/low-tide replenishment; exact behavior varies by version/configuration. Always measure <code>doOnRequest</code> per stage and actual DB fetches.

## 10. `flatMap`: Concurrency Caps Simultaneous Subscriptions

An anti-pattern:

~~~java
Flux<Order> orders = Flux.fromIterable(orderIds)
    .flatMap(id -> repository.findById(id));
~~~

With thousands of IDs, default <code>flatMap</code> concurrency/prefetch (depending on overload/version) can allow more concurrent inner subscriptions than the backend tolerates. Never rely on defaults. Specify limits explicitly:

~~~java
Flux<Order> orders = Flux.fromIterable(orderIds)
    .flatMap(
        id -> repository.findById(id),
        8,   // max concurrent inner Publishers
        1    // prefetch per inner Publisher
    );
~~~

Here <code>findById</code> returns <code>Mono&lt;Order&gt;</code>, so `prefetch=1` per inner Mono carries no large batching effect. The value **8** caps inner publishers actively subscribed by this operator; it does not cap queries across other concurrent HTTP requests.

### 10.1. `flatMap` Can Reorder Results

If ID1 takes 500 ms while ID2 takes 10 ms, ID2 can emit before ID1. For unordered endpoints this works well. When history must keep ordering, choose:

~~~java
Flux<Order> ordered = Flux.fromIterable(orderIds)
    .concatMap(id -> repository.findById(id));
~~~

<code>concatMap</code> runs inner publishers sequentially, preserving order and usually dropping stage concurrency to one. The tradeoff is higher total latency from waiting sequentially.

### 10.2. `flatMapSequential` Still Runs Concurrently

~~~java
Flux<Order> orderedConcurrent = Flux.fromIterable(orderIds)
    .flatMapSequential(
        id -> repository.findById(id),
        8,
        1
    );
~~~

<code>flatMapSequential</code> subscribes to multiple inner sources concurrently yet emits results in upstream order. If an early inner source is very slow while later ones emit fast, the operator **buffers reordering results**. Keeping order does not solve unbounded memory; concurrency/prefetch/buffer budgets remain essential.

### 10.3. Choosing Operators

| Operator | Preserves Order? | Concurrency | Risk to Watch |
|---|---|---|---|
| <code>map</code> | Yes | Does not spawn async work | Blocking I/O in `map` stalls event loop |
| <code>flatMap</code> | No order guarantee | Yes, if bounded | Too many inner sources |
| <code>concatMap</code> | Yes | Usually one inner at a time | Cumulative sequential latency |
| <code>flatMapSequential</code> | Yes | Yes | Reordering buffer when early inner is slow |
| <code>switchMap</code> | Latest inner only | Cancels prior inner | Can discard business results that needed saving |
| <code>merge</code> | No order guarantee | Yes | Hot sources and demand |
| <code>zip</code> | Pairs signals | Multiple sources | Waits on slow source; early-completing source truncates |
| <code>buffer</code> | Groups into lists | Not a DB page | Memory grows with batch size |

### 10.4. `flatMap` Concurrency Differs from Connection Count

Drivers can multiplex requests, share connection pools, or hold server-side cursors. <code>flatMap(...,8)</code> does not prove the backend holds only eight TCP connections; it bounds inner subscriptions inside that operator. Likewise, one inner publisher can issue multiple network fetches and retain resources over a long lifetime. Monitor connection pools, server request counts, and in-flight ops separately.

## 11. Prefetch Is Not Identical to Database Page Size

In many Reactor overloads, <code>prefetch</code> is how many elements are requested ahead from an inner `Publisher`, not a parameter sent to the database. For example:

~~~java
Flux<LineItem> lines = orderIdsFlux
    .flatMap(
        orderId -> repository.findLines(orderId),
        4,
        16
    );
~~~

If <code>findLines</code> returns <code>Flux&lt;LineItem&gt;</code>, Reactor may request several items per inner stream to sustain throughput. Meanwhile the driver may use fetch size 100 rows. A system can simultaneously have:

~~~text
HTTP downstream demand = 1 item
Reactor inner prefetch = 16 items
Cassandra pageSize = 100 rows
flatMap concurrency = 4 query streams
driver internal buffering = implementation-dependent
~~~

Do not multiply those numbers and declare memory is strictly 4×16; entire pages may already be fetched and decoded. Benchmark against real data formats.

### 11.1. When Larger Prefetch Helps

- High-latency I/O with fast downstream consumption and ample memory.
- Pipelining small, controlled records.
- Driver with sound flow control and connection pooling.
- Slow-reader and cancel cases are tested.

### 11.2. When Smaller Prefetch Helps

- Large rows containing nested documents/BSON.
- Heavy CPU processing or slow HTTP downstream.
- Low time-to-first-item requirements without full batches.
- Reducing memory amplification across many concurrent subscriptions.

Setting prefetch too low can increase network/wakeup overhead; no single default fits every workload.

## 12. Buffering: Accept Overflow or Reject Work?

An unbounded buffer merely postpones overload rather than solving it:

~~~java
// ANTI-PATTERN when the source can outpace downstream unboundedly.
Flux<Event> unsafe = source.onBackpressureBuffer();
~~~

With continuous push sources, heap grows whenever the producer outpaces the consumer. A bounded buffer alters failure behavior:

~~~java
Flux<Event> bounded = source
    .onBackpressureBuffer(256);
~~~

When the buffer fills, how the operator signals overflow and treats excess data follows version-specific Reactor semantics; never assume "buffer full means the database pauses" if the source cannot pause. For transactional events, **overflow should surface explicitly so upstream retries from a durable log**, rather than silently dropping.

### 12.1. Drop and Latest Only When Domain Permits

~~~java
// Suitable only for fast-updating data where stale values are unneeded.
Flux<SensorGauge> uiOnly = liveGaugeUpdates
    .onBackpressureLatest();
~~~

A UI showing "current temperature" may tolerate dropping intermediate updates, yet even telemetry used for **statistical averages** becomes skewed if samples drop. Never apply <code>onBackpressureLatest</code> to account balances, payments, outbox, or audit streams.

### 12.2. Buffers Are Bytes, Not Just Item Counts

A buffer of 256 items could be 256 IDs totaling a few kilobytes, or 256 1 MiB documents. Set memory budgets in **decoded bytes** and enforce item-size/schema caps. When payload sizes vary widely, item-count caps are necessary but insufficient.

### 12.3. `buffer(n)` and `bufferTimeout`

~~~java
Flux<List<Event>> batches = events
    .bufferTimeout(100, Duration.ofMillis(200));
~~~

This operator groups batches up to count/time bounds (exact timing/backpressure varies by version), helping align writes with backends. It does not grant exactly-once behavior, flush into durable transactions, or make an unbounded queue bounded just because each list holds 100 items. Bound **pending batches**, batch payload sizes, errors/timeouts, and retries.

### 12.4. Never `collectList` on Unbounded Streams

~~~java
Mono<List<Event>> all = repository.findAll().collectList();
~~~

If <code>findAll()</code> returns millions of events or never terminates, <code>collectList()</code> retains everything in heap until completion, negating memory-bounded streaming. Use only with explicit upper bounds (e.g., preceded by <code>take(100)</code> and known driver fetch semantics).

## 13. Schedulers and Blocking I/O: `boundedElastic` Is a Bridge, Not Magic

When only a blocking API exists, a temporary bridge:

~~~java
import reactor.core.publisher.Mono;
import reactor.core.scheduler.Schedulers;

Mono<Order> order = Mono
    .fromCallable(() -> legacyBlockingRepository.findById("ord-101"))
    .subscribeOn(Schedulers.boundedElastic());
~~~

<code>boundedElastic</code> moves blocking work off the event loop onto a more suitable scheduler, yet:

- It still consumes threads/connections and queues tasks.
- Needs separate global concurrency, pool size, timeout, and cancellation policies.
- Reactor cancellation cannot always interrupt/abort an in-flight blocking driver call.
- Because each DB call holds a thread until done, throughput remains resource-capped.
- <code>publishOn</code>/<code>subscribeOn</code> change where signals execute; they **do not** turn a blocking client into async I/O.

### 13.1. Avoid `block()` in Reactive Flows

~~~java
// ANTI-PATTERN on a WebFlux event-loop.
Order order = repository.findById(id).block();
~~~

<code>block()</code> risks stalling or failing on non-blocking event loops and breaks coherent demand/cancel propagation. At synchronous boundaries such as tests/CLIs, `block` with timeout may be acceptable; inside reactive request pipelines, compose `Mono`/`Flux` via operators.

### 13.2. Distinguish Concurrency from Thread Count

A reactive driver handles many I/O operations with few event-loop threads. However, serialization, TLS, BSON decoding, JSON mapping, and CPU-heavy transforms still consume CPU. Higher concurrency than thread count does not mean CPU load is free; keep heavy CPU work off the Netty event loop and assign dedicated schedulers where appropriate.

## 14. Bounding Local Concurrency with Non-Blocking Semaphores

A simple in-JVM bulkhead can fail fast when no permit is free, instead of calling blocking <code>Semaphore.acquire()</code> on the event loop.

~~~java
import java.util.concurrent.RejectedExecutionException;
import java.util.concurrent.Semaphore;
import java.util.function.Supplier;
import reactor.core.publisher.Mono;

public final class ReactiveBulkhead {
    private final Semaphore slots = new Semaphore(32);

    public <T> Mono<T> guard(Supplier<Mono<T>> operation) {
        return Mono.defer(() -> {
            if (!slots.tryAcquire()) {
                return Mono.error(
                    new RejectedExecutionException("DB bulkhead full"));
            }
            return Mono.defer(operation)
                    .doFinally(signal -> slots.release());
        });
    }
}
~~~

Example:

~~~java
Flux<Order> results = Flux.fromIterable(orderIds)
    .flatMap(
        id -> bulkhead.guard(() -> repository.findById(id)),
        8
    );
~~~

Invariant: each subscription entering <code>guard</code> acquires at most one permit; when the operation emits complete/error/cancel, <code>doFinally</code> releases the permit. <code>Mono.defer(operation)</code> ensures synchronous exceptions thrown by `operation` convert into error signals and still run cleanup.

### 14.1. Limitations of This Illustrative Bulkhead

- **The permit is released when the `Publisher` finishes/cancels**, not necessarily when the server finishes remote I/O. If remote work does not abort immediately, actual in-flight backend work can briefly exceed permits after cancellations.
- Scopes only **one JVM instance**; 20 pods with 32 slots each can still open up to 640 subscriptions.
- Implements no fair queueing, tenant quotas, or wait deadlines; immediate rejection may be desired or replaced with bounded asynchronous admission.
- Permits do not directly measure server-side cursors/connections.
- For streaming <code>Flux</code>, guard **the entire stream lifetime**, rather than guarding each page with a <code>Mono</code> and losing track of aggregate backend quotas.

In production, consider Resilience4j Bulkhead, custom async semaphores, or distributed workload control, checking support for cancellation, acquire timeouts, metrics, and fairness in your library version.

### 14.2. Never `block()` or `acquire()` Waiting for Permits on the Event Loop

A loop like <code>while (!tryAcquire()) Thread.sleep(...)</code> in a Reactor chain is an anti-pattern. If waiting is required, build a non-blocking admission queue with bounded size and timeout. When expired, reject early to protect heap and DB.

## 15. Page-by-Page Async Reading: Store-Agnostic Abstraction

For a cursor-based backend API, model:

~~~java
import java.util.List;
import reactor.core.publisher.Mono;

record DbPage<T>(
        List<T> items,
        String nextCursor
) {}

interface PageFetcher<T> {
    Mono<DbPage<T>> fetch(
            String cursor,
            int pageSize);
}
~~~

The function below reads sequentially page by page with a **finite page budget**. It illustrates application-layer composition only; the backend SDK must implement <code>fetch</code> truly non-blockingly.

~~~java
import reactor.core.publisher.Flux;
import reactor.core.publisher.Mono;

static <T> Flux<T> readPages(
        PageFetcher<T> fetcher,
        String cursor,
        int pageSize,
        int pagesRemaining) {

    return Flux.defer(() -> {
        if (pageSize < 1 || pageSize > 500) {
            return Flux.error(
                new IllegalArgumentException("invalid pageSize"));
        }
        if (pagesRemaining <= 0) {
            return Flux.error(
                new IllegalStateException("page budget exhausted"));
        }

        return Mono.defer(() ->
                fetcher.fetch(cursor, pageSize))
            .flatMapMany(page -> {
                Flux<T> current =
                    Flux.fromIterable(page.items());

                String next = page.nextCursor();
                if (next == null || next.isBlank()) {
                    return current;
                }
                return current.concatWith(
                    Flux.defer(() ->
                        readPages(
                            fetcher,
                            next,
                            pageSize,
                            pagesRemaining - 1)));
            });
    });
}
~~~

### 15.1. Why Use `concatWith` and `defer`?

<code>current.concatWith(next)</code> preserves page order, and the next page's `Publisher` is created lazily. Sequentially, the next page need not be fetched until the next stage is subscribed. However, Reactor/drivers may still prefetch and buffer internally; the example does not strictly guarantee one page in memory if the backend prefetches.

<code>pagesRemaining</code> ensures a query cannot loop forever. If a token remains when the page budget runs out, the example raises an explicit error; a real HTTP API can return the continuation cursor to the caller. Never swallow the error and return a silently truncated list.

### 15.2. An Empty Page Can Still Carry a Cursor

Some APIs like DynamoDB `Query` can return <code>items=[]</code> while <code>LastEvaluatedKey</code> is still present due to `FilterExpression`. The function above continues whenever `nextCursor` exists; never stop simply because <code>items.isEmpty()</code>.

### 15.3. Prevent Repeating Cursor Tokens

In practice, <code>nextCursor</code> must be validated, bound to tenant/query shape, and if the backend unexpectedly repeats the same token without forward progress, measured/rejected with an error; the page budget acts as a final backstop rather than replacing consistency/replay logic.

### 15.4. `take(n)` Does Not Produce a Valid HTTP Page Cursor Automatically

~~~java
Flux<Order> top100 = readPages(fetcher, null, 50, 10)
    .take(100);
~~~

This stops demand after 100 Orders, yet if page size differs from returned count or post-filters run, the **last fetched page's** token does not necessarily point right after the 100th item. If the API returns <code>nextCursor</code>, track intra-page offsets or emit tokens only at full-page boundaries so callers never skip items on resume.

## 16. Multi-Dimensional Work Budgets: Pages, Bytes, Deadlines, and Fairness

An API with <code>pageSize=100</code> is unsafe if each record can be 2 MiB or 10,000 HTTP streams open concurrently. Coordinate:

~~~text
maxRowsPerResponse = 500
maxPagesPerResponse = 10
maxPageSize = 100
maxDecodedBytesPerResponse = 8 MiB
maxInFlightPerRequest = 2
maxInFlightPerTenant = 8
maxInFlightPerBackend = 64
maxQueueWait = 50 ms
requestDeadline = 2s
retryAttempts = 2 (for example, per operation)
~~~

This is an illustrative policy, not a universal production config. With a filter discarding 99% of items, a query can exhaust `maxPages` before reaching 500 items; return a cursor or partial-result status per contract instead of looping infinitely.

### 16.1. Prioritize Deadlines

If the API deadline is 2 seconds and a DB request already queued for 1.8 seconds, firing three 2-second retries violates the budget. Compute **remaining deadline** per query attempt and avoid starting new work when remaining time is insufficient.

### 16.2. Budgets at Read vs Write Boundaries

- Read endpoints can return continuation tokens when hitting budget.
- Write pipelines cannot drop remaining items like reads; use durable queues/upstream backpressure or reject before accepting.
- Background backfills can pause at checkpoints.
- Live dashboards can throttle update frequency or keep latest-only if the contract allows.

### 16.3. One Work Item Consumes Multiple Resources

A query may consume one backend permit, one per-tenant slot, a slice of decoded memory, and a transaction scope. When acquiring multiple quotas, standardize acquisition/release order and avoid holding one permit long while waiting for another. Any wait queue must be bounded; do not build distributed semaphores when local measurable quotas suffice.

## 17. MongoDB Reactive Driver: Cursor `batchSize` and Bounded Queries

The MongoDB Reactive Streams Driver provides Reactive Streams `Publisher`s; when reading large document sets, the driver uses cursors and batch fetching. Example with compatible dependencies and imports:

~~~java
import com.mongodb.client.model.Filters;
import com.mongodb.client.model.Sorts;
import com.mongodb.reactivestreams.client.MongoCollection;
import org.bson.Document;
import reactor.core.publisher.Flux;

MongoCollection<Document> collection =
    mongoDatabase.getCollection("orders");

Flux<Document> recent = Flux.from(
    collection.find(
            Filters.and(
                Filters.eq("tenantId", tenantId),
                Filters.eq("customerId", customerId)))
        .sort(Sorts.orderBy(
            Sorts.descending("createdAt"),
            Sorts.descending("_id")))
        .batchSize(100)
        .limit(500)
);
~~~

<code>batchSize(100)</code> tunes batch size within server/driver limits; <code>limit(500)</code> caps **total documents returned by the query**. A batch may hold fewer than 100 due to response-size/server behavior. A reactive wrapper does not remove the need for a compound index on `(tenantId, customerId, createdAt)` and global concurrency caps.

### 17.1. Cursors, Cancellation, and Server Resources

A subscription can open a server-side cursor. If the client disconnects, the driver may cancel/close the cursor depending on state, yet already-dispatched remote work can continue briefly. Even 500 independent backpressured HTTP streams each holding a cursor can consume substantial server resources.

### 17.2. Deep Pagination with `skip` Is Not Cheap

<code>skip(999900).limit(100)</code> can force the server to scan past hundreds of thousands of records. For deep pagination, consider **keyset/seek pagination** on <code>(createdAt,_id)</code> with sorting, indexes, and tenant/query-shape-bound cursors. Never use small page sizes to mask expensive backend scans.

### 17.3. Spring Data `ReactiveMongoTemplate`

<code>ReactiveMongoTemplate</code>/<code>ReactiveMongoRepository</code> provide reactive access in Spring. Yet <code>Flux&lt;Order&gt;</code> does not imply the query has a limit/index, nor stop <code>collectList()</code> from retaining millions of documents. Verify query shapes, cursor batches, memory, mapping CPU, and error/cancel hooks on your actual driver version.

## 18. Redis: `SCAN COUNT` Is a Hint; Pub/Sub Is Not a Durable Stream

Redis read patterns differ significantly:

- <code>GET</code>/<code>MGET</code> access keys directly without SQL-style paging.
- <code>SCAN</code> iterates incrementally via a cursor and `COUNT` hint.
- Redis Streams use <code>XREAD</code>/<code>XREADGROUP</code>, `COUNT`, consumer groups, and `ACK`.
- Redis Pub/Sub pushes to subscribers and **does not provide durable replay by default**.

### 18.1. `SCAN` Does Not Guarantee Exactly `COUNT` Items

~~~text
SCAN 0 MATCH session:* COUNT 100
~~~

<code>COUNT 100</code> hints at scan work per call, not promising 100 keys per page. An iteration may return an empty page with a non-zero cursor. Loops must continue until **the returned cursor is 0**, never stopping on empty item lists.

~~~text
cursor=0  -> keys=[a,b], next=12
cursor=12 -> keys=[],    next=31
cursor=31 -> keys=[c],   next=0
~~~

Redis `SCAN` is also not a transactionally consistent snapshot while the keyspace mutates: duplicates can occur, and keys added/removed mid-scan have specific semantics. If an exact point-in-time key set is needed, redesign the model instead of running <code>KEYS *</code> in production.

### 18.2. Redis Pub/Sub Is a Hot Producer

If Pub/Sub emits 50,000 updates/s while a browser consumes 200/s, enforce a policy: keep latest-only for UI state, move to durable Streams if replay is needed, throttle upstream, or reject subscriptions. Unbounded <code>onBackpressureBuffer()</code> turns overload into heap exhaustion.

### 18.3. Redis Streams `COUNT` Differs from Max Pending Work

~~~text
XREADGROUP GROUP group-a worker-1
  COUNT 100 BLOCK 1000 STREAMS order-events >
~~~

Shown across lines for readability; send a valid single-line Redis command in real code. `COUNT` limits entries per read; it does not cap pending consumer-group records or total concurrent records processed in Java. Java must throttle downstream writes and issue `ACK` only per durable processing contracts.

An entry delivered but unacknowledged remains in the pending entries list and can be redelivered/claimed per Streams mechanics; ensure stable event IDs and idempotent writes. Never `ACK` before the canonical operation is durable per policy.

### 18.4. Lettuce Reactive/Async

Lettuce offers version-dependent async/reactive APIs with connection/client usage constraints. Do not open a new Redis connection per key unnecessarily. Monitor pending commands, request timeouts, and memory buffers; returning `Mono`/`Flux` does not automatically bound queued commands waiting to go to Redis.

## 19. Cassandra: `pageSize`, `AsyncResultSet`, and Paging State

Cassandra accesses data by partition/clustering keys; a `SELECT` can span multiple pages. With compatible Cassandra Java Driver 4.x:

~~~java
import com.datastax.oss.driver.api.core.cql.SimpleStatement;

SimpleStatement statement = SimpleStatement.builder(
        "SELECT occurred_at, event_id, payload " +
        "FROM activity_by_customer " +
        "WHERE tenant_id = ? AND customer_bucket = ?")
    .addPositionalValues(tenantId, customerBucket)
    .setPageSize(100)
    .build();
~~~

Table/column names are illustrative and must match your real schema; never use <code>ALLOW FILTERING</code> as a substitute for partition-key design.

### 19.1. `AsyncResultSet` Returns the Current Page

~~~java
import com.datastax.oss.driver.api.core.cql.AsyncResultSet;
import com.datastax.oss.driver.api.core.cql.Row;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.CompletionStage;

CompletionStage<AsyncResultSet> first =
    cassandraSession.executeAsync(statement);

first.thenCompose(result -> {
    for (Row row : result.currentPage()) {
        // Map one page to DTOs.
    }
    if (!result.hasMorePages()) {
        return CompletableFuture.completedFuture(result);
    }
    return result.fetchNextPage();
});
~~~

This shows two steps to illustrate the API, not a loop consuming every row. <code>currentPage()</code> differs from the entire `SELECT` result; reading everything requires composing pages in a workflow with bounded page counts, bytes, deadlines, and error handling.

### 19.2. Paging State Must Be Scoped

Paging state is not a stable business ID. If exposed via public APIs, integrity-protect it and bind it to tenant, query, parameters, driver compatibility, and expiry. Never accept Customer A's paging state to query Customer B. Multi-page paging also does not provide an ACID snapshot across mutations while iterating.

### 19.3. Reactive Driver Support Must Be Verified by Version

Driver generations may provide reactive execution APIs and manage paging internally. API names and fetch policies vary across versions; inspect your actual driver and test how downstream demand maps to real page fetches. Never assume <code>executeReactive</code> from one release exists identically in every major version.

### 19.4. A Hot Partition Is Not Saved by `pageSize=100`

100 HTTP requests × 8 subqueries per request = 800 active operations (before driver scheduling). If every subquery hits the same hot partition, a small page size will not distribute load evenly. Fix query design, partition bucketing, per-key limits, and latency/throttling metrics rather than raising `flatMap` concurrency to mask coordinator overload.

## 20. Neo4j: Result Streaming, Fetch Size, and Graph Fan-Out

Neo4j Java Driver provides reactive APIs across generations/versions. Class names may differ, yet core principles hold:

- The `Driver` is long-lived and manages connection pooling.
- Sessions/transactions belong to one work scope and must not be shared concurrently across requests.
- Queries need tenant scoping, selective starting points, bounded traversals, and projections.
- Fetch size tunes record transfer between server and driver where supported.
- Subscriber backpressure does not cap how many paths the database traverses.
- Cancel/error must close sessions/transactions per driver contract.

### 20.1. Graph Traversal Can Multiply Rows

~~~cypher
MATCH (c:Customer {tenantId: $tenantId, customerId: $customerId})
      -[:PLACED]->(o:Order)
      -[:CONTAINS]->(p:Product)
RETURN o.orderId AS orderId, p.sku AS sku;
~~~

A Customer with many Orders and many Products per Order can generate millions of matches. Adding <code>limitRate(10)</code> on the resulting `Flux` does not shrink server-side traversal. Index `Customer`, bound `Orders` early, bound hops/fan-out, and inspect query plans.

### 20.2. `LIMIT` Differs from `fetchSize`

~~~cypher
MATCH (c:Customer {tenantId: $tenantId, customerId: $customerId})
      -[:PLACED]->(o:Order)
WITH o
ORDER BY o.createdAt DESC, o.orderId DESC
LIMIT 30
RETURN o.orderId AS orderId;
~~~

<code>LIMIT 30</code> caps rows at that Cypher stage. Fetch size tunes driver record streaming. Even when returning 30 rows, the database may still traverse/sort many candidate Orders; verify with <code>EXPLAIN</code>/<code>PROFILE</code> in an appropriate test environment.

### 20.3. Avoid Closing the Session Before the Reactive `Publisher` Is Subscribed

A common lifecycle bug is opening a `Session`, building a lazy `Publisher`, and closing the `Session` immediately before subscription. The result/cursor needs the `Session` open throughout consumption. Use resource-managed reactive scopes cleaning up on complete/error/cancel instead of returning a lazy `Publisher` bound to an already-closed resource.

### 20.4. Transaction Retries Do Not Solve External Side Effects

Managed transaction callbacks can retry transient errors per driver policy. Never send emails, update Redis counters, or call payment services inside callbacks assuming Neo4j rollback reverses external effects. `MERGE` graph projections still need unique constraints, stable event IDs, and version guards.

## 21. DynamoDB `AsyncClient`: `QueryPaginator` and `Limit`

AWS SDK for Java 2.x supports <code>DynamoDbAsyncClient</code> and paginator publishers in compatible APIs. For DynamoDB `Query`, the paginator emits **QueryResponse pages**, not individual items.

~~~java
import java.util.Map;
import software.amazon.awssdk.services.dynamodb.model.QueryRequest;
import software.amazon.awssdk.services.dynamodb.model.QueryResponse;
import software.amazon.awssdk.services.dynamodb.model.AttributeValue;
import reactor.core.publisher.Flux;

QueryRequest request = QueryRequest.builder()
    .tableName("CustomerOrders")
    .keyConditionExpression("#pk = :pk")
    .expressionAttributeNames(Map.of("#pk", "PK"))
    .expressionAttributeValues(Map.of(
        ":pk",
        AttributeValue.builder().s(customerKey).build()))
    .scanIndexForward(false)
    .limit(100)
    .build();

Flux<QueryResponse> pages =
    Flux.from(asyncClient.queryPaginator(request));

Flux<Map<String, AttributeValue>> items =
    pages.concatMapIterable(QueryResponse::items);
~~~

<code>asyncClient</code> is an application-managed <code>DynamoDbAsyncClient</code>. Check your exact SDK version to confirm the async paginator implements a Reactor-compatible `Publisher`.

### 21.1. `Limit` in DynamoDB Is Not Post-Filter Item Count

<code>Limit=100</code> in `Query` caps items **evaluated** per page per API semantics, not guaranteeing 100 items returned after `FilterExpression`. Pages are also size-capped in bytes. A page may be empty yet still carry <code>LastEvaluatedKey</code>; continue while the token exists rather than stopping on <code>items.isEmpty()</code>.

### 21.2. `PagePublisher` Can Retain an Entire Page in Memory

After <code>concatMapIterable</code>, downstream might request one item, yet an entire <code>QueryResponse</code> was already fetched and decoded. Therefore measure response bytes, prefetched pages, and in-flight operations; `request(1)` does not prove only one `AttributeValue` map sits on the heap.

### 21.3. Eventual GSIs and Hot Partition Keys

GSI reads are eventual and do not support strong consistency. DynamoDB enforces capacity/hot-key limits regardless of async publishers; raising concurrency or retrying simultaneously when throttled worsens saturation. Cap request rates, in-flight requests, and apply backoff with jitter.

### 21.4. Cursor Security

<code>LastEvaluatedKey</code> must be passed accurately to <code>ExclusiveStartKey</code> without letting users inject arbitrary tokens to query other tenants. If exposed as an HTTP cursor, bind it to tenant/query shape/index/sort/expiry and integrity-protect it; it is not a permanent event checkpoint.

## 22. Time-Series, ClickHouse, and Search: Small Pages Do Not Mean Cheap Queries

| Specialized System | Read Unit | Risk |
|---|---|---|
| Time-series DB | Time ranges/chunks/blocks | Wide time windows, dense data points |
| ClickHouse analytics | Result blocks | Server scans billions of rows before returning a few |
| Elasticsearch/OpenSearch | `size`, PIT/`search_after` | Deep pagination, snapshot/cursor lifecycles |
| Object storage | Files/parts/chunks | Decompression spikes heap |
| Event brokers | Fetch batches and ACKs | Pending deliveries, retries/duplicates |

### 22.1. Elasticsearch/OpenSearch Deep Pagination

Never expose <code>from=1_000_000,size=100</code> in user APIs without performance proof. For deep pagination, use **PIT + `search_after`** where engine/version supports it, with deterministic sort/tie-breakers and token/cursor expiry. PIT and snapshots carry server-side costs; Java `limitRate` does not erase them.

### 22.2. ClickHouse and Server Work

ClickHouse queries can stream blocks, yet <code>SELECT ... GROUP BY</code> across many partitions still reads and sorts vast data before returning a handful of rows. Bound filters/time partitions, server query quotas, result sizes, query planning, and concurrency rather than merely lowering Java prefetch.

### 22.3. Accurate Time-Series Must Not Drop Samples

A real-time metrics `Flux` might use latest-only for a UI if business allows. When computing `SUM`/`COUNT`/`AVG` over historical telemetry, dropping samples under backpressure corrupts results. When lossless delivery is required, use durable brokers or pause/retry with checkpoints.

## 23. Comparison Table of Backend Controls

| Backend | Common Read Controls | What Not to Infer |
|---|---|---|
| MongoDB | `find` filter/sort/limit, cursor `batchSize` | `batchSize` is the total limit |
| Redis SCAN | Cursor, `MATCH`, `COUNT` hint | `COUNT` is exact page length |
| Redis Streams | `COUNT`, `BLOCK`, consumer-group pending/ack | `ACK` grants exactly-once DB effects |
| Cassandra | Statement `pageSize`, async paging, paging state | Paging creates an ACID snapshot of all rows |
| Neo4j | Cypher `LIMIT`/traversal bounds, fetch size | Fetch size is a server-side `LIMIT` |
| DynamoDB | `Query Limit`, `LastEvaluatedKey` | `Limit` is item count after `FilterExpression` |
| ClickHouse | Server filters/quotas, blocks | Reading little at client means a cheap query |
| Elasticsearch | `size`, PIT/`search_after` | Small response means cheap shard search |

**Principle:** bound what the database **must scan**, what the driver **prefetches**, what Java **runs concurrently**, and what the API **returns**. No single operator can replace those four layers.

## 24. Cancellation, Timeouts, and Resource Cleanup

When an HTTP client disconnects, <code>cancel()</code> can propagate back to the `Publisher`, yet distinguish:

~~~text
Work not yet initiated:
  No DB request may need to be sent.

Work sent, reading:
  Driver may stop fetching/close cursor,
  though an in-flight remote request may continue.

Work sent to write:
  DB may have committed before client canceled/timed out.
  Outcome may be indeterminate.
~~~

### 24.1. `usingWhen` for Asynchronous Resources

When a session/cursor must open and close with subscription lifecycle, Reactor offers <code>usingWhen</code>:

~~~java
import reactor.core.publisher.Flux;
import reactor.core.publisher.Mono;

// SessionFactory/SessionHandle are illustrative application interfaces,
// not types from any specific DB SDK.
Flux<Order> rows = Flux.usingWhen(
    sessionFactory.openAsync(),
    session -> session.queryOrders(),
    session -> session.closeAsync(),
    (session, error) -> session.closeAsync(),
    session -> session.closeAsync()
);
~~~

This shows cleanup paths across complete, error, and cancel. For drivers with different lifecycles, use their corresponding resource APIs; never return a lazy `Publisher` holding a session closed before subscription. Cleanup itself can also fail; add metrics/logging and prevent leaked sessions.

### 24.2. Reactor `timeout` Is Not Always a Total Request Deadline

~~~java
Flux<Order> bounded = repository.findOrders(customerId)
    .take(100)
    .timeout(Duration.ofSeconds(2));
~~~

With the basic duration overload, timeout measures **gap until the next signal**, not necessarily an absolute wall-clock deadline across the whole HTTP request. A stream emitting one item per second can run past 2 seconds. To enforce a total deadline, track remaining budget from the gateway/app across all operations alongside driver-level request/connect/acquisition timeouts.

### 24.3. Retries Can Re-Subscribe to Cold Publishers

~~~java
import java.time.Duration;
import reactor.util.retry.Retry;

Flux<Order> retried = repository.findOrders(customerId)
    .retryWhen(
        Retry.backoff(2, Duration.ofMillis(100))
            .maxBackoff(Duration.ofSeconds(1))
            .jitter(0.5)
            .filter(TransientDbFailure.class::isInstance)
    );
~~~

<code>TransientDbFailure</code> is an **illustrative application-defined exception class**, not a universal type across drivers. For cursor reads, retries can open a fresh query and **re-emit previously delivered items**. For writes, lost responses after commit mean retries can cause double side effects. Classify errors, bound attempts, apply jitter and total deadlines, and account for retries **at both SDK and Reactor layers**.

### 24.4. Cancel Does Not Free Permits in Sync with DB Termination

In Section 14's bulkhead, <code>doFinally(CANCEL)</code> releases the permit when the subscription cancels. If remote I/O does not abort immediately, the database still runs an active request after the permit returns. Thus local permits are **not an exact count** of active server requests; enforce driver/server timeouts, metrics, and cancellation-storm load tests.

### 24.5. Incomplete Streams and API Contracts

If a streaming response has sent 100 of 500 items and then fails, the client already received partial data. You cannot casually retry the whole query and re-append the first 100 items onto the same response. Design idempotent client handling, clear continuation cursors, or atomic paged responses (no partial streaming) where required.

## 25. Retries, Idempotency, and Cross-Store Consistency

A Java service may write to MongoDB and then update Redis, Cassandra, and Neo4j. No backpressure operator turns those writes into a shared ACID transaction.

~~~mermaid
flowchart TD
    A["Business command"] --> B["MongoDB authoritative write"]
    B --> C["Outbox event"]
    C --> D["Bounded consumer/projector"]
    D --> E["Redis cache"]
    D --> F["Cassandra timeline"]
    D --> G["Neo4j graph read model"]
    H["Retry + dedupe + reconciliation"] -.-> D
~~~

### 25.1. Durable Backlogs Absorb Long-Lived Rate Mismatches

If downstream Cassandra slows down for 30 minutes, the JVM buffer must not retain all events unboundedly. With a durable broker/outbox, the projector throttles active reads/writes while the backlog sits in monitored, retained storage. ACK sources only after achieving durable outcomes per contract; crashing after DB commit before ACK triggers redelivery and demands idempotent effects.

### 25.2. Concurrency Caps Do Not Guarantee Correctness

Two workers processing the same `eventId`:

~~~text
worker A: begin write eventId=e7
worker B: begin write eventId=e7
~~~

If both check Redis ("not yet processed") and perform an unconditional backend write, a race still occurs. Enforce unique keys, conditional updates, transactions, or deduplication at the authoritative store. Lowering concurrency makes races rarer, **never proving** exactly-once behavior.

### 25.3. Failure Cases and Recommended Actions

| Case | Action |
|---|---|
| Bulkhead full before starting work | Fail fast with 429/503 per contract |
| Read deadline exhausted | Surface error or partial cursor explicitly; never swallow |
| Write timeout, outcome unknown | Stable ID, status lookup/idempotent retry |
| Projection lag | Return eventually consistent / pending status |
| Permanent schema/auth error | Reject/quarantine; never retry indefinitely |
| Throttling/transient | Backoff+jitter, lower concurrency |
| Invalid cursor | Reject, ask caller to re-query |
| Replayed event | Deduplicate/canonical upsert; never double-increment counters |

### 25.4. Retry Budgets with Request Deadlines

An HTTP request with a 2-second deadline that waited 1.8 seconds in queue must not launch three more attempts with 2-second timeouts each. Track remaining budget, cap app-layer attempts, and account for internal SDK retries. Once past the deadline, avoid launching unnecessary new writes.

## 26. Dynamic Concurrency, Fairness, and Hot Keys

Static concurrency limits often suffice; for highly variable workloads, an **adaptive concurrency controller** can adjust slots based on latency/throttling:

~~~text
Backend healthy, p95 stable, minimal throttling:
  Increase slots gradually up to hard maximum.

p95 spikes or throttling errors appear:
  Decrease slots quickly, increase backoff.

Queue wait high while backend is unsaturated:
  Inspect bottlenecks in app/driver pools.
~~~

This is a general concept, not a complete algorithm. Real designs need min/max bounds, hysteresis, cooldowns, metric windows, and load testing to avoid oscillation.

### 26.1. Fix Query Shapes Before Raising Concurrency

An unindexed MongoDB scan, hot Cassandra partition, hot DynamoDB GSI key, or unbounded Neo4j traversal will not speed up by adding 20 subscriptions. Fix filters/indexes/partitions/graph queries first, then tune concurrency.

### 26.2. Separate Quotas by Operation Class

~~~text
pointLookup:         64 active slots
customerTimeline:    16 active slots
analyticsExport:      2 active slots
backgroundReindex:    1 active slot
~~~

Illustrative thresholds. Also enforce a **global cap**, because summed quotas exceeding DB capacity still cause overload. Reserve minimum guaranteed slots for small tenants when fairness is required so one large tenant cannot monopolize queues.

### 26.3. Both Rate Limits and In-Flight Budgets Are Needed

Rate limiters protect against requests/second bursts; bulkheads bound active operations when latency rises. Per-partition-key limiters may be needed when hot keys arise; backend-wide quotas do not stop millions of writes from piling onto one logical partition.

### 26.4. Scale-Out Multiplies Total Load

If each pod holds 32 slots and autoscales to 20 pods, the service can generate up to 640 corresponding subscriptions. Do not equate that directly with 640 TCP connections, yet it can easily exceed database capacity. When autoscaling, budget cluster-wide capacity and watch actual active backend work.

## 27. Observability: Measure Per Layer, Not Just HTTP Throughput

A reactive system cannot be evaluated solely by successful requests/s. Track metrics for demand, backend I/O, and data correctness.

| Layer | Metrics | Issues Detected |
|---|---|---|
| HTTP/WebFlux | Active streams, cancel rate, response bytes, deadline | Slow clients or disconnects |
| Reactor | Sampled demand traces, buffered counts, overflows | Wrong prefetch/queue settings |
| Application bulkhead | In-flight, queue wait, reject count | Admission and fairness |
| Driver | Open cursors, pending requests, pool acquire time | Resource leaks/saturation |
| Database | Slow queries, throttles, CPU, latency, DB hits | Hot keys/scans/server overload |
| Paging | Pages/request, items/page, scanned vs returned | Budget waste/filter inefficiency |
| Memory | Heap, direct buffers, allocation/GC pauses | Memory amplification |
| Retries | Attempts/command, exhausted budgets | Retry storms |
| Correctness | Missing IDs, duplicate effects, cursor gaps | Data loss/duplication |
| Cross-store | Outbox/projection lag, DLQ age, mismatches | Eventual convergence |

### 27.1. Distinguish Subscriptions from DB Requests

An HTTP stream may be open before acquiring a bulkhead permit. Conversely, a canceled subscription can leave a remote query active briefly. Therefore keep metrics distinct:

~~~text
app.active.subscriptions
app.bulkhead.permits.used
sdk.pending.network.requests
db.active.commands
~~~

Do not lump them under one `activeQueries` name assuming identical values. Track the metrics actually exposed by your drivers and backends.

### 27.2. Measure Bytes and Items Together

100 records × 100 bytes differs vastly from 100 records × 1 MiB. Track size histograms, max decoded item size, page counts, prefetched page counts, and buffer occupancy. A 256-item cap does not guarantee low memory when document sizes vary wildly.

### 27.3. `Count`, `ScannedCount`, and Request Cost

In DynamoDB, <code>Count</code> differs from <code>ScannedCount</code> when filters discard evaluated items. In MongoDB/Neo4j/Cassandra, cost is observed via store-specific explain/metrics rather than applying one "ScannedCount" term across all NoSQL engines.

### 27.4. Never Put `eventId` in Metric Labels

Event IDs, full cursor tokens, raw user IDs, and timestamps have high cardinality or sensitivity. Use bounded-cardinality operation names, routes, backends, error classes, and tenant tiers; keep request details inside access-controlled tracing and audit logs.

### 27.5. Tracing a Multi-Page Read Request

~~~text
HTTP GET /activities
 -> authorize tenant
 -> acquire bulkhead
 -> DB page 1
 -> decode and emit
 -> DB page 2
 -> client cancellation
 -> cursor cleanup
 -> release permit
~~~

Log page sizes/counts, bytes, durations, in-flight state, cancel signals, and cleanup outcomes. If page 3 was prefetched before cancellation, inspect driver behavior instead of assuming pending remote requests stop instantaneously.

## 28. Testing Demand, Concurrency, and Pagination

Use Reactor Test <code>StepVerifier</code> to verify demand contracts on small `Publisher`s:

~~~java
import reactor.core.publisher.Flux;
import reactor.test.StepVerifier;

StepVerifier.create(Flux.range(1, 5), 0)
    .expectSubscription()
    .thenRequest(2)
    .expectNext(1, 2)
    .thenRequest(3)
    .expectNext(3, 4, 5)
    .verifyComplete();
~~~

This test illustrates `request(n)` in Reactor; it **does not prove** MongoDB fetches only two documents from the server.

### 28.1. Peak Concurrency in `flatMap`

~~~java
import java.time.Duration;
import java.util.concurrent.atomic.AtomicInteger;
import reactor.core.publisher.Flux;
import reactor.core.publisher.Mono;

AtomicInteger active = new AtomicInteger();
AtomicInteger peak = new AtomicInteger();

var result = Flux.range(0, 100)
    .flatMap(i -> Mono.defer(() -> {
        int now = active.incrementAndGet();
        peak.accumulateAndGet(now, Math::max);
        return Mono.delay(Duration.ofMillis(10))
            .thenReturn(i)
            .doFinally(sig -> active.decrementAndGet());
    }), 8)
    .collectList()
    .block(Duration.ofSeconds(10));

// In JUnit, prefer formal assertions.
assert result != null && result.size() == 100;
assert peak.get() <= 8;
~~~

This measures **inner `Publisher` subscriptions within one operator**, not backend TCP connections. With 20 HTTP requests each running <code>flatMap(concurrency=8)</code>, add a shared bulkhead to cap the total.

### 28.2. Testing Empty Pages That Still Have a Token

A fake `PageFetcher` returns:

~~~text
Page 1: items=[A,B], cursor=t2
Page 2: items=[],    cursor=t3
Page 3: items=[C],   cursor=null

Expected items: [A,B,C]
~~~

The pipeline must not stop at page 2. With `maxPages=2`, it must emit a work-budget error or return the continuation cursor rather than claiming the dataset ended. Also test repeating tokens, invalid tenants, altered query filters, and forged cursors.

### 28.3. Testing Cancellation

1. Subscriber requests one item and then cancels.
2. Assert no pages are fetched beyond allowed prefetch/in-flight policies.
3. Verify cursor/session cleanup and permit release.
4. For hot sources, verify bounded buffers and overflow policies.
5. Against real backends, inspect server cursors/requests rather than only Reactor signals.

### 28.4. Testing Timeouts and Retries

Simulate a read failing transiently twice before succeeding; assert max attempts, backoff, and total deadline. Simulate a write committing while its ACK is lost, then retrying with a stable `operationId`; assert the logical effect happens only once. Do not test error mapping while ignoring unknown outcomes.

### 28.5. Integration Tests Against Real Drivers

A fake source does not prove paging in MongoDB/Cassandra/Neo4j/DynamoDB. Use matching test backends to verify query limits, page continuation, cancellation, sort stability, index/partition keys, and resource cleanup. Local emulators do not fully reproduce network latency, failovers, throttling, or replication lag; benchmark performance and saturation in appropriate staging environments.

### 28.6. Soak Tests and Slow Consumers

A few-hundred-millisecond test misses leaks. Run long-lived streams with slow clients, mid-page cancellations, errors/retries, skewed item sizes, and hot tenants. Watch heap, GC, direct buffers, open cursors, pending commands, queue depths, and semaphore permits. Once all subscriptions end, resources must return to baseline.

## 29. Anti-Patterns and Fixes

| Anti-pattern | Consequence | Replacement |
|---|---|---|
| Return `Flux` and trust DB obeys backpressure | Driver still fetches/buffers large chunks | Measure remote fetches and paging |
| `request(1)` means one network record | Backend fetches a whole page | Distinguish item demand from page I/O |
| `limitRate(64)` as DB `pageSize` | Tuning wrong layer | Use SDK fetch size |
| `flatMap` without explicit concurrency | Excessive queries | Explicit cap + global bulkhead |
| `flatMapSequential` has no buffering | Reordering backlog | Cap concurrency/prefetch |
| `concatMap` everywhere | Low throughput when order is unneeded | Pick per contract |
| Unbounded `onBackpressureBuffer()` | OOM | Bounded queue/durable upstream |
| `onBackpressureDrop()` for payment events | Lost transactions | Lossless broker/ACK |
| `collectList()` on `findAll()` | Accumulates entire dataset in heap | Query limits/streaming |
| `block()` on Netty event loop | Stalls event loop | Reactive composition/bounded offload |
| `Semaphore.acquire()` on event loop | Blocks threads | Non-blocking admission |
| Raising concurrency during backend throttling | Retry storm | Reduce load, fix hot keys/queries |
| Page size as total result limit | Reads/returns too much | Server limit and API budget |
| `SCAN COUNT` as exact page length | Broken pagination | Cursor semantics |
| Stopping on empty page | Skips subsequent pages | Continuation token |
| DynamoDB `Limit` as post-filter count | Truncated results | Page budget/proper index queries |
| Deep MongoDB `skip` | Degrades with offset | Seek pagination |
| Neo4j fetch size instead of Cypher `LIMIT` | Huge traversal | `LIMIT` at right stage/index |
| Unpartitioned Cassandra query | Hot/scan reads | Model by access pattern |
| Unscoped cursor tokens | Cross-tenant leak | Sign/bind to query scope |
| Treating timeout as write rollback | Duplicate effects | Stable keys/idempotency |
| Infinite `retry()` | Duplicates/livelock | Classified bounded retries |
| New driver client per request | Connection churn | Singleton lifecycle |
| Reactor cancel means server stopped immediately | Underestimates in-flight work | Cleanup + server metrics |
| Per-pod bulkhead ignoring replica count | Aggregate overload on backend | Cluster capacity planning |
| Global quota without per-tenant caps | Hot tenant causes starvation | Fair quotas |
| Item-count buffer cap without byte limits | OOM on large documents | Size histograms/byte caps |
| Measuring throughput alone | Misses p99/GC/correctness | Multi-dimensional SLOs |

### 29.1. Three Mandatory Review Questions

1. **If downstream stops reading for 30 seconds:** where does data reside, can heap grow without bound, and can the producer pause?
2. **If 1,000 requests arrive simultaneously:** how many DB calls are in flight, which backends/tenants get priority, and how does rejection behave when full?
3. **If a write commits yet the response is lost:** will retries corrupt state or create duplicate effects?

A solid answer provides query/page limits, resource scopes, metrics, and test evidence—not merely Reactor operator names.

## 30. Case Study: Order History with Slow HTTP Clients

**Context:** Order Service uses authoritative MongoDB, a Cassandra activity timeline, Redis cache, and Neo4j for graph recommendations. API <code>/customers/{id}/activities</code> reads Cassandra and returns up to the 100 latest activities; some mobile clients read very slowly.

Initial version:

~~~java
Flux<Activity> unsafe = Flux.fromIterable(customerIds)
    .flatMap(id -> activityRepository.findAllByCustomer(id))
    .onBackpressureBuffer()
    .take(100);
~~~

Problems:

- A single request can open multiple partition queries.
- <code>flatMap</code> has no explicit concurrency cap.
- Unbounded buffer when downstream slows down.
- <code>take(100)</code> does not automatically revoke already-launched remote work.
- No per-tenant quotas or timeout/retry budgets.
- Results can reorder as inner queries finish at varying speeds.
- No stable HTTP cursor for pagination.

### 30.1. Redesigning from the Access Pattern

If the endpoint asks for **one Customer**, do not query arbitrary customer ID lists. Use a Cassandra partition key on <code>(tenantId,customerId,timeBucket)</code> or matching model, clustering newest-first, with explicit page sizes and bounded cursors.

~~~text
maxResponseItems = 100
driverPageSize = 50
maxPages = 4
perRequestInFlight = 1
perTenantInFlight = 4
perPodBackendInFlight = 24
admissionWait = 50 ms
totalRequestDeadline = 2 seconds
~~~

Numbers above are for exercise design. When history spans multiple time buckets, walk buckets chronologically with bounded fan-out instead of firing hundreds of queries across every month simultaneously and sorting in Java.

### 30.2. Illustrative Memory Budget

One JVM holding at most C=24 active queries, page size P=100, decoded row size B=4 KiB, and K=2 concurrent pages:

~~~text
M_pages ≈ 24 × 100 × 4 KiB × 2
        = 19,200 KiB
        = 18.75 MiB
~~~

That covers estimated page memory, excluding HTTP buffers, object mapping, and caches. Across 12 pods, 24 subscriptions per pod generates far greater capacity demand than one pod; never equate that directly to exact TCP connections, yet monitor active database commands.

### 30.3. Canceling Mid-Way Through Page Two

~~~mermaid
sequenceDiagram
    participant H as HTTP Client
    participant J as Java Service
    participant D as Driver
    participant C as Cassandra
    H->>J: GET /activities
    J->>D: fetch page 1
    D->>C: query
    C-->>D: 50 records
    D-->>J: page 1
    J-->>H: stream 50 records
    J->>D: fetch page 2
    H-xJ: disconnect
    J->>D: cancel/cleanup
    Note over D,C: In-flight request may still exist
    J->>J: release resources + metrics
~~~

Do not dispatch page 3 once demand is canceled and the driver has no mandatory work left; release sessions/permits and monitor server-side in-flight queries. Never promise page 2 definitely did not complete.

### 30.4. Hot Tenants and Fairness

If `tenant-a` sends 90% of traffic, a 24-slot global bulkhead can saturate. Per-tenant cap=4, bounded waits, and early rejection prevent starving other tenants. Still, cap=4 does not split a hot Cassandra partition into multiple physical partitions; revisit key/bucketing if that is the bottleneck.

### 30.5. When to Move the Query to Another Read Model

An endpoint filtering across many tenants/customers/time ranges with complex predicates likely does not fit Cassandra timeline partitions. Consider an appropriate search/analytics projection with a clear consistency contract instead of running thousands of Cassandra queries and merging in Java.

### 30.6. SLO Acceptance Targets

| Illustrative Target | Evidence |
|---|---|
| At most 100 items/response | Response count |
| At most 4 queries/tenant | Peak tenant in-flight |
| At most 24 active subscriptions/pod | Bulkhead metrics |
| Queue wait under 50 ms | Admission p95/p99 |
| 2s deadline | Whole-request duration |
| No skipped/duplicated items on resume | Cursor integration test |
| Cancellation leaks no cursors | Resource cleanup test |
| No Cassandra retry storms | Throttle/retry metrics |
| Works properly when events arrive late | Canonical data reconciliation |

Thresholds are design exercises, not generic production presets for all workloads.

## 31. Lab: Designing Bounded Reactive NoSQL Access

**Context:** A Java WebFlux service reads an activity timeline from Cassandra and occasionally enriches with MongoDB Order details. MongoDB is the authoritative order store; Cassandra is the timeline projection. The service must survive slow consumers and high concurrent requests.

### Part A — Define the API, Query, and Consistency Contract

Two endpoints:

~~~text
GET /activities?customerId=cust-01&pageSize=50&cursor=...
GET /orders/ord-101
~~~

Requirements:

1. Extract `tenantId` from the authenticated context; never trust a client-supplied query parameter.
2. Validate <code>customerId</code> and <code>orderId</code> per business rules.
3. Ensure timeline queries use proper partition/clustering keys and stable sort; if spanning time buckets, enforce max buckets/work budget.
4. Return paged responses with opaque `nextCursor` or streaming with explicit continuation semantics; **never** return a cursor for a partially processed page.
5. Document eventual consistency of the Cassandra projection relative to authoritative MongoDB.
6. Restrict `pageSize` to `1..100` and bound total bytes/request.
7. Never use Cassandra <code>ALLOW FILTERING</code> to patch an unindexed access pattern.

### Part B — Design `PageReader` and DTOs

~~~java
import java.util.List;
import reactor.core.publisher.Mono;

record ActivityDto(
        String activityId,
        java.time.Instant occurredAt,
        String type
) {}

record ActivityPage(
        List<ActivityDto> items,
        String nextCursor
) {}

record QueryScope(
        String tenantId,
        String customerId
) {}

interface ActivityPageReader {
    Mono<ActivityPage> readPage(
            QueryScope scope,
            String cursor,
            int pageSize);
}
~~~

When implementing:

- Cursor tokens carry/version query shape, tenant scope, sort keys, and expiry per contract.
- If a backend page is empty while a token remains, handle it properly (either continue reading within bounded work or return the token).
- When returning a list page in one HTTP response, bound list length by `pageSize`/bytes.
- If the projection mutates between requests, state clearly whether snapshot guarantees exist.
- Never let users freely specify database/table/index names.

### Part C — Reading with a Bulkhead and Deadline

An illustrative controller/service with injected dependencies:

~~~java
import java.time.Duration;
import reactor.core.publisher.Mono;

public Mono<ActivityPage> getActivities(
        QueryScope authorizedScope,
        String cursor,
        int pageSize) {

    if (pageSize < 1 || pageSize > 100) {
        return Mono.error(
            new IllegalArgumentException("pageSize 1..100"));
    }

    return dbBulkhead.guard(() ->
            activityReader.readPage(
                authorizedScope, cursor, pageSize))
        .timeout(Duration.ofSeconds(2));
}
~~~

Code assumes <code>dbBulkhead</code> and <code>activityReader</code> are injected and <code>authorizedScope</code> comes from the auth layer. For a single-page `Mono`, a 2-second timeout bounds waiting for this operation's signal/result; if an endpoint spans multiple pages/retries, enforce an outer **total deadline** across the workflow.

### Part D — Choose Operators by Requirement

Suppose the API enriches 100 activities from MongoDB:

~~~java
Flux<ActivityDto> enriched = Flux.fromIterable(activities)
    .flatMap(
        activity -> mongoBulkhead.guard(
            () -> enrichWithOrder(activity)),
        4,
        1
    );
~~~

Here <code>enrichWithOrder</code> is a service function returning <code>Mono&lt;ActivityDto&gt;</code>. Build variants:

1. <code>flatMap(...,4,1)</code>: allows out-of-order results.
2. <code>concatMap(...)</code>: preserves order, processes sequentially.
3. <code>flatMapSequential(...,4,1)</code>: preserves output order with concurrency and buffering.
4. Do not enrich 100 activities if the UI needs only 20; apply the limit before this stage.
5. If MongoDB throttles, cap concurrency/retries and consider batched ID lookups instead of N+1 queries.

Compare p95, total latency, order correctness, pending MongoDB requests, and memory across the three approaches.

### Part E — Pagination and Resource Lifecycle

Use the fake `PageFetcher` from Section 15. Test:

~~~text
page1=[a,b], next=t2
page2=[],    next=t3
page3=[c],   next=null
~~~

Assert result <code>[a,b,c]</code>. Then:

- Set `maxPages=2`; must produce an explicit error/cursor.
- Simulate `t2` repeating infinitely; page budget must halt it.
- Swap `tenantId` after cursor creation; server must reject.
- Cancel subscription after the first item; resources/permits are released.
- Simulate failure after page 2; decide whether to retry the full query, resume, or return partial.
- For records exceeding byte budget, fail/reject per contract rather than retaining unboundedly.

### Part F — Impact of Page Size and Concurrency

Build three scenarios:

| Scenario | Page size | `flatMap` concurrency | Expected Observation |
|---|---:|---:|---|
| S1 | 10 | 2 | Low memory, many round trips |
| S2 | 100 | 8 | Higher throughput if backend supports it |
| S3 | 500 | 32 | May raise heap/GC/p99/throttling |

Never assume S3 is fastest. Measure:

- p50/p95/p99 HTTP latency.
- Pages/s, DB calls/s, and peak in-flight DB calls.
- Mean/max decoded bytes per page.
- Heap occupancy, GC pauses, and direct buffer memory.
- Backend throttling, queue waits, rejection counts.
- Data correctness: exact item IDs/order, no skips/duplicates.
- Impact of slow clients and HTTP cancellations.

Test 1 pod then 12 pods; assess total load multiplied by replica count.

### Part G — Fault Injection

1. MongoDB read suffers a temporary timeout.
2. Cassandra page 2 query fails.
3. Client cancels after page 1.
4. Backend still processes a remote request after cancel.
5. One tenant sends 90% of traffic.
6. Bulkhead fills right as another request arrives.
7. SDK and Reactor retries are both enabled.
8. Write operation commits yet its response is lost.
9. A Redis Pub/Sub producer outpaces downstream by 100x.
10. An outbox projector lags for 30 minutes and then recovers.

For each scenario, state API status, retry behavior, resource cleanup, data consistency, and alerting metrics.

### Part H — Acceptance Report

| Criterion | Evidence |
|---|---|
| Reactive contract | `request(n)`/cancel tests |
| Page correctness | Empty pages continue while token exists |
| Query limits | No unbounded queries |
| Connection lifecycle | No leaked cursors/sessions |
| Concurrency | Peak inner and global backend caps |
| Tenant fairness | One hot tenant does not cause starvation |
| Memory | Bounded decoded bytes/queues |
| Error handling | Transient vs permanent |
| Retry correctness | Stable operation ID, no double effects |
| Deadline | Retries never exceed total budget |
| Cross-store | Authoritative MongoDB / eventual Cassandra view |
| Slow consumer | No unbounded heap growth |
| Observability | Pages, bytes, pending DB ops, rejects/lag |
| Production readiness | Staging load tests and rollback plan |

**Acceptance bar:** the system opens no more DB operations than allowed within scope, holds no unbounded buffers for slow clients, handles paging/cursors properly on empty pages, releases resources on terminal/cancel, handles timeouts/retries safely, and proves bounds via tests and metrics.

## 32. Self-Assessment Questions

1. What does backpressure in Reactive Streams control?
2. How do <code>Publisher</code>, <code>Subscriber</code>, and <code>Subscription</code> differ?
3. Does <code>request(n)</code> apply to items or database network requests?
4. Why does <code>request(1)</code> not prove the backend fetched only one row?
5. Does `cancel` guarantee a remote write did not commit?
6. Do `Mono`/`Flux` prove I/O is non-blocking?
7. Why is <code>Mono.fromCallable(blockingCall)</code> still blocking?
8. When should <code>Schedulers.boundedElastic()</code> be used and what limits are needed?
9. When can a cold `Publisher` cause repeated side effects?
10. What happens when a hot `Publisher` outpaces its consumer?
11. Does <code>limitRate(64)</code> mean 64 requests/second?
12. How does page size differ from total result limit?
13. Why can an overly large page size increase memory/p99?
14. Why can an overly small page size reduce throughput?
15. What do variables C, P, B, and K represent in page memory estimation?
16. How does concurrency limit differ from rate limit?
17. What does Little's Law help estimate about in-flight requests?
18. Why do 8 concurrent queries not guarantee 8 TCP connections?
19. Can <code>flatMap</code> change item ordering?
20. What are the ordering and concurrency traits of <code>concatMap</code>?
21. Why can <code>flatMapSequential</code> buffer items?
22. Does Reactor prefetch automatically change MongoDB `batchSize`?
23. With 20 HTTP requests each using `flatMap` concurrency 8, why is a global cap needed?
24. When can <code>onBackpressureLatest</code> be used without breaking business logic?
25. Why is <code>onBackpressureDrop</code> unsuitable for payment/audit events?
26. What risk does <code>collectList</code> on `findAll` carry?
27. When should non-blocking `Semaphore.tryAcquire` replace blocking `acquire`?
28. Does releasing a permit on cancel guarantee the DB request stopped?
29. How does MongoDB `batchSize` differ from `limit`?
30. Why is deep MongoDB `skip` often unsuitable for pagination?
31. Does Redis `SCAN COUNT` promise an exact number of returned keys?
32. What does an empty Redis `SCAN` page with a non-zero cursor mean?
33. How does Redis Pub/Sub differ from Redis Streams regarding durable replay?
34. Does Cassandra `AsyncResultSet.currentPage` return the entire query?
35. Is Cassandra paging state a business ID?
36. Can Neo4j fetch size replace Cypher `LIMIT`?
37. Why can graph traversal still be huge even when the client asks for few records?
38. Is DynamoDB `Query Limit` the item count after `FilterExpression`?
39. How must `LastEvaluatedKey` be used and protected?
40. Why can an HTTP cursor pointing mid-page skip items?
41. Does an empty page always mean no more data exists?
42. How can Reactor stream timeout differ from a total deadline?
43. How can retrying a read after a partial stream duplicate items?
44. Why do write timeouts produce unknown outcomes?
45. How do backoff/jitter help during backend throttling?
46. Why can 32 permits per pod become too high when scaling to 20 pods?
47. Which metrics separate application subscriptions from remote DB calls?
48. Do `StepVerifier` tests prove backend network paging?
49. When must requests be rejected with 429/503 instead of queueing infinitely?
50. Beyond high throughput, what evidence shows a reactive access layer is **safe under load**?

**Conclusion:** In asynchronous NoSQL access, **backpressure** regulates signals between `Publisher` and `Subscriber`, **page size** regulates fetch granularity, and **concurrency limits** guard active operations in flight. These three mechanisms are related yet non-interchangeable. A truly resilient Java pipeline also requires access-pattern-matched queries/indexes, bounded buffers and byte caps, global/per-tenant admission, request deadlines, cancellation cleanup, scoped pagination cursors, budgeted retries, and idempotency. MongoDB, Redis, Cassandra, Neo4j, DynamoDB, and analytics stores differ in fetch/paging semantics; never assume Reactor operators erase server costs. Only through tests with slow consumers, cancellations, concurrency, retries, and metrics for memory/p95/p99/correctness does a system have evidence that it behaves properly under load pressure.
