# Subscription and Execution Timing

In reactive programming, a `Mono<T>` or `Flux<T>` describes a data source that will emit results in the future. Building a pipeline only wires processing steps together; the data source normally does not start working until there is a **subscription**. A subscription connects the receiver to the publisher, communicates demand for how many elements to receive, and allows canceling the stream when no longer needed.

This concept is especially important when using RSocket. A `request-response` or `request-stream` call is typically represented by a `Mono` or `Flux`. Only when that publisher is subscribed to is the RSocket interaction initiated; afterward, demand and cancellation signals can propagate back through the reactive chain to regulate the data stream.

## 1. Publisher, Subscriber, and Subscription

Reactive Streams defines three main roles:

| Component | Responsibility |
|---|---|
| `Publisher<T>` | Provides a sequence of elements, an error, or a completion signal. In Reactor, `Mono<T>` emits at most one element, while `Flux<T>` emits zero to many elements. |
| `Subscriber<T>` | Subscribes to receive data and handles `onNext`, `onError`, and `onComplete` signals. |
| `Subscription` | Represents the relationship between a subscriber and a publisher; allows requesting more data via `request(n)` or stopping reception via `cancel()`. |

The basic sequence of a subscription is as follows:

1. The subscriber calls `subscribe()` on the publisher.
2. The publisher calls `onSubscribe(subscription)` to provide the stream-control object.
3. The subscriber calls `request(n)` to indicate it is ready to receive up to `n` elements.
4. The publisher emits elements via `onNext(value)` according to available demand.
5. The stream terminates with exactly one terminal signal: `onComplete()` or `onError(error)`. The subscriber may also call `cancel()` before the stream finishes.

```text
Subscriber                         Publisher
    |                                  |
    |----------- subscribe() --------->|
    |<------ onSubscribe(subscription)-|
    |                                  |
    |----------- request(2) ---------->|
    |<----------- onNext(A) -----------|
    |<----------- onNext(B) -----------|
    |                                  |
    |<--------- onComplete() ----------|
```

`request(n)` is the backpressure mechanism of Reactive Streams. A subscriber can request one element at a time, in batches, or request unbounded demand using `Long.MAX_VALUE`. Convenience `subscribe()` overloads in Reactor typically request unbounded demand; therefore, if you need demand control, use a subscriber with an explicit request strategy.

The following example processes one element at a time and only then requests the next one:

```java
Flux.range(1, 5)
    .subscribe(new BaseSubscriber<Integer>() {
        @Override
        protected void hookOnSubscribe(Subscription subscription) {
            request(1);
        }

        @Override
        protected void hookOnNext(Integer value) {
            process(value);
            request(1);
        }
    });
```

Demand expresses the subscriber's capacity to receive, not a commitment to a rate per second. A publisher may use internal buffers or prefetching, but must obey the rule not to emit more elements than the demand authorized by the subscriber.

## 2. Four Moments to Distinguish

When reading a reactive pipeline, distinguish between pipeline assembly time, subscription time, request time, and signal time.

| Moment | What Happens | Example |
|---|---|---|
| Assembly time | Publishers and operators are wired into a pipeline. Normally, logic inside operators has not run yet. | Calling `map`, `filter`, `flatMap` to build a processing chain. |
| Subscription time | A subscriber attaches to the publisher; subscription propagates from downstream to upstream. Cold sources normally start work at this stage. | Calling `mono.subscribe()` or the framework subscribing to a returned publisher. |
| Request time | The subscriber emits demand via `request(n)`. The publisher is permitted to emit data according to that demand. | `BaseSubscriber.request(1)`. |
| Signal time | Callbacks receive `onNext`, `onError`, or `onComplete`. Depending on the source and scheduler, signals may arrive immediately or later. | Callbacks in `subscribe(onNext, onError, onComplete)`. |

With synchronous sources like `Flux.range`, elements may be emitted immediately on the thread calling `subscribe()`. Thus, the `onNext` callback can even run before the `subscribe()` call returns. With asynchronous sources such as network streams or `Flux.interval`, signals typically arrive later.

The core point is that **creating a publisher does not mean executing the publisher**. However, check how input values are constructed: a Java expression evaluated before being passed into `Mono.just(...)` still runs immediately at assembly time.

## 3. Lazy Execution: Running at Subscription Time

Compare two ways of creating a `Mono`:

```java
// readProfile() is called immediately when this line executes.
Mono<Profile> eager = Mono.just(readProfile());

// readProfile() is called only when a subscription occurs.
Mono<Profile> lazy = Mono.fromCallable(this::readProfile);
```

`Mono.just(value)` holds a value that already exists. It does not defer evaluating the expression used to produce `value`. By contrast, `Mono.fromCallable(...)` holds a task and invokes that task when the publisher is subscribed to. If the task throws an exception, Reactor converts the exception into an `onError` signal.

When you need to create a new publisher for each subscriber, use `defer`:

```java
Mono<Profile> profilePerSubscriber = Mono.defer(() ->
    Mono.fromCallable(this::readProfile)
);
```

The function inside `defer` is called each time there is a subscription. This is useful when you need to read the latest state, build a fresh request, or capture the current timestamp per invocation.

```java
Mono<Instant> requestTime = Mono.defer(() -> Mono.just(Instant.now()));
```

If a cold publisher is subscribed to twice, the source work is typically executed twice:

```java
Mono<Profile> profile = Mono.fromCallable(this::readProfile);

profile.subscribe(this::useProfile);
profile.subscribe(this::auditProfile);
```

Two independent subscriptions can trigger two data reads. This is also important to keep in mind for publishers representing RSocket calls: in the typical case, each subscription to a request publisher initiates a separate interaction with the remote peer. Operators such as `cache`, `share`, or other sharing mechanisms can change this behavior; do not assume every publisher creates a new request or shares one request.

## 4. Cold Publishers and Hot Publishers

Subscription has different semantics depending on the source type:

- **Cold publishers** start emitting data per subscriber. Each subscriber typically gets its own execution and receives the sequence starting from the beginning. Publishers created from `Mono.fromCallable`, `Flux.range`, or a regular RSocket request call normally behave as cold publishers.
- **Hot publishers** can emit data independently of subscribers. A subscriber joining late may miss elements emitted earlier. Events pushed from a shared source, such as a `Sinks.Many`, are a common example.

```java
// Each subscription creates a new sequence.
Flux<Integer> cold = Flux.defer(() -> Flux.range(1, 3));

// Multiple subscribers can observe the same shared source.
Flux<Integer> shared = Flux.range(1, 3).share();
```

`share()` changes the lifecycle and how data is distributed across subscribers. Choose cold or hot based on business requirements: whether each client needs an independent result per request, or multiple clients need to observe the same ongoing event stream.

## 5. Subscription Triggers the RSocket Interaction

In Spring RSocket, `RSocketRequester` creates publishers for the interaction models. Calling `route(...)`, `data(...)`, and `retrieveMono(...)` or `retrieveFlux(...)` builds the publisher. Only when the publisher is subscribed to does the client execute the interaction with the server.

### Request-response

```java
Mono<Quote> latestQuote = requester
    .route("quotes.latest")
    .data("ACME")
    .retrieveMono(Quote.class);

return latestQuote;
```

The publisher has type `Mono<Quote>` because the interaction returns at most one result. If a service or controller method returns this `Mono` to the framework, the framework subscribes at the request-handling boundary. Calling `subscribe()` manually here can detach the workflow from the framework's request lifecycle.

### Request-stream

```java
Flux<Quote> quotes = requester
    .route("quotes.stream")
    .data(new QuoteRequest("ACME"))
    .retrieveFlux(Quote.class);

return quotes
    .take(10)
    .doOnNext(this::handleQuote)
    .doFinally(signal -> log.debug("Quote stream ended: {}", signal));
```

When the publisher is subscribed to, the client opens a request-stream. `Flux` represents multiple results, and subscriber demand is used to regulate data reception. In the example, `take(10)` completes after at most ten elements and cancels the upstream subscription; cancellation propagates through the chain so RSocket can stop the requested stream.

### Fire-and-forget

```java
Mono<Void> sendAuditEvent = requester
    .route("audit.record")
    .data(event)
    .send();

return sendAuditEvent;
```

`send()` returns `Mono<Void>`. Subscription initiates the send operation. Because fire-and-forget has no response payload from the server, completion of this publisher must not be interpreted as server-side business processing having finished and succeeded; it reflects only the send lifecycle at the API and transport level.

### Request-channel

Request-channel allows the client to send an input publisher while simultaneously receiving an output publisher:

```java
Flux<PriceUpdate> updates = requester
    .route("prices.channel")
    .data(clientCommands)
    .retrieveFlux(PriceUpdate.class);

return updates;
```

Here, `clientCommands` is the data source the client sends; `updates` are the elements the server returns. Subscribing to `updates` starts the channel interaction. Both directions can continue operating within the same interaction and both must be managed according to the subscription lifecycle.

On the server side, Spring can manage the subscription for the publisher returned by a handler:

```java
@MessageMapping("quotes.stream")
public Flux<Quote> stream(QuoteRequest request) {
    return quoteService.stream(request.symbol());
}
```

The handler returns a `Flux` so the framework connects it to the incoming RSocket request. There is no need to call `subscribe()` inside the handler. Subscribing manually can spawn a detached stream where the framework no longer controls demand, errors, and cancellation tied to the client connection.

## 6. Controlling Threads and Execution Timing

Subscription determines when the source is activated; a scheduler determines where a piece of work executes. These two concepts are related, not identical. A reactive pipeline does not automatically run in parallel just because it uses `Flux` or `Mono`.

```java
Mono<Profile> profile = Mono.fromCallable(() -> repository.loadProfile("u-42"))
    .subscribeOn(Schedulers.boundedElastic())
    .map(this::toProfileView)
    .publishOn(Schedulers.parallel())
    .map(this::calculateSummary);

return profile;
```

- `subscribeOn(...)` affects where the subscription takes place and where the upstream source starts running. `boundedElastic` fits when synchronous or blocking library APIs must be called.
- `publishOn(...)` switches handling of downstream signals from that operator position onward to the chosen scheduler. In the example, `calculateSummary` runs on a scheduler suited for CPU work.
- Without specifying a scheduler, synchronous operators generally run on the thread emitting the signal. Asynchronous sources may emit on a separate thread managed by the source or library itself.

With RSocket, network I/O is typically handled by the runtime on event loops. Do not call blocking operations such as `block()`, synchronous JDBC queries, or `Thread.sleep()` directly on an event loop, because one blocked thread can slow down many connections. If a blocking API must be used, isolate that task on an appropriate scheduler; prefer reactive drivers and APIs whenever possible.

## 7. Canceling a Subscription and Managing Lifecycles

A subscription is not only for starting data reception. It is also how the receiver expresses that it no longer needs the stream. Reactor provides `Disposable` from `subscribe()` overloads:

```java
Disposable subscription = quotes.subscribe(
    this::handleQuote,
    error -> log.error("Cannot receive quotes", error),
    () -> log.info("Quote stream completed")
);

// When the screen closes or the user leaves the stream:
subscription.dispose();
```

`dispose()` cancels the subscription. With request-stream or request-channel, the cancel signal propagates through the pipeline and can cause the RSocket interaction to stop. When remote resources are released also depends on the publisher, transport, and how the handler handles cancellation.

You can observe terminal signals to clean up resources:

```java
Flux<Data> stream = dataService.stream()
    .doFinally(signalType -> releaseLocalResources());
```

`doFinally` is called when the stream completes, errors, or is canceled. For asynchronous resources with their own closing procedure, use Reactor's resource-management operators such as `usingWhen` so cleanup stays within the reactive lifecycle.

A subscriber must handle errors. Using `subscribe()` without an error consumer can send errors to Reactor's default error handler and make them hard to correlate with request context. In services and controllers, it is usually best to let errors keep flowing inside `Mono` or `Flux` and handle them at the application boundary.

## 8. Common Mistakes

| Practice | Consequence | Fix |
|---|---|---|
| Creating a publisher but never subscribing and never returning it to the framework | A cold publisher is never activated, so the expected work never runs. | Return `Mono`/`Flux` to the caller or subscribe at the boundary owning the task lifecycle. |
| Calling `subscribe()` inside a service and returning a different publisher | Creates a side subscription; the caller loses full control over errors, cancellation, and completion timing of that work. | Compose tasks with `map`, `flatMap`, `then`, or an appropriate operator and return a single pipeline. |
| Using `Mono.just(expensiveCall())` expecting lazy behavior | `expensiveCall()` already ran before `Mono.just` was created. | Use `fromCallable`, `fromSupplier`, or `defer` as needed. |
| Subscribing multiple times to a cold publisher | May repeatedly execute queries, side effects, or RSocket requests. | Clarify whether each subscriber needs its own interaction or shared/cached results. |
| Blocking an event loop with `block()` or blocking APIs | Reduces capacity to serve concurrent connections and can cause stalls. | Keep pipelines non-blocking; isolate blocking parts on an appropriate scheduler. |
| Not managing subscriptions of a long-lived stream | The stream may keep holding resources after the user no longer needs data. | Retain the `Disposable` when subscribing manually and cancel it when the usage lifecycle ends; prefer letting the framework manage it if possible. |

## 9. How to Inspect Execution Timing

When an RSocket request emits no data or emits data multiple times, check the following in order:

1. Has the publisher been subscribed to? If returned from a controller or handler, identify which framework is responsible for subscribing.
2. Is the source cold or hot? Does a new subscription re-trigger the request or side effects?
3. Are values computed at assembly time or subscription time? Check calls placed inside the argument to `just(...)`.
4. Has the subscriber generated demand? Are there operators limiting, holding, or dropping demand such as `take`, `limitRate`, or `onBackpressure...`?
5. Did the subscription end with `onComplete`, `onError`, or `cancel`? Check error handlers and cleanup with `doFinally` if needed.
6. Which thread is the work running on? Look for blocking operations that may be occupying an event loop or shared scheduler.

You can add logging at key points without creating a new subscription:

```java
Flux<Quote> traced = requester
    .route("quotes.stream")
    .data(new QuoteRequest("ACME"))
    .retrieveFlux(Quote.class)
    .doOnSubscribe(s -> log.debug("Quote subscription started"))
    .doOnRequest(n -> log.debug("Quote demand: {}", n))
    .doOnNext(quote -> log.debug("Received quote: {}", quote))
    .doOnError(error -> log.warn("Quote stream failed", error))
    .doFinally(signal -> log.debug("Quote subscription ended: {}", signal));
```

These hooks observe the lifecycle of an existing subscription. They are useful for distinguishing between a publisher created but not yet run, a stream running with no demand yet, and a stream that ended due to error or cancellation.

## Conclusion

Subscription is the link between a publisher and a data consumer: it activates cold sources, establishes demand, receives signals, and allows canceling the stream. When working with RSocket, identify which publisher represents the network interaction, who is responsible for subscribing, how demand is managed, and when the subscription ends. Understanding these moments lets you predict accurately when requests are sent, when data begins arriving, which thread tasks run on, and when resources are released as the client stops receiving data.
