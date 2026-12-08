# flatMapSequential: Concurrent Processing with Ordered Emission

In a reactive pipeline, each input element may need to call another Publisher to fetch additional data. If those calls complete with different latencies, results can arrive out of the original order. Sometimes we want to leverage concurrent processing to increase throughput while still preserving the result order matching the input stream.

Project Reactor provides `flatMapSequential` for that scenario. The operator subscribes to inner Publishers concurrently within a configured limit, while keeping the emitted results in the order of the source elements that created them.

For example, a system receives order IDs in the sequence `ORD-101`, `ORD-102`, `ORD-103`. Each ID needs to call a service to retrieve processing history. The service might return results for the third order before the first order. If the UI or report-exporting step requires input order, `flatMapSequential` lets requests run concurrently while still emitting the result groups in order of the orders.

## 1. Problem: completion out of input order

Suppose the source emits three order IDs in order:

~~~java
Flux<String> orderIds = Flux.just(
    "ORD-101",
    "ORD-102",
    "ORD-103"
);
~~~

Each ID is turned into an asynchronous call:

~~~java
Flux<OrderSummary> summaries = orderIds
    .flatMap(id -> orderService.loadSummary(id));
~~~

`flatMap` subscribes to multiple inner Publishers and emits results as soon as they arrive. If the call for `ORD-103` completes before `ORD-101`, `ORD-103`'s result can appear first. This is the intended behavior of `flatMap`; the operator prioritizes merging results and does not guarantee source ordering.

In some flows, completion order does not matter. However, in scenarios such as building a report in event order, emitting data groups in request order, or pairing results with input order, out-of-order results can complicate downstream layers.

`flatMapSequential` solves this requirement by allowing multiple inner Publishers to be active at the same time, and then arranging result emission according to the order of the source elements that produced each inner Publisher.

## 2. How flatMapSequential works

General form:

~~~java
Flux<R> result = source.flatMapSequential(
    value -> createInnerPublisher(value),
    maxConcurrency,
    prefetch
);
~~~

The operator does three things:

1. Receives elements from the source Publisher in order.
2. Applies the mapper and subscribes to inner Publishers, up to `maxConcurrency` active branches.
3. Buffers results from later branches if needed, then emits them in the order of the branches corresponding to the source elements.

Suppose the source emits A, B, C. The inner Publishers may complete in the order C, B, A. `flatMapSequential` still emits the elements belonging to group A first, followed by group B and group C.

~~~mermaid
sequenceDiagram
    participant O as Outer Publisher
    participant A as Inner A
    participant B as Inner B
    participant C as Inner C
    participant D as Downstream

    O->>A: subscribe(A)
    O->>B: subscribe(B)
    O->>C: subscribe(C)
    B-->>B: completes early
    C-->>C: completes next
    A-->>A: completes last
    A-->>D: emit group A results
    B-->>D: emit buffered group B results
    C-->>D: emit buffered group C results
~~~

The diagram shows that result emission order can differ from the completion order of the inner Publishers. Branches B and C can finish early, yet their results are held until group A finishes emitting.

This means `flatMapSequential` does not sort results by value or by a business key. It preserves group order according to the element order of the source Publisher. If the source emits B then A, group B is still emitted before group A, regardless of alphabetical order or completion times.

## 3. Example: fetching details for multiple orders

Suppose each order can have multiple history events. The `auditClient.eventsFor(orderId)` service returns `Flux<AuditEntry>`. We want to load history for multiple orders at the same time, while keeping all events of an earlier order before emitting events of the next order.

~~~java
import reactor.core.publisher.Flux;

Flux<AuditEntry> orderedAudit = orderIds
    .flatMapSequential(
        auditClient::eventsFor,
        8,
        16
    );
~~~

In the example:

- `auditClient::eventsFor` creates an inner Publisher for each order ID.
- `8` is the limit on how many inner Publishers are subscribed concurrently.
- `16` is the prefetch for each inner Publisher.
- The result remains `Flux<AuditEntry>`.

Suppose the source emits `ORD-101`, `ORD-102`, `ORD-103`. The service might finish loading the history of `ORD-103` first, yet events for this order are held until preceding groups have been emitted. Downstream receives the groups in the order `ORD-101`, `ORD-102`, `ORD-103`.

If each source element produces only a single result—such as calling a service returning `Mono<OrderSummary>`—the operator is still useful:

~~~java
Flux<OrderSummary> orderedSummaries = orderIds
    .flatMapSequential(
        orderService::loadSummary,
        8,
        1
    );
~~~

With Mono inner Publishers, each branch has at most one data element. `maxConcurrency` still determines how many calls can be active concurrently; a prefetch of 1 suits one result per branch.

Types `OrderId`, `AuditEntry`, `OrderSummary`, and services in the examples are application-defined domain types.

## 4. Comparing flatMapSequential, flatMap, and concatMap

All three operators take a mapper that creates an inner Publisher, yet they differ in how they coordinate and emit results:

| Operator | Inner Publisher subscription | Result emission order | Characteristics |
|---|---|---|---|
| `flatMap` | Can subscribe to multiple branches concurrently | In order of result arrival | Prioritizes throughput and does not preserve source order. |
| `flatMapSequential` | Subscribes to multiple branches concurrently within limit | Follows source element order | May buffer results of branches that complete early. |
| `concatMap` | Processes inner Publishers one by one | Follows source element order | Moves to the next branch only after the previous branch completes. |

Example with the same mapper:

~~~java
Flux<Result> unordered = ids.flatMap(this::load);
Flux<Result> orderedConcurrent = ids.flatMapSequential(this::load);
Flux<Result> orderedSequential = ids.concatMap(this::load);
~~~

Choose the operator by requirement:

- Use `flatMap` when order does not matter and you want to merge results as soon as available.
- Use `flatMapSequential` when you want to process multiple branches concurrently while downstream needs source order.
- Use `concatMap` when processing must be sequential, such as when a later operation depends on state produced by the previous operation or when multiple simultaneous active calls are undesirable.

Preserving order does not mean running sequentially. `flatMapSequential` allows later branches to start and finish while an earlier branch is still running. This very capability improves resource utilization compared to `concatMap` for independent tasks.

## 5. Observing emission order with a timed example

We can simulate three calls with different latencies. Branch A takes 300 ms, B takes 100 ms, and C takes 50 ms. The inner Publishers can complete in the order C, B, A, yet the output remains A, B, C.

~~~java
import java.time.Duration;
import java.util.function.Function;
import reactor.core.publisher.Flux;
import reactor.core.publisher.Mono;

Function<String, Duration> delayFor = id -> switch (id) {
    case "A" -> Duration.ofMillis(300);
    case "B" -> Duration.ofMillis(100);
    default -> Duration.ofMillis(50);
};

Flux<String> ordered = Flux.just("A", "B", "C")
    .flatMapSequential(
        id -> Mono.delay(delayFor.apply(id)).thenReturn(id),
        3,
        1
    );
~~~

`Mono.delay` creates a Publisher that emits only after the specified duration. Because `maxConcurrency` is 3, all three branches can be subscribed without waiting for the previous branch to finish. Even though C and B complete first, results are emitted in the order A, B, C.

This can be verified with StepVerifier and virtual time:

~~~java
import java.time.Duration;
import org.junit.jupiter.api.Test;
import reactor.core.publisher.Flux;
import reactor.core.publisher.Mono;
import reactor.test.StepVerifier;

@Test
void flatMapSequentialGiuThuTuNguon() {
    StepVerifier.withVirtualTime(() ->
            Flux.just("A", "B", "C")
                .flatMapSequential(
                    id -> Mono.delay(
                            Duration.ofMillis(id.equals("A") ? 300 : 50)
                        ).thenReturn(id),
                    3,
                    1
                )
        )
        .thenAwait(Duration.ofMillis(300))
        .expectNext("A", "B", "C")
        .verifyComplete();
}
~~~

Passing a Supplier into `withVirtualTime` ensures the pipeline is created after the virtual scheduler is installed. The test verifies the final emission order; to verify actual concurrency in a system, you also need to inspect the active branch count or use an appropriate observability tool.

## 6. maxConcurrency: limiting active branches

`maxConcurrency` sets the maximum number of inner Publishers subscribed concurrently. This is an important limit when the mapper calls an external service, queries a database, or performs expensive work.

~~~java
Flux<EnrichedOrder> enriched = orders
    .flatMapSequential(
        order -> enrichmentService.enrich(order),
        6,
        8
    );
~~~

With `maxConcurrency = 6`, at most six inner Publishers can be active simultaneously. When one branch completes and a slot is freed, the operator can pull another source element and subscribe to the next branch.

If concurrency is too low, the pipeline may underutilize the target service's capacity. If too high, the application may generate too many concurrent requests, increasing pressure on connection pools, threads, memory, and dependent services.

Choose concurrency based on real limits:

- Load-handling capacity of the called service.
- Connection pool size and concurrent request limits.
- CPU or I/O cost of each branch.
- Size of data held in queues.
- p95/p99 latency and error rate as load grows.

Concurrency only limits the number of active inner Publishers. It does not automatically rate-limit per second and does not guarantee every branch uses its own thread. Execution depends on the inner Publishers and the schedulers they use.

## 7. prefetch and the order-preserving buffer

The `prefetch` parameter determines how many elements are requested in advance from each inner Publisher. For a branch emitting multiple elements, the operator can pre-request an amount of data and hold it in a queue while downstream consumes.

~~~java
Flux<AuditEntry> orderedAudit = orderIds
    .flatMapSequential(
        auditClient::eventsFor,
        8,
        32
    );
~~~

In the example, up to eight inner Publishers are active concurrently and each branch has a prefetch of 32. If the first branch is slow, subsequent branches can emit data into queues without being released downstream yet. This is the cost paid to preserve order.

An initial estimate for the amount of data requested from active branches is `maxConcurrency × prefetch`. This is not a strict bound on total pipeline memory, since there are also upstream queues, other operators, in-flight payloads, and internal data structures.

| Configuration | Typical impact |
|---|---|
| Low concurrency, low prefetch | Fewer concurrent requests and less buffered data; throughput may be low when I/O is slow. |
| High concurrency, low prefetch | Many branches running together, but each branch pre-requests fewer elements. |
| Low concurrency, high prefetch | Fewer active branches, but each branch can hold more elements. |
| High concurrency, high prefetch | Can increase throughput while increasing risk of data accumulation and memory pressure. |

Avoid increasing both parameters at once when tuning. Measure latency, throughput, pending element counts, and memory before changing configuration.

## 8. Head-of-line blocking: when the first branch is slow

Preserving order introduces an important consequence: a slow first branch can delay emitting results of later branches, even when those later branches have already finished.

This phenomenon is commonly called head-of-line blocking. For example:

- Branch A takes 2 seconds.
- Branch B takes 100 ms.
- Branch C takes 80 ms.

B and C finish early, but their results must wait for A. If B and C emit many elements, data can accumulate in internal queues.

~~~mermaid
flowchart TD
    A["Inner A: slow, running"] --> W["Order-preserving buffer area"]
    B["Inner B: completed"] --> W
    C["Inner C: completed"] --> W
    W --> O["Downstream: waits for A, then B, then C"]
~~~

This is not an operator bug. It is a direct consequence of the requirement to preserve order. If downstream does not genuinely need source order, `flatMap` may be a better fit and allow emitting B and C as soon as they are ready.

Some ways to mitigate the impact:

- Reduce the processing time of the first branch through query optimization or caching.
- Bound concurrency and prefetch to control the amount of data that can accumulate.
- Split the source into independent partitions if business rules only require ordering within each partition.
- Choose `flatMap` if ordering is not a business constraint.
- Use `concatMap` if strict sequential execution is required and multiple concurrent branches are unwanted.

Do not mechanically tack on a sort step at the end as a substitute. Sorting typically needs to hold many results until all data is known or clear sort boundaries exist; `flatMapSequential` preserves source stream order directly during emission.

## 9. Error handling in inner Publishers

By default, when an inner Publisher emits an error, the error is forwarded downstream and the remaining branches may be cancelled under the operator's fail-fast policy. This is appropriate when a single error makes the entire result unreliable.

~~~java
Flux<OrderSummary> summaries = orderIds
    .flatMapSequential(
        id -> orderService.loadSummary(id),
        8,
        1
    )
    .onErrorMap(error ->
        new OrderSummaryException("Unable to load order data", error)
    );
~~~

If business rules allow continuing with other orders, error handling can be placed inside the inner Publisher:

~~~java
Flux<OrderResult> results = orderIds
    .flatMapSequential(
        id -> orderService.loadSummary(id)
            .map(summary -> OrderResult.success(id, summary))
            .onErrorResume(error ->
                Mono.just(OrderResult.failure(id, error))
            ),
        8,
        1
    );
~~~

In this case, an order's error is converted into a domain-typed error result. That branch completes normally after emitting the replacement result, so subsequent groups can still be emitted in source order.

If error propagation needs to be delayed until active branches finish processing, Reactor provides the `flatMapSequentialDelayError` variant. Use it only when business policy wants to collect or delay errors; consider that holding data and keeping branches running can increase resource consumption.

## 10. Cancellation and inner Publisher lifecycle

When downstream cancels the subscription, `flatMapSequential` propagates the cancellation request to the source and managed inner Publishers. This helps stop work that is no longer needed, provided the source and driver support cancellation.

For example, downstream only needs three results:

~~~java
Flux<OrderSummary> firstThree = orderIds
    .flatMapSequential(
        orderService::loadSummary,
        8,
        1
    )
    .take(3);
~~~

Once `take(3)` has received three elements, it cancels the upstream subscription and completes downstream. Active branches receive cancellation. Underlying work may take time to stop if requests have already been sent to an external service.

Cancellation is not an `onComplete` signal for each inner Publisher. Downstream may complete normally due to `take`, while upstream branches are cancelled because their results are no longer needed.

## 11. Testing ordering and concurrency limits

`StepVerifier` helps verify element emission order. With asynchronous sources, virtual time can be used to create differing completion times without waiting in real time.

~~~java
import java.time.Duration;
import org.junit.jupiter.api.Test;
import reactor.core.publisher.Flux;
import reactor.core.publisher.Mono;
import reactor.test.StepVerifier;

@Test
void ketQuaDuocPhatTheoThuTuNguon() {
    StepVerifier.withVirtualTime(() ->
            Flux.just(1, 2, 3)
                .flatMapSequential(
                    value -> Mono.delay(
                            Duration.ofMillis(value == 1 ? 300 : 50)
                        )
                        .thenReturn(value),
                    3,
                    1
                )
        )
        .thenAwait(Duration.ofMillis(300))
        .expectNext(1, 2, 3)
        .verifyComplete();
}
~~~

Concurrency can be tested using an active-branch counter. The example below increments the counter when each branch starts and decrements it when the branch ends:

~~~java
import java.time.Duration;
import java.util.concurrent.atomic.AtomicInteger;
import org.junit.jupiter.api.Test;
import reactor.core.publisher.Flux;
import reactor.core.publisher.Mono;
import reactor.test.StepVerifier;
import static org.junit.jupiter.api.Assertions.assertEquals;

@Test
void soPublisherConDongThoiKhongVuotQuaGioiHan() {
    AtomicInteger active = new AtomicInteger();
    AtomicInteger maxObserved = new AtomicInteger();

    StepVerifier.withVirtualTime(() ->
            Flux.range(1, 20)
                .flatMapSequential(
                    value -> Mono.defer(() -> {
                        int current = active.incrementAndGet();
                        maxObserved.accumulateAndGet(current, Math::max);
                        return Mono.delay(Duration.ofMillis(10))
                            .thenReturn(value)
                            .doFinally(signal -> active.decrementAndGet());
                    }),
                    4,
                    1
                )
        )
        .thenAwait(Duration.ofMillis(100))
        .expectNextCount(20)
        .verifyComplete();

    assertEquals(4, maxObserved.get());
}
~~~

In the example, `Mono.defer` increments the counter when the inner Publisher is subscribed, and `doFinally` decrements it when the branch finishes. This measurement tracks the number of active branches rather than just counting when results are emitted.

Additional cases worth testing:

- A later branch completes earlier, yet its result is still emitted after the earlier branch.
- An inner Publisher emits multiple elements; order within each group and order across groups are preserved.
- A slow first branch causes later branch results to be buffered.
- An error in one branch propagates immediately or turns into an error result per policy.
- Cancellation from downstream propagates to active branches.
- Changing `maxConcurrency` and `prefetch` does not change output order.

## 12. When should you use flatMapSequential?

`flatMapSequential` is suitable when each source element produces an independent Publisher that can run concurrently, yet downstream requires results in source order.

| Requirement | Choice |
|---|---|
| Prioritize early results, no need to preserve order | `flatMap` |
| Need source order and want multiple branches running concurrently | `flatMapSequential` |
| Need source order and process only one branch at a time | `concatMap` |
| Need sorting by a business key other than source order | Create a separate sorting step with an appropriate storage strategy |

Before choosing, ask yourself:

- Are the inner Publishers independent enough to run concurrently?
- Does downstream genuinely require the source Publisher's order?
- Might a slow branch force subsequent branches to wait too long?
- Are the concurrency and prefetch limits aligned with the target service's resources?
- When one branch fails, should the whole stream stop or continue with individual error results?

`flatMapSequential` is a balanced choice between concurrent processing and ordered emission. It improves resource utilization when calls are independent while keeping result structure predictable for downstream. In return, the pipeline may have to buffer results and suffer head-of-line blocking when the first branch is slow. Understanding concurrency, prefetch, errors, and cancellation clearly will help use this operator properly in reactive Java applications.
