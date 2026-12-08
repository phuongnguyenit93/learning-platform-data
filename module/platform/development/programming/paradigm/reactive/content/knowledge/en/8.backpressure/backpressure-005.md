# Demand Propagation Through Each Operator in a Chain

## Demand flows opposite to data

In Reactive Streams, data and demand travel in two opposite directions. Elements and terminal signals flow from the source to the subscriber in the **upstream → downstream** direction. Conversely, `request(n)` and `cancel()` signals travel from the subscriber toward the source in the **downstream → upstream** direction.

Each intermediate operator typically acts both as a subscriber to the preceding publisher and as a publisher to the next step. Therefore, an operator must forward or adjust demand to match how it transforms data. When the final subscriber requests three elements, the source does not necessarily receive exactly one `request(3)` call: operators may request extra to compensate, split into batches, prefetch, or coordinate multiple sources.

This is why demand must be understood at each boundary of the pipeline. `request(n)` always refers to the number of elements the subscriber at that boundary is ready to receive; it does not necessarily equal the number of elements the original source must read to produce them.

```mermaid
flowchart LR
    S["Subscriber"] -->|"request(n), cancel()"| O3["Final operator"]
    O3 -->|"adjusted demand"| O2["Middle operator"]
    O2 -->|"adjusted demand"| O1["First operator"]
    O1 --> P["Source Publisher"]
    P -->|"onNext / onError / onComplete"| O1
    O1 --> O2
    O2 --> O3
    O3 --> S
```

In the Java reactive ecosystem, `Publisher` and `Subscriber` follow the Reactive Streams contract; Reactor provides `Flux` and `Mono` along with operators to build processing graphs. How demand propagates depends on each operator's semantics, the number of sources, buffering capability, and the schedulers used.

## Fundamental rules of demand

`Subscription.request(n)` accepts a `long` parameter. The value must be greater than zero; `request(0)` and negative numbers violate the contract and result in an error. Requests are additive; if the sum exceeds the representable range of `long`, demand is treated as `Long.MAX_VALUE`, meaning unbounded demand.

A publisher must not emit more `onNext` signals than the remaining total demand. However, a publisher may emit fewer than demanded if the source has no data yet or terminates early. `onComplete` and `onError` are terminal signals and do not consume a unit of demand like `onNext`.

Demand has meaning at each boundary. If an operator receives an element and drops it, that element does not reach the downstream subscriber. If an operator aggregates multiple elements into one result, one unit of downstream demand may require multiple upstream elements. Consequently, you cannot look at `request(5)` at the subscriber and conclude the source only processed five elements.

## One-in, one-out operators

For operators that preserve element count, such as `map`, `cast`, or an observation step like `doOnNext`, one upstream element produces one downstream element. Semantically, demand can be forwarded one-to-one: if downstream requests `n` elements, the operator needs at most `n` upstream elements to produce them.

```java
Flux<Integer> values = Flux.range(1, 100)
    .map(number -> number * 2)
    .doOnNext(value -> System.out.println("Transformed: " + value));
```

`map` never needs to read extra elements to make up for discarded ones, because each input yields exactly one output. If the mapper throws an exception, the pipeline emits `onError` and terminates that branch; the operator cannot produce more valid values to satisfy remaining demand.

In practice, libraries may optimize signal passing and coalesce requests. Thus, the one-to-one rule describes element-count semantics rather than guaranteeing that logs will always show a separate `request` call per element.

## Operators that can drop elements: filter and skip

`filter` only forwards elements that match a predicate. If the subscriber requests two elements while the source emits many non-matching values, the operator must continue requesting upstream until it finds two matching elements or the source terminates.

```java
Flux<Integer> selected = Flux.range(1, 20)
    .filter(number -> number % 5 == 0);
```

Suppose downstream requests two values. `filter` may have to inspect `1`, `2`, `3`, `4`, `5`, and then `6`, `7`, `8`, `9`, `10` to forward the two values `5` and `10`. The source emitted more than two elements even though downstream only requested two output elements. If the source completes before enough matches are found, the subscriber receives fewer elements than requested followed by `onComplete`.

`skip(k)` also consumes the first `k` elements without forwarding them downstream. To produce `n` output elements, the operator must skip `k` elements and then take more elements from upstream. Roughly speaking, upstream demand must cover both the skipped portion and the portion downstream wants; actual implementations may split requests into batches.

Key takeaway: downstream demand counts elements forwarded across the downstream boundary. It does not count source elements inspected or discarded.

## Limiting operators: take

`take(k)` caps the number of elements forwarded downstream at most at `k`. Once it has received that many elements, the operator cancels the upstream subscription and completes downstream. It both limits output count and can stop the source from doing further work.

```java
Flux.range(1, 1_000)
    .take(3)
    .subscribe(System.out::println);
```

The convenience subscriber in the example normally requests unboundedly, yet `take(3)` allows at most three elements through. After the third element, it cancels upstream. This is the difference between `take(3)` and `limitRate(3)`: `take` limits the total number of elements forwarded, whereas `limitRate` adjusts how data is requested in batches.

## Grouping operators: buffer and collectList

With `buffer(size)`, one downstream element is a collection containing multiple upstream elements. If the buffer size is five, a request for one buffer normally requires up to five source elements to form a full buffer. If the source completes while the buffer is not yet full, the operator may emit a final buffer containing fewer than five elements.

```java
Flux.range(1, 100)
    .buffer(5)
    .take(2)
    .subscribe(batch -> System.out.println("Batch: " + batch));
```

`take(2)` requests two elements at the boundary after `buffer`; each element is a list. To build two full lists, `buffer(5)` needs up to ten source elements. Once two lists are produced and downstream needs no more, `take` can cancel upstream. The exact count observed at the source boundary is also affected by operator prefetch and early source completion.

`collectList()` likewise aggregates multiple elements into a single result:

```java
Mono<List<Integer>> allValues = Flux.range(1, 1_000)
    .collectList();
```

A subscriber to `Mono<List<Integer>>` only needs to request one result, but the operator must consume the entire finite source and wait for completion before emitting the list. One unit of downstream demand can therefore correspond to a thousand upstream elements. On an infinite source, `collectList()` can never emit a complete list and risks growing data continuously in memory.

`reduce` and `count` are also examples of aggregation: they can consume many upstream elements to produce a single downstream result. When analyzing backpressure, look at what the operator's output unit is and how many inputs are needed to produce that unit.

## Operators creating inner publishers: flatMap and concatMap

`flatMap` turns each source element into an inner publisher and merges the elements emitted by those inner publishers. This is a more complex demand case than a one-to-one relationship because there is one outer source and multiple inner sources.

```java
import java.time.Duration;
import reactor.core.publisher.Flux;
import reactor.core.publisher.Mono;

Flux.range(1, 20)
    .flatMap(
        id -> Mono.delay(Duration.ofMillis(100)).map(tick -> "Result " + id),
        4,
        1
    )
    .subscribe(System.out::println);
```

In this example, `flatMap` allows at most four inner publishers to be active concurrently. The last parameter configures prefetch for each inner publisher. Downstream demand is distributed across inner results; simultaneously, `flatMap` manages how many outer elements to fetch to open more inner publishers and how much data to request from each inner. Thus, a `request(n)` at the end of the pipeline cannot simply be translated into an exact `request(n)` at the outer source.

Inner publishers may finish in a different order than the outer elements. If sequential processing and ordering are required, `concatMap` subscribes to the next inner publisher only after the current one completes. It may still prefetch a few outer elements to maintain throughput, but it does not run multiple inner publishers concurrently like `flatMap`.

When using `flatMap`, choose `concurrency` and `prefetch` explicitly. Too high a concurrency can fire many external requests at once; large prefetch can increase elements held in memory. Both parameters affect active work and queues, even when the final subscriber has low demand.

## Combining multiple sources: zip and merge

`zip` needs one element from each source to produce one combined result. Therefore, when downstream requests one zipped result, the operator must coordinate demand across all participating sources to obtain one element from each. If one source terminates with no elements left to pair, `zip` may terminate without producing all the downstream results requested.

`merge` merges signals from multiple sources and forwards elements as they arrive. It must manage downstream demand alongside demand sent to each active source. Results may interleave according to the emission timing of the sources.

These two operators show that demand does not only travel along a straight line. When the graph branches, combining operators must distribute demand and coordinate completion or errors from multiple upstreams.

## publishOn: demand passing through a queue and prefetch

`publishOn` creates an execution boundary: signals downstream of the operator are processed on the specified scheduler. To avoid transferring one element at a time in lockstep, Reactor can pre-request a batch of upstream data and store it in an internal queue. As downstream requests and processes data, the queue drains and the operator replenishes upstream demand per its prefetch mechanism.

```java
import reactor.core.publisher.Flux;
import reactor.core.scheduler.Schedulers;

Flux.range(1, 100)
    .publishOn(Schedulers.parallel(), 8)
    .map(number -> number * 10)
    .subscribe(System.out::println);
```

Here, `publishOn` is configured with a prefetch of eight elements. It can pre-request data from the source, hold it in a queue, and emit it to the `map` stage according to downstream demand. Consequently, the source may receive requests before the final subscriber finishes processing the current element. Prefetch improves scheduler utilization but introduces buffering and pending data.

`subscribeOn` primarily coordinates the subscription process and upstream source execution on the chosen scheduler. It does not serve the same role as the downstream queue boundary created by `publishOn`. When analyzing demand, identify which operators actually have prefetch or buffers rather than inferring solely from the fact that the pipeline uses schedulers.

## limitRate: splitting requests into batches

Reactor provides `limitRate(highTide)` and a variant with `lowTide` to tune how demand propagates upstream. Instead of forwarding a large request as a single correspondingly large request, the operator splits it into smaller batches and replenishes demand at the configured threshold.

```java
Flux.range(1, 1_000)
    .limitRate(32)
    .map(number -> "record-" + number)
    .subscribe(System.out::println);
```

`limitRate(32)` paces upstream requests into batches with a high tide of 32. It does not cap the total elements of the stream at 32; if downstream keeps requesting, all 1,000 elements can still be emitted. To limit total element count, use `take(32)`.

`limitRate` is useful when you want to regulate request batch sizes sent to the source. However, it is not a global memory bound for every operator in the pipeline. If there are buffers, prefetch queues, or inner publishers before or after it, those queues must also be factored into memory pressure assessments.

## Observing demand at each position with doOnRequest

`doOnRequest` allows observing the demand quantity passing through the operator's position. Placing it on both sides of an operator helps show how the operator forwarded or adjusted demand.

```java
import org.reactivestreams.Subscription;
import reactor.core.publisher.BaseSubscriber;
import reactor.core.publisher.Flux;

Flux<Integer> pipeline = Flux.range(1, 20)
    .doOnRequest(n -> System.out.println("Source received request: " + n))
    .map(number -> number * 2)
    .filter(number -> number % 6 == 0)
    .doOnRequest(n -> System.out.println("Downstream requested: " + n));

pipeline.subscribe(new BaseSubscriber<Integer>() {
    @Override
    protected void hookOnSubscribe(Subscription subscription) {
        request(2);
    }

    @Override
    protected void hookOnNext(Integer value) {
        System.out.println("Received: " + value);
    }
});
```

The subscriber only requests two matching elements. `filter` may need to read more source elements to find two values satisfying the predicate. The `doOnRequest` after `filter` observes the subscriber's request; the `doOnRequest` before `filter` observes the requests `filter` forwards to the source, including replenishment requests for discarded elements.

Do not use log line counts as proof that an operator always issues a specific number of request calls. Internal optimizations, fusion, synchronous sources, schedulers, and how an operator batches requests can alter call counts. Read logs as observations at a boundary, then cross-reference them against the operator's element-count semantics.

## How to trace demand in a real pipeline

When a subscriber receives less data than the source can emit or the system shows signs of queue buildup, analyze in order:

1. Identify the initial demand of the final subscriber. Convenience `subscribe` overloads usually request unboundedly; `BaseSubscriber` allows batched requests.
2. Walk backward operator by operator and identify its output unit: a single element, a buffer, an inner publisher, or an aggregated result.
3. Identify operators that can discard elements and must request replacements, such as `filter` or `skip`.
4. Identify operators that aggregate multiple inputs into one output or spawn multiple inner publishers, such as `buffer`, `collectList`, `reduce`, and `flatMap`.
5. Inspect scheduler boundaries and `prefetch`, `concurrency`, and buffer parameters; pay special attention to `publishOn` and multi-source combining operators.
6. Check total element limits and cancellation signals. `take` can terminate upstream; `limitRate` only throttles demand batches.
7. Use `doOnRequest`, metrics, and logs at key boundaries to compare actual behavior against the demand model.

## Common misconceptions

- **One downstream request always equals one upstream request:** only roughly true for one-in, one-out operators. `filter`, `buffer`, `flatMap`, and aggregations change the cardinality relationship.
- **If the subscriber requests two elements, the source processes only two elements:** if an operator filters or drops data, the source may need to emit more than two elements to produce two outputs.
- **One demand for a buffer needs only one source element:** a buffer may require many source elements to produce one output collection.
- **`flatMap` simply forwards demand along a single line:** it manages outer source demand, multiple inner publishers, concurrency, and prefetch.
- **`publishOn` only switches threads:** it also creates an asynchronous boundary with a queue and prefetch, affecting how much data is pre-requested and held in memory.
- **`limitRate(32)` limits the stream to 32 elements:** it splits upstream demand into batches; `take(32)` is what limits the total forwarded elements.
- **Backpressure guarantees no buffers exist:** operators can hold data internally. You must control prefetch and queue bounds across the entire graph.

When designing Reactor pipelines, treat demand as an element count that has meaning at each boundary. Each operator is responsible for forwarding or adjusting that demand according to how it transforms data. Understanding this relationship helps you choose the right `concurrency`, `prefetch`, buffers, and rate limits, thereby controlling active work and preventing sources or consumers from being overloaded in asynchronous event streams.
