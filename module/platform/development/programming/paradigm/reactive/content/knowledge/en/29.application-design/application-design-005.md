# Choosing Operators by Order, Cardinality, Time, and Demand

A Reactor pipeline often has multiple ways to express the same data flow. Picking an operator simply because its name sounds familiar can change the order of results, the number of elements emitted, wait times, or how much work upstream has to perform. When designing a reactive application, start from the contract the consumer needs: how many results are needed, whether order must be preserved, how long it is allowed to wait, and at what rate downstream can consume.

In the Java ecosystem, `Mono` represents at most one result while `Flux` represents zero to many results. Reactor operators allow composing these two types into asynchronous pipelines. Choosing the right operator helps the system leverage backpressure, bound resources, handle time, and maintain clear semantics from service to API.

## 1. Four questions before choosing an operator

Before writing a pipeline, answer four questions:

1. **Order:** must results preserve input order, or can they be emitted in completion order?
2. **Cardinality:** do you need one result, at most N results, all results, or a batch of results?
3. **Time:** do you need timeouts, delays, sampling, windowing, or periodic emission?
4. **Demand:** does downstream request data in batches, or can the source emit faster than the consumer?

These questions are interrelated. For example, `flatMap` increases concurrency and can cause results to arrive out of order; `take(n)` limits the element count and cancels upstream once satisfied; `bufferTimeout` groups elements by both size and duration; `limitRate` shapes how requests are sent upstream.

## 2. Choose Mono or Flux by cardinality

Cardinality is the number of results a publisher can emit. Choose the return type according to the operation's contract:

| Need | Suitable Type | Example |
| --- | --- | --- |
| At most one result | `Mono<T>` | Find an order by ID |
| Zero or one result | `Mono<T>` | Find a profile that might not exist |
| Multiple results | `Flux<T>` | Read a list of orders or an event stream |
| Care only about completion/error | `Mono<Void>` | Save an audit record or send a command |

Example finding one order:

~~~java
Mono<Order> findOrder(String id) {
    return orderRepository.findById(id);
}
~~~

The repository may emit one order then complete, complete empty if not found, or emit an error. `Mono<Order>` expresses those exact three possibilities.

Example reading multiple orders:

~~~java
Flux<Order> findOrdersByCustomer(String customerId) {
    return orderRepository.findByCustomerId(customerId);
}
~~~

Do not convert a `Flux` into a `Mono` just for the convenience of calling `block()`. Any conversion must explicitly express the policy for the remaining elements.

### Cardinality-changing operators

| Operator | Result | Behavior |
| --- | --- | --- |
| `next()` | `Mono<T>` | Takes the first element; completes empty if source has none and cancels the rest |
| `single()` | `Mono<T>` | Requires exactly one element; errors if source is empty or has more than one element |
| `singleOrEmpty()` | `Mono<T>` | Allows zero or one element; errors if more than one element |
| `collectList()` | `Mono<List<T>>` | Collects all elements into a `List` and emits once |
| `count()` | `Mono<Long>` | Counts elements and emits the total |
| `then()` | `Mono<Void>` | Ignores values, keeping only completion or error |
| `thenReturn(value)` | `Mono<R>` | Ignores source values and emits one value after source completes |

Examples:

~~~java
Mono<Order> firstOrder = orderRepository.findAll()
    .filter(Order::isReady)
    .next();

Mono<Order> exactlyOneOrder = orderRepository.findByExternalId(externalId)
    .single();

Mono<List<Order>> allOrders = orderRepository.findByCustomerId(customerId)
    .collectList();
~~~

`next()` is suitable when only the first element is needed. `single()` is suitable when having more than one result violates the contract and must be detected. `collectList()` is suitable for finite, bounded datasets. If the source can emit indefinitely or is very large, collecting everything into a `List` can exhaust memory; use pagination, bounded `buffer`, or per-element processing instead.

`Mono.from(publisher)` also takes at most one element and cancels the rest. It does not verify that the source has exactly one element. When you need to enforce cardinality, use `single()` or `singleOrEmpty()` according to the desired contract.

## 3. Preserve order or prioritize concurrency?

Simple transformation operators like `map` and `filter` preserve input signal order. When each element must invoke an asynchronous publisher, choosing among `concatMap`, `flatMap`, and `flatMapSequential` determines the trade-off between order and concurrency.

| Operator | Inner Publisher Execution | Output Emission Order | Trade-off |
| --- | --- | --- | --- |
| `concatMap` | Sequential, waits for previous inner publisher to finish | Input order | Easy to control order but reduces concurrency |
| `flatMap` | Can run concurrently | Order in which inner publishers emit | Higher throughput but results may interleave |
| `flatMapSequential` | Subscribes to inner publishers concurrently | Input order | Preserves order but may buffer early-completed results |

### Use concatMap when order is a business requirement

~~~java
Flux<Receipt> receipts = orderEvents.concatMap(event ->
    receiptService.createReceipt(event)
);
~~~

The inner publisher for the next event is processed only after the previous inner publisher finishes. This is useful when operations depend on order, such as updating the same aggregate or writing sequential steps of a workflow.

### Use flatMap when elements are independent

~~~java
Flux<Profile> profiles = userIds.flatMap(
    profileClient::fetchProfile,
    16
);
~~~

The concurrency parameter limits how many inner publishers are subscribed to concurrently. Results can arrive in request completion order rather than the order of `userIds`. This is the right choice when requests are independent and the consumer does not require ordering.

### Use flatMapSequential when both concurrency and order are needed

~~~java
Flux<EnrichedOrder> enriched = orderIds.flatMapSequential(
    orderClient::fetchAndEnrich,
    8
);
~~~

Inner publishers can execute concurrently, but results are emitted in source order. If the first inner publisher is slow while later ones finish first, later results must wait in a queue. Thus, preserving order can increase memory usage and observed latency.

### Combining multiple sources: concat, merge, zip, and combineLatest

| Operator | Combination Behavior | When to use |
| --- | --- | --- |
| `concat` | Subscribes to sources one by one, emits all from the first before moving to the next | Need ordering per source |
| `merge` | Subscribes to sources and emits signals as they arrive | Independent sources, interleaved order is acceptable |
| `zip` | Pairs the Nth element of each source into a tuple | Need a corresponding set of values by position |
| `combineLatest` | Once every source has at least one value, emits a new combination whenever any source updates | Need the latest state across multiple sources |

Example using `zip` to combine profile and preference info:

~~~java
Mono<AccountView> accountView = Mono.zip(
        accountClient.findAccount(accountId),
        preferenceClient.findPreferences(accountId)
    )
    .map(tuple -> new AccountView(tuple.getT1(), tuple.getT2()));
~~~

`zip` requires sources to supply values to form a tuple. If one source completes empty, no matching tuple can be formed and the result may complete empty. Do not use `zip` when the business meaning is "get the latest values" or "wait for all sources to finish"; choose `combineLatest` or `concat` when those semantics fit better.

## 4. Limiting the number of elements

Quantity-limiting operators help control payload sizes, processing time, and the amount of data downstream must consume.

| Operator | Meaning |
| --- | --- |
| `take(n)` | Emits at most the first `n` elements then completes downstream and cancels upstream |
| `skip(n)` | Discards the first `n` elements |
| `takeWhile(predicate)` | Emits elements while the condition holds; stops at the first element failing it |
| `takeUntil(predicate)` | Emits up to and including the first element matching the stop condition, then completes |
| `distinct()` | Emits only values not seen before according to equality |
| `distinctUntilChanged()` | Drops consecutive duplicate values |
| `limitRate(n)` | Shapes upstream requests into batches; does not limit total element count |

Example API returning at most 20 results:

~~~java
Flux<SearchResult> search(String query) {
    return searchRepository.search(query)
        .take(20);
}
~~~

`take(20)` caps the number of results emitted to the consumer. Once 20 elements arrive, upstream receives cancellation. If the source has already performed side effects or invoked I/O that does not support cancellation, the underlying work may still continue; you must understand the adapter's cancellation behavior.

`distinct()` may retain the set of seen values to detect duplicates. On long-lived streams with high cardinality, memory for this set can grow continuously. `distinctUntilChanged()` only needs to compare with the immediately preceding value, making it better when you only want to suppress consecutive identical updates.

## 5. Grouping elements by size or time

`buffer` and `window` both group elements, but emit groups differently:

- `buffer` collects elements into a collection, then emits the collection.
- `window` emits a child publisher representing the group of elements.

Example batching up to 100 events or after one second:

~~~java
Flux<List<Event>> batches = eventSource.events()
    .bufferTimeout(100, Duration.ofSeconds(1));
~~~

Each batch is emitted when 100 elements accumulate or when the time window expires. `bufferTimeout` is useful when sending batches to a destination system with high per-call overhead. However, batch size, pending batches, and downstream processing speed still need to be bounded.

If you need to process each element in a group without allocating a large `List`:

~~~java
Flux<Flux<Event>> windows = eventSource.events()
    .windowTimeout(100, Duration.ofSeconds(1));

Flux<ProcessedEvent> processed = windows.concatMap(window ->
    window.concatMap(event -> processor.process(event))
);
~~~

`windowTimeout` emits child `Flux`es. The consumer must subscribe to and consume those windows; in the example, `concatMap` sequentially processes each window and each event within a window. If processing concurrently, bound concurrency and evaluate pressure on connection pools or target services.

## 6. Choosing time-based operators

Time operators serve different needs. Do not swap them casually just because they all accept a `Duration`.

| Operator | Behavior | Appropriate Use Case |
| --- | --- | --- |
| `delayElements(duration)` | Delays each element before emitting | Slowing down emission cadence or simulating latency |
| `timeout(duration)` | Emits an error if no signal arrives within the allowed duration; supports fallback | Bounding wait time |
| `interval(duration)` | Emits incrementing numbers periodically | Polling or periodic ticks |
| `elapsed()` | Emits pairs of elapsed duration and element | Measuring intervals between signals |
| `timestamp()` | Attaches a timestamp to each element | Recording emission times |
| `sample(duration)` | Periodically emits the latest received value | High-frequency state snapshots |
| `sampleTimeout(factory)` | Emits an element only if its timer publisher completes before a newer element replaces it | Debouncing, e.g., waiting for a user to stop typing |

### Timeout is a wait limit, not a delay

~~~java
Mono<Product> product = productClient.find(productId)
    .timeout(Duration.ofSeconds(2));
~~~

If the source emits no signal within the configured duration, `timeout` emits `TimeoutException` and requests upstream cancellation. A fallback can be provided:

~~~java
Mono<Product> product = productClient.find(productId)
    .timeout(
        Duration.ofSeconds(2),
        productCache.find(productId)
    );
~~~

With `Flux`, `timeout` applies to the wait between consecutive signals, not simply the total duration of the entire stream. If you need to cap total duration, design a deadline at the request boundary or use a timeout mechanism suited to the overall operation.

### Debounce for continuously changing streams

In Reactor, `sampleTimeout` can be used to keep the last value after a quiet period:

~~~java
Flux<String> searchQueries = queryChanges
    .map(String::trim)
    .filter(query -> !query.isBlank())
    .sampleTimeout(query ->
        Mono.delay(Duration.ofMillis(300))
    );
~~~

If a new query arrives before the previous query's timer fires, the previous query is dropped. Once the user pauses typing long enough, the latest query is emitted. This reduces search calls in UIs. Do not use debounce for events that must all be processed, such as transactions, audit events, or messages requiring zero loss.

### Sample to take periodic snapshots

~~~java
Flux<MetricSnapshot> snapshots = liveMetrics
    .sample(Duration.ofSeconds(5));
~~~

`sample` emits the latest value at each interval. Intermediate values may be skipped; it fits current-state dashboards but not streams where every change must be preserved.

## 7. Distinguish demand from quantity limits

In Reactive Streams, a subscriber sends `request(n)` to indicate how many elements it can receive. Demand is a flow-control signal, not a request to fetch a total of `n` elements and terminate.

For example, a subscriber can request 10 elements, receive all 10, and then request 10 more. The publisher can keep emitting throughout the lifetime of the subscription.

`limitRate(n)` shapes upstream requests into smaller batches. It prevents a large immediate downstream request from forcing the source to prepare excessive data at once. `limitRate` does not cap the total number of elements and does not replace `take(n)`.

~~~java
Flux<Event> controlled = eventSource.events()
    .limitRate(64);
~~~

If downstream requests many elements, Reactor splits upstream demand into batches according to the `limitRate` configuration. Choose the batch size based on throughput, latency, and source capabilities; too small a value can increase request overhead and lower throughput.

### Backpressure strategies when a source cannot wait for demand

Some hot sources or callback APIs emit data at their own pace. When a source cannot throttle to match demand, specify how to handle elements arriving while downstream is not ready:

| Operator | Behavior When Downstream Lacks Demand | Risk / Trade-off |
| --- | --- | --- |
| `onBackpressureBuffer()` | Buffers elements waiting for consumer | Buffer can grow memory if producer is consistently faster than consumer |
| `onBackpressureDrop()` | Drops elements arriving without demand | Data loss; suitable only when business rules allow |
| `onBackpressureLatest()` | Keeps only the latest element, replacing pending ones | Drops intermediate values |
| `onBackpressureError()` | Emits an error when demand cannot be met | Overload becomes an explicit error to handle |

Example bounded buffer:

~~~java
Flux<SensorEvent> events = sensorSource.events()
    .onBackpressureBuffer(1_000);
~~~

Buffer-size-bounded overloads can emit an overflow error when the limit is exceeded. Verify the overflow policy and add metrics/alerts if the data is high-value. A bounded buffer caps memory but does not slow down the producer.

Example dropping old data and keeping the latest state:

~~~java
Flux<DeviceStatus> latestStatus = deviceStatusSource
    .onBackpressureLatest();
~~~

This works when the consumer only needs the current device status. If a full history of every status change is needed, use a bounded buffer, durable queue, or another storage mechanism.

`onBackpressureBuffer`, `onBackpressureDrop`, and `onBackpressureLatest` typically request unboundedly from upstream according to the source's pace and handle elements at the operator level. They are policies for when downstream lacks demand; they do not turn a non-backpressure-capable source into a backpressure-capable one.

## 8. Combining order, cardinality, time, and demand in one pipeline

Suppose a search screen receives query strings typed by a user. The application wants to:

- Ignore blank queries.
- Wait for the user to stop typing for 300 ms.
- Keep only results for the latest query.
- Limit wait time on the search service.
- Emit no more than 50 results per display stream.
- Pace downstream demand in batches.

~~~java
Flux<SearchResult> results = queryChanges
    .map(String::trim)
    .filter(query -> !query.isBlank())
    .sampleTimeout(query ->
        Mono.delay(Duration.ofMillis(300))
    )
    .distinctUntilChanged()
    .switchMap(query ->
        searchClient.search(query)
            .timeout(Duration.ofSeconds(2))
            .onErrorResume(
                TimeoutException.class,
                error -> Flux.empty()
            )
    )
    .take(50)
    .limitRate(32);
~~~

Here, `sampleTimeout` reduces calls while the user is typing; `switchMap` cancels the old search publisher when a new query arrives; `timeout` caps wait time for results; `take(50)` limits output element count; `limitRate(32)` shapes upstream requests. Each operator addresses a specific requirement.

If the search service had to return results in input query order or process every query, `switchMap` would be inappropriate because it cancels previous inner publishers. In that case, `concatMap` or `flatMap` with concurrency chosen per requirements would be needed.

## 9. Quick decision table

| Design Question | Typically Suitable Operator | What to Verify |
| --- | --- | --- |
| Need only the first element? | `next()` or `take(1)` | Whether the source cancels after the first element |
| Must there be exactly one element? | `single()` | Both empty and more than one element are errors |
| Process sequentially, preserve order? | `concatMap` | Throughput and inner publisher wait time |
| Process concurrently, order not needed? | `flatMap` | Concurrency bound and interleaving |
| Process concurrently, preserve order? | `flatMapSequential` | Buffering and latency when early publishers are slow |
| Pair corresponding values from multiple sources? | `zip` | Empty sources or mismatched emission rates |
| Keep only the latest state? | `combineLatest` or `sample` depending on need | Whether each source must emit an initial value first |
| Limit total number of elements? | `take(n)` | Upstream cancellation |
| Group by count or duration? | `bufferTimeout` / `windowTimeout` | Batch size and processing concurrency |
| Limit wait time for a signal? | `timeout` | Per-signal timeout vs. whole-request deadline |
| Wait for user to stop changing input? | `sampleTimeout` | Do not use if every event must be retained |
| Pace upstream demand? | `limitRate` | Does not limit total element count |
| Source cannot handle backpressure? | `onBackpressureBuffer/Drop/Latest/Error` | Data loss policy and memory limits |

## 10. Common design mistakes

- **Using `flatMap` and assuming input order:** inner publishers may complete in a different order; use `concatMap` or `flatMapSequential` if order matters.
- **Using `concatMap` for independent tasks that could run concurrently:** the pipeline may sacrifice throughput unnecessarily.
- **Using `collectList()` on large or infinite streams:** all elements are held in memory until the source completes.
- **Using `next()` when exactly one element must be verified:** `next()` just takes the first element; use `single()` if multiple results are an error.
- **Confusing `limitRate` with `take`:** `limitRate` shapes requests, `take` limits total element count.
- **Using unbounded `onBackpressureBuffer()`:** a producer faster than the consumer can grow the heap continuously.
- **Using `onBackpressureLatest()` for auditable events:** intermediate values may be overwritten.
- **Using `sampleTimeout` for commands that must all be processed:** earlier elements may be dropped when new ones arrive.
- **Using `timeout` as a total duration cap on a `Flux`:** `timeout` usually measures inter-signal intervals; overall deadlines must be designed separately.
- **Holding transactions or connections across a long-lived `Flux`:** resources may remain held for extended periods.
- **Leaving `flatMap` concurrency unbounded:** many concurrent I/O requests can exhaust pools or overload target services.
- **Relying on operators to fix non-compliant sources:** verify adapters and publishers at the source boundary.

## 11. Testing operator choices

`StepVerifier` helps verify data and terminal signals. For ordering, write expectations in the exact order that must be guaranteed:

~~~java
StepVerifier.create(
        Flux.just("A", "B", "C")
            .concatMap(value -> Mono.just(value + "-done"))
    )
    .expectNext("A-done", "B-done", "C-done")
    .verifyComplete();
~~~

For element limits and cancellation:

~~~java
StepVerifier.create(Flux.range(1, 100), 0)
    .thenRequest(3)
    .expectNext(1, 2, 3)
    .thenCancel()
    .verify();
~~~

For time, use virtual time so tests do not wait on wall clocks:

~~~java
StepVerifier.withVirtualTime(() ->
        Flux.interval(Duration.ofSeconds(1)).take(3)
    )
    .thenAwait(Duration.ofSeconds(3))
    .expectNext(0L, 1L, 2L)
    .verifyComplete();
~~~

When testing timer-based publishers, create the publisher inside the `withVirtualTime` supplier so the virtual scheduler is installed before assembly. To verify demand, use `StepVerifier.create(publisher, 0)` and `thenRequest(n)`. To verify that I/O is actually cancelled, test the adapter or driver directly; `thenCancel()` only confirms that the subscriber sent a cancel signal.

## 12. Operator selection checklist in code reviews

When reviewing a pipeline, trace from source to consumer and check:

1. Input and output cardinality: `Mono`, `Flux`, empty, or multiple elements?
2. Which operators can alter counts or cancel upstream?
3. Are inner publishers independent; is concurrency bounded?
4. Is result ordering guaranteed, or did it just happen to pass in tests?
5. Is all data being buffered into memory?
6. Does timeout measure inter-signal gaps or an overall request deadline?
7. Do any operators drop data, such as `sample`, `sampleTimeout`, `drop`, or `latest`?
8. How is demand propagated; does the source support backpressure?
9. Does cancellation reach clients/drivers and release resources?
10. Do tests verify the exact contract for data, order, cardinality, timing, and terminal signals?

Choosing operators according to the consumer's contract makes pipelines predictable and operable. Use `Mono`/`Flux` to express cardinality; `concatMap`, `flatMap`, or `flatMapSequential` to select ordering and concurrency; `take`, `single`, `collectList`, or `bufferTimeout` to control element counts; time operators to cap waits or group signals; `limitRate` and backpressure strategies to manage rate mismatches. No single operator fits every situation. State explicitly whether data may be dropped, what ordering is guaranteed, maximum memory bounds, and what happens when downstream cancels; then test those exact commitments with `StepVerifier`.
