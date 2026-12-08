# Reading Files and I/O Sources: Checking Blocking Behavior of Adapters

When bringing a synchronous I/O API into a reactive pipeline, merely wrapping the call in `Mono` or `Flux` does not make that operation non-blocking. If a file read, JDBC query, or synchronous library call runs on an event-loop thread, that thread remains held until I/O finishes. A proper reactive adapter defers the operation until subscription time, runs blocking work on an appropriate scheduler, manages resource lifecycles, and provides ways to verify actual runtime behavior.

This lesson belongs to the **Source Creation** chapter of the **REACTIVE_PROGRAMMING** module. The module focuses on reactive thinking through asynchronous event streams, the Publisher–Subscriber contract, and Reactive Streams backpressure; learners practice `Mono`, `Flux`, operator composition, scheduler control, error handling, and pipeline testing in the Java ecosystem. Within this lesson, we use Project Reactor to turn file reading and synchronous I/O into reactive sources with controlled behavior.

## Wrapping a Blocking Call Does Not Make It Non-Blocking

Suppose an application needs to read a file's contents using `Files.readString`, a synchronous Java API:

~~~java
Mono<String> unsafeRead(Path path) throws IOException {
    return Mono.just(Files.readString(path));
}
~~~

This code reads the file immediately when the `Mono.just(...)` expression is evaluated. Reading happens on the caller thread, before anyone subscribes. If the operation throws `IOException`, the exception is also thrown right at publisher creation instead of becoming a `Mono` `onError` signal.

`Mono.fromCallable` defers the call until subscription and turns exceptions into error signals:

~~~java
Mono<String> content = Mono.fromCallable(
    () -> Files.readString(path)
);
~~~

However, the publisher above still runs the `Callable` on whichever thread performs the subscription if no scheduler is specified. If an HTTP event loop subscribes to this publisher, the file read can still block the event loop. You need to assign a scheduler for blocking sources:

~~~java
Mono<String> readText(Path path) {
    return Mono.fromCallable(() -> Files.readString(path))
        .subscribeOn(Schedulers.boundedElastic());
}
~~~

`fromCallable` handles deferral and converts exceptions into reactive signals. `subscribeOn(Schedulers.boundedElastic())` moves source execution onto a scheduler designed for blocking tasks with unbounded wait times. Upon subscription, Reactor schedules the `Callable` on a worker of this scheduler; the subscribing thread does not wait for the file read to finish.

We can compare the three cases:

| How publisher is created | When file is read | Executing thread |
|---|---|---|
| `Mono.just(Files.readString(path))` | Immediately when expression is evaluated | Method caller thread |
| `Mono.fromCallable(() -> Files.readString(path))` | On subscribe | Subscribing thread if scheduler is not changed |
| `Mono.fromCallable(...).subscribeOn(boundedElastic())` | On subscribe | Worker of `boundedElastic` |

Therefore, the two conditions to verify are **execution timing** and **executing thread**. A publisher can be lazy yet still block an inappropriate thread.

## Choosing the Right Scheduler for Synchronous I/O

Reactor provides several schedulers for different purposes:

| Scheduler | Characteristics | Typical usage |
|---|---|---|
| `Schedulers.parallel()` | Fixed-size worker pool suited for short CPU computations | Data parsing, CPU-bound transformations |
| `Schedulers.boundedElastic()` | Pool for blocking tasks with bounded workers and queues | Synchronous file reads, JDBC, blocking HTTP clients, legacy APIs |
| `Schedulers.immediate()` | Executes immediately on the current thread | Cases needing direct execution, not for blocking I/O |
| `Schedulers.single()` | Single shared sequential worker | Lightweight ordered work on one thread, not for long blocking I/O |

Do not move synchronous file reads to `parallel()` just because the name sounds fast. `parallel` workers are meant for CPU-bound work; blocking them with I/O can stall other pipelines sharing that scheduler.

`boundedElastic` is not an infinite resource either. The scheduler caps worker count and queued tasks according to Reactor's configuration. If the application submits too many blocking tasks, tasks may wait in the queue. Thus, apply concurrency limits at the caller layer, monitor latency, and avoid launching millions of blocking operations simultaneously.

### `subscribeOn` and `publishOn` have different roles

`subscribeOn` affects the subscription process and upstream source execution. This is the operator to use to move a blocking call inside `fromCallable` onto `boundedElastic`.

`publishOn` switches downstream signal processing to the specified scheduler. It does not move a source call that already ran upstream onto the new scheduler:

~~~java
// Insufficient to move the Files.readString call off the subscribing thread.
Mono<String> unsafe = Mono.fromCallable(
        () -> Files.readString(path))
    .publishOn(Schedulers.boundedElastic());

// Moves Callable execution onto boundedElastic.
Mono<String> safe = Mono.fromCallable(
        () -> Files.readString(path))
    .subscribeOn(Schedulers.boundedElastic());
~~~

You can combine both when you need to read a file on a blocking worker and then process its contents on a compute scheduler:

~~~java
Mono<ParsedDocument> document = readText(path)
    .publishOn(Schedulers.parallel())
    .map(this::parseDocument);
~~~

In this example, reading the file executes on `boundedElastic`; the parsing step after `publishOn` executes on `parallel`. Shift to the compute scheduler only when downstream work genuinely needs CPU resources and fits the application's thread budget.

## Reading Files Line by Line and Closing Resources Properly

Reading the entire content with `Files.readString` suits moderately sized files. For large files, reading line by line lets the pipeline process data incrementally and avoids holding the entire content in memory.

`Files.lines(path)` returns a `Stream<String>` backed by a system resource that must be closed. You can combine it with `Flux.using` to open the stream on subscribe and close it when the publisher completes or is cancelled:

~~~java
Flux<String> readLines(Path path) {
    return Flux.using(
        () -> Files.lines(path),
        stream -> Flux.fromStream(stream),
        Stream::close
    ).subscribeOn(Schedulers.boundedElastic());
}
~~~

The three parts of `Flux.using` each play a role:

1. Resource supplier opens the stream when subscribed.
2. Source factory converts the stream into a `Flux` emitting lines.
3. Resource cleanup closes the stream when consumption ends or the subscription is cancelled.

`subscribeOn(boundedElastic())` ensures opening, reading, and closing the resource happen during source execution on the scheduler intended for blocking I/O. Keep cleanup inside the publisher; if you merely call `Files.lines` and omit `Stream.close`, file descriptors can remain open longer than intended.

If only part of the content is needed, the Subscriber can cancel after receiving enough lines:

~~~java
StepVerifier.create(readLines(path).take(3))
    .expectNext("dòng thứ nhất", "dòng thứ hai", "dòng thứ ba")
    .verifyComplete();
~~~

`take(3)` cancels the upstream subscription after receiving three elements. With the `using` structure, this cancellation triggers cleanup to close the stream. This is why resource lifecycles must be bound to subscription lifecycles.

## Adapting Other Synchronous I/O APIs into Reactive Sources

The same principle applies to many adapters:

~~~java
Mono<Account> loadAccount(String id) {
    return Mono.fromCallable(() -> jdbcDao.findAccount(id))
        .subscribeOn(Schedulers.boundedElastic());
}

Mono<Response> callLegacyClient(Request request) {
    return Mono.fromCallable(() -> legacyHttpClient.execute(request))
        .subscribeOn(Schedulers.boundedElastic());
}
~~~

These examples fit when `jdbcDao` and `legacyHttpClient` are synchronous APIs. They do not turn JDBC or the HTTP client into a non-blocking protocol; they isolate blocking wait time on an appropriate worker and bring results into the Publisher–Subscriber contract.

If a library already provides a reactive driver or genuinely asynchronous I/O API, prefer the library's native adapter. Do not move a non-blocking API onto `boundedElastic` merely because it performs I/O. Choose the scheduler based on the API's actual runtime behavior, not solely on whether the method name contains words like “read”, “send”, or “query”.

## Verifying Adapter Blocking Behavior

Testing an adapter should examine at least three aspects:

- **Lazy:** does the I/O operation run when creating the publisher or only on subscribe?
- **Scheduler:** does blocking work run on an appropriate worker?
- **Resources and errors:** are resources closed on completion or cancellation, and do exceptions become `onError`?

### Verifying laziness and error signals with StepVerifier

You can use a counter to confirm the call does not run before subscribing:

~~~java
AtomicInteger calls = new AtomicInteger();

Mono<String> source = Mono.fromCallable(() -> {
    calls.incrementAndGet();
    return "nội dung";
}).subscribeOn(Schedulers.boundedElastic());

assertEquals(0, calls.get());

StepVerifier.create(source)
    .expectNext("nội dung")
    .verifyComplete();

assertEquals(1, calls.get());
~~~

This test confirms `Callable` runs only when subscribed and is invoked once for that subscription. If the publisher is subscribed to multiple times, a standard `fromCallable` re-invokes the `Callable` for each subscription; consider caching if business rules truly require sharing a read result.

For missing or unreadable paths, I/O errors become `onError` signals:

~~~java
StepVerifier.create(readText(Path.of("missing-file.txt")))
    .expectError(IOException.class)
    .verify();
~~~

`Files.readString` throws `IOException`; `Mono.fromCallable` converts that exception into a publisher error. In application code, callers can handle errors with `onErrorMap`, `onErrorResume`, or let them propagate to an appropriate error-handling boundary.

### Observing the executing thread

During development, you can log the thread name directly inside the I/O call:

~~~java
Mono<String> readTextWithTrace(Path path) {
    return Mono.fromCallable(() -> {
        log.debug("Reading file on {}", Thread.currentThread().getName());
        return Files.readString(path);
    }).subscribeOn(Schedulers.boundedElastic());
}
~~~

Logging inside the `Callable` shows which thread actually performs the read. Logging inside a `doOnNext` placed after `publishOn` shows which thread processes downstream signals, not which thread performed the I/O. Place observation points at the exact boundary you want to verify.

### Detecting blocking with BlockHound

BlockHound is a runtime verification tool that can detect certain instrumented blocking calls when they execute on threads marked as non-blocking, such as `Schedulers.parallel()` workers. In a test suite, you can install BlockHound once:

~~~java
BlockHound.install();
~~~

Then verify detection with a recognized blocking call:

~~~java
Mono<String> blockingProbe = Mono.fromCallable(() -> {
    Thread.sleep(10);
    return "done";
}).subscribeOn(Schedulers.parallel());

StepVerifier.create(blockingProbe)
    .expectError(BlockingOperationError.class)
    .verify();
~~~

This probe confirms BlockHound is catching blocking calls on non-blocking schedulers. To test a specific adapter, run the adapter's call on a non-blocking scheduler in an environment with BlockHound active and observe the error if the underlying method is instrumented. Afterward, switch the adapter back to `boundedElastic` and re-test business behavior.

BlockHound is not proof that every I/O API is non-blocking or that every blocking operation has been detected. Detection capability depends on instrumented methods, library versions, JDK version, and integration configuration. For native APIs or uninstrumented libraries, combine thread observation, latency measurement, and vendor documentation checks.

## Common Design Mistakes

| Practice | Problem | How to handle |
|---|---|---|
| `Mono.just(blockingCall())` | Executes I/O immediately at publisher creation | Use `Mono.fromCallable` |
| `fromCallable` without `subscribeOn` | Blocking can run on the subscribing thread, including event loops | Use `subscribeOn(boundedElastic())` |
| Only placing `publishOn(boundedElastic())` after the source | Moves downstream handling but does not move the source call | Apply `subscribeOn` to the blocking source |
| Putting blocking I/O inside `map` on a `parallel` stream | Holds compute workers during I/O waits | Isolate blocking source with `fromCallable` and `subscribeOn` |
| Using `Files.lines` without closing the stream | Can leak file descriptors | Bind resource to subscription with `Flux.using` |
| Blocking with `block()` on request paths | Loses async benefits and can block event loops | Return `Mono`/`Flux` to callers |
| Using `boundedElastic` for every kind of I/O | Consumes workers and blurs blocking/non-blocking boundaries | Prefer reactive drivers when available; isolate only blocking APIs |

## Process for Designing an I/O Adapter

When converting a synchronous API into a reactive source, follow this sequence:

1. Determine whether the call is blocking from library documentation and actual runtime behavior.
2. Use `fromCallable` for single results or `Flux.using` for sources requiring resource management.
3. Use `subscribeOn(Schedulers.boundedElastic())` to isolate blocking operations from event loops and compute schedulers.
4. Ensure exceptions become `onError` and resources are closed on completion or cancellation.
5. Use StepVerifier to check laziness, data, errors, and subscription cancellation; use thread observation and BlockHound as supplementary verification layers.
6. Bound concurrency and monitor queues as I/O traffic grows.

A good reactive adapter preserves the business semantics of the original API while making execution timing, executing threads, error signals, and resource lifecycles explicit. Once those characteristics are verified, combining I/O sources with `Mono`, `Flux`, and downstream operators becomes safer and more predictable.
