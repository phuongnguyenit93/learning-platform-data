# Many Groups, Unconsumed Groups, and the Risk of Backpressure Deadlock

`groupBy` is very useful when an event stream needs to be handled separately by key, such as grouping updates by customer, account, or device. However, each key creates a separate `GroupedFlux`. If the source has too many keys, if a group is not subscribed to, or if downstream only consumes some groups while other groups keep receiving data, internal queues can fill up and prevent the pipeline from making progress.

In the `REACTIVE_PROGRAMMING` module, learners practice asynchronous event streams, the Publisher–Subscriber contract, and Reactive Streams backpressure; while using `Mono`, `Flux`, operator composition, scheduler control, error handling, and pipeline testing in the Java ecosystem. This lesson explains the lifecycle of groups and windows, the relationship between demand on the outer stream and demand on each inner stream, and how to design to avoid deadlock/stalls when grouping.

## 1. `groupBy` creates an inner stream per key

`groupBy(keyMapper)` transforms a `Flux<T>` into a `Flux<GroupedFlux<K, T>>`. Each distinct observed key creates a group. Elements with the same key are routed into the same `GroupedFlux`.

```java
Flux<GroupedFlux<String, OrderEvent>> groups = orderEvents
    .groupBy(OrderEvent::customerId);
```

For example, the source emits the following events:

```text
customer=A: order-created
customer=B: payment-confirmed
customer=A: order-shipped
customer=C: order-created
customer=B: order-shipped
```

`groupBy` creates three groups: A, B, and C. Group A receives A's two events in source order; group B receives B's two events; group C receives one event. Each group can be handled by its own pipeline.

Each `GroupedFlux` is a single-subscriber (*unicast*) publisher: a group should be subscribed to only once. Do not share the same `GroupedFlux` across multiple independent consumers by calling `subscribe` multiple times. If multiple components need to observe the same group, replicate or share the data via an appropriate operator after a single consumer owns the group.

```java
Flux<ProcessedEvent> processed = orderEvents
    .groupBy(OrderEvent::customerId)
    .flatMap(group -> group.concatMap(event ->
        updateCustomer(group.key(), event)
    ));
```

Here `flatMap` subscribes to the created groups, while `concatMap` inside each group sequentially processes events belonging to the same customer. Different groups can be processed concurrently.

The key point to remember is that `groupBy` does not merely attach a key property to elements. It creates inner publishers with their own lifecycles and consumption requirements. Therefore, downstream must manage both the outer stream of groups and each inner group stream.

## 2. Two levels of demand must both be satisfied

After `groupBy`, there are two levels of consumption:

1. **The outer stream** emits new `GroupedFlux` instances. The outer subscriber must request and receive the groups.
2. **Each group stream** emits elements belonging to that key. Each group must be subscribed to and consumed to drain pending elements.

Dataflow diagram:

```text
                    Flux<Event>
                         |
                      groupBy
                         |
             Flux<GroupedFlux<Key, Event>>
                  /       |       \
                 /        |        \
              Group A  Group B   Group C
                |        |         |
             consume  consume   consume
                \        |         /
                 \       |        /
                 downstream processing
```

Subscribing only to the outer stream is not enough if emitted `GroupedFlux` instances are not consumed. An unsubscribed group can hold elements in its internal queue. When that queue or the prefetch buffer fills up, that group can prevent `groupBy` from continuing to pull data from upstream. When the source can no longer emit, other groups may also stop receiving elements even though their subscribers are waiting.

Hence, the fundamental rule is: **every created group must be consumed or handled by an intentional discarding policy**. Never create groups and leave inner publishers neglected.

## 3. Why can an unconsumed group stall the pipeline?

Reactive Streams uses demand to bound the number of emitted elements. `groupBy` needs to receive source elements, determine their keys, and route each element into the corresponding group's queue. If downstream does not consume a group, elements for that group still need temporary storage while waiting.

A sequence of events can unfold like this:

1. The source emits events belonging to A, B, and C.
2. `groupBy` creates the corresponding groups and emits them on the outer stream.
3. Downstream subscribes only to A and B; group C is not subscribed to.
4. The source keeps emitting many C events. These elements accumulate in C's queue.
5. Once buffer capacity or granted request capacity is exhausted, `groupBy` can no longer keep receiving data as needed.
6. The pipeline can stop making progress, even when A and B still have data to process.

This is a form of stall caused by backpressure and incomplete consumption. No thread has to be locked; the application may simply stop forwarding new signals downstream.

### Example prone to stalling

```java
Flux<GroupedFlux<String, OrderEvent>> groups = orderEvents
    .groupBy(OrderEvent::customerId);

groups
    .filter(group -> group.key().equals("A"))
    .flatMap(group -> group);
```

The pipeline only keeps group A. Other groups are filtered out of the outer stream without their inner elements being consumed. With a source emitting many events for other keys, dropped groups can accumulate data and cause `groupBy` to stop progressing.

If you only want to process customer A, the simpler and safer approach is to filter events before creating groups:

```java
Flux<OrderEvent> customerAEvents = orderEvents
    .filter(event -> event.customerId().equals("A"));
```

When only one key needs processing, `groupBy` is unnecessary. Filtering early reduces element count and avoids creating unwanted groups.

## 4. When some groups must be dropped, still consume them

There are cases where the decision to keep or drop can only be made after the group has been created, based on `group.key()`. If discarding a group on the outer stream, make sure the discarded inner publisher is still drained.

```java
Flux<ProcessedEvent> selected = orderEvents
    .groupBy(OrderEvent::customerId)
    .flatMap(group -> {
        if (isActiveCustomer(group.key())) {
            return group.concatMap(event -> process(event));
        }

        // Consume and discard elements of unselected groups.
        return group.thenMany(Flux.empty());
    });
```

The `group.thenMany(Flux.empty())` branch subscribes to the group, drains its elements, and completes without emitting data downstream. This avoids leaving a group neglected. However, if there are very many inactive groups or long-lived groups, keeping a subscription per group still consumes resources.

If the filter condition can be checked per event, prefer filtering before `groupBy`:

```java
Flux<ProcessedEvent> selected = orderEvents
    .filter(event -> isActiveCustomer(event.customerId()))
    .groupBy(OrderEvent::customerId)
    .flatMap(group -> group.concatMap(this::process));
```

Filtering early typically lowers group cardinality, reduces memory, and simplifies lifecycles. Only drain discarded groups when the decision genuinely depends on the group itself or metadata only available after `groupBy` creates the group.

## 5. High cardinality increases group count and internal state

One group is created per distinct key. If the source has a few fixed tenants, group count can be small and predictable. If the key is a request ID, session ID, or an identifier nearly unique per event, the number of groups can grow over time.

Unsuitable example:

```java
Flux<GroupedFlux<UUID, RequestEvent>> byRequest = requestEvents
    .groupBy(RequestEvent::requestId);
```

If each request has its own UUID, almost every element creates a new group. With a long-lived source, group structures and associated queues can grow rapidly. `groupBy` is not a TTL-based group store and does not automatically evict a group just because no events arrived for a while.

When the source completes, groups complete along with the source lifecycle. With an unbounded source or long-lived connection, groups can stay alive as long as the source stays active. Therefore, do not use keys with unbounded cardinality without a lifecycle and resource management strategy.

### Signs that cardinality is too high

- The number of new groups grows continuously and never decreases.
- Heap usage grows over time even when per-element processing speed is steady.
- Latency increases as the number of tenants, sessions, or devices grows.
- Many inner publishers are created while few active subscribers exist.
- The pipeline stops emitting even though some groups have subscribers waiting for data.
- Pending element counts or prefetch grow while downstream throughput drops.

Measure active group counts, new groups per time interval, queue sizes, group subscriber counts, and processing latency. Do not look only at CPU: a backpressured pipeline can show low CPU while making no progress.

## 6. `flatMap` concurrency must match active group count

A common way to consume groups is `flatMap`. However, the bounded-concurrency overload only subscribes simultaneously to a fixed number of inner publishers.

```java
Flux<Result> results = events
    .groupBy(Event::tenantId)
    .flatMap(group -> group.concatMap(this::process), 8);
```

This example allows at most eight groups to be processed concurrently. If the system guarantees no more than eight active groups, that limit can work. If the source can create more groups and unsubscribed groups keep receiving elements, queues of waiting groups can fill up. Then `groupBy` can stall.

With small, clearly bounded cardinality, choose concurrency high enough to consume all concurrently active groups:

```java
int maximumActiveTenants = 16;

Flux<Result> results = events
    .groupBy(Event::tenantId, 32)
    .flatMap(
        group -> group.concatMap(this::process),
        maximumActiveTenants
    );
```

In this example, the system is assumed to have at most 16 active tenants in the subscription. `32` is the prefetch chosen for `groupBy`; `16` is the concurrency to subscribe to and drain the groups. Values only make sense when aligned with actual source limits and processing capacity.

Do not attempt to solve unbounded cardinality by arbitrarily setting an enormous concurrency. That can spawn excessive inner subscriptions, concurrent tasks, and retained resources. If group count cannot be bounded, consider a finite partitioning model or a different processing strategy.

### Why might `concatMap` at the group level be unsuitable?

```java
events
    .groupBy(Event::tenantId)
    .concatMap(group -> group.concatMap(this::process));
```

Outer `concatMap` subscribes to only one group at a time. On a long-lived source, the first group may never complete because the overall source keeps emitting. Subsequent groups are never subscribed to and can accumulate data. This is a common cause of stalls in pipelines combining `groupBy` with an outer `concatMap`.

If you need sequential processing within each group but concurrent processing across groups, use `flatMap` at the outer level and `concatMap` at the inner level:

```java
events
    .groupBy(Event::tenantId)
    .flatMap(group -> group.concatMap(this::process));
```

Remember that default `flatMap` also has a concurrency limit. If the number of concurrently active groups can exceed that limit, re-evaluate cardinality and group draining capacity.

## 7. Using `window` when splitting streams into finite segments

`window` also creates inner publishers, but window boundaries are based on element count, time, or a condition rather than keys. Example:

```java
Flux<Flux<Event>> windows = events.window(100);
```

Each window holds at most 100 elements. Once full, the current window completes and a new window is created. Unlike `groupBy`, windows increase over time while each window has a finite lifecycle if its closing condition is met.

`window` also requires consuming inner publishers. If windows are emitted without being subscribed to, window elements can be retained and slow down or stall the source.

```java
Flux<BatchResult> results = events
    .windowTimeout(100, Duration.ofSeconds(1))
    .flatMap(window -> window
        .collectList()
        .filter(batch -> !batch.isEmpty())
        .flatMap(batch -> batchService.process(batch))
    );
```

This example creates windows bounded by 100 elements or one second, then consumes each window by collecting it into a list and processing it. Because each window is consumed in `flatMap`, inner data has a subscriber. If batch processing is asynchronous, you can bound `flatMap` concurrency to control running batches; balance that limit against window creation rate to prevent uncontrolled queue growth.

## 8. Using `buffer` when an inner publisher is not needed

If the goal is simply collecting elements into a collection, `buffer` is often simpler than `groupBy` or `window`:

```java
Flux<BatchResult> results = events
    .bufferTimeout(100, Duration.ofSeconds(1))
    .filter(batch -> !batch.isEmpty())
    .concatMap(batch -> batchService.process(batch));
```

`bufferTimeout` emits `List<T>` when the size or time limit is reached. Downstream receives the collection directly without needing to subscribe to an inner `Flux`. This avoids an inner-publisher lifecycle layer that could be overlooked.

`buffer` still has memory cost. Bound size and time, and control how many batches are being processed. If using `flatMap` to process multiple batches concurrently, limit concurrency; if batch order must be preserved, use `concatMap`.

### Choosing the operator by required data structure

| Need | Suitable operator | Main risk |
|---|---|---|
| Group by key and process each key separately | `groupBy` | High cardinality, unconsumed groups, large active group count. |
| Split into segments by count/time | `window`, `windowTimeout` | Undrained inner publishers or too many concurrent windows processing. |
| Collect into lists by count/time | `buffer`, `bufferTimeout` | Large lists or many queued batches. |
| Filter only specific keys | `filter` before `groupBy` | If filtering after `groupBy`, dropped groups may go undrained. |

## 9. Alternative strategies when keys have high cardinality

If per-key processing is required but the number of keys cannot be bounded, consider changing the model.

### Partitioning into a fixed number of shards

Instead of creating one group per tenant, you can map tenants onto a finite number of shards:

```java
int shardCount = 32;

Flux<ShardEvent> sharded = events
    .groupBy(event -> Math.floorMod(
        event.tenantId().hashCode(), shardCount
    ))
    .flatMap(shard -> shard.concatMap(event ->
        processWithinShard(shard.key(), event)
    ), shardCount);
```

Maximum group count is bounded by `shardCount`. Different tenants can fall into the same shard and be processed sequentially within that shard. This can reduce concurrency while preserving relative order per shard. Evaluate key distribution to avoid a hot shard reducing throughput.

Hash partitioning does not automatically create global business ordering. If per-tenant ordering must be guaranteed, events for the same tenant must always map to the same shard and processing inside each shard must be sequential.

### Windowed processing instead of keeping long-lived groups

If business logic only needs aggregates per minute or over short intervals, use time-based `window` or `buffer` rather than maintaining a long-lived group per key. After a window completes, results can be persisted to a data store and temporary state released.

### Using a TTL state store or external partitioning

For data with many keys, per-key state can be stored in a cache or data store with a TTL policy, or messages can be partitioned at the broker. The reactive pipeline only processes finite partitions. TTL and state eviction must be grounded in business requirements; do not delete a group solely due to brief inactivity if a late-arriving event still needs prior state.

## 10. Backpressure and monitoring points

When `groupBy` creates multiple groups, backpressure appears on both the outer stream and the group streams. Subscribers must request new groups, and each group needs demand to pull elements. `prefetch` affects how many elements are requested ahead, yet raising prefetch does not fix unconsumed groups.

Useful metrics:

- Active group count and groups created per time interval.
- Subscribed group count, groups awaiting subscription, and discarded groups.
- Elements received, processed, dropped, and queued per shard or group.
- Latency from receiving an event to finishing processing.
- Open batches/windows count and concurrently processing batches.
- Heap usage, queue utilization, and overload detection counts.

If one group processes slowly, elements for that group can accumulate. Increasing concurrency can help if downstream resources have headroom, yet can also overload databases or external services. Bound both the number of running groups and concurrent requests within each group.

Do not use `onBackpressureBuffer()` as a general workaround for an unconsumed group. Buffering only shifts a stall into holding more data in memory; if the source remains faster than the consumer, memory can still grow to its limit. Fix the root cause by draining groups, bounding cardinality, shedding load, or using a different partitioning model.

## 11. Testing unconsumed groups and cardinality

`StepVerifier` can verify that groups are created and inner elements are routed properly. With `groupBy`, subscribe to and drain every group in tests.

```java
Flux<String> source = Flux.just(
    "A-1", "B-1", "A-2", "C-1", "B-2"
);

Flux<String> processed = source
    .groupBy(value -> value.substring(0, 1))
    .flatMap(group -> group.map(value -> group.key() + ":" + value));

StepVerifier.create(processed)
    .expectNextCount(5)
    .verifyComplete();
```

Do not assert global interleaved order because `flatMap` may emit results according to group scheduling. You can check order within each individual group by collecting results per key or using synchronous sources and operators in tests.

Scenarios to test:

1. Low key count with every group consumed.
2. Key count reaching the design limit with sufficient concurrency to drain groups.
3. Discarded groups drained, or data filtered before `groupBy`.
4. Long-lived source continuing to emit into multiple groups without leaving inner publishers neglected.
5. One slow group while other groups can still progress according to concurrency policy.
6. Error in one group handled per policy; errors neither hidden nor unexpectedly stopping the source.
7. Downstream cancel cancelling the subscription and releasing source resources.
8. Buffers or windows fully consumed with appropriate size/concurrency bounds.

For tests involving time or asynchronous sources, use virtual schedulers, latches, or synchronization signals. Avoid relying on `Thread.sleep` to reproduce stalls, as outcomes easily depend on machine speed.

## 12. Real-world scenario: processing per-customer updates

A system receives events from many customers. Each customer can continuously emit state updates. The requirement is to update state for the same customer in order, while different customers are processed concurrently.

If the number of active customers is bounded and predictable, `groupBy` is a good fit:

```java
int maxActiveCustomers = 24;

Flux<UpdateResult> results = customerEvents
    .filter(event -> customerRegistry.isActive(event.customerId()))
    .groupBy(CustomerEvent::customerId, 64)
    .flatMap(
        group -> group.concatMap(event ->
            customerStateService.apply(group.key(), event)
        ),
        maxActiveCustomers
    );
```

`filter` reduces unnecessary keys before creating groups. `concatMap` preserves update order per customer. `flatMap` allows processing multiple customers concurrently, with concurrency chosen according to the active customer limit and state service capacity. If active customers can exceed `maxActiveCustomers`, re-evaluate the model to avoid undrained groups.

If customer count is unbounded or each customer appears only a few times in a long-lived stream, you can partition across a fixed number of shards or process in windows. The choice should reflect ordering requirements, state lifetime, and the ability to bound group count.

## 13. Checklist for avoiding stalls when batching and splitting streams

- Determine key cardinality before using `groupBy`.
- Ensure every `GroupedFlux` is subscribed to and consumed or drained by an explicit policy.
- Filter unnecessary elements before `groupBy` whenever possible.
- Choose `flatMap` concurrency sufficient for the bounded concurrent groups; do not assume default concurrency is always enough.
- Avoid `concatMap` at the outer level when groups can be long-lived or never complete until the overall source ends.
- Do not use keys that are nearly unique per element without a lifecycle-bounding strategy.
- Bound prefetch, buffers, batch count, and concurrency to downstream resources.
- Use `window`/`buffer` when splitting by count or time without needing long-lived key groups.
- Consider fixed shards, broker partitions, or a TTL state store when cardinality cannot be bounded.
- Monitor group count, unconsumed group count, queues, heap, and latency.
- Test unselected groups, slow groups, long-lived sources, cancellation, and errors.

`groupBy` is powerful when keys are bounded and every group is properly consumed. When group count grows unchecked or inner publishers are neglected, pipelines can accumulate data and stop progressing. Understanding both levels of demand, keeping every group in an explicit consumption flow, and choosing `window` or `buffer` where appropriate will help you design more stable reactive pipelines.
