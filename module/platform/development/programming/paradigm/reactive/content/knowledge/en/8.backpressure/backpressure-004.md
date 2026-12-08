# Batched Demand, Prefetch, and Batch Size Tuning

Backpressure allows a Subscriber to signal how much data it is ready to receive via `request(n)`. In real applications, requesting one element at a time can incur high coordination overhead; requesting a sufficient amount in batches often reduces communication cost and keeps the processing flow steady.

Project Reactor provides related mechanisms that solve different tasks:

- **Batched demand:** the Subscriber calls `request(n)` to ask for an additional group of up to `n` elements.
- **Prefetch:** an operator requests a quantity of elements from upstream ahead of time and holds them in an internal queue so downstream can consume them gradually.
- **Buffering elements into batches:** an operator groups multiple elements into a collection or batch before forwarding.
- **Batch size tuning:** selecting demand size, prefetch, or elements per batch based on processing capacity, latency, and resource limits.

These concepts are related but not synonymous. Understanding the boundaries between them helps avoid oversized queues, increased latency, or memory pressure when processing data streams.

## 1. Why is batched demand useful?

Suppose a Subscriber reads events from a data source and processes each event. If it calls `request(1)` after every element, the Publisher receives many small requests. In a pipeline with multiple asynchronous stages, these coordination cycles can increase overhead.

Instead, the Subscriber can request 32 elements at once, process that group, and then request the next group. Demand is still counted in elements, but the requests are grouped into batches.

~~~mermaid
sequenceDiagram
    participant S as Subscriber
    participant P as Publisher

    S->>P: request(3)
    P-->>S: onNext(A)
    P-->>S: onNext(B)
    P-->>S: onNext(C)
    S->>P: request(3)
    P-->>S: onNext(D)
    P-->>S: onNext(E)
    P-->>S: onNext(F)
~~~

In the diagram, the Subscriber requests three elements at a time. If the source terminates early, the Publisher may emit fewer elements than requested. If the source temporarily has no data, the Subscriber may have to wait for the next element. Unused demand is retained; multiple `request(n)` calls accumulate into the outstanding demand.

Batched demand is useful when:

- Coordination overhead per request is significant.
- The Subscriber naturally processes data in groups.
- The source can supply data faster than processing speed, yet the Subscriber still wants to bound the number of permitted emissions.
- A balance is needed between throughput, latency, and pending data volume.

Batched demand does not mean the Publisher must pack elements into a list. Each `onNext(value)` still carries an individual element. To group payloads into a list, operators such as `buffer` or `bufferTimeout` are required.

## 2. Actively requesting in batches with BaseSubscriber

Reactor's convenience `subscribe(...)` overloads effectively request unbounded demand. When you need to control how many elements are requested, you can implement `BaseSubscriber` and call `request(n)` in batches.

The following example requests 32 elements initially. Only after processing all 32 elements of the current batch does the Subscriber request the next batch:

~~~java
import org.reactivestreams.Subscription;
import reactor.core.publisher.BaseSubscriber;
import reactor.core.publisher.Flux;

final class BatchedSubscriber extends BaseSubscriber<OrderEvent> {
    private final int batchSize;
    private int remainingInBatch;

    BatchedSubscriber(int batchSize) {
        if (batchSize <= 0) {
            throw new IllegalArgumentException("batchSize must be greater than 0");
        }
        this.batchSize = batchSize;
    }

    @Override
    protected void hookOnSubscribe(Subscription subscription) {
        requestNextBatch();
    }

    @Override
    protected void hookOnNext(OrderEvent event) {
        process(event);

        remainingInBatch--;
        if (remainingInBatch == 0) {
            requestNextBatch();
        }
    }

    private void requestNextBatch() {
        remainingInBatch = batchSize;
        request(batchSize);
    }

    private void process(OrderEvent event) {
        // Process a single event.
    }
}

Flux<OrderEvent> events = eventSource.events();
events.subscribe(new BatchedSubscriber(32));
~~~

`remainingInBatch` counts the elements left in the current demand batch. The Subscriber requests more only after finishing the requested group. Because `hookOnNext` callbacks are serialized by the Reactive Streams contract, this simple counter works for the example.

Two points to keep in mind:

- Batched demand bounds the number of requested elements; it does not guarantee the source always has that many elements available.
- If `process(event)` starts asynchronous work and returns immediately, this example only limits the number of callbacks received, not the number of running asynchronous tasks. For asynchronous processing, tie requesting the next batch to when the group of tasks actually completes.

Do not call `request(batchSize)` after every `onNext` if the intent is batched demand. Doing so adds demand on every element and can cause total demand to grow unboundedly.

## 3. limitRate: splitting demand into upstream batches

In a Reactor pipeline, you usually do not need to write a custom Subscriber to split demand. The `limitRate` operator throttles how much demand downstream propagates upstream.

~~~java
import reactor.core.publisher.Flux;

Flux<OrderEvent> controlled = eventSource.events()
    .limitRate(64);
~~~

`limitRate(64)` splits large downstream requests into upstream request batches bounded by a high tide of 64. When the number of consumed elements reaches the replenishment threshold, Reactor requests more elements from upstream.

With the single-argument high-tide overload, Reactor uses a default low-tide threshold equal to about 75% of the high tide to replenish demand before the current batch runs dry.

You can specify both high tide and low tide:

~~~java
import reactor.core.publisher.Flux;

Flux<OrderEvent> controlled = eventSource.events()
    .limitRate(64, 16);
~~~

| Parameter | Role |
|---|---|
| `highTide` | Bounds the upstream request amount per batch. |
| `lowTide` | Consumed threshold at which Reactor requests more elements. |

With `limitRate(64, 16)`, the operator can request up to 64 elements in a batch and replenish demand when consumption reaches the low-tide threshold. Choosing a low tide smaller than the high tide creates lead time to fetch more data before the queue empties.

If `limitRate(64, 0)` is used, low-tide replenishment is disabled; the next request batch is sent only after the current batch's demand is completely consumed. This is a stricter batching mode that can increase the risk of downstream waiting when the source has latency.

`limitRate` regulates demand. It does not collect elements into a collection and is not a per-second rate limiter. Limiting requests per unit of time is a separate rate-limiting problem.

## 4. Prefetch: pre-loading data for downstream operators

Prefetch is the number of elements an operator requests ahead of time from upstream to hold ready in an internal queue. The goal is for downstream to have data to continue processing while upstream generates more data.

For example, `publishOn` shifts downstream operator execution to another scheduler and uses a queue to connect the two sides:

~~~java
import reactor.core.publisher.Flux;
import reactor.core.scheduler.Schedulers;

Flux<OrderEvent> processed = eventSource.events()
    .publishOn(Schedulers.parallel(), 32)
    .map(this::calculate);
~~~

The parameter `32` is the prefetch of `publishOn`. The operator can request a batch of elements from upstream ahead of time, place them in a queue, and emit them to downstream according to demand. As the queue is consumed down to the replenishment threshold, it requests more data.

Prefetch reduces idle gaps between processing stages, especially when upstream and downstream run on different schedulers. However, an overly large prefetch can:

- Increase memory used by internal queues.
- Hold data longer before processing, increasing latency.
- Cause many already-requested elements to continue flowing through intermediate stages after downstream demand drops.
- Mask a slow downstream by accumulating more queued data.

An overly small prefetch can also cause downstream to wait frequently for upstream to fetch more data, lowering throughput when the source has latency.

Therefore, prefetch is a tuning parameter balancing pipeline utilization against queued data in memory.

## 5. Prefetch in flatMap and combining operators

`flatMap` can run multiple inner Publishers concurrently. Two parameters are commonly tuned: concurrency and prefetch:

~~~java
import reactor.core.publisher.Flux;

Flux<Receipt> receipts = orderIds
    .flatMap(
        id -> paymentClient.charge(id),
        8,
        16
    );
~~~

In the example:

- `concurrency = 8` caps the maximum number of concurrently subscribed inner Publishers.
- `prefetch = 16` controls how many elements are requested ahead of time from each inner Publisher.

If an inner Publisher emits only a single result such as `Mono<Receipt>`, each branch usually holds only one element. For inner Publishers emitting multiple elements, prefetch affects how much data is pre-requested from each branch.

Concurrency and prefetch can multiply the amount of pending data. A rough initial estimate for data from active branches is concurrency multiplied by prefetch; this is only an estimate, as there are also queues upstream, in `publishOn`, and in other operators.

If downstream processes slowly, increasing both concurrency and prefetch at once can cause memory to grow rapidly. Tune one parameter at a time and measure pending elements, latency, and throughput.

Other operators also have prefetch parameters:

~~~java
import reactor.core.publisher.Flux;

Flux<Receipt> ordered = orderIds
    .flatMapSequential(
        id -> paymentClient.charge(id),
        8,
        16
    );
~~~

`flatMapSequential` runs inner Publishers concurrently while emitting results in source order. Preserving order may cause results from branches that finish early to wait for preceding branches; the result queue must therefore be factored in when selecting concurrency and prefetch.

With `concatMap`, inner Publishers are processed sequentially; the prefetch parameter controls how many outer source elements are pre-requested while waiting for processing. Choose the operator based on ordering requirements and parallelism before tuning prefetch.

## 6. Grouping elements into batches with buffer

If the target service supports writing multiple records in a single call, splitting demand into batches is not enough. You need to group elements into a collection for batch submission.

`buffer(n)` collects up to `n` elements into a list and emits that list:

~~~java
import java.util.List;
import reactor.core.publisher.Flux;

Flux<List<OrderEvent>> batches = eventSource.events()
    .buffer(100);
~~~

When the source has enough data, downstream receives lists of 100 events. If the source completes when the last batch has fewer than 100 elements, `buffer(100)` still emits the final batch containing the remaining elements.

If batches need to be emitted either upon reaching a size or after waiting too long, use `bufferTimeout`:

~~~java
import java.time.Duration;
import java.util.List;
import reactor.core.publisher.Flux;

Flux<List<OrderEvent>> batches = eventSource.events()
    .bufferTimeout(100, Duration.ofMillis(250));
~~~

This operator emits a batch when 100 elements are reached or when 250 ms elapses. It prevents small batches from waiting too long during low traffic.

It can be combined with asynchronous writes:

~~~java
import java.time.Duration;
import java.util.List;
import reactor.core.publisher.Flux;

Flux<Void> writes = eventSource.events()
    .bufferTimeout(100, Duration.ofMillis(250))
    .filter(batch -> !batch.isEmpty())
    .flatMap(
        batch -> repository.saveAll(batch),
        4,
        1
    );
~~~

In the example, each batch holds up to 100 events; at most four batch write operations run concurrently. The prefetch for each write Publisher is set to 1 because each batch is treated as a single unit of work. Adjust concurrency according to connection pool limits and database load capacity.

Note: `buffer` changes the downstream element type from `OrderEvent` to `List<OrderEvent>`. It does not replace the demand protocol. Backpressure still propagates through the operator, while keeping batches in memory is part of the cost to account for.

## 7. Choosing batch size by latency and processing capacity

No single batch size fits every source and system. Small batches reduce latency and memory held per batch, but can increase the number of service calls. Large batches reduce call counts and often improve throughput, but increase the wait time to assemble a batch and the cost when a batch fails.

| Batch size | Benefits | Costs or risks |
|---|---|---|
| Small | Fast response, little memory per batch, easier small-scope retries. | Many calls, high communication overhead. |
| Medium | Balances throughput, latency, and memory in many cases. | Requires measurement to find the right threshold. |
| Large | Fewer calls, leverages bulk operations well. | High memory usage, increased assembly latency, and higher retry cost. |

A practical process for selecting batch size:

1. Start with a small size, such as 32 or 64 elements.
2. Measure throughput, processing time per batch, end-to-end latency, and pending element count.
3. Increase batch size incrementally if service-call overhead is significant and memory headroom remains.
4. Decrease batch size if latency rises, memory approaches limits, or a single batch takes too long to process.
5. Re-evaluate when traffic, payload size, or target service capacity changes.

Set an upper bound on batch size. A batch with a fixed element count can still consume substantial memory if each element carries a large payload. In such cases, consider bounding by total bytes or payload size in addition to element count.

## 8. Adjusting batch size dynamically under load

Batch size can be adjusted based on system state rather than using a fixed constant. For example, a system can shrink batches when database latency rises and gradually increase them when the service runs smoothly.

A simple policy might use three tiers:

| Observed condition | Suggested batch size |
|---|---:|
| Low latency, short queue, CPU and connection pool headroom | 128 |
| Normal latency, moderate load | 64 |
| High latency or continuously growing queue | 16 |

These numbers only illustrate how to design a policy; measure in a realistic environment before applying.

For example, a controller can pick the next batch size based on the processing latency of the just-completed batch:

~~~java
import java.time.Duration;

final class BatchSizer {
    private int current = 64;

    int nextBatchSize(Duration lastBatchLatency) {
        if (lastBatchLatency.compareTo(Duration.ofSeconds(1)) > 0) {
            current = Math.max(16, current / 2);
        } else if (lastBatchLatency.compareTo(Duration.ofMillis(200)) < 0) {
            current = Math.min(128, current + 16);
        }

        return current;
    }
}
~~~

This is a simple control policy, not an optimal algorithm. In real systems, use multiple signals rather than just the timing of a single batch:

- p95 or p99 latency of the target operation.
- Queue length and number of pending elements.
- Error, timeout, and retry rates.
- CPU, heap, and connection pool utilization.
- Input throughput compared to processing throughput.

Avoid changing batch size too frequently, as doing so can cause system oscillation. You can use evaluation intervals, step-size limits per adjustment, and hysteresis to keep the policy stable.

Reactor does not automatically resize batches from these metrics. The application must build the adaptive policy and wire it into how demand is issued or how batches are formed. For example, a custom Subscriber can use `BatchSizer` to choose how many elements to request next; a batching pipeline can select batch configuration per stage or per partition.

## 9. Coordinating batched demand, prefetch, and buffering

A pipeline may have multiple layers holding data simultaneously:

~~~mermaid
flowchart LR
    A["Source Publisher"] --> B["limitRate: split requests"]
    B --> C["publishOn: prefetch queue"]
    C --> D["bufferTimeout: assemble batch"]
    D --> E["flatMap: concurrency + prefetch"]
    E --> F["Subscriber / target service"]
~~~

Each layer serves a purpose:

- `limitRate` throttles the demand propagated upstream.
- `publishOn` prefetches data and switches execution to another scheduler.
- `bufferTimeout` groups elements into batches for downstream group processing.
- `flatMap` controls the number of concurrently active inner Publishers and the data prefetched from each branch.

The queues across these layers can add up. For example, if `publishOn` has prefetched data and `bufferTimeout` continues holding elements while waiting for a full batch, the total number of elements inside the pipeline can exceed any single prefetch parameter.

When analyzing memory, account for:

- Elements in each operator's queue.
- Batches waiting to be written.
- Active write operations and elements per batch.
- Average and maximum size of an individual element.
- Number of concurrent subscribers or partitions.

Backpressure bounds the amount of data requested through the protocol, but it does not guarantee that every queue in the application has a fixed size. An operator may buffer proactively, a hot source may have its own policy, or a layer outside Reactive Streams may accumulate data. Inspect the entire pipeline and all integration boundaries.

## 10. Testing request and batch behavior

You can use `StepVerifier` to verify element counts and completion behavior. With a custom Publisher or `TestPublisher`, you can observe the Subscriber requesting data in batches.

Example testing batches from `buffer`:

~~~java
import java.util.List;
import org.junit.jupiter.api.Test;
import reactor.core.publisher.Flux;
import reactor.test.StepVerifier;

@Test
void bufferGomPhanTuThanhCacLo() {
    StepVerifier.create(Flux.range(1, 5).buffer(2))
        .expectNext(List.of(1, 2))
        .expectNext(List.of(3, 4))
        .expectNext(List.of(5))
        .verifyComplete();
}
~~~

The test confirms that the final batch is emitted upon source completion even though it contains only one element.

You can test batch emission timing for `bufferTimeout` using virtual time:

~~~java
import java.time.Duration;
import java.util.List;
import org.junit.jupiter.api.Test;
import reactor.core.publisher.Flux;
import reactor.test.StepVerifier;

@Test
void bufferTimeoutPhatBatchKhiHetThoiGian() {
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
}
~~~

The source emits two elements and remains open. Because the batch has not reached three elements, `bufferTimeout` emits the list after one second elapses. Virtual time enables testing without waiting in real time.

When exact demand needs to be verified, use a custom Subscriber or `BaseSubscriber` that records request calls. You can also use `TestPublisher` to control emission timing and verify downstream never receives more than demand.

Cases to include in the test suite:

- A full batch is emitted immediately upon reaching maximum size.
- A partial final batch is emitted when the source completes.
- A batch is emitted on timeout even when under full size.
- Downstream cancellation stops batch assembly and propagates cancellation upstream.
- Upstream errors are propagated or handled according to the chosen policy.
- Concurrency bounds the number of active batch operations.
- Adaptive batch sizing stays within configured minimum and maximum bounds.

## 11. Choosing the right mechanism

When designing a pipeline, start from the question you need to solve:

| Need | Mechanism to consider |
|---|---|
| Request upstream in batches | `BaseSubscriber` with `request(n)` or `limitRate` |
| Pre-load data across schedulers | `publishOn(..., prefetch)` |
| Process multiple inner Publishers concurrently | `flatMap(mapper, concurrency, prefetch)` |
| Group multiple elements into a collection | `buffer(n)` |
| Group by size or elapsed time | `bufferTimeout(n, duration)` |
| Limit the number of requested elements | Bounded demand and appropriate backpressure operators |
| Adapt batches dynamically under load | Application-level control policy driven by metrics |

Batched demand, prefetch, and buffering are three complementary tools. `request(n)` decides how many elements the Subscriber allows to be emitted; prefetch helps operators prepare data so the pipeline waits less; buffering groups multiple elements into one unit of work. Tuning batch sizes should be guided by throughput, latency, and the memory limits of the entire pipeline.

In the Java reactive ecosystem, coordinating these mechanisms properly allows handling high event volumes efficiently while keeping control over the data flowing through the system. This is an essential part of designing `Mono` and `Flux` pipelines with explicit backpressure that can be observed and tuned to real workloads.
