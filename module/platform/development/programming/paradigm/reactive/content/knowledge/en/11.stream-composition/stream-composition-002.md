# Stream Composition

## flatMap: Coordinating Sub-streams and Allowing Interleaved Results

In a reactive pipeline, each element of the source stream may need to trigger an asynchronous operation and produce its own result stream. For example, a list of order IDs needs to be used to call multiple lookup services; each order may return one or more detail records, and requests complete at different times.

Project Reactor provides the **flatMap** operator to transform each source element into an inner Publisher and then merge the signals from those inner Publishers into a single output stream. Inner streams can be subscribed concurrently and results are emitted as soon as they become ready. Consequently, the output order may differ from the source element order, and elements from multiple inner streams may interleave.

### 1. From map to flatMap

**map** applies a synchronous function to each element and produces exactly one output value per function invocation. If the function returns a Publisher, the result of **map** will be a Publisher nested inside a Publisher:

~~~java
Flux<Mono<Order>> nested =
    orderIds.map(id -> orderClient.findOrder(id));
~~~

The data type is **Flux<Mono<Order>>**: the outer stream emits Mono objects, without automatically merging the results inside each Mono. To receive Order objects directly, we need an operator that knows how to subscribe to the inner Publishers and merge their signals.

**flatMap** performs both tasks: mapping each element to an inner Publisher, then merging the elements emitted by those inner Publishers:

~~~java
Flux<Order> orders =
    orderIds.flatMap(id -> orderClient.findOrder(id));
~~~

The resulting type becomes **Flux<Order>**. If an inner Publisher completes empty, it contributes no elements. If an inner Publisher emits multiple elements, all of those elements can appear in the result stream.

This can be visualized as:

~~~text
Source:       id-1       id-2       id-3
               |          |          |
               v          v          v
Inner streams: Publisher1 Publisher2 Publisher3
               |          |          |
               +-----+----+----+-----+
                     |
                     v
              Merged result stream
~~~

### 2. Results are emitted when inner streams are ready

Suppose three lookup requests are sent nearly simultaneously. The second request completes first, the third completes next, and finally the first completes. With **flatMap**, results are typically emitted according to when the inner Publishers emit signals:

~~~text
Source order:       A -------- B -------- C

Processing time:    A ------------------------> A'
                    B -------> B'
                    C -------------> C'

flatMap output:              B' ------ C' -------- A'
~~~

The diagram only illustrates the possibility of completing at different times. In practice, emission timing depends on the source, scheduler, and processing time of each branch. **flatMap** makes no promise to preserve source order; it forwards signals as the inner Publishers emit them.

Example with Monos completing after different durations:

~~~java
import java.time.Duration;

import reactor.core.publisher.Flux;
import reactor.core.publisher.Mono;

Flux<Integer> results =
    Flux.just(1, 2, 3)
        .flatMap(value ->
            Mono.delay(Duration.ofMillis(40L - value * 10L))
                .map(tick -> value)
        );
~~~

In this example, value 1 has a 30 ms delay, value 2 has a 20 ms delay, and value 3 has a 10 ms delay. When the inner Publishers run concurrently, results can arrive in the order 3, 2, 1. Neither tests nor business logic should assume the result will always be 1, 2, 3.

### 3. Interleaving elements from inner streams

Interleaving becomes even clearer when each source element maps to a **Flux** that emits multiple elements. For example, each order can produce a stream of order lines:

~~~java
Flux<OrderLine> allLines =
    orderIds.flatMap(id -> orderClient.streamLines(id));
~~~

If the stream for order A emits A1, A2, A3, and the stream for order B emits B1, B2, B3, the output may take the form:

~~~text
Inner source A:  A1 -------- A2 -------- A3
Inner source B:  B1 ---- B2 -------- B3

Possible output: B1 ---- A1 -- B2 ---- A2 -- B3 ---- A3
~~~

The output is a single merged sequence of signals. Elements from a single inner stream generally preserve the relative order of that inner stream itself, whereas elements across different inner streams can interleave. This is an important point when processing multiple concurrent data sources.

### 4. Business example: looking up multiple orders

An admin page needs to fetch details for multiple order IDs. Each service call returns a Mono, and requests may complete at different times:

~~~java
import reactor.core.publisher.Flux;

Flux<OrderDetails> details =
    Flux.fromIterable(orderIds)
        .flatMap(orderClient::findDetails, 8);
~~~

The parameter 8 limits the maximum number of inner Publishers subscribed concurrently under this overload. If there are hundreds of order IDs, Reactor does not need to launch all requests at once; new requests are subscribed as slots become available within the concurrency limit.

Limiting concurrency is useful when the downstream service has connection quotas, request limits, or finite processing resources. A concurrency value that is too large can overload the service, while one that is too small can reduce throughput when requests are primarily I/O-bound.

### 5. flatMap does not create new threads automatically

**flatMap** allows multiple inner Publishers to be active together, but does not automatically move work onto another thread. If the mapper performs heavy synchronous computation or calls a blocking API before returning a Publisher, that call can still block the thread handling source signals.

The example below creates a Mono from a blocking operation:

~~~java
import reactor.core.publisher.Flux;
import reactor.core.publisher.Mono;
import reactor.core.scheduler.Schedulers;

Flux<CustomerProfile> profiles =
    customerIds.flatMap(id ->
        Mono.fromCallable(() -> legacyClient.loadProfile(id))
            .subscribeOn(Schedulers.boundedElastic()),
        16
    );
~~~

**fromCallable** defers the call until subscription and turns exceptions into error signals. **subscribeOn(Schedulers.boundedElastic())** schedules the blocking operation on an appropriate scheduler. The concurrency parameter 16 limits the number of concurrently active inner Publishers through this branch.

If the API client is already non-blocking and returns Mono/Flux, there is no need to wrap it in **fromCallable** or switch schedulers just to get concurrency. Let the reactive client perform I/O via its own mechanism, and use **flatMap** to coordinate the inner Publishers.

### 6. Controlling concurrency and prefetch

Reactor provides overloads that let you control the number of concurrently active inner Publishers and the number of elements requested in advance from each inner Publisher:

~~~java
Flux<Event> events =
    source.flatMap(
        event -> eventClient.fetchRelatedEvents(event),
        12,
        4
    );
~~~

In the example:

- 12 is **concurrency**: the maximum number of inner Publishers subscribed concurrently.
- 4 is **prefetch**: the number of elements requested in advance from each inner Publisher in the operator's coordination mechanism.

Concurrency controls the number of active inner branches. Prefetch controls the amount of signals the operator requests ahead from each branch to keep work flowing. Increasing these values can improve throughput when the source frequently waits on I/O, but can also increase pending elements and memory usage.

Do not choose values based solely on CPU count. Consider I/O latency, external service limits, element size, downstream speed, and memory budget. Measuring under representative load will help select a better configuration.

### 7. Comparing flatMap, flatMapSequential, and concatMap

All three operators map each source element into an inner Publisher, yet differ in how they subscribe and emit results:

| Operator | Inner Publisher subscription | Output order | When appropriate |
| --- | --- | --- | --- |
| **flatMap** | Can subscribe to multiple branches concurrently | In order of branch emission; branches can interleave | Prioritizing throughput and global order is not required |
| **flatMapSequential** | Can subscribe to multiple branches concurrently in advance | Preserves order of source elements; later branch results may have to wait | Wanting concurrent I/O while preserving output order |
| **concatMap** | Subscribes and processes each inner Publisher sequentially | Strictly follows source order | Needing to serialize operations or depending on prior results |

For example, the same mapper can be used with different operators:

~~~java
Flux<Result> unordered =
    ids.flatMap(id -> client.fetch(id), 8);

Flux<Result> orderedConcurrent =
    ids.flatMapSequential(id -> client.fetch(id), 8);

Flux<Result> sequential =
    ids.concatMap(id -> client.fetch(id));
~~~

With **flatMapSequential**, a later branch may finish earlier, but its results are held until preceding branches finish emitting so that the output preserves source order. This may require additional memory if an earlier branch is slow while many later branches have already completed.

With **concatMap**, the next inner Publisher is only subscribed after the current inner Publisher completes. This reduces the number of concurrently active branches and is suitable when operations have ordering dependencies, such as sequential state updates for the same entity.

### 8. Handling errors from an inner Publisher

By default, if an inner Publisher emits an error, **flatMap** propagates that error downstream and cancels remaining active branches under the fail-fast error policy. Elements already emitted before the error have still been received by downstream; unemitted elements may no longer be processed.

Example:

~~~java
Flux<CustomerProfile> profiles =
    customerIds.flatMap(id -> customerClient.findProfile(id));
~~~

If one lookup call fails, the entire pipeline can terminate with **onError**. If the business logic allows skipping a failed customer and continuing with others, errors can be handled inside each inner Publisher:

~~~java
Flux<CustomerProfile> profiles =
    customerIds.flatMap(id ->
        customerClient.findProfile(id)
            .onErrorResume(error -> {
                log.warn("Failed to load profile {}", id, error);
                return Mono.empty();
            })
    );
~~~

Here, an error in one branch is converted into an empty Mono, so that branch emits no profile while other branches can still continue. Only use this approach if missing results are acceptable to the business logic; do not silently swallow critical errors.

If you want to delay error propagation until active inner Publishers complete, Reactor provides **flatMapDelayError**:

~~~java
Flux<Result> results =
    ids.flatMapDelayError(
        id -> client.fetch(id),
        8,
        16
    );
~~~

The operator still records errors, but lets active branches continue emitting before forwarding the error downstream. It does not turn errors into success, nor does it guarantee that every unsubscribed branch will always be processed; you must read the pipeline's error semantics carefully and define the expected behavior when an element fails.

### 9. Backpressure during merging

Downstream may request data slower than the combined rate of the inner Publishers. **flatMap** coordinates demand with the inner branches through prefetch and internal queues. When downstream is not ready to receive more, the operator may hold a number of pending elements in configured queues.

That means concurrency and prefetch affect memory pressure. A configuration with many concurrent branches and large prefetch can hold many elements at once, especially when each element has a large payload. Limit concurrency, pick a moderate prefetch, and avoid letting downstream process too slowly relative to the aggregate speed of the branches.

Backpressure only regulates Publishers that follow the Reactive Streams protocol or adapters that have an overflow-handling policy. If an inner Publisher connects to a callback source that does not support demand, the adapter still needs a buffer, drop, latest, or error policy suited to the business requirements.

### 10. Testing ordering and interleaving

When testing **flatMap**, avoid assuming output order if inner Publishers have different completion times. For time-based sources, you can use StepVerifier's virtual time to test delay-based ordering:

~~~java
import java.time.Duration;

import reactor.core.publisher.Flux;
import reactor.core.publisher.Mono;
import reactor.test.StepVerifier;

StepVerifier.withVirtualTime(() ->
        Flux.just(1, 2, 3)
            .flatMap(value ->
                Mono.delay(Duration.ofMillis(40L - value * 10L))
                    .map(tick -> value)
            )
    )
    .thenAwait(Duration.ofMillis(40))
    .expectNext(3, 2, 1)
    .verifyComplete();
~~~

Three inner Publishers are created with delays of 30, 20, and 10 ms, respectively. When the virtual clock advances sufficiently, results are expected in completion order: 3, 2, 1. This test illustrates that **flatMap** does not preserve source order.

If source-ordered output is required, you can test **flatMapSequential**:

~~~java
import java.time.Duration;

import reactor.core.publisher.Flux;
import reactor.core.publisher.Mono;
import reactor.test.StepVerifier;

StepVerifier.withVirtualTime(() ->
        Flux.just(1, 2, 3)
            .flatMapSequential(value ->
                Mono.delay(Duration.ofMillis(40L - value * 10L))
                    .map(tick -> value)
            )
    )
    .thenAwait(Duration.ofMillis(40))
    .expectNext(1, 2, 3)
    .verifyComplete();
~~~

The branches can still run concurrently, yet StepVerifier receives results in source element order. When testing real pipelines, you should also verify the concurrency limit, error handling from a single branch, and cancellation behavior when downstream cancels.

### 11. When should you use flatMap?

**flatMap** is suitable when each source element needs to trigger an independent asynchronous operation, results may arrive out of source order, and the application prioritizes throughput. Common scenarios include:

- Calling multiple services to look up information for a list of IDs.
- Reading multiple files or storage objects from different keys.
- Processing each event with an independent I/O task.
- Transforming one element into multiple child results and merging them into an output stream.

Before choosing an operator, determine:

- Does the source order need to be preserved?
- Does each element produce a Mono or a multi-element Flux?
- How many inner Publishers are allowed to be active concurrently?
- How many elements should each branch prefetch?
- If one branch fails, should other branches be cancelled, continue, or convert the error into a business result?
- Is downstream capable of consuming the merged rate?

If order does not matter, **flatMap** is usually the flexible choice. If you need concurrent execution while preserving order, consider **flatMapSequential**. If you need to process each branch in strict sequence, use **concatMap**. Choosing the right operator helps the pipeline achieve suitable throughput while preserving the correct business semantics.
