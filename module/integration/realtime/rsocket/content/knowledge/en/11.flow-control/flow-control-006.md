# Effects of prefetch, limitRate, publishOn, and flatMap

RSocket uses a demand mechanism to regulate data on stream-based interactions. A subscriber requests the number of items it needs to receive; the publisher should only emit within that demand limit. When programming with Reactor, the `prefetch` parameter along with the operators `limitRate`, `publishOn`, and `flatMap` alter how demand propagates upstream to the data source. They help boost throughput or decouple work from the current thread, yet can also increase the number of items waiting in buffers.

In a realtime application, what matters is not only how fast the server emits data. You must know how many items each stream requests, which operators are pre-requesting items, how many asynchronous tasks are running concurrently, and which queues hold data. If these numbers are left unchecked, a slow consumer client can drive up memory usage and lengthen latency.

## 1. Demand and Backpressure in RSocket

RSocket supports per-stream flow control. When a client initiates `REQUEST_STREAM`, the request frame contains the initial number of items the client wants to receive. When more data is needed, the receiver sends a `REQUEST_N` frame to increase demand. The server tracks demand and must not emit more items than requested for that stream.

At the Reactor layer, this mechanism is expressed with Reactive Streams: the subscriber calls `request(n)` through the subscription, and the publisher receives demand and emits up to `n` items. With the RSocket Reactor integration, application-side demand translates into corresponding requests in the RSocket protocol. How operators modify demand affects the `REQUEST_N` values sent over the connection.

```mermaid
sequenceDiagram
    participant A as Client application
    participant R as RSocket client
    participant S as RSocket server
    participant P as Data publisher
    A->>R: subscribe and request(10)
    R->>S: REQUEST_STREAM (initial request N = 10)
    S->>P: request(10)
    P-->>S: 10 items
    S-->>R: PAYLOADs per demand
    R-->>A: onNext(...)
    A->>R: request more
    R->>S: REQUEST_N
    S->>P: request next items
```

Demand is an item count, not a time-based rate. `request(100)` means the subscriber is ready to receive up to 100 requested items; it does not mean 100 items per second. If time-based throttling is required, a separate rate-limiting mechanism must be used.

Backpressure is also only effective when the data source honors Reactive Streams. If data comes from callbacks, a message broker, or a hot source that cannot stop emitting, an appropriate buffering, dropping, or keep-latest policy is needed. Simply adding `limitRate` downstream cannot force a non-backpressure-aware source to stop emitting data.

## 2. What Is Prefetch?

`prefetch` is the number of items an operator requests from upstream before downstream finishes consuming the currently available items. Rather than waiting for downstream to request one item at a time before querying the source, the operator pre-fetches a batch and stores it in a local queue. This reduces demand-exchange frequency and keeps the pipeline running smoothly when downstream speed fluctuates.

Prefetch is not a separate RSocket frame. It is a Reactor operator parameter. When an operator pre-requests data from an RSocket publisher, that demand can be reflected as initial request N or `REQUEST_N` frames on the stream.

For example, if an operator has a prefetch of 32, it can pre-request up to 32 items from upstream. As items are consumed and the queue nears depletion, the operator requests more according to its replenishment policy. Exact replenishment thresholds and defaults depend on the operator and Reactor version; therefore, specify parameters explicitly in memory- or latency-sensitive pipelines.

Large prefetch can improve throughput because the source has data ready to process immediately, though it also increases memory needed for queues. Small prefetch reduces pre-buffered items, yet can cause the pipeline to wait frequently for upstream replenishment. Good values depend on payload size, source latency, per-item processing time, and concurrent stream count.

## 3. limitRate Adjusts Upstream Demand

`limitRate` caps the size of request batches sent upstream. It splits a large downstream request into smaller batches to avoid requesting excessive data all at once.

Example:

```java
Flux<Quote> quotes = requester.route("prices.watch")
    .data(new PriceSubscription("ACME"))
    .retrieveFlux(Quote.class)
    .limitRate(64);
```

In this example, the client consumes the price stream through a publisher with `limitRate(64)`. The operator caps each demand batch forwarded upstream at a high-tide of 64. As downstream continues consuming, the operator replenishes demand according to its replenishment threshold.

You can tune both high-tide and low-tide:

```java
Flux<Quote> quotes = requester.route("prices.watch")
    .data(new PriceSubscription("ACME"))
    .retrieveFlux(Quote.class)
    .limitRate(64, 0);
```

The first parameter is high-tide, the limit of a single request batch. The second parameter is low-tide, which decides when to grant additional demand. Setting low-tide to `0` creates strict batching behavior: the operator waits until the current batch is completely consumed before requesting the next batch. With a non-zero low-tide, the operator can request more before the entire batch runs dry so the pipeline pauses less often.

`limitRate` is not a per-second rate limit, does not cap concurrent streams, and does not directly bound processing time. High-tide is also not a cap on total items sitting in every pipeline queue; downstream operators can still have their own prefetch and buffers. `limitRate` only shapes the demand forwarded upstream. If you need to cap requests per second or concurrent tasks, combine tools suited to that goal.

### Using limitRate on the Server Side

The server can also use `limitRate` to adjust how an internal publisher receives demand from the RSocket responder layer:

```java
@MessageMapping("prices.watch")
public Flux<Quote> watch(PriceSubscription request) {
    return quoteService.stream(request.symbol())
        .limitRate(128)
        .map(this::toResponse);
}
```

If `quoteService.stream` honors backpressure, `limitRate` helps break up demand from the responder to the data source. If the source is a callback or hot publisher that cannot stop emitting, consider how to wrap it into a backpressure-aware publisher or choose a bounded buffer/drop/latest strategy.

## 4. publishOn Creates an Asynchronous Boundary and Queue

`publishOn` shifts processing of subsequent operators onto a Scheduler. It introduces an asynchronous boundary: upstream emits signals into a queue, and a Scheduler worker drains items and executes downstream steps.

Example:

```java
import reactor.core.scheduler.Schedulers;

Flux<QuoteView> views = requester.route("prices.watch")
    .data(new PriceSubscription("ACME"))
    .retrieveFlux(Quote.class)
    .publishOn(Schedulers.parallel(), 32)
    .map(this::toView);
```

Here, `toView` runs on a worker provided by `Schedulers.parallel()`. The parameter `32` is `publishOn`'s prefetch: the operator pre-requests a batch of items and holds them in a queue for the worker to process. If `toView` is slower than upstream speed, the queue can fill up to the prefetch limit, and upstream demand then drops or pauses until space frees up.

`publishOn` does not by itself turn a sequential transformation into parallel execution. Downstream signals after a given `publishOn` are still processed sequentially on the worker assigned to that subscription. To process multiple items concurrently, use patterns like `flatMap` or `parallel` with an appropriate Scheduler.

Placing `publishOn` too early or using too large a prefetch can leave many payloads waiting in memory. Placing it after a blocking step will not help if blocking already occurred before the Scheduler boundary. For blocking work, switch to an appropriate Scheduler before executing it—typically `subscribeOn(Schedulers.boundedElastic())` for blocking sources or `publishOn` before a blocking step in the pipeline.

### publishOn vs. subscribeOn

`publishOn` switches execution of downstream signals starting from where the operator is placed. `subscribeOn` affects where the subscription process begins and is typically used to run subscription/upstream work on another Scheduler. The two operators address different points; do not add both out of habit without identifying which segment needs a thread switch.

## 5. flatMap Controls Concurrent Asynchronous Tasks

`flatMap` transforms each upstream item into an inner publisher and subscribes to those inner publishers. Inner publishers can run concurrently; results are emitted as each publisher completes and yields data. Consequently, output order may differ from input order.

Two key parameters of the `flatMap(mapper, concurrency, prefetch)` overload are:

- `concurrency`: maximum number of inner publishers subscribed to concurrently. It bounds active tasks running at the same time.
- `prefetch`: number of items pre-requested from each inner publisher. It affects how much data is pre-fetched and potentially held in internal queues.

Example enriching each quote with an asynchronous call:

```java
Flux<EnrichedQuote> enriched = quotes.flatMap(
    quote -> riskService.enrich(quote),
    8,
    1
);
```

Suppose `riskService.enrich` returns `Mono<EnrichedQuote>`. `concurrency = 8` allows up to eight enrichment calls to be subscribed concurrently. `prefetch = 1` suits inner publishers producing at most one item like `Mono`; the prefetch parameter becomes more relevant when an inner publisher can emit multiple items.

If each inner publisher returns a `Flux`, prefetch applies to each active inner publisher. For example, `concurrency = 8` and `prefetch = 16` can permit up to roughly 128 items to be pre-requested from inner publishers, excluding queues in other operators and in-flight data. This is a load estimation method, not a guarantee that every queue stays full.

`flatMap` can boost throughput when work is independent and I/O-bound, though excessive concurrency can overload databases, HTTP services, CPU, or connection pools. Choose concurrency according to dependent service capacity and measure actual load.

### Result Ordering

`flatMap` does not guarantee preserving input order. If you need to run inner publishers concurrently while emitting results in source order, consider `flatMapSequential`. If you need to process items sequentially and subscribe to only one inner publisher at a time, use `concatMap`. Both options have different throughput and buffering characteristics compared to `flatMap`.

## 6. How Operators Interact with Each Other

Operators do not operate in isolation. A downstream operator can pre-request data from an upstream operator; that upstream operator may in turn have its own queue or prefetch. When reading a pipeline, trace how demand flows backward from the end of the pipeline to the source.

Example:

```java
Flux<EnrichedQuote> stream = requester.route("prices.watch")
    .data(new PriceSubscription("ACME"))
    .retrieveFlux(Quote.class)
    .limitRate(64)
    .publishOn(Schedulers.parallel(), 32)
    .flatMap(riskService::enrich, 8, 1);
```

This pipeline has several distinct limits:

1. `flatMap` subscribes to at most eight `riskService::enrich` inner publishers concurrently.
2. `publishOn` creates an async queue with prefetch 32 and hands subsequent processing to a Scheduler.
3. `limitRate(64)` splits downstream requests into batches with high-tide up to 64 when forwarding to the RSocket publisher.
4. RSocket translates stream demand through flow control so the server emits only the requested number of items.

The number 64 does not mean the entire pipeline holds at most 64 items. `publishOn` and `flatMap` can have their own queues. On the other hand, if downstream requests less than high-tide, `limitRate` does not artificially inflate demand to fill a batch. Actual demand depends on how downstream operators request and consumption speed.

When memory must be bounded, map out every queuing point: `publishOn`, each `flatMap` inner publisher, source buffers, and any other prefetching operators. Then estimate based on concurrent subscription count and payload size. A modest per-stream configuration can still create substantial total load if thousands of streams run simultaneously.

## 7. Example of a Flow-Controlled RSocket Client

Suppose a server exposes route `prices.watch` to emit continuous prices. The client wants to map data into a UI model and call an asynchronous risk service to enrich the data. This can be structured clearly in stages:

```java
import reactor.core.publisher.Flux;
import reactor.core.scheduler.Schedulers;

Flux<Quote> source = requester.route("prices.watch")
    .data(new PriceSubscription("ACME"))
    .retrieveFlux(Quote.class);

Flux<QuoteView> views = source
    .limitRate(64, 0)
    .publishOn(Schedulers.parallel(), 32)
    .map(this::toView);

Flux<EnrichedQuote> enriched = views.flatMap(
    riskService::enrich,
    8,
    1
);
```

In this example, `limitRate(64, 0)` requests upstream in strict batches, `publishOn` offloads view creation to a worker, and `flatMap` caps concurrent enrichment calls. These are limits at distinct layers; tune them based on stream count, risk service latency, and quote size.

In a UI application, subscribe at the lifecycle management layer and handle results:

```java
Disposable subscription = enriched.subscribe(
    this::updateDashboard,
    error -> log.error("Price stream failed", error)
);

// When dashboard closes or user navigates away:
subscription.dispose();
```

Disposing the subscription stops client-side stream consumption and can trigger a cancellation frame on RSocket if the stream is active. Manage the `Disposable` to avoid leaving streams running after the screen or session ends.

## 8. Choosing Prefetch and Concurrency Values

No single set of values fits all applications. Start from resource limits and data characteristics:

| Parameter | Increasing typically leads to | Decreasing typically leads to |
|---|---|---|
| Prefetch | More data ready in queues, less waiting on upstream, higher memory | Smaller queues, less pre-retained data, potentially more frequent source waits |
| `limitRate` high-tide | Larger upstream request batches | Smaller request batches, finer-grained demand |
| `publishOn` prefetch | More items queued for worker | Fewer queued items, worker may starve more easily when source is slow |
| `flatMap` concurrency | More concurrent inner publishers, higher dependency load | Fewer concurrent tasks, lower throughput for independent I/O |
| `flatMap` prefetch | More items pre-requested from each inner publisher | Fewer items waiting per inner publisher |

One way to estimate memory is multiplying concurrent subscriptions by the number of items queues can hold and average payload size. For instance, 500 streams each with four queues holding up to 32 payloads equals roughly 64,000 item slots before counting other buffers. Add overhead for Java objects, byte arrays, queues, and data held by inner publishers.

Reactor defaults can vary by operator and version. Do not rely on a default number remembered from an older project. For performance-critical pipelines, specify prefetch/concurrency explicitly, document the Reactor version, and measure under a realistic workload.

## 9. Common Confusions

**Prefetch is data emission speed.** False. Prefetch is the number of items pre-requested, not items per second.

**limitRate limits rate over time.** False. It breaks upstream demand into batches. Time-based rate limiting requires a separate mechanism.

**publishOn makes code run in parallel.** False. It switches downstream signals to a Scheduler and creates an async boundary; one subscription passing through one `publishOn` still processes signals sequentially on its assigned worker.

**flatMap is just an async map.** `flatMap` also subscribes to inner publishers concurrently and can emit results out of source order. Concurrency must be bounded to dependent service capacity.

**Increasing prefetch always makes the system faster.** High prefetch can cut wait time, but increases memory, queuing latency, and retained data when downstream is slow.

**limitRate protects every data source.** Only backpressure-aware sources slow down on demand. For hot sources that cannot stop, choose a bounded buffer, drop, or latest strategy.

**An RSocket connection has only one demand counter.** Flow control applies per stream. Multiple streams multiplexed on one connection can have different demands and consumption rates; total stream resources still share the same process and connection.

## 10. Testing Demand and Backpressure Behavior

Reactor Test provides `StepVerifier` to control subscriber demand. The following example uses a finite source, creates a verifier with initial request `0`, and requests items in batches:

```java
import reactor.core.publisher.Flux;
import reactor.test.StepVerifier;

Flux<Integer> source = Flux.range(1, 10).limitRate(4);

StepVerifier.create(source, 0)
    .thenRequest(1)
    .expectNext(1)
    .thenRequest(2)
    .expectNext(2, 3)
    .thenCancel()
    .verify();
```

`StepVerifier` controls the demand the test subscriber sends down the pipeline. If the pipeline includes `publishOn` or prefetching operators, upstream may already receive more pre-requests than the verifier directly asks for; this is expected operator behavior to account for when testing.

For RSocket integration testing, run a data-emitting server that can observe `request(n)` calls or generated item counts. The client uses `StepVerifier` to request in batches and verifies the server does not emit beyond protocol demand. Test separately when `limitRate`, `publishOn`, and `flatMap` are present, since each operator can reshape demand and retained item counts.

When measuring performance, track at least: active stream count, requested item count, queue length if instrumented, heap usage, per-item processing time, end-to-end latency, running inner tasks, and timeout/cancel error counts. Measuring only aggregate throughput can hide growing queues or worsening latency.

## 11. Operator Selection Guide by Goal

| Goal | Operator/configuration to consider | What to observe |
|---|---|---|
| Split large upstream requests | `limitRate(highTide, lowTide)` | Items per batch and replenishment timing |
| Offload processing from current thread | `publishOn(scheduler, prefetch)` | Queue, Scheduler, downstream processing time |
| Run multiple independent I/O calls | `flatMap(mapper, concurrency, prefetch)` | Active task count, dependency load, output ordering |
| Preserve order while running inner publishers concurrently | `flatMapSequential` | Buffers waiting on earlier results and latency |
| Process inner publishers sequentially | `concatMap` | Throughput and per-item wait time |
| Reduce pre-retained data | Lower prefetch or concurrency | Starvation and memory usage |

Change one parameter at a time and run the same load scenario. Record throughput, p95/p99 latency, heap, stream count, and dependent system load. If raising prefetch barely improves throughput while heap climbs sharply, the change may not be worthwhile. If lowering concurrency raises latency because I/O tasks queue up, consider raising the cap within dependency tolerance.

## 12. Conclusion

`prefetch` determines how much data an operator pre-requests; `limitRate` splits demand sent upstream; `publishOn` establishes a Scheduler boundary with a queue; `flatMap` controls how many inner publishers run concurrently and how much data is pre-requested from each. Each operator affects demand and memory at a different point in the pipeline.

In RSocket applications, these choices influence how Reactor demand translates into stream flow control. Inspect the full pipeline from subscriber back to source, identify all queues and concurrency caps, and measure under realistic load. A sound configuration maintains required throughput, keeps latency stable, and keeps resource usage within system limits.
