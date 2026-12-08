# `buffer`: Grouping Elements into Batches by Count or Time

In the `REACTIVE_PROGRAMMING` module, we learn how to structure asynchronous event streams according to the Publisher–Subscriber contract and Reactive Streams backpressure, while practicing `Mono`, `Flux`, operator composition, scheduler control, error handling, and pipeline testing in the Java ecosystem. When processing many events, sometimes we do not want to process each element individually. We can group multiple elements into a batch and send that batch to the next storage, computation, or service-call step.

Reactor provides `buffer` operators to turn a `Flux<T>` into a `Flux<List<T>>`. Each emitted element is a group of input elements. A batch can close when it reaches a maximum count, when a time interval elapses, or when whichever of the two comes first triggers. The choice of batching strategy affects latency, throughput, memory, and how downstream receives demand.

## 1. How does `buffer` change data shape?

Suppose a source emits events `A`, `B`, `C`, `D`, `E`, `F`. When using `buffer(3)`, Reactor groups three consecutive elements into a list:

```java
Flux<List<String>> batches = Flux.just("A", "B", "C", "D", "E", "F")
    .buffer(3);
```

The output stream looks like:

```text
[A, B, C]
[D, E, F]
```

The data type changes from `Flux<String>` to `Flux<List<String>>`. Downstream receives one list per batch instead of receiving individual strings.

```mermaid
flowchart LR
    A[Flux: A, B, C, D, E, F] --> B[buffer 3]
    B --> C[List: A, B, C]
    B --> D[List: D, E, F]
```

`buffer` groups data into collections; it does not process the elements on behalf of downstream. Subsequent steps need to accept a batch, process that list, and then emit results or complete.

## 2. Batching by count with `buffer(maxSize)`

`buffer(int maxSize)` opens a batch and adds elements to it until `maxSize` is reached. When the count is reached, the batch is emitted downstream and a new batch begins.

```java
Flux<List<Integer>> batches = Flux.range(1, 8)
    .buffer(3);
```

Result:

```text
[1, 2, 3]
[4, 5, 6]
[7, 8]
```

When the source completes and the final batch does not yet have the full count, Reactor still emits the final batch containing the remaining elements. This is an important point when processing batches: the final batch can be smaller than `maxSize`.

Count-based batching works well when downstream or a storage service has a batch-size limit, for example writing at most 500 records in a bulk insert statement or sending at most 100 events in a single request.

```java
Flux<Receipt> receipts = incomingOrders
    .buffer(100)
    .concatMap(batch -> orderService.processBatch(batch));
```

Each call to `processBatch` receives a list of at most 100 orders. `concatMap` processes each batch in order and waits for the current batch to complete before moving to the next. If you want to process multiple batches concurrently, you can use `flatMap` with an explicit concurrency limit; be sure to account for result ordering and load on the backing service.

## 3. Batching by time with `buffer(Duration)`

When data arrives irregularly, waiting for a full count can force a small batch to wait for a very long time. `buffer(Duration timespan)` collects elements arriving within a time interval and emits the list when that interval ends.

```java
Flux<List<Event>> batches = eventSource
    .buffer(Duration.ofSeconds(1));
```

With the configuration above, each one-second interval is a collection cycle. If many events arrive during that interval, they are placed into the same list. If only a few arrive, the emitted list is correspondingly small. When the source completes before the current collection interval ends, pending elements are emitted in the final batch.

Time-based batching is suitable for telemetry, logs, UI events, or data that needs to be sent periodically. For example, a dashboard can update once per second instead of processing a request for every measurement sample.

```java
Flux<List<Metric>> metricBatches = metrics
    .buffer(Duration.ofMillis(500));
```

An important limitation: setting only a duration places no bound on the number of elements in a batch. If the source emits hundreds of thousands of events in a short period, that interval's list can still become very large. When both latency and size need to be bounded, use `bufferTimeout`.

## 4. Batching by count or time with `bufferTimeout`

`bufferTimeout(int maxSize, Duration maxTime)` closes a batch when either of two conditions is met:

- The batch has reached `maxSize` elements.
- The batch's `maxTime` duration has elapsed.

Whichever condition occurs first triggers emitting the batch. Then, a new batch begins.

```java
Flux<List<Event>> batches = eventSource
    .bufferTimeout(100, Duration.ofMillis(500));
```

With this configuration, each batch contains at most 100 events and is emitted when 100 elements are reached or when 500 ms have passed while collecting. When the source completes, a non-empty final batch is emitted even if neither the count nor the time limit has been reached.

This is often a practical choice for systems receiving continuous events:

- Under high load, batches quickly reach 100 elements, taking advantage of bulk operations.
- Under low load, the timer emits the batch after at most the configured wait time, avoiding holding a few events for too long.

```mermaid
flowchart TD
    A[Receive element] --> B[Add to current buffer]
    B --> C{Reached maxSize?}
    C -->|Yes| E[Emit batch]
    C -->|No| D{Elapsed maxTime?}
    D -->|Yes| E
    D -->|No| A
    E --> F[Open next batch]
    F --> A
```

`maxSize` bounds the number of elements in each batch. `maxTime` bounds the batch collection time under normal scheduler operation; it is not a hard real-time guarantee. When the timer thread is overloaded, actual emission times may be delayed.

## 5. Choosing among the three batching approaches

| Operator | Batch emission condition | Advantages | Limitations |
|---|---|---|---|
| `buffer(maxSize)` | Count reached or source completes | Predictable batch size | Low-traffic batches may wait a long time |
| `buffer(timespan)` | Time interval elapses or source completes | Bounds wait time on a cadence | No count-based upper bound on elements per batch |
| `bufferTimeout(maxSize, maxTime)` | Count reached, time elapsed, or source completes | Balances batch size and latency | Must tune both parameters and monitor load |

You can apply the following selection guidelines:

- Choose `buffer(maxSize)` if bulk operation requirements matter and the source emits data steadily.
- Choose `buffer(timespan)` if a timed emission cadence matters more than batch size and the source rate is controlled.
- Choose `bufferTimeout(maxSize, maxTime)` if you need both an element-count limit and a wait-time limit.

## 6. Schedulers and batch emission timing

Time-based batching operators require a scheduler to track deadlines. Reactor uses a default scheduler for timing operations; some overloads allow passing a custom scheduler when the application needs to control where the timer runs.

```java
Scheduler timerScheduler = Schedulers.newSingle("batch-timer");

Flux<List<Event>> batches = eventSource
    .bufferTimeout(
        100,
        Duration.ofMillis(500),
        timerScheduler
    );
```

An application-created scheduler must have its lifecycle managed and be disposed when the owning component shuts down. Do not create a new scheduler for every batch. If using the default scheduler, there is no need to manually dispose Reactor's global scheduler.

The scheduler determines the scheduling of timed batch emissions, while batch processing work can run on a different scheduler. If downstream performs blocking I/O, you can shift the processing step to `boundedElastic`:

```java
Flux<Receipt> receipts = eventSource
    .bufferTimeout(100, Duration.ofMillis(500))
    .publishOn(Schedulers.boundedElastic())
    .concatMap(batch -> blockingRepository.saveBatch(batch));
```

`publishOn` switches the buffer's output signals to the chosen scheduler. It does not change the batch-closing condition. If processing a batch takes longer than creating a batch, you must bound the pending work and measure latency, rather than assuming switching schedulers alone will solve overload.

## 7. Sequential, concurrent, and error handling for batches

After batching, downstream receives `List<T>`. You can choose how to process batches according to requirements:

```java
// Sequential: the next batch waits for the previous batch to complete.
Flux<SaveResult> sequential = source
    .bufferTimeout(200, Duration.ofSeconds(1))
    .concatMap(repository::saveBatch);

// Up to 4 batches processed concurrently.
Flux<SaveResult> concurrent = source
    .bufferTimeout(200, Duration.ofSeconds(1))
    .flatMap(repository::saveBatch, 4);
```

`concatMap` is suitable when ordering across batches must be preserved or when the target system should only receive one batch at a time. `flatMap` increases throughput when the target service supports parallel processing; results may be emitted in completion order rather than original batch order.

If a batch fails, the error signal terminates the subscription by default and subsequent batches are not processed. If you want to isolate errors per batch, place recovery handling inside the mapping function:

```java
Flux<BatchOutcome> outcomes = source
    .bufferTimeout(200, Duration.ofSeconds(1))
    .concatMap(batch -> repository.saveBatch(batch)
        .thenReturn(BatchOutcome.success(batch.size()))
        .onErrorResume(error -> auditFailedBatch(batch, error)
            .thenReturn(BatchOutcome.failure(batch.size(), error))));
```

The example assumes `saveBatch` returns `Mono<?>` and `auditFailedBatch` returns `Mono<Void>`. A batch's failure is recorded and converted into a `BatchOutcome`, allowing the pipeline to continue with the next batch. Only recover this way if business rules allow continuing after a batch fails; for system-wide errors or errors requiring rollback, let the error signal terminate the stream and handle it at the appropriate boundary.

## 8. Backpressure and memory bounds

When using `buffer`, downstream demand is counted in terms of output elements, which are batches. A request for one output element means requesting one batch, not a single element from the source. The operator must receive enough upstream data to build that batch and may hold elements in memory while waiting for the emission condition.

This has several consequences:

1. `buffer(maxSize)` bounds the number of elements in each batch, yet you still need to account for emitted batches waiting for downstream processing.
2. `buffer(timespan)` bounds the collection time, but does not bound the number of elements during a heavy burst.
3. `bufferTimeout(maxSize, maxTime)` bounds individual batch size and collection time, but does not automatically create an overall memory limit across all queues in the pipeline.
4. If the source cannot respect backpressure or keeps emitting rapidly, add an overflow policy, bound concurrency, or use appropriate durable storage.

For example, if each batch holds up to 500 elements but downstream allows 20 pending batches, the number of retained elements can far exceed 500. Account for element size, pending batch count, concurrency, and queues in schedulers or clients.

Do not choose `maxSize` and `maxTime` solely based on average throughput. Measure bursts, batch processing latency, payload sizes, and memory budgets. If data loss is unacceptable, choose a data-preserving strategy and explicit overflow handling.

## 9. Distinguishing `buffer` and `window`

`buffer` and `window` both group elements by count or time, but their output data types differ:

| Operator | Output type | How downstream consumes it |
|---|---|---|
| `buffer(...)` | `Flux<List<T>>` | Receives a collection that has been filled or closed |
| `window(...)` | `Flux<Flux<T>>` | Receives an inner Publisher and can process elements inside that window |

Example with buffer:

```java
Flux<List<Event>> batches = events.buffer(100);
```

Example with window:

```java
Flux<Flux<Event>> windows = events.window(100);
```

With `buffer`, downstream receives a list after the batch closes. With `window`, downstream receives an inner `Flux` representing a group of elements; it can subscribe to and process elements in the group reactively. Choose `buffer` when the target API needs a collection, such as `saveAll(List<T>)`. Choose `window` when you want to keep operations as a Publisher and process in a streaming fashion rather than building a collection first.

## 10. Testing count-based and time-based batching

### Testing by count

With a finite source, you can verify both full batches and the remaining final batch:

```java
StepVerifier.create(Flux.range(1, 8).buffer(3))
    .expectNext(List.of(1, 2, 3))
    .expectNext(List.of(4, 5, 6))
    .expectNext(List.of(7, 8))
    .verifyComplete();
```

### Testing by time with virtual time

Avoid using `Thread.sleep` to test timers because tests become slow and dependent on machine load. Use `StepVerifier.withVirtualTime` to advance the virtual clock:

```java
TestPublisher<Integer> source = TestPublisher.create();

StepVerifier.withVirtualTime(() ->
        source.flux().bufferTimeout(10, Duration.ofSeconds(1))
    )
    .then(() -> source.next(1, 2, 3))
    .thenAwait(Duration.ofSeconds(1))
    .expectNext(List.of(1, 2, 3))
    .then(source::complete)
    .verifyComplete();
```

In this example, `maxSize` is 10 so three elements are not enough to close the batch by count. `thenAwait` advances the virtual clock by one second to verify the buffer is emitted due to timeout. Then the source completes. `TestPublisher` lets you actively emit data in the test, while the supplier passed to `withVirtualTime` creates the timing operator after the virtual scheduler has been installed.

Also add tests for an empty source, a source completing mid-batch, a source erroring while collecting, a batch reaching exact `maxSize`, and downstream cancelling the subscription. For concurrent processing, verify concurrency limits and result ordering as required.

## 11. Common mistakes

| Mistake | Consequence | Resolution |
|---|---|---|
| Using only `buffer(maxSize)` for low-rate sources | The final batch may wait very long to gather enough elements | Use `bufferTimeout` for an emission deadline |
| Using only `buffer(Duration)` for bursty sources | A single batch can hold too many elements | Use `bufferTimeout` to set a size limit |
| Assuming `maxSize` bounds total pipeline memory | Many batches may be waiting or processing concurrently | Bound concurrency and monitor queues |
| Using unbounded `flatMap` to save batches | Too many concurrent requests overload the target service | Set explicit concurrency or use `concatMap` |
| Confusing `buffer` with `window` | Choosing the wrong data type for the next processing step | Use `buffer` for collections, `window` for inner Publishers |
| Not handling partial final batches | Remaining data may be misinterpreted when the source completes | Test and design partial-batch handling |
| Using `Thread.sleep` in tests | Tests are slow and flaky | Use `StepVerifier.withVirtualTime` |

## 12. Selection workflow

When you need to group data into batches, determine:

1. **What is the maximum batch size?** Choose based on target API limits, bulk operation cost, and memory budget.
2. **How long can a batch wait at most?** If latency must be bounded, use `bufferTimeout` or time-based buffering.
3. **Can the source emit bursts?** If so, bound each batch size and control overall queues.
4. **Should batches be processed sequentially or concurrently?** Use `concatMap` for sequential, `flatMap` with bounded concurrency for parallel.
5. **What if a batch fails?** Decide whether to stop the whole pipeline or record the error per batch and continue.
6. **Does downstream need a collection or an inner stream?** Choose `buffer` for a collection or `window` for an inner Publisher.
7. **Can timing conditions be tested?** Use virtual time to verify timeout-triggered batches and the final batch on source completion.

`buffer` turns an element stream into batches suitable for bulk operations. Count-based batching optimizes batch size, time-based batching controls latency, and `bufferTimeout` combines both. When paired with clear backpressure, concurrency, and error-handling policies, the pipeline can improve processing efficiency while keeping memory and behavior under control as load changes.
