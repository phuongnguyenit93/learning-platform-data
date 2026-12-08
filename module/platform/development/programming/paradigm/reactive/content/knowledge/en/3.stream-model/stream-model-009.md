# Distinguishing Reactive Streams from Java Stream and Collections

## Three concepts solving three different needs

In Java, `Collection`, `Stream` from `java.util.stream`, and reactive streams can all appear in code that processes multiple elements. However, they are not three names for the same thing. Each concept focuses on a distinct problem:

- **Collection** is a data structure used to store and manage elements. Examples: `List`, `Set`, and `Queue`. `Map` also belongs to the Java Collections Framework, though it is a separate abstraction that does not implement the `Collection` interface.
- **Java Stream** is a way to describe a computation processing data from a source through steps such as filtering, mapping, and aggregating. The Stream API belongs to `java.util.stream`.
- **Reactive stream** is a model for processing a sequence of signals or elements emitted over time, with a contract for subscription, data delivery, termination, and demand throttling. In Java, Reactive Streams defines the `Publisher`–`Subscriber` protocol; Project Reactor provides `Flux` and `Mono` for building pipelines under this model.

Key differences lie in how data exists, how pipelines are triggered, how the receiver consumes data, and how the system coordinates when emission rate outpaces processing rate. Understanding these differences helps pick the right tool for the problem rather than relying solely on which API has `Stream` in its name.

## Collection: where data is stored

A collection holds elements so a program can access, add, remove, search, or iterate over them. Example:

```java
import java.util.ArrayList;
import java.util.List;

List<String> names = new ArrayList<>();
names.add("An");
names.add("Bình");
names.add("Chi");

for (String name : names) {
    System.out.println(name);
}
```

After creating the list, elements remain stored in `names` until modified or the collection is no longer referenced. The program can traverse the list multiple times. Mutability depends on the collection type: `ArrayList` allows adding and removing elements, while `List.of(...)` creates an unmodifiable list.

A collection usually represents a dataset determined at a point in time. It does not inherently describe asynchronous processing, event emission schedules, or consumption demand. When data needs to be iterated, the program can use a loop or create a Java Stream from the collection.

## Java Stream: describing a computation over a data source

The Java Stream API provides intermediate operations such as `filter`, `map`, `sorted` and terminal operations such as `collect`, `count`, `reduce`, `forEach`. Intermediate operations are typically lazy: they build the pipeline without traversing data yet. The pipeline executes when a terminal operation is invoked.

```java
import java.util.List;
import java.util.stream.Collectors;

List<String> names = List.of("An", "Bình", "Chi", "Dũng");

List<String> selected = names.stream()
    .filter(name -> name.length() > 2)
    .map(String::toUpperCase)
    .collect(Collectors.toList());

System.out.println(selected);
```

`names.stream()` creates a Stream describing how to traverse the data. `filter` and `map` chain processing steps; `collect` triggers traversal and collects results into a new collection. The original list continues to exist independently of the resulting list.

A Java Stream is not a storage structure. Once a stream has been consumed by a terminal operation, that stream cannot be reused for another traversal. To process the data again, create a new stream from a re-traversable source, such as calling `names.stream()` again.

A Java Stream processes sequentially on the calling thread by default. Parallel processing can be requested with `parallelStream()` or `parallel()`, though this only changes how elements are processed. It does not create a demand protocol like Reactive Streams and does not turn terminal operations into an API returning asynchronous results. Usually, calling `collect`, `count`, or `forEach` still waits for the computation to finish before returning control.

```java
import java.util.List;
import java.util.stream.Collectors;

List<Integer> numbers = List.of(12, 80, 120, 240);

List<Integer> largeResults = numbers.parallelStream()
    .filter(number -> number > 100)
    .map(number -> number * number)
    .collect(Collectors.toList());
```

In the example, elements can be processed in parallel using Java Stream's execution mechanism, yet the calling thread still receives `largeResults` after the terminal operation finishes. Pay attention to thread safety of processing functions, side effects, result order, and task-splitting overhead. Do not assume `parallelStream()` is always faster than sequential processing.

## Reactive stream: processing data and signals on demand

Reactive Streams focuses on communication between sender and receiver. The standard protocol defines these roles:

- `Publisher<T>` emits elements of type `T`.
- `Subscriber<T>` receives signals from the publisher.
- `Subscription` is the link allowing the subscriber to request more elements via `request(n)` or cancel via `cancel()`.
- `Processor<T, R>` is both a subscriber to an upstream source and a publisher to downstream; operators in reactive libraries play a similar intermediate processing role.

In Reactor, `Flux<T>` represents zero to many elements, while `Mono<T>` represents zero to at most one element. They are publisher types that can be chained with operators to form pipelines:

```java
import reactor.core.publisher.Flux;

Flux<String> names = Flux.just("An", "Bình", "Chi", "Dũng")
    .filter(name -> name.length() > 2)
    .map(String::toUpperCase);

names.subscribe(
    value -> System.out.println("Received: " + value),
    error -> System.err.println("Error: " + error.getMessage()),
    () -> System.out.println("Completed")
);
```

The pipeline above looks similar in processing form to a Java Stream: filter then transform each name. However, results are delivered to the subscriber via `onNext` signals, followed by `onComplete` on success or `onError` on failure. The subscriber can control data demand at the Reactive Streams level. With a synchronous publisher like `Flux.just`, signals may be emitted right during the `subscribe` call; with an asynchronous source or scheduler, signals may arrive later on another execution thread.

Reactive does not mean every source automatically runs asynchronously. A Reactor pipeline can emit data synchronously on the calling thread. To create a thread-switching boundary, an asynchronous source or appropriate scheduler configuration is needed, such as `subscribeOn` or `publishOn`. Similarly, calling `block()` to get a result synchronously causes the calling thread to wait and loses non-blocking benefits at that point.

## Direct comparison

| Aspect | Collection | Java Stream (`java.util.stream`) | Reactive stream (Reactive Streams / Reactor) |
|---|---|---|---|
| Primary purpose | Store and manage elements | Describe a computation over a data source | Coordinate sender and receiver of data via signals |
| Data | Elements held in the structure | Read from a source; pipeline does not store intermediate results like a collection | Can emit data over time without holding all results in memory |
| Activation | Add, remove, access, or iterate operations | Terminal operation triggers the pipeline | `subscribe` establishes subscription and starts lazy sources |
| Consumption | Access or iterate via iterator/loop | Terminal operations like `collect`, `count`, `reduce` | Subscriber receives `onNext`, `onError`, `onComplete` |
| Demand throttling | No common demand protocol | No `request(n)` per Reactive Streams | Has `request(n)` and `cancel()` |
| Asynchrony | Not provided by collections | Sequential by default; parallel stream supports parallel execution, though terminal ops usually wait | Supports asynchronous processing and scheduler boundaries; exact behavior depends on source and pipeline |
| Reusability | Can be iterated multiple times depending on collection | Each Stream is consumed only once | Can have multiple subscriptions; re-running vs sharing depends on cold/hot source |
| Infinite or long-lived data | Unsuitable for storing an entire infinite stream | Can describe infinite sources, though terminal ops must have a stopping condition | Suits long-lived event streams; subscriber can limit demand or cancel |
| Errors | Usually raised directly from operations or iteration | Exceptions thrown during pipeline execution | Represented by `onError` signal, recoverable via operators |

Do not infer capabilities merely from naming. A collection can serve as a source for both Java Stream and reactive stream. Both Java Stream and reactive stream have operators like `map` and `filter`, but their consumption protocols and lifecycles differ.

## Backpressure: a key distinction of Reactive Streams

The Java Stream API does not define a demand mechanism between the processor and the data source. When a terminal operation traverses a source, elements are pulled through the pipeline according to the Stream implementation. `limit` can be used to cap the number of processed elements, but `limit` is a pipeline operator, not a protocol for a subscriber to inform a publisher how many elements it can currently accept.

Reactive Streams has backpressure. The subscriber calls `request(n)` to indicate how many elements it is ready to receive. The publisher must honor the total requested demand and not emit `onNext` beyond demand. The subscriber can also call `cancel()` to terminate the subscription. Intermediate operators can adjust or buffer demand, so attention must be paid to buffer and prefetch limits when designing pipelines.

The following Reactor example shows a subscriber requesting in small batches:

```java
import org.reactivestreams.Subscription;
import reactor.core.publisher.BaseSubscriber;
import reactor.core.publisher.Flux;

Flux.range(1, 20).subscribe(new BaseSubscriber<Integer>() {
    @Override
    protected void hookOnSubscribe(Subscription subscription) {
        request(3); // Initially request only three elements.
    }

    @Override
    protected void hookOnNext(Integer value) {
        System.out.println("Processed: " + value);
        request(3); // Request more after processing the current element.
    }
});
```

The snippet illustrates demand control; in real applications, batch sizes and request timing must be determined based on processing capacity. With `Long.MAX_VALUE`, a subscriber signals unbounded demand. A non-positive request violates the contract and leads to an error.

Backpressure is especially useful when a source can emit rapidly or continuously while the receiver has finite processing capacity. It helps coordinate speeds and limit the amount of pending data. Backpressure does not automatically make a blocking function non-blocking; blocking I/O inside an operator can still hold the execution thread.

## Time and continuously arriving data

Collections usually represent already-present elements. Java Streams usually process one pass of data from a source, even if the source can be generated lazily or infinitely. Reactive streams fit when data originates over time: messages from a message broker, user events, state changes, sensor data, or results from asynchronous services.

For example, `Flux.interval` emits an incrementing number periodically. A pipeline can take the first few elements and consume them:

```java
import java.time.Duration;
import reactor.core.publisher.Flux;

Flux.interval(Duration.ofMillis(500))
    .take(3)
    .subscribe(value -> System.out.println("Tick: " + value));
```

This source emits over time on Reactor's timer scheduler. `take(3)` limits the element count; after receiving three elements, the subscription is cancelled and the source stops emitting for that subscriber. This is a natural representation for a sequence of events with emission timestamps, whereas collections do not describe when elements appear.

Java Streams can also generate infinite data with `Stream.generate` or `Stream.iterate`, yet the terminal operation must have a stopping condition such as `limit`. The Stream API does not provide a subscriber contract for a receiver to independently throttle demand or cancel an active event source.

## Converting between collections, Java Streams, and reactive streams

These models can be combined within the same application. Collections often serve as initial data sources; Java Streams suit local computations over an existing dataset; reactive streams suit chaining asynchronous sources, handling events, or controlling demand.

### From collection to reactive stream

Reactor can create a `Flux` from an `Iterable`:

```java
List<String> cachedNames = List.of("An", "Bình", "Chi");

Flux<String> names = Flux.fromIterable(cachedNames)
    .filter(name -> name.length() > 2);
```

This conversion does not automatically turn a collection into an asynchronous event source. `Flux.fromIterable` usually iterates the collection upon subscription; without adding a scheduler boundary or an asynchronous source, emission may run synchronously on the thread executing the subscription.

### From Java Stream to reactive stream

A Java Stream can be converted into a `Flux`, noting that a Java Stream can only be consumed once. If the publisher may be subscribed to multiple times, supply a new Stream for each subscription:

```java
List<String> cachedNames = List.of("An", "Bình", "Chi");

Flux<String> names = Flux.fromStream(cachedNames::stream)
    .map(String::toUpperCase);
```

The form `Flux.fromStream(cachedNames.stream())` receives a single concrete Stream object, usable only once. Using the supplier `cachedNames::stream` allows Reactor to obtain a fresh Stream when needed for each subscription. Ensure the source can produce fresh streams and has proper resource lifecycle management.

### Collecting reactive results back into a collection

When a complete data structure is genuinely needed, elements of a `Flux` can be collected into a `List`:

```java
Mono<List<String>> allNames = Flux.just("An", "Bình", "Chi")
    .map(String::toUpperCase)
    .collectList();
```

`collectList()` produces a `Mono<List<String>>`; the list is only available once the source completes. This works well for finite streams with controllable result sizes. If the source is long-lived or infinite, collecting everything into a collection will never complete or may consume unbounded memory. In those cases, process element by element or in batches instead of accumulating everything.

## Choosing the tool for the problem

| Need | Typically appropriate choice | Reason |
|---|---|---|
| Store a list of orders to access, update, and iterate multiple times | `List<Order>` or suitable collection | Requires a data storage and manipulation structure |
| Filter, transform, and aggregate a finite in-memory dataset | Java Stream | Concise pipeline; terminal operation produces synchronous result |
| Process CPU computations in parallel over a finite dataset | Java parallel Stream or suitable executor | Work can be partitioned; measure performance and control side effects |
| Combine multiple asynchronous I/O calls | `Mono` / `Flux` and reactive clients | Asynchronous results can be chained without blocking at each step |
| Ingest continuous events with differing emission and consumption rates | Reactive Streams | Provides demand, subscription cancellation, and terminal signals |
| Need both stored data and reactive processing | Collection combined with `Flux.fromIterable` or reactive repositories | Each component fulfills its proper role in the architecture |

When choosing reactive streams, inspect the entire chain from source to subscriber. A pipeline returning `Flux` that internally calls synchronous JDBC or `block()` can still occupy a thread while waiting. Schedulers can isolate some blocking tasks, but do not change the nature of the underlying API. Prefer drivers and clients supporting non-blocking I/O when high concurrency is required.

## Common misconceptions to avoid

- **Collections and Streams are the same:** collections store elements; Java Streams describe computations traversing a source. A Stream is not a copy of a collection and does not store intermediate results like a list.
- **Java Streams and reactive streams are identical because both have `map` and `filter`:** operator names are similar, while activation mechanisms, consumption protocols, demand, and lifecycles differ.
- **Parallel Stream is reactive:** parallel processing is not synonymous with an asynchronous protocol with backpressure. A parallel Stream's terminal operation still typically returns results after computation finishes.
- **Reactive always runs on another thread:** reactive sources can emit synchronously. Check the source and scheduler to determine where execution occurs.
- **Converting a collection to `Flux` provides backpressure across all layers:** the publisher honors demand at the protocol level, yet operators may buffer or prefetch. Configure and monitor pipeline limits.
- **Every `Flux` can be collected into a `List`:** only collect all elements when the source is finite and result size is controlled.

When designing Java applications, start from the nature of the data and how it is consumed. Use collections to store data, Java Streams to describe computations over finite sources, and reactive streams when coordinating signals over time, handling asynchronous operations, or throttling demand between producer and consumer. Clearly distinguishing these three roles keeps pipelines readable, improves resource control, and prevents accidentally introducing blocking points into reactive flows.
