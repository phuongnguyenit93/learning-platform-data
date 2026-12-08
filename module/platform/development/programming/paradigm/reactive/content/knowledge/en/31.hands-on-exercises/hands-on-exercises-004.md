# Reading Data in Batches and Handling a Slow Consumer

In a data synchronization task, a source may read thousands of records faster than a target service can write them. Sending each record in a separate request drives up network and round-trip overhead. Collecting all data into a single list can grow memory usage uncontrollably. Processing everything concurrently without limits can overload the target service or exhaust connection pools.

This exercise builds a Reactor pipeline that reads pending orders, groups them into batches bounded by size and maximum wait time, and sends them one by one to an intentionally slow consumer. You will use `Flux`, `bufferTimeout`, `limitRate`, `concatMap`, and `StepVerifier` to regulate read pacing, bound in-flight work, and verify behavior when downstream is slow.

## 1. Scenario and Requirements

A system needs to archive old orders to an archive service. The repository can emit a `Flux<Order>` from the database. The archive service accepts a list of orders per request and takes around 200 ms to process a batch.

The design must satisfy:

- Each batch contains at most 100 orders.
- If 100 orders have not yet accumulated, flush the batch after at most 500 ms so the first records are not held too long.
- Process only one batch at a time to preserve order and limit load on the archive service.
- Read according to pipeline demand, avoiding loading the entire result set into memory.
- If writing a batch exceeds 3 seconds, emit a timeout for error handling.
- Mark a batch as completed only after the archive service confirms success.

Overall flow:

~~~mermaid
flowchart LR
    A[Database Flux<Order>] --> B[limitRate]
    B --> C[bufferTimeout]
    C --> D[concatMap: one active batch]
    D --> E[Slow archive service]
    E --> F[Receipt]
~~~

`bufferTimeout` handles batching; `concatMap` limits active inner publishers; demand propagates upstream from the consumer to the source. These three mechanisms complement one another.

## 2. Preparing Data Types and Contracts

Start with minimal data types:

~~~java
import java.math.BigDecimal;
import java.time.Duration;
import java.util.List;

import reactor.core.publisher.Flux;
import reactor.core.publisher.Mono;

record Order(long id, String customerId, BigDecimal total) {}

record ArchiveReceipt(int accepted, long lastOrderId) {}

interface OrderRepository {
    Flux<Order> findPendingOrders();
}

interface ArchiveClient {
    Mono<ArchiveReceipt> archive(List<Order> orders);
}
~~~

The repository returns `Flux<Order>` so the database adapter can emit rows according to demand. The archive client returns `Mono<ArchiveReceipt>` because each batch submission produces a single confirmation receipt or an error.

In a real application, `findPendingOrders()` should use a query with a stable ordering, such as by primary key. For large datasets, configure the driver fetch size or use keyset pagination. Reactor's `limitRate` throttles requests between publishers; it does not automatically configure the database driver's fetch size.

## 3. Creating the Read and Batching Pipeline

First, write a pipeline that only groups data:

~~~java
Flux<List<Order>> batches = repository.findPendingOrders()
    .bufferTimeout(100, Duration.ofMillis(500));
~~~

`bufferTimeout(100, Duration.ofMillis(500))` emits a batch when either condition occurs:

- The batch already holds 100 orders.
- 500 ms have elapsed since the batch began waiting for data.

If the source completes while the final batch has fewer than 100 elements, the remaining elements are still emitted as a final batch. Therefore, the consumer must accept batches smaller than the maximum size.

To inspect the output clearly, try a finite source:

~~~java
Flux<List<Integer>> batches = Flux.range(1, 7)
    .buffer(3);
~~~

This source produces three batches: `[1, 2, 3]`, `[4, 5, 6]`, and `[7]`. `buffer(3)` groups purely by size; `bufferTimeout` adds a time condition so a batch does not wait indefinitely when the source emits slowly.

Do not use `collectList()` on a large source. `collectList()` emits a single list only when upstream completes and holds all elements in memory. `bufferTimeout` retains data in smaller chunks, suited for continuous processing pipelines.

## 4. Throttling Requests from the Source

Add `limitRate` before the batching step:

~~~java
Flux<List<Order>> batches = repository.findPendingOrders()
    .limitRate(128)
    .bufferTimeout(100, Duration.ofMillis(500));
~~~

`limitRate(128)` splits large downstream requests into smaller upstream request batches according to Reactor's replenishment policy. It does not limit the total number of orders read. Nor does it replace database fetch size or pagination.

When the source is a Reactive Streams–compliant publisher, requests propagate upstream so the source emits only as much data as the pipeline can consume. If the source is a callback API or hot source that cannot slow down, you need a dedicated policy for data arriving while downstream lacks demand: a bounded buffer with explicit overflow handling, dropping if business rules allow, or writing to a durable queue.

Do not add an unbounded `onBackpressureBuffer()` to hide a slow consumer. An unbounded buffer merely delays when overload appears and can cause heap usage to grow continuously.

## 5. Processing One Batch at a Time

Suppose the archive service takes 200 ms to write each batch. `concatMap` advances to the next batch only after the current batch's inner publisher completes:

~~~java
Flux<ArchiveReceipt> receipts = repository.findPendingOrders()
    .limitRate(128)
    .bufferTimeout(100, Duration.ofMillis(500))
    .concatMap(batch -> archiveClient.archive(batch), 1);
~~~

The parameter `1` sets `concatMap`'s prefetch to a small value. `concatMap` preserves batch order and keeps only one inner publisher active at a time. When the archive service is slow, downstream does not yet request the next batch; demand propagates upstream through the operators to the source.

Do not replace `concatMap` with unbounded `flatMap`. `flatMap` can subscribe to many archive requests simultaneously and emit receipts in completion order. If batches are independent and the target service tolerates concurrency, you may use `flatMap` with an explicit limit, such as:

~~~java
Flux<ArchiveReceipt> receipts = batches.flatMap(
    batch -> archiveClient.archive(batch),
    4
);
~~~

A concurrency of 4 allows at most four inner publishers to be active simultaneously per the operator's contract. Measure connection pools, rate limits, and target service capacity before increasing the number. If receipt order must be preserved, `concatMap` is the simpler choice.

## 6. Completing the Service with Timeout and Observability

Encapsulate constants and the pipeline inside a service:

~~~java
import java.time.Duration;
import java.util.List;

import reactor.core.publisher.Flux;
import reactor.core.publisher.Mono;

class OrderArchiveService {
    private static final int BATCH_SIZE = 100;
    private static final int SOURCE_RATE = 128;
    private static final Duration MAX_BATCH_WAIT =
        Duration.ofMillis(500);
    private static final Duration ARCHIVE_TIMEOUT =
        Duration.ofSeconds(3);

    private final OrderRepository repository;
    private final ArchiveClient archiveClient;

    OrderArchiveService(
            OrderRepository repository,
            ArchiveClient archiveClient) {
        this.repository = repository;
        this.archiveClient = archiveClient;
    }

    Flux<ArchiveReceipt> archivePendingOrders() {
        return repository.findPendingOrders()
            .limitRate(SOURCE_RATE)
            .bufferTimeout(BATCH_SIZE, MAX_BATCH_WAIT)
            .concatMap(this::archiveBatch, 1)
            .checkpoint("order-archive.batch-pipeline");
    }

    private Mono<ArchiveReceipt> archiveBatch(List<Order> batch) {
        return archiveClient.archive(List.copyOf(batch))
            .switchIfEmpty(Mono.error(
                new IllegalStateException("Archive completed without a receipt")
            ))
            .flatMap(receipt -> {
                if (receipt.accepted() != batch.size()) {
                    return Mono.error(new IllegalStateException(
                        "Archive accepted " + receipt.accepted()
                            + " of " + batch.size() + " orders"
                    ));
                }
                return Mono.just(receipt);
            })
            .timeout(ARCHIVE_TIMEOUT);
    }
}
~~~

`List.copyOf(batch)` converts the batch into an unmodifiable list before passing it to the client. This prevents a consumer from accidentally mutating a collection created by the pipeline.

The service requires a receipt and verifies that the accepted count matches the batch size before emitting the receipt downstream. A `Mono.empty()` or a receipt confirming only part of the batch becomes an error, so the caller cannot mistake empty completion for successful archival.

`timeout` bounds the wait time for an archive response. On timeout, downstream receives `TimeoutException` and the inner publisher's subscription is cancelled. That does not guarantee the archive server has stopped processing the request; if the request already reached the server, the operation may still run. Therefore, the archive endpoint should support an idempotency key—such as an ID range key or batch ID—so retries do not create duplicate records.

`checkpoint` adds a named marker to the assembly traceback to aid diagnostics when the pipeline fails. Place checkpoints only at meaningful boundaries; there is no need to add them to every operator.

## 7. Why Does the Pipeline Prevent a Slow Consumer from Exhausting Memory?

While `archiveBatch` is running, `concatMap` does not advance to the next inner publisher. If the repository supports backpressure, upstream data requests are throttled according to what the pipeline can process. Operators can still retain a bounded amount of internal data to form batches or stage upcoming elements, so you need to control batch size, prefetch, and driver fetch size together.

Distinguish the limits:

| Mechanism | What does it limit? | What does it NOT guarantee? |
| --- | --- | --- |
| `bufferTimeout(100, 500 ms)` | Up to 100 elements per batch; time-based flush | Does not bound all queues inside drivers or the application |
| `concatMap(..., 1)` | Sequential inner publisher execution with small prefetch | Does not control database fetch size |
| `limitRate(128)` | Splits upstream requests into batches | Does not limit total element count |
| Database fetch size | Rows fetched by driver per round trip, driver-dependent | Does not limit queues at the archive client |
| Pagination | Size of one query page | Does not automatically throttle consumer write speed |

A backpressure-capable pipeline does not mean every underlying component can pause or throttle. Check each adapter and driver configuration.

## 8. Testing Batch Behavior with StepVerifier

Verify that a finite source produces batches of the expected sizes and retains the remainder:

~~~java
import java.time.Duration;
import java.util.List;

import org.junit.jupiter.api.Test;
import reactor.core.publisher.Flux;
import reactor.core.publisher.Mono;
import reactor.test.StepVerifier;

class BatchPipelineTest {
    @Test
    void emitsFullBatchesAndFinalPartialBatch() {
        Flux<List<Integer>> batches = Flux.range(1, 7)
            .bufferTimeout(3, Duration.ofSeconds(1));

        StepVerifier.create(batches)
            .expectNext(
                List.of(1, 2, 3),
                List.of(4, 5, 6),
                List.of(7)
            )
            .verifyComplete();
    }
}
~~~

The `range` source emits synchronously and completes quickly, so the final batch is flushed on source completion. The test does not need to wait one second.

Add a test verifying that a batch is flushed by time even before the source completes:

~~~java
StepVerifier.withVirtualTime(() ->
        Flux.concat(
            Flux.just(1, 2),
            Mono.delay(Duration.ofMillis(600))
                .thenMany(Flux.just(3))
        )
        .bufferTimeout(10, Duration.ofMillis(500))
    )
    .thenAwait(Duration.ofMillis(500))
    .expectNext(List.of(1, 2))
    .thenAwait(Duration.ofMillis(100))
    .expectNext(List.of(3))
    .verifyComplete();
~~~

The first two elements are emitted as a batch after 500 ms, before the third element arrives at 600 ms. The last element is flushed when the source completes. The test uses virtual time so there is no real-time waiting.

## 9. Simulating a Slow Consumer and Verifying Concurrency

Create a consumer that takes 100 ms per batch. Use `concatMap` to ensure only one batch is processed at a time:

~~~java
import java.time.Duration;
import java.util.concurrent.atomic.AtomicInteger;

import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.assertEquals;

import reactor.core.publisher.Flux;
import reactor.core.publisher.Mono;
import reactor.test.StepVerifier;

class SlowConsumerTest {
    @Test
    void processesOnlyOneBatchAtATime() {
        AtomicInteger inFlight = new AtomicInteger();
        AtomicInteger maxInFlight = new AtomicInteger();

        StepVerifier.withVirtualTime(() ->
                Flux.range(1, 6)
                    .buffer(2)
                    .concatMap(batch -> Mono.defer(() -> {
                        int active = inFlight.incrementAndGet();
                        maxInFlight.accumulateAndGet(active, Math::max);

                        return Mono.delay(Duration.ofMillis(100))
                            .thenReturn(batch.size())
                            .doFinally(signal ->
                                inFlight.decrementAndGet()
                            );
                    }), 1)
            )
            .thenAwait(Duration.ofMillis(300))
            .expectNext(2, 2, 2)
            .verifyComplete();

        assertEquals(1, maxInFlight.get());
        assertEquals(0, inFlight.get());
    }
}
~~~

`Mono.defer` increments the counter when the inner publisher is actually subscribed. `doFinally` decrements the counter on every termination path of the inner publisher. Virtual time lets three batches finish without waiting 300 ms in real time. The `maxInFlight == 1` assertion confirms that no two batches run simultaneously.

If you switch `concatMap` to `flatMap` with concurrency greater than one, the test can observe multiple concurrent batches. In that case, update assertions to match the new concurrency limit rather than assuming sequential execution.

## 10. Testing Archive Timeout and Errors

A batch can fail due to a timeout or an error from the archive service. Verify that errors propagate out of the pipeline:

~~~java
StepVerifier.withVirtualTime(() ->
        Mono.<ArchiveReceipt>never()
            .timeout(Duration.ofSeconds(3))
    )
    .thenAwait(Duration.ofSeconds(3))
    .expectError(java.util.concurrent.TimeoutException.class)
    .verify();
~~~

In the real service, if one batch fails, `concatMap` terminates the pipeline with an error by default and does not proceed to subsequent batches. This is usually safe when you need to know exactly which batch has not been acknowledged. If business rules allow continuing, handle errors inside the mapper with an explicit policy while recording failed batches for retry or reconciliation.

Do not use `onErrorResume(error -> Mono.empty())` to silently drop failed batches. Consumers would observe normal completion even though data was never archived.

## 11. Sources That Do Not Support Backpressure

Not every source is a throttleable publisher. A callback API can push events into the application at its own pace. For such sources, downstream `limitRate` does not slow down the callback producer.

Before connecting a push source into a pipeline, choose an explicit policy:

- **Bounded buffer:** hold at most N events and emit an error or trigger an overflow handler when full.
- **Drop:** discard events when capacity is unavailable, only when business rules allow data loss.
- **Latest:** keep only the newest state, suited for state telemetry rather than transaction history.
- **Durable queue/broker:** offload pressure to a persistent queue with a retention policy.

For business events that must not be lost, do not use drop or latest. Place data into a durable queue or require the producer to support acknowledgements and flow control.

## 12. Extension Exercises

After completing the basic pipeline, try these changes:

1. Reduce batch size from 100 to 20 and measure how much archive request count increases.
2. Reduce `MAX_BATCH_WAIT` from 500 ms to 100 ms; observe the count of small batches when the source emits slowly.
3. Replace `concatMap` with `flatMap` using concurrency 2; verify concurrent batches do not exceed the limit.
4. Make the archive service twice as slow; observe total completion time and waiting data volume.
5. Make the archive service fail on the second batch; determine which batch was acknowledged and which needs retry.
6. Add an idempotency key per batch and test sending the same batch twice.
7. Replace the repository source with a non-backpressured push callback; choose a bounded overflow policy.
8. If querying a large database, try keyset pagination and persist a checkpoint ID after each acknowledged batch.

### Completion Criteria

- Batches do not exceed the configured size.
- Final batches or timed-out batches are still emitted when they contain elements.
- Concurrent in-flight batches do not exceed the chosen limit.
- The pipeline does not use `collectList()` to hold the entire source.
- Archive timeouts and errors are exposed to the caller or recorded in a reconcilable retry mechanism.
- Cancellation and errors do not cause unacknowledged batches to be marked complete.
- Tests use `StepVerifier`, without `Thread.sleep` for time synchronization.

## 13. Common Pitfalls When Reading Batches with a Slow Consumer

- **Collecting everything into `collectList()`:** holds all data in heap and emits only when the source completes.
- **Using an unbounded buffer:** a producer faster than the consumer causes the queue to grow endlessly.
- **Sending every batch with unbounded `flatMap`:** generates too many concurrent requests and can exhaust pools.
- **Confusing `limitRate` with fetch size:** Reactor's request window and database driver fetching are two different layers.
- **Using only `buffer(n)` on sparse sources:** the final batch may wait until source completion to emit; use `bufferTimeout` if time-based flushing is needed.
- **Assuming timeouts definitely stop the server:** timeout cancels the upstream subscription, but the server may already have received and executed the request.
- **Retrying write batches without idempotency:** can write duplicates if an earlier attempt succeeded while the response was lost.
- **Swallowing errors so the pipeline continues:** unarchived data may be skipped with no recovery state.
- **Holding a single transaction for the whole long-running process:** connections and locks can be held too long; prefer short per-batch transactions when business rules allow.

## 14. Exercise Summary

A batched reading pipeline must balance batch size, wait time, and consumer speed. `bufferTimeout` forms batches bounded by element count or time; `limitRate` throttles requests to the source; `concatMap` processes sequentially and bounds active inner publishers; `StepVerifier` verifies batching, concurrency, timeouts, and terminal signals. When the consumer is slow, allow backpressure to propagate to the source if the adapter supports it; if the source is push-only, set a buffer bound or use a durable queue with a concrete overflow policy. For writes with side effects, use idempotency and record progress only after receiving a successful acknowledgement. These choices keep memory usage, target service load, and data state within predictable bounds for large-data workloads.
