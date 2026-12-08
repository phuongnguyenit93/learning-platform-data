# Memory Retained by cache, replay, collect, and groupBy

A reactive pipeline can process data signal by signal, yet that does not mean every pipeline uses little memory. Certain operators actively retain elements to replay to later subscribers, wait for source completion before producing an aggregate result, or maintain multiple separate groups and queues. If element counts, lifetimes, or key counts are unbounded, retained memory can grow continuously.

In Reactor, cache and replay store signals so late subscribers can receive past data. Collect operators accumulate elements into a result structure such as a List or Map. groupBy creates an inner publisher per key and must manage active groups along with waiting elements in each group. These operators are valuable when application semantics require them, though each introduces a distinct retention model.

This lesson helps estimate memory retained by these operators, choose count- or time-based bounds, avoid unbounded accumulation, and test retention behavior. The focus is performance and data lifecycle inside Reactor pipelines.

## 1. Reactive does not mean zero data retention

Reactive Streams regulates element flow using demand. A subscriber requests a number of elements; a publisher must not emit beyond the requested amount. This coordinates pace between upstream and downstream.

Backpressure does not automatically erase data an operator has chosen to retain. An operator may:

- Keep elements in a cache for replay.
- Hold elements in a buffer until downstream signals demand.
- Accumulate all elements to build a List or Map.
- Maintain a queue for each group created by groupBy.
- Prefetch an amount of data to sustain throughput.

Therefore, distinguish two questions:

1. How many elements is downstream currently requesting?
2. How many elements or objects are intermediate operators retaining in memory?

A subscriber might request only one element while an earlier operator already holds hundreds. Conversely, a publisher may emit rapidly while downstream processes immediately without accumulating, keeping memory flat.

## 2. Estimating memory cost

Memory cost cannot be estimated accurately from element count alone. Each element may be a small object or a large object graph containing strings, lists, byte arrays, and references to many other objects. Queues and data structures also carry overhead.

A simple estimation model:

    memory ≈ retainedElements × averageRetainedSize
              + queueAndIndexOverhead
              + activeGroupAndSubscriptionOverhead

For example, if a cache holds 100,000 objects and each object plus its object graph occupies 2 KiB on average, raw data alone reaches roughly 200 MiB, excluding queues, references, object headers, metadata, and copies created by codecs.

This is only an estimate. Actual size should be measured using heap dumps, Java Flight Recorder, or a profiler. A cap on element count is not an absolute byte cap: 1,000 objects carrying 1 KiB payloads differ greatly from 1,000 objects carrying 1 MiB payloads.

When designing, bound at least one of these dimensions:

- Number of retained elements.
- Retention duration.
- Payload size.
- Number of active groups or keys.
- Number of concurrent subscriptions and tasks.

For large payloads or highly variable sizes, combining multiple bounds is often necessary.

## 3. cache retains signals for replay

Flux.cache turns a publisher into a hot source that stores signals. Upstream is subscribed to when the first subscriber registers; received signals are stored and replayed to subsequent subscribers per the cache policy.

Example:

    Flux<Event> cachedEvents =
        eventRepository.streamRecentEvents()
            .cache();

The first subscriber triggers the source. Later subscribers can receive cached events, including terminal signals stored by the cache.

An important caveat is that cache is not a short-lived buffer by default. With unbounded-history Flux.cache(), every emitted element can remain retained for as long as the cache stays referenced. If the source is an infinite stream, memory grows with the total number of emitted elements.

Unsuitable example for a long-running stream:

    Flux<Metric> allMetrics =
        metricSource.liveMetrics()
            .cache();

If metricSource emits continuously, an unbounded cache retains an ever-growing history. A new subscriber may also have to process a huge backlog of history before seeing fresh data.

### 3.1. Bounding history by element count

If you only need to replay a recent slice of elements, use a history-bounded cache:

    Flux<Event> recentEvents =
        eventRepository.streamEvents()
            .cache(500);

The cache retains at most the 500 most recent elements for later subscribers. This bound fits cases where the application only needs a short history window.

Count-based bounds stop growth by item count, but do not impose an exact byte bound. If each Event carries a huge payload, 500 items can still consume substantial memory.

### 3.2. Bounding history by time

You can set a TTL for cached signals:

    Flux<Event> recentEvents =
        eventRepository.streamEvents()
            .cache(Duration.ofMinutes(2));

Signals are retained according to the cache's time policy. TTL helps when late subscribers only need recent history.

TTL does not equal a count limit. If a source emits one million events within two minutes, a time-bounded cache can still hold a massive volume of data inside that TTL window.

TTL determines when signals are no longer valid for replay per cache semantics. It does not guarantee heap drops at the exact expiration instant: releasing references and reclaiming memory still depend on operator cleanup mechanics and the garbage collector.

### 3.3. Combining count and time bounds

When you need to cap both history length and retention duration, use the cache overload accepting both history and TTL:

    Flux<Event> recentEvents =
        eventRepository.streamEvents()
            .cache(500, Duration.ofMinutes(2));

In this example, the cache holds at most the 500 most recent elements and applies a two-minute TTL. The two limits complement each other:

- History cap limits the number of retained elements.
- TTL limits how long old elements remain eligible for replay.

Check which overloads exist in your project's reactor-core version. Available overloads and timer options can vary across versions.

## 4. Caching values, empty completions, and errors alike

Mono.cache also stores terminal results so subsequent subscribers avoid re-invoking the source:

    Mono<Product> cachedProduct =
        productClient.findById(productId)
            .cache();

A Mono can terminate with a value, empty completion, or error. Mono's cache retains the corresponding terminal signal; consequently, errors can also be replayed to later subscribers. If an error is transient, caching errors indefinitely can keep serving errors to future requests even after the external service recovers.

Consider TTL or distinct policies for values, empty completions, and errors if supported by your Reactor version. Avoid caching transient errors as long as successful data if business semantics do not permit it.

Another subtlety is that cache is tied to the publisher instance. If each method invocation creates a new Mono and caches on that instance, independent calls create separate caches:

    Mono<Product> find(String id) {
        return productClient.findById(id).cache();
    }

This snippet does not create a global per-id cache. Sharing results across requests requires a keyed store with explicit size bounds, TTL, and invalidation policies. Never use an unbounded Map in a singleton service as a substitute for a proper cache.

## 5. Lifecycle and cancellation of cache

Cache alters source semantics. A typical cold publisher performs separate work per subscription. Once cache is added, upstream is shared and signals are retained for replay.

This brings several consequences:

- The first subscriber can trigger the upstream connection.
- Later subscribers can receive previously emitted data.
- Cancelling one subscriber does not clear the cache.
- The cache may keep the source and history alive per operator semantics.
- Errors and completions can be retained for replay.

Do not use cache as a lifecycle manager for a streaming connection if the application needs upstream stopped when no subscribers remain. When you need a shared connection active while subscribers exist and disconnected when subscribers leave, consider publish().refCount() or share() with suitable semantics.

share() does not replay history to late subscribers as cache does. It shares live signals among currently connected subscribers. Choose according to requirements:

| Requirement | Suggested operator |
|---|---|
| Store and replay recent history | cache(history) or replay(history) |
| Share live signals without history | share() |
| Connect when enough subscribers arrive and disconnect below threshold | publish().refCount(n) |
| Manually control connection timing | publish() or replay() then call connect() |

## 6. replay and ConnectableFlux buffers

replay produces a ConnectableFlux capable of buffering signals for late subscribers. Unlike cache, ConnectableFlux lets you control when upstream connects via connect, autoConnect, or refCount.

Example:

    ConnectableFlux<Event> replayed =
        eventSource.events()
            .replay(100);

    replayed.connect();

replay(100) keeps a history of at most 100 elements for late subscribers. Calling connect() initiates the source connection. Subscribers can register before or after connect depending on desired semantics.

To auto-connect once the first subscriber arrives:

    Flux<Event> sharedRecent =
        eventSource.events()
            .replay(100)
            .autoConnect(1);

autoConnect(1) connects upstream when at least one subscriber arrives. The connection does not automatically disconnect when the last subscriber leaves; to manage subscriber counts and disconnection, use refCount or manage the Disposable returned by connect.

### 6.1. Count-bounded replay

replay(history) caps retained history items. This is a good choice when only a fixed-count window is needed, such as the last 100 events for a new subscriber to synchronize state.

### 6.2. Unbounded replay

replay() without a history bound can retain all signals for replay. For infinite streams, this poses the same heap growth risk as unbounded cache.

### 6.3. Time-bounded replay

Some replay overloads allow bounding history by TTL. Combine a history cap with TTL if burst rates can spike sharply over short periods. Verify exact overloads in your project's Reactor version.

## 7. How do cache and replay differ?

Both operators can store history and replay signals, yet their connection control models differ:

| Characteristic | cache | replay |
|---|---|---|
| Return type | Cached Flux or Mono | ConnectableFlux |
| Upstream start | When the first subscriber registers | When connect, autoConnect, or refCount is triggered |
| Retains history | Yes | Yes |
| Connection control | Less direct | Explicitly controllable |
| Subscriber management | Cache serves late subscribers | Combined with connect/refCount/autoConnect |
| Best suited for | Simple per-instance signal caching | Multicasting needing connection control and replay |

Do not pick cache just to share a publisher. If you only need to multicast live data to active subscribers, share may fit better without holding long-term history.

## 8. collect accumulates data until the source terminates

Collect operators fold multiple signals into one aggregate result. They generally must retain data in memory until upstream completes.

Example with collectList:

    Mono<List<Order>> allOrders =
        orderRepository.findAll()
            .collectList();

collectList holds every emitted Order and emits the List only when the source completes. Memory grows linearly with record count.

For finite, bounded sources, collectList can be fine. For huge tables or infinite streams, it can cause heap pressure or never emit a result.

Risky example:

    Mono<List<Metric>> allMetrics =
        metricSource.liveMetrics()
            .collectList();

If the source never completes, this Mono never emits the list. While waiting, it keeps accumulating elements.

### 8.1. collectMap

collectMap retains one value per key:

    Mono<Map<String, DeviceStatus>> statusByDevice =
        statusEvents.collectMap(DeviceStatus::deviceId);

Memory grows with the number of unique keys. If keys have high or continuously growing cardinality, the Map can grow without bound. When multiple elements share the same key, later values replace earlier ones per collectMap semantics.

### 8.2. collectMultimap

collectMultimap keeps a collection of values per key:

    Mono<Map<String, Collection<Event>>> eventsByTenant =
        events.collectMultimap(Event::tenantId);

Unlike collectMap, this operator retains multiple elements per key. All elements remain in memory, so cost scales with total event count rather than just tenant count.

### 8.3. collectSortedList

collectSortedList must retain elements before sorting:

    Mono<List<Order>> sortedOrders =
        orders.collectSortedList(
            Comparator.comparing(Order::createdAt)
        );

Memory cost is O(n) in element count, alongside typical O(n log n) sorting CPU cost. Never use it on unbounded streams. To sort large datasets, let the database sort via indexes and read in pages, or use a resource-bounded external sort/job.

### 8.4. reduce does not always use constant memory

reduce maintains an accumulator:

    Mono<Long> total =
        orderAmounts.reduce(0L, Long::sum);

Here the accumulator is a Long, so memory stays nearly constant with element count. However, if the accumulator is a List or Map and each step appends data, it still grows with input size:

    Mono<List<Event>> accumulated =
        events.reduceWith(
            ArrayList::new,
            (list, event) -> {
                list.add(event);
                return list;
            }
        );

This code fundamentally accumulates all data just like collectList. reduceWith accepts a supplier so each subscription gets a fresh accumulator; passing a pre-created mutable object as seed across subscriptions risks shared state across subscribes. Never judge cost by operator name alone; check whether the accumulator grows with element count.

## 9. Keeping collect within bounds

If you need to aggregate a finite subset, bound the source before collecting:

    Mono<List<Event>> firstThousand =
        eventSource.events()
            .take(1_000)
            .collectList();

take(1_000) caps total elements entering collectList. The list holds at most 1,000 items, though byte size still depends on each Event's payload.

For batch aggregation, use a finitely sized buffer:

    Flux<BatchResult> batches =
        eventSource.events()
            .buffer(500)
            .concatMap(batch ->
                batchProcessor.process(batch)
            );

Each batch holds up to 500 elements. concatMap processes each batch sequentially, running only one inner publisher at a time. Nevertheless, concatMap can still prefetch upcoming batches into its queue. To limit prefetch to one batch, use the prefetch-parameterized overload:

    Flux<BatchResult> batches =
        eventSource.events()
            .buffer(500)
            .concatMap(
                batch -> batchProcessor.process(batch),
                1
            );

If using flatMap, multiple batches may be processed and exist in memory simultaneously; bound concurrency and prefetch and calculate total waiting items.

For infinite streams, bufferTimeout can close batches on count or elapsed time:

    Flux<BatchResult> batches =
        eventSource.events()
            .bufferTimeout(
                500,
                Duration.ofSeconds(2)
            )
            .filter(batch -> !batch.isEmpty())
            .concatMap(batchProcessor::process, 1);

Batches are bounded by count and duration, yet downstream must still keep up or enforce an overload policy. Time-based buffers may emit small batches when the source slows down.

## 10. groupBy creates separate groups and queues

groupBy routes elements into GroupedFlux streams by key:

    Flux<GroupedFlux<String, Event>> groups =
        eventSource.events()
            .groupBy(Event::tenantId);

Each GroupedFlux represents one key. When a new key appears, its corresponding group is emitted downstream. Elements sharing the same key are routed into the same group.

Example counting events per tenant:

    record TenantCount(String tenantId, long count) {}

    Flux<TenantCount> counts =
        eventSource.events()
            .groupBy(Event::tenantId)
            .flatMap(group ->
                group.count()
                    .map(count ->
                        new TenantCount(group.key(), count)
                    ),
                16
            );

flatMap subscribes to each group and counts its items. This works when concurrent tenant count is bounded and every group is consumed.

group.count() emits only when the group completes. On an infinite event source, groups typically stay open so count will not emit until the source ends. For continuous streams, use time/batch windows or incremental accumulators if periodic outputs are required.

### 10.1. Memory footprint of groupBy

groupBy must manage:

- Metadata for each key and GroupedFlux.
- Queues holding elements awaiting each group's consumer.
- Subscriptions and terminal states for each group.
- Groups actively being processed downstream.

If a source produces millions of distinct keys, group count can explode. If downstream consumes slowly or fails to subscribe to a group, elements accumulate in queues and upstream can face backpressure.

groupBy does not cache entire history the way cache does, yet active queues and groups still hold references to data. Consequently, key cardinality and group consumption pace are critical memory variables.

### 10.2. Every group must be consumed

Each emitted GroupedFlux must be subscribed to and consumed. Groups are unicast: they are not designed for multiple independent subscribers reading one group. If a group is left undrained, its queue can retain elements and stall upstream via backpressure.

Avoid creating groups and ignoring some without an explicit policy. If only certain keys are needed, filter by key beforehand or use another partitioning strategy instead of opening thousands of unconsumed groups.

### 10.3. flatMap concurrency must match group count

Combining groupBy with flatMap hides an important trap. flatMap caps how many inner publishers are subscribed concurrently. If the number of active groups needing consumption exceeds concurrency and unsubscribed groups continue receiving elements, the source may fail to make progress toward completion.

For example, flatMap with concurrency 4 subscribes to at most four groups at once. If the source emits more groups and the remaining groups must be drained for upstream to advance, the pipeline can deadlock/stall.

With groupBy, ensure:

- Key cardinality has a reasonable bound.
- Every group is consumed.
- Concurrency is sufficient to drain active groups by design.
- Prefetch and queues fit inside the memory budget.

Raising concurrency can process more groups simultaneously while raising memory usage. If cardinality is huge or unpredictable, groupBy may be the wrong operator.

## 11. When should groupBy be avoided?

Do not use groupBy solely to group records on a field with millions of distinct values. Alternatives include:

- Using a database GROUP BY query if aggregation can run in the database.
- Using window or buffer to process bounded batches.
- Using a partition key with bounded cardinality.
- Using a size-bounded Map accumulator with eviction if only aggregate state is needed.
- Sending data to a key-partitioned broker when long-lived per-partition processing is needed.

For instance, if you only need event counts per tenant and tenant cardinality is very high, aggregate in the database:

    SELECT tenant_id, COUNT(*)
    FROM event_log
    WHERE created_at >= :since
    GROUP BY tenant_id;

Databases can leverage hash or sort aggregation; they still consume resources, yet benefit from execution engines, indexes, and workload limits. Compare real costs rather than assuming in-application aggregation is always lighter.

## 12. Interaction among cache, collect, and groupBy

Memory risk escalates sharply when chaining multiple data-retaining operators:

    Flux<List<Event>> result =
        source
            .cache()
            .groupBy(Event::tenantId)
            .flatMap(group ->
                group.collectList()
            );

This illustrative pipeline stacks multiple retention layers:

1. cache retains the entire signal history.
2. groupBy creates per-key groups and queues.
3. collectList retains every element of each group until the group completes.

If the source is infinite, unbounded cache keeps growing. Groups may stay open until upstream ends, so collectList inside each group may never emit for a long time. This combination is especially hazardous on continuous streams.

Ask for every operator:

- What data is being retained?
- Until when is it retained?
- Is there a count, time, or byte limit?
- What happens when a subscriber cancels?
- Does the operator hold the source or connections open?
- Can batching or aggregation happen earlier?

Never add cache before groupBy "just in case a subscriber arrives late" without a clear replay requirement. Never collect an entire group if you only need counts or sums; use a small accumulator instead.

## 13. Explicitly bounded alternatives

| Requirement | Operator/approach | Retained memory |
|---|---|---|
| Replay only the last 100 items | cache(100) or replay(100) | At most 100 history items plus overhead |
| Retain history for only two minutes | cache(Duration) or TTL-bounded replay | Depends on emission rate during TTL |
| Bound both count and time | cache(history, ttl) | Bounded along both dimensions |
| Collect a finite page | take(n).collectList() | At most n items |
| Batch processing | buffer(n).concatMap(..., 1) | Active batch plus at most one prefetched batch |
| Count elements | count or reduce with Long | Fixed-size accumulator |
| Sum values | reduce with numeric or small summary type | Fixed-size accumulator |
| Group by low-cardinality key | groupBy consuming every group | Group metadata and waiting queues |
| Group by very high cardinality | Database aggregation or partitioned processing | Distributed across managed resources |

An operator without explicit numeric bounds is not automatically wrong. It can fit a finite dataset already bounded by query or business logic. What matters is proving that bound at the source and preserving it as data scales.

## 14. Streaming reads and writes instead of retaining history

When downstream only needs to process each element once, keep the pipeline streaming:

    Mono<Void> persistAll =
        eventRepository.streamPending()
            .concatMap(event ->
                archiveRepository.save(toArchiveRecord(event))
            )
            .then();

concatMap processes each event sequentially within this subscription. The pipeline never materializes a List holding all events.

If parallel processing is allowed, set bounded concurrency:

    Mono<Void> persistConcurrently =
        eventRepository.streamPending()
            .flatMap(
                event -> archiveRepository.save(
                    toArchiveRecord(event)
                ),
                8
            )
            .then();

At most eight inner operations are subscribed concurrently per flatMap configuration. Include prefetched data, waiting requests, and per-event payload size when estimating memory.

If archive persistence is an order-sensitive side effect, use concatMap or storage-level sequencing. Never switch to flatMap merely for speed when ordering is a business invariant.

## 15. Testing retention semantics

Tests should verify replayed elements, history bounds, terminal behavior, and proper group consumption. You can use TestPublisher and StepVerifier.

Example verifying cache retains only the last two elements:

    TestPublisher<Integer> source =
        TestPublisher.create();

    Flux<Integer> cached =
        source.flux().cache(2);

    StepVerifier.create(cached)
        .then(() -> source.next(1, 2, 3))
        .then(source::complete)
        .expectNext(1, 2, 3)
        .verifyComplete();

    StepVerifier.create(cached)
        .expectNext(2, 3)
        .verifyComplete();

The first subscriber receives all data as the source emits. The second subscriber receives only the last two cached elements. This test verifies the count-based history cap.

Example verifying collectList emits only after source completion:

    TestPublisher<Integer> source =
        TestPublisher.create();

    Mono<List<Integer>> collected =
        source.flux().collectList();

    StepVerifier.create(collected)
        .then(() -> source.next(4, 5))
        .then(source::complete)
        .expectNext(List.of(4, 5))
        .verifyComplete();

Example using groupBy with small key count and all groups consumed:

    record Event(String tenantId, int value) {}
    record GroupCount(String tenantId, long count) {}

    Flux<GroupCount> counts =
        Flux.just(
                new Event("A", 1),
                new Event("B", 2),
                new Event("A", 3)
            )
            .groupBy(Event::tenantId)
            .flatMap(group ->
                group.count()
                    .map(count ->
                        new GroupCount(group.key(), count)
                    ),
                2
            );

    StepVerifier.create(
            counts.collectMap(
                GroupCount::tenantId,
                GroupCount::count
            )
        )
        .expectNext(Map.of("A", 2L, "B", 1L))
        .verifyComplete();

flatMap can emit group results in completion order, so the test does not assume order A then B. Here only two finite groups exist; collectMap builds a tiny result to compare contents order-independently.

Unit tests do not prove heap stays below a byte budget. To evaluate memory, run controlled load with representative payloads, measure heap after warm-up, monitor GC, and inspect heap dumps if unexpected growth appears.

## 16. Observing memory and finding retention roots

When heap grows, identify which objects remain retained and the reference path from GC roots:

- Is a cache or replay buffer retaining long history?
- Is a Mono<List<T>> or collectList waiting on a source that never completes?
- Are collectMap or collectMultimap experiencing growing key cardinality?
- Is groupBy creating too many groups or leaving groups undrained?
- Are queues from publishOn, flatMap, onBackpressureBuffer, or schedulers filling up?
- Did a subscriber cancel while a shared cache or task still holds the source alive?
- Is a singleton, static field, or closure holding a publisher/cache longer than intended?

Tools like Java Flight Recorder, heap dumps, Eclipse MAT, or profilers reveal heap-dominating objects and retention paths. Metrics for group count, queue depth, subscriber count, and emission/consumption rates help spot trends before heap exhaustion.

Do not infer a memory leak from a single heap increase. The JVM may keep allocated heap after GC for reuse. Observe retained heap across GC cycles and check whether objects stay reachable from GC roots.

## 17. Common design mistakes

**Using unbounded cache() on an infinite stream.** History grows with total emitted signals. Choose a history cap, TTL, or skip caching if replay is unnecessary.

**Assuming TTL automatically bounds element count.** High emission rates can produce massive element counts within a TTL. Combine with a history cap when needed.

**Using cache to share across all requests.** Cache belongs to a publisher instance; use explicit keys, invalidation, and TTL for business-level result caching.

**Forgetting that errors are cached too.** Later subscribers can keep receiving stale errors. Choose TTL or a different policy when errors may be transient.

**Collecting an entire unbounded source.** collectList, collectMultimap, and collectSortedList retain data until termination. Bound the source or process in batches.

**Assuming reduce always uses O(1) memory.** Memory depends on the accumulator. A List accumulator still grows with element count.

**Using groupBy with unbounded cardinality.** Group counts and queues can grow sharply. Consider database aggregation or alternative partitioning.

**Failing to drain every GroupedFlux.** Unconsumed groups can retain queues and stall upstream.

**Setting flatMap concurrency lower than groups needing draining.** Unsubscribed groups can stall the pipeline. Size concurrency based on cardinality and memory budget.

**Stacking cache, groupBy, and collectList without totaling cost.** Each operator retains another layer of data; total retained heap can far exceed expectations.

**Confusing backpressure with a heap limit.** Backpressure throttles demand; accumulating operators can still retain data per their own policies.

## 18. Checklist before using data-retaining operators

Before adding cache, replay, collect, or groupBy, answer:

1. Do late subscribers genuinely need to receive past history?
2. At most how many elements and for how long will cache/replay retain data?
3. What are the average and maximum sizes of one element?
4. Will cache also retain errors or empty signals?
5. Who owns the publisher and how long does the cache live?
6. Could the source be infinite or burst at sharp rates?
7. Does collect receive a finite source with a known bound?
8. Does reduce's accumulator grow with element count?
9. What is groupBy's maximum key cardinality?
10. Is every group subscribed to and drained?
11. Do flatMap concurrency and prefetch match group count?
12. Can processing use batches, windows, or database aggregation instead?
13. Does cancellation properly release subscriptions and resources?
14. Have tests verified history caps, terminal signals, group consumption, and high-load behavior?

cache, replay, collect, and groupBy can all retain references to data after elements pass through an operator. Cache and replay hold history for later subscribers; collect retains accumulators until source completion; groupBy holds groups plus waiting elements awaiting consumption. To keep memory stable in Reactor pipelines, explicitly define data lifetimes and cardinality, enforce finite bounds, consume every group, and avoid gathering unbounded sources into a single heap structure.
