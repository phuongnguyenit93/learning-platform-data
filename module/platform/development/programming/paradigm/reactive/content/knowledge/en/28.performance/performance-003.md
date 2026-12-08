# Tuning Prefetch, Batch Size, and Buffers

A reactive pipeline can be slow or memory-heavy even when every individual operator is simple. The cause often lies in how data is requested ahead of time, grouped into batches, and held in queues between stages. Prefetching helps an operator prepare data for downstream; batching groups multiple elements into a single unit of work; buffering holds waiting elements when producer and consumer speeds differ. Tuning these three factors helps balance throughput, latency, and memory in Reactor applications.

This lesson belongs to the **Performance** chapter of the `REACTIVE_PROGRAMMING` module. The module teaches reactive thinking through asynchronous event streams, the Publisher–Subscriber contract, and Reactive Streams backpressure; learners practice `Mono`, `Flux`, operator composition, scheduler control, error handling, and pipeline testing in the Java ecosystem. The focus here is understanding prefetch and demand, choosing batch sizes, controlling queues, and recognizing when buffering merely hides a consumer that is too slow.

After this lesson, you will be able to:

- Distinguish downstream demand, operator prefetch, and buffer capacity.
- Tune `limitRate`, `publishOn`, and `flatMap` based on real load.
- Choose `buffer`, `bufferTimeout`, or `window` according to batch processing needs.
- Estimate memory retained across multiple queues and inner Publishers.
- Choose overflow policies suited for hot sources that do not honor demand.
- Identify patterns prone to memory accumulation such as `collectList`, unbounded buffers, and unconsumed groups.
- Measure throughput, latency, and queueing to tune parameters with evidence.

## 1. Demand, prefetch, and buffer are three distinct concepts

Reactive Streams uses demand so a subscriber can signal how many elements it is ready to receive via `Subscription.request(n)`. Backpressure propagates demand from downstream to upstream, allowing the source to regulate its emission rate.

In a pipeline, an operator may request an amount of elements from upstream ahead of time so downstream does not have to wait after processing each item before requesting the next. This advance request amount is commonly called **prefetch**. Elements already requested but not yet processed may sit in an operator's internal queue or at a scheduler boundary.

**Buffer capacity** is the storage limit of a holding area. It may be configured explicitly with `onBackpressureBuffer`, a `publishOn` queue, or arise from batching constructs. Capacity does not equal demand: a buffer may have free space while upstream has not yet been requested for more data, or demand may have been issued while data waits in a queue.

| Concept | Meaning | Question to answer |
|---|---|---|
| Demand | Number of elements requested by downstream | How much is the consumer ready to receive? |
| Prefetch | Number of elements an operator requests ahead to process continuously | How many elements does the operator need prepared? |
| Buffer capacity | Number of elements that can be held in a queue/buffer | When the consumer is slow, how much data can wait at most? |
| Batch size | Number of elements grouped into one batch | How many elements should each processing or write call contain? |

These parameters are related, not interchangeable. Increasing prefetch does not make a consumer process faster; increasing batch size does not automatically generate extra demand; increasing buffer capacity only allows more waiting data to be held.

## 2. `limitRate`: splitting upstream requests

`limitRate` throttles how downstream demand is translated into smaller requests sent upstream. It is helpful when a downstream subscriber requests a large number of elements, yet you want upstream to receive requests in bounded batches.

```java
Flux<Event> events = eventSource
    .limitRate(100);
```

In this example, `limitRate(100)` caps upstream requests into high-tide batches. The operator can request more before the entire batch is consumed, based on its low-tide/replenishment strategy.

An overload allows specifying both high-tide and low-tide:

```java
Flux<Event> events = eventSource
    .limitRate(100, 25);
```

- `highTide=100`: maximum request batch size asked from upstream.
- `lowTide=25`: when remaining elements drop to the replenishment threshold, the operator requests more to keep data ready.

If `lowTide=0` is set, the operator requests in stricter batches: it waits until the current batch is completely consumed before requesting the next batch. This can reduce the number of elements held ahead, but increases wait gaps between batches if upstream responds slowly.

`limitRate` is not a time-based rate limit. It does not mean "100 elements per second"; it adjusts request size by demand. If you need to cap emission rate over time, look at operators such as `limitRequest`, `delayElements`, `sample`, or an appropriate rate limiter mechanism.

## 3. Prefetch of `publishOn`

`publishOn` creates a boundary that processes downstream signals on the chosen scheduler. To keep workers processing continuously, the operator prefetches a number of elements from upstream and holds waiting elements in a queue.

```java
Flux<Result> results = source
    .publishOn(Schedulers.parallel(), 32)
    .map(this::cpuBoundTransform);
```

The parameter `32` is the boundary's prefetch in this example. It controls how many elements are requested ahead and can be held waiting for the worker to process. An appropriate value depends on payload size, per-element processing time, and upstream speed.

Large prefetch can:

- Keep workers busier when upstream has signal emission latency.
- Absorb short bursts and reduce small request trips.
- Increase elements sitting in the queue, increasing memory and wait latency.

Small prefetch can:

- Reduce data waiting at the boundary.
- Make the pipeline more sensitive to latency between request calls.
- Lower throughput if workers frequently run out of data to process.

A pipeline with multiple `publishOn` stages can have multiple independent queues. If each boundary holds a significant number of elements, the total waiting elements can be much larger than a single operator's prefetch.

Do not add `publishOn` just to increase prefetch. Introduce a scheduler boundary when an execution context switch is required; tuning prefetch comes after placing scheduler switches correctly.

## 4. Prefetch and concurrency in `flatMap`

`flatMap` has two commonly tuned parameters:

```java
Flux<Detail> details = ids
    .flatMap(id -> client.fetchDetail(id), 16, 8);
```

- `concurrency=16`: limits the number of concurrently subscribed inner Publishers.
- `prefetch=8`: number of elements requested ahead from each inner Publisher.

For multi-element inner Publishers, how much data can be requested and retained depends on both concurrency and prefetch. The example above can maintain up to 16 inner Publishers, each potentially having its own waiting data. This is not a guarantee that exactly `16 × 8` elements are always in memory, but that product gives a rough estimate of data prefetched from inner streams.

If the mapper returns a `Mono` emitting at most one element, inner prefetch has less impact than when each inner is a long `Flux`. If the mapper returns multi-element streams, evaluate both concurrency and prefetch.

### Concurrency is not batch size

`flatMap(..., concurrency)` limits active inner Publishers. It does not group source elements into a list and does not guarantee each inner receives a fixed batch.

To send data in batches, use `buffer` before the processing step:

```java
Flux<WriteResult> writes = events
    .buffer(100)
    .flatMap(batch -> repository.writeBatch(batch), 4);
```

This pipeline creates batches of up to 100 events, then allows up to 4 batch write operations to run concurrently. These are two distinct bounds: batch size controls elements per write; concurrency controls concurrent writes.

## 5. Grouping data with `buffer`

`buffer(maxSize)` collects up to `maxSize` elements into a `List` and emits that list downstream. When the source completes, a partial final batch is still emitted if it contains elements.

```java
Flux<List<Event>> batches = eventSource
    .buffer(100);
```

With 235 events, the result is two batches of 100 elements and one batch of 35 elements. `buffer` does not wait forever for 100 elements after the source completes; the remaining batch is emitted upon `onComplete`.

Example writing batches to a repository:

```java
Flux<BatchResult> results = eventSource
    .buffer(100)
    .concatMap(repository::writeBatch);
```

`concatMap` processes each batch in order, waiting for the previous batch to finish before starting the next. If batches are independent and the repository handles concurrent writes, `flatMap` with bounded concurrency can be used:

```java
Flux<BatchResult> results = eventSource
    .buffer(100)
    .flatMap(repository::writeBatch, 4);
```

Switching from `concatMap` to `flatMap` changes ordering and concurrency. Only do so when business logic permits out-of-order batch completion.

### Batch size affects latency and throughput

Larger batches generally reduce calls to repositories or remote APIs, improving batch efficiency. However, they can also:

- Force the first element to wait longer until the batch fills up.
- Increase memory because each batch retains larger payloads.
- Increase processing and retry cost when a batch fails.
- Grow transaction or database statement sizes past system limits.

Small batches lower wait time and per-batch memory, but increase call counts and fixed overhead. Measure with real payloads and dependencies rather than picking a large number by intuition.

## 6. `bufferTimeout`: closing batches by size or time

In continuous streams, `buffer(100)` may fail to emit a batch if the source emits 20 elements and then goes quiet without completing. `bufferTimeout` solves this by closing the batch when either the element count is reached or the timeout elapses.

```java
Flux<List<Event>> batches = eventSource
    .bufferTimeout(100, Duration.ofMillis(500));
```

A batch is emitted upon reaching 100 elements or after waiting up to roughly 500 ms according to the operator's timer. This balances sufficiently large batches with bounded wait time.

Telemetry processing example:

```java
Flux<WriteResult> writes = telemetry
    .bufferTimeout(250, Duration.ofSeconds(1))
    .concatMap(repository::insertMeasurements);
```

If telemetry emits quickly, batches close at 250 elements. If emission is slow, the accumulated batch is emitted when the timer fires. When the source completes, remaining elements are emitted as the final batch.

`bufferTimeout` introduces time sensitivity into the pipeline. In tests, use virtual time to verify timeout-based batch closing without waiting on real wall-clock time. Also check which scheduler/timer the overload and Reactor version in your project use.

### Overlapping and gapped buffers

Some `buffer` overloads let you specify `maxSize` and `skip`:

```java
Flux<List<Integer>> overlapping = Flux.range(1, 6)
    .buffer(3, 1);
```

With `maxSize=3` and `skip=1`, a new element opens a new batch while earlier batches may still be collecting. This yields overlapping batches such as `[1,2,3]`, `[2,3,4]`, `[3,4,5]`... depending on closing boundaries.

If `skip` is larger than `maxSize`, gaps occur between batches and some elements belong to no batch. Overlapping multiplies how many times an element appears across batches, increasing memory and processing cost. Use it only when business logic genuinely requires sliding windows.

## 7. `window`: splitting into inner streams instead of Lists

`window` has a similar goal to `buffer`, except instead of emitting `List<T>`, it emits `Flux<T>` representing each group:

```java
Flux<Flux<Event>> windows = eventSource
    .window(100);
```

Each window is an inner Publisher. You can process each window using reactive operators:

```java
Flux<Summary> summaries = eventSource
    .window(100)
    .concatMap(window -> window
        .reduce(Summary.empty(), Summary::add));
```

`window` is useful when transforming or aggregating grouped data without necessarily building a `List` first. However, inner Publishers must be subscribed to and consumed properly. If many windows are created without keeping up, elements and inner subscriptions can continue holding resources or accumulating backlog.

| Criterion | `buffer` | `window` |
|---|---|---|
| Emitted item type | `List<T>` | `Flux<T>` |
| Processing style | Ready-made collection for batch API calls | Apply reactive operators inside each group |
| Memory | Holds elements in a collection until batch closes | Manages inner Publishers and waiting data over the window lifecycle |
| Best suited for | Database APIs accepting lists, bulk writes | Reactive aggregation, per-group operator processing |

If a downstream API requires a list, `buffer` is usually simpler. If further reactive processing per group is needed, `window` can be more expressive.

## 8. Buffers for hot sources and overflow policies

A Reactive Streams-compliant source adjusts emission speed based on demand. However, some hot sources or callback APIs emit events without waiting for consumer requests. In those cases, you must decide what happens if the producer outpaces the consumer.

Reactor offers operators such as:

- `onBackpressureBuffer`: holds incoming elements in a buffer.
- `onBackpressureDrop`: discards elements when downstream does not request in time.
- `onBackpressureLatest`: keeps only the latest value while downstream is slow.
- `onBackpressureError`: emits an error when the source emits beyond demand.

Bounded buffer example:

```java
Flux<SensorEvent> events = hotSensorSource
    .onBackpressureBuffer(
        1_000,
        dropped -> metrics.increment("sensor.buffer.evicted")
    );
```

When the buffer reaches capacity and cannot accept more, an overload with an overflow callback can signal an error per the operator's semantics. Pick an overload matching desired behavior when full and verify the API of your Reactor version.

If older data loses value once newer data arrives, `onBackpressureLatest` can fit well:

```java
Flux<DashboardReading> latestReadings = hotDashboardSource
    .onBackpressureLatest();
```

For telemetry displaying current status, dropping intermediate samples may be acceptable. For financial transactions or audit logs, dropping data is usually unacceptable; persist durably, throttle the producer, or fail with an error to signal overload.

### Avoid unbounded buffers

`onBackpressureBuffer()` without a finite capacity can retain ever more elements if the producer stays faster than the consumer. That converts backpressure into memory accumulation and can eventually cause `OutOfMemoryError`.

Set a justified capacity and explicitly define behavior when full: fail, drop, latest, or offload to durable storage. Never use a buffer to hide a chronically slow consumer.

## 9. `collectList` and full-source collecting operations

`collectList()` gathers all elements of a `Flux` into a `List` and emits the list only when the source completes:

```java
Mono<List<Event>> allEvents = eventSource.collectList();
```

This suits finite sources with known, bounded sizes. For infinite sources or long-lived streams, `collectList` never emits and accumulates elements indefinitely in memory.

If you only need batch processing, do not collect the entire source:

```java
Flux<WriteResult> writes = eventSource
    .buffer(500)
    .concatMap(repository::writeBatch);
```

This code holds one batch at a time and releases it once processed, rather than waiting for the whole source to finish. Still, if downstream processes batches slowly and upstream or another buffer keeps accumulating, you still need demand and queue control across layers.

## 10. Estimating waiting memory

A simple estimate multiplies the number of elements that may be held by the average payload size, then adds overhead from objects, queues, and management structures.

Suppose a pipeline has:

- One `publishOn` with prefetch 64.
- `flatMap` with concurrency 8 and inner prefetch 16 each.
- One batch under construction holding up to 100 elements.

A rough estimate of elements potentially retained across stages is:

\[
64 + (8 \times 16) + 100 = 292\text{ elements}
\]

If an average payload occupies about 2 KB, raw payloads alone take roughly 584 KB, excluding object headers, references, queue nodes, buffer collections, and temporary operator data. This is just an estimate to illustrate how buffers compound; actual element counts depend on demand, fusion, the source, processing timing, and specific operators.

With multiple concurrent subscriptions, multiply by the number of active pipelines. For instance, 200 concurrent requests holding similar amounts can multiply total waiting memory many times over a single request.

### A mental model for capacity

```text
Approximate total waiting memory
  = waiting elements
    × average payload size
    + queue / collection / object overhead
```

To size capacity, know:

- Average and worst-case payload size.
- Number of concurrent subscriptions.
- Prefetch of each boundary.
- Concurrency and prefetch of each inner Publisher.
- Batch size and number of active batches.
- How long the consumer can lag behind the producer.

## 11. Backpressure does not replace external resource limits

Backpressure throttles the number of elements requested between Publisher and Subscriber. It does not automatically bound other resources such as database connections, open HTTP requests, file handles, or concurrent transactions.

For example, `flatMap(..., 100)` can open up to 100 inner Publishers within one subscription. If each inner opens a connection, the database pool still needs sufficient capacity or concurrency must be lowered. When multiple requests run the pipeline simultaneously, total inner operations can be even higher.

Combine:

- Demand/backpressure to throttle elements inside the stream.
- Bounded concurrency to limit inner operations.
- Bulkheads or shared semaphores to bound dependencies process-wide.
- Connection pools and timeouts to bound transport resources.
- Bounded queues and overflow policies to prevent uncontrolled backlogs.

Never use a prefetch number as a substitute for sizing connection pools or bulkheads.

## 12. Choosing batch size by goal

There is no single optimal batch size for all pipelines. The right size depends on fixed per-call cost, dependency limits, payload size, and acceptable user latency.

| Scenario | Initial tuning direction | What to measure |
|---|---|---|
| Database batch writes | Moderate batch size, sequential or low concurrency | Transaction duration, locks, throughput, and batch errors. |
| Sending HTTP bulk APIs | Match payload limits and API quotas | Request size, response latency, rate limits. |
| Continuous telemetry | `bufferTimeout` to bound both size and wait time | First-sample latency, batches/second, average batch size. |
| Dashboards needing only latest state | Consider latest/drop | Drop rate and display lag. |
| Audits or lossless transactions | No drops; bounded queue or durable storage | Overflow, backlog, durability, and recovery speed. |

Tuning should start from conservative values, measure representative load, adjust one parameter at a time, and compare results. Changing batch size, prefetch, and concurrency simultaneously makes it hard to tell which change affected latency or memory.

## 13. Measuring throughput, latency, and backlog

Looking only at elements processed per second is insufficient. A pipeline with high throughput that holds huge queues can suffer severe latency and rising memory over time.

Track at least:

- **Throughput:** elements or batches processed per second.
- **End-to-end latency:** time from element creation until processing finishes.
- **Queue depth/backlog:** waiting elements at boundaries or ingress buffers.
- **In-flight operations:** active inner Publishers or dependency requests.
- **Actual batch size:** mean, p95 element count, and batches closed due to timeout.
- **Overflow/drop:** discarded elements or buffer-full counts.
- **Memory/GC:** heap usage, allocation rate, and pause times.

If throughput stops rising while queues grow continuously, the consumer may be the bottleneck. Raising prefetch or buffer capacity only delays hitting full capacity. Optimize the slow processing step, throttle the producer, add real capacity, or apply load shedding.

### Example measuring batch timing

```java
Flux<WriteResult> writes = events
    .bufferTimeout(200, Duration.ofMillis(300))
    .flatMap(batch -> {
        long started = System.nanoTime();
        return repository.writeBatch(batch)
            .doFinally(signal -> {
                long elapsed = System.nanoTime() - started;
                metrics.recordBatch(batch.size(), elapsed, signal);
            });
    }, 3);
```

This example illustrates recording batch size, processing duration, and terminal signal. In production, use Micrometer timers/distribution summaries or unified instrumentation rather than custom metric helpers without controlled tags/cardinality.

## 14. Testing batching and demand

`StepVerifier` helps verify batches are emitted by size and the final batch on source completion:

```java
StepVerifier.create(
        Flux.range(1, 7).buffer(3)
    )
    .expectNext(List.of(1, 2, 3))
    .expectNext(List.of(4, 5, 6))
    .expectNext(List.of(7))
    .verifyComplete();
```

### Testing `bufferTimeout` with virtual time

```java
StepVerifier.withVirtualTime(() ->
        Flux.concat(
            Flux.just(1, 2),
            Flux.never()
        ).bufferTimeout(3, Duration.ofSeconds(1))
    )
    .thenAwait(Duration.ofSeconds(1))
    .expectNext(List.of(1, 2))
    .thenCancel()
    .verify();
```

Two elements do not reach batch size 3, so the timer closes the batch after one second. Because `never` does not complete, the test cancels explicitly after asserting the batch. Virtual time must be configured for the scheduler used by the operator; create the pipeline inside `withVirtualTime`'s supplier.

### Testing `limitRate` by requests

You can observe upstream demand with `doOnRequest`:

```java
AtomicLong requested = new AtomicLong();

Flux<Integer> source = Flux.range(1, 20)
    .doOnRequest(requested::addAndGet)
    .limitRate(5, 0);

StepVerifier.create(source, 0)
    .thenRequest(3)
    .expectNext(1, 2, 3)
    .thenRequest(2)
    .expectNext(4, 5)
    .thenCancel()
    .verify();
```

In this test, `limitRate` splits demand into upstream batches with high-tide 5 and low-tide 0. Observe actual requests via logs or `doOnRequest`; do not assume total `requested` always equals elements received downstream, because operators can prefetch in batches.

### Testing drops or overflow

For hot sources, use `TestPublisher` to control emission and verify overflow policies. Tests should cover full buffers, dropped items, overflow errors, and cancellation. Do not rely on sleep to induce races; explicitly controlling demand and emissions yields repeatable results.

## 15. Common mistakes

| Wrong practice | Consequence | Fix |
|---|---|---|
| Raising prefetch to fix a slow consumer | Larger queues without higher throughput; latency and heap rise. | Find the bottleneck stage and throttle the producer. |
| Treating `limitRate` as a per-second rate limiter | Misunderstands demand-based request batching. | Use a rate limiter or time-pace the source if rate capping is required. |
| Confusing `flatMap` concurrency with batch size | Misbounds request count or items per write. | Use `buffer` for batches, concurrency for inner operations. |
| Using `collectList` on an unbounded source | Never completes and accumulates data continuously. | Process with bounded `buffer` or `window`. |
| Using an unbounded backpressure buffer | Can exhaust heap when producer outpaces consumer long-term. | Use finite capacity and an explicit overflow policy. |
| Choosing large batches without measuring latency | First item waits longer and batch failures cost more. | Balance size against timeout and SLOs. |
| Using `window` without consuming inner Publishers | Groups are not processed properly; backlogs or resources can be retained. | Subscribe/flatten each window with an appropriate operator. |
| Measuring throughput alone | Misses queue depth, tail latency, and GC. | Monitor latency, backlog, memory, and overflow alongside throughput. |
| Summing single capacities without concurrency | Underestimates memory of multiple concurrent requests. | Estimate across active pipelines and real payloads. |

## 16. Checklist for tuning prefetch, batch, and buffer

Before deploying settings to production, confirm:

- Does the source honor Reactive Streams demand, or is it a hot/push source?
- Which operators prefetch, and how many boundaries/inner Publishers exist?
- Does `limitRate` need to split upstream requests?
- Does `flatMap` concurrency match dependency capacity?
- Does batch size fit API/database limits and target latency?
- Should batches close on timeout when the source emits slowly?
- Do buffers have finite bounds and explicit overflow policies?
- Is there any risk of retaining the entire source via `collectList` or unconsumed groups?
- Has total waiting data been estimated using payload size and subscription count?
- Have throughput, p95/p99 latency, queue depth, in-flight calls, heap, and GC been measured?
- Have tests verified final batches, timeouts, demand, overflow, drops, and cancellation?

Prefetch keeps operators supplied with work; batch size governs how much data is processed per call; buffers absorb speed mismatches up to a limit. Effective performance tuning treats them as one system: demand, concurrency, queues, and payload size jointly determine throughput, latency, and memory. With finite capacity, clear overflow policies, and representative metrics, a `Flux` pipeline can handle bursts stably without masking an overloaded consumer.
