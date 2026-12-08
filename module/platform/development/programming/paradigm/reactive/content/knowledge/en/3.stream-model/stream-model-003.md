# Sources, Operators, Consumers, and the Processing Graph

## Viewing a reactive pipeline as a graph

In reactive programming with Java, data typically flows through a sequence of steps: a source emits data, operators transform or coordinate the data, and a consumer receives the results. That sequence of steps forms a **processing graph**. Each node in the graph performs a role; the edges represent the direction in which data and signals travel through the pipeline.

In the Reactive Streams ecosystem, `Publisher` is the component emitting elements, `Subscriber` is the component receiving them, and `Subscription` connects both sides and allows the receiver to request data or cancel reception. Libraries such as Project Reactor provide `Mono` and `Flux` to represent data sources and steps in the graph:

- `Mono<T>` represents a result that may not appear or may appear at most once.
- `Flux<T>` represents a stream that may have zero elements, one element, or many elements.

A pipeline is usually described by chaining operators. When a subscriber subscribes, execution begins for lazy sources and operators. From that point on, data flows downstream toward the subscriber; data demand and cancellation commands propagate upstream toward the source according to the Reactive Streams contract.

## Four main components

### 1. Data source

A source produces or ingests input data for the pipeline. A source can be pre-existing data in memory, a deferred computation, a service call, an event stream, or an adapter bridging another library.

Several common ways to create a source in Reactor:

| API | Role | When appropriate |
|---|---|---|
| `Flux.just(a, b, c)` | Emits pre-existing values | Small, already-computed data |
| `Flux.fromIterable(items)` | Emits elements of an `Iterable` sequentially | Existing list or collection |
| `Flux.range(start, count)` | Emits a range of integers | For example, generating indices or interval data |
| `Mono.just(value)` | Emits a single pre-existing value | A single already-computed result |
| `Mono.fromCallable(callable)` | Invokes a function upon subscription and emits the result | Synchronous computation or API that needs to be deferred |
| `Mono.defer(supplier)` / `Flux.defer(supplier)` | Creates a new publisher for each subscription | Need to read fresh state or create a separate source per subscription |

Distinguishing eager and lazy sources is very important. In `Mono.just(repository.find(id))`, the expression `find(id)` is called immediately when Java evaluates the argument to create the `Mono`. In `Mono.fromCallable(() -> repository.find(id))`, the call is deferred until subscription. If creating the publisher itself needs to happen per subscription, `defer` can be used:

```java
Mono<User> eager = Mono.just(repository.findUser(userId));

Mono<User> lazy = Mono.fromCallable(
    () -> repository.findUser(userId)
);

Mono<User> perSubscription = Mono.defer(
    () -> reactiveRepository.findById(userId)
);
```

In the example, `repository.findUser` returns a `User`, whereas `reactiveRepository.findById` returns a `Mono<User>`. The `eager` snippet calls the synchronous method right when constructing the expression; `lazy` defers the synchronous call until subscription time; `perSubscription` defers calling the reactive method as well and creates a new publisher for each subscription. The value passed to `Mono.just` must be non-`null`.

A source can also emit an error instead of data, or complete with no elements. For example, `Mono.empty()` completes normally without emitting `onNext`; `Mono.error(exception)` emits an error signal. These are valid pipeline outcomes, not abnormal cases to hide.

### 2. Operator

An operator takes a publisher as input and produces another publisher as output. It can transform elements, filter elements, combine multiple sources, control flow, switch execution contexts, or handle errors. Most operators do not immediately start the entire pipeline on their own; they describe the steps to be applied when subscribed.

Common operator categories:

| Category | Representative operators | Meaning |
|---|---|---|
| Transformation | `map`, `cast` | Converts each value to another form |
| Filtering | `filter`, `distinct`, `take` | Retains or limits matching values |
| Combination | `concat`, `merge`, `zip`, `combineLatest` | Combines or coordinates multiple sources |
| Mapping to another publisher | `flatMap`, `concatMap`, `switchMap` | Creates an inner publisher from each value and merges results according to the operator's policy |
| Aggregation | `reduce`, `scan`, `collectList` | Aggregates one or more elements |
| Observation | `doOnNext`, `doOnError`, `doFinally` | Observes signals for logging, metrics, or diagnostics |
| Error handling | `onErrorReturn`, `onErrorResume`, `retry` | Chooses a fallback value, fallback source, or retry policy |
| Execution scheduling | `subscribeOn`, `publishOn` | Selects a scheduler for the source or steps downstream of the scheduling point |

For example, `map` preserves a one-to-one relationship from input value to output value, whereas `filter` can drop elements. `flatMap` lets each element open another publisher, often useful when calling multiple asynchronous services. Results from `flatMap` may interleave and are not guaranteed to preserve source order. If sequential processing and order preservation are required, consider `concatMap`; if only the latest publisher matters and the previous one should be cancelled, consider `switchMap`.

Observation operators like `doOnNext` should not be used to replace data transformations. Use `map` to produce new values and reserve `doOnNext` for side tasks such as logging or incrementing counters. Keeping these two purposes separate makes the graph readable and avoids relying on hard-to-control side effects.

### 3. Consumer (subscriber)

The Subscriber is the receiving point for data and decides what to do when an element, error, or completion signal arrives. In Reactor applications, overloads of `subscribe` create convenient subscribers:

```java
Flux<Integer> numbers = Flux.range(1, 5)
    .filter(number -> number % 2 == 1)
    .map(number -> number * 10);

numbers.subscribe(
    value -> System.out.println("Value: " + value),
    error -> System.err.println("Error: " + error.getMessage()),
    () -> System.out.println("Stream completed")
);
```

The output is `10`, `30`, `50`, and then the pipeline completes. The first function handles each value, the second handles errors, and the third handles normal completion. If only passing a value consumer without defining error handling, consider how errors are logged and propagated in the application; errors should not be silently ignored.

At the Reactive Streams level, a subscriber receives signals in contract order:

1. `onSubscribe(subscription)` is called to establish the data-receiving relationship.
2. The Subscriber uses the received `Subscription` to call `request(n)`, signaling how many elements it is ready to receive, or calls `cancel()` to cancel.
3. The Publisher sends no more than the requested demand via `onNext(value)` signals.
4. Unless the subscription is cancelled, the stream ends with exactly one `onComplete()` or `onError(error)` signal; after a terminal signal, no further elements follow.

Reactor also provides `BaseSubscriber` for explicit demand control. The following example initially requests two elements and requests two more after each processing step:

```java
import org.reactivestreams.Subscription;
import reactor.core.publisher.BaseSubscriber;
import reactor.core.publisher.Flux;

Flux.range(1, 10).subscribe(new BaseSubscriber<Integer>() {
    @Override
    protected void hookOnSubscribe(Subscription subscription) {
        request(2);
    }

    @Override
    protected void hookOnNext(Integer value) {
        System.out.println("Processed: " + value);
        request(2);
    }
});
```

This illustrates the demand mechanism; in real applications, the next request amount should be based on processing capacity and resource limits. Requesting `Long.MAX_VALUE` corresponds to unbounded demand. Requesting a non-positive number violates the contract and leads to an error signal under Reactive Streams.

### 4. Processing graph

The graph provides an overall view of sources, operators, and subscribers connected together. For example, a stream of numbers is filtered, converted to order IDs, asynchronously loads order details, records an observation, and then passes to the consumer:

```mermaid
flowchart LR
    A["Source: Flux.range"] --> B["filter: even numbers"]
    B --> C["map: create order ID"]
    C --> D["flatMap: load order"]
    D --> E["doOnNext: record"]
    E --> F["Subscriber: process result"]
```

Code illustrating the main processing:

```java
Flux.range(1, 8)
    .filter(id -> id % 2 == 0)
    .map(id -> "ORDER-" + id)
    .flatMap(orderId -> orderService.findReactive(orderId))
    .doOnNext(order -> metrics.recordReceived(order.id()))
    .subscribe(
        order -> responseHandler.accept(order),
        error -> errorHandler.accept(error),
        () -> logger.info("Finished processing orders")
    );
```

Here, `range` creates the source, `filter` and `map` transform the stream, `flatMap` connects each ID to a publisher loading the order, `doOnNext` observes the result, and `subscribe` delivers data to the consumer. Suppose `findReactive` returns `Mono<Order>`. If loading requests complete out of order, results from `flatMap` may arrive in completion order; replace `flatMap` with `concatMap` if business requirements demand preserving order and sequential processing is acceptable.

A graph can contain multiple combined sources or multiple processing branches. However, calling `subscribe` multiple times on the same pipeline does not automatically create a branch sharing a single execution. With a cold source, each subscriber usually triggers an independent execution. This can cause source queries or computations to execute repeatedly. When a source needs to be shared among multiple subscribers, explore multicast mechanisms such as Reactor's `publish`, `share`, or `Sinks`, while clearly defining connection timing, disconnection, and buffering policies.

## Data and signals travel in two directions

An important characteristic of Reactive Streams is that data and demand travel in opposite directions:

- **Downstream:** `onNext` values, `onError` error signals, and `onComplete` completion signals flow from the publisher through operators to the subscriber.
- **Upstream:** the subscriber requests a number of elements via `request(n)` or stops receiving via `cancel()`. Intermediate operators forward and adjust demand to coordinate with the preceding publisher.

This is the foundation of backpressure. The Subscriber can request an amount of data matching its processing capacity, thus avoiding overloading the receiver from an unrestricted emitting source. An operator may buffer, batch, spawn inner publishers, or prefetch a number of elements, so demand is not necessarily forwarded one-to-one unchanged through every node. When designing a pipeline, pay attention to operators with prefetch or buffers and choose appropriate limits.

General signal diagram:

```mermaid
flowchart TB
    P[Publisher / source] -->|onNext, onError, onComplete| O[Intermediate operator]
    O -->|data signals| S[Subscriber]
    S -->|request(n), cancel()| O
    O -->|forwarded demand| P
```

Do not confuse backpressure with blocking the calling thread. Backpressure throttles the amount of data allowed to be emitted; blocking/non-blocking describes whether the execution thread must wait. A pipeline with backpressure can still contain blocking I/O calls if code inside an operator performs a blocking operation.

## Graph assembly time and runtime

With Reactor's lazy sources and operators, chaining operators typically only builds a pipeline description. For example:

```java
Flux<String> names = Flux.just("An", "Bình", "Chi")
    .filter(name -> name.length() > 2)
    .map(String::toUpperCase);
```

The snippet above creates a new publisher describing the steps to perform. Because there is no subscriber yet, the pipeline has not emitted data to a consumer. When `names.subscribe(...)` is called, a subscription is established and the source begins emitting according to demand. If `subscribe` is called again on this cold source, the pipeline runs again for the new subscriber.

This separates graph declaration from activation and consumption. Functions returning `Mono` or `Flux` can be written to compose pipelines across multiple application layers; the appropriate layer decides where to subscribe. In reactive web applications, the framework typically manages the subscription at the HTTP boundary. If each layer calls `subscribe` on its own, control flow and error handling can become fragmented, leaving the caller unable to coordinate results.

Some sources are **cold**: each subscription typically gets its own execution, such as `Flux.range` or a publisher created from a lazy data-read operation. Some sources are **hot**: data is emitted over time and subscribers only receive signals available during the period they participate, depending on the source's policy. Choosing cold or hot affects work sharing, data consistency, and subscription lifecycle.

## Introducing schedulers into the graph

A scheduler determines where a piece of work is executed. It does not change the roles of source, operator, or subscriber, but affects the execution thread of nodes in the graph.

```java
import reactor.core.publisher.Flux;
import reactor.core.scheduler.Schedulers;

Flux.range(1, 5)
    .map(number -> number * 2)
    .publishOn(Schedulers.parallel())
    .map(number -> "Value " + number)
    .subscribe(System.out::println);
```

In this example, `publishOn` switches the processing of signals downstream of it to the specified scheduler. `subscribeOn` is typically used to schedule the subscription process and upstream source execution. Scheduler selection should be based on the kind of work: `parallel` fits short CPU-bound computations, while `boundedElastic` is commonly used to isolate controlled blocking tasks. Moving a blocking function to another scheduler only isolates where it occupies a thread; the operation itself remains blocking. Avoid calling `block()` on event loop threads or threads designed to handle many concurrent events.

## Error handling in the graph

An error is a terminal signal of the publisher branch emitting the error. If not handled at a recovery operator, the error propagates downstream and terminates the subscription. Errors can be observed with `doOnError`, replaced with a fallback value via `onErrorReturn`, or switched to a fallback publisher via `onErrorResume`:

```java
Mono<User> user = userService.findById(userId)
    .doOnError(error -> logger.warn("Failed to load user", error))
    .onErrorResume(error -> userCache.findById(userId));
```

`doOnError` only observes the error; it does not handle or clear the error. `onErrorResume` replaces the path after an error with a fallback publisher. Therefore, the placement of recovery operators determines the scope of errors handled. Avoid turning every error into an empty or default value if doing so hides business or infrastructure errors.

## How to read and design a good graph

When reading a pipeline, trace the graph in the following order:

1. Identify the emitting source, when the source is created, and whether the source is cold or hot.
2. Read the operators in chained order to understand how data types, element counts, and result order may change.
3. Identify the subscriber or where the framework performs the subscription; check how values, errors, and completion are handled.
4. Trace demand, cancellation, buffers, and prefetch to understand how data pressure propagates upstream.
5. Check schedulers and any blocking calls inside the source or operators.
6. Examine whether there are multiple subscribers or multiple branches, and determine whether the source is executed repeatedly or shared.

A maintainable graph typically has clear sources and data types, each operator performs a meaningful step, error handling is placed at a layer with sufficient context, and subscription lives at the lifecycle-managing boundary. When observation is needed, use `doOn...` operators or appropriate instrumentation; when transforming data, use transformation operators. Organizing the graph this way makes it easier to trace data flow, locate bottlenecks, and control behavior under increasing load.
