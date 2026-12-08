# Scheduler, subscribeOn, and observeOn in RxJava

RxJava processes data through chains of events, but a chain emitting signals does not mean every operation runs on the same thread. When an application reads data from the network, transforms data, and updates the UI, we need to choose where each piece of work executes. RxJava uses **Scheduler** to represent an execution environment, **subscribeOn** to schedule subscription to the source, and **observeOn** to shift downstream signal processing.

This lesson belongs to the **RxJava** chapter of the **REACTIVE_PROGRAMMING** module. The module teaches thinking in asynchronous event streams, the Publisher–Subscriber contract, and Reactive Streams backpressure; learners practice **Mono**, **Flux**, operator composition, scheduler control, error handling, and pipeline testing in the Java ecosystem. In this section, we focus on RxJava 3 and how to select a Scheduler, place thread boundaries, manage subscription lifecycles, and test execution timing.

## What Is a Scheduler?

A **Scheduler** is the abstraction RxJava uses to schedule work. It decides whether a task executes on the current thread, a shared thread, a thread pool, or an application-provided executor. A Scheduler does not change the meaning of data; it changes how and when pipeline tasks execute.

A pipeline can contain multiple kinds of work:

- Reading files or calling synchronous HTTP libraries: may wait on I/O.
- Parsing JSON, computing, or filtering large datasets: mainly uses CPU.
- Updating UI components: must run on the platform's UI thread.
- Running sequential tasks: may require a single worker to preserve execution order.

Putting all work onto one thread can freeze the UI or force independent tasks to wait on each other. Conversely, creating too many threads increases context-switching overhead and memory usage. Choosing a Scheduler per work type helps balance those trade-offs.

## Common Schedulers in RxJava

RxJava 3 provides static Schedulers through the **Schedulers** class:

| Scheduler | Characteristics | Use cases |
|---|---|---|
| `Schedulers.io()` | Reuses workers for I/O tasks; can spawn more threads as demand rises and reclaim idle workers | Calling synchronous APIs, JDBC, file reads, or blocking libraries |
| `Schedulers.computation()` | Worker pool sized based on available CPUs | Parsing, calculations, and CPU-bound transformations |
| `Schedulers.single()` | One shared thread for tasks needing sequential execution | Lightweight tasks needing global ordering |
| `Schedulers.newThread()` | Creates a new thread per worker | Special cases needing a dedicated worker; avoid spawning repeatedly for short tasks |
| `Schedulers.trampoline()` | Queues tasks and runs them on the current thread | Sequential coordination without switching to another thread |
| `Schedulers.from(executor)` | Uses an application-provided Executor | Need pool control, resource limits, or integrating an existing executor |

Do not use `Schedulers.computation()` for blocking I/O. Its workers are designed for CPU-bound work; if they are tied up waiting on network or disk, other computations can be delayed.

`Schedulers.io()` fits synchronous APIs with wait times, but the pool can grow with concurrent workload. It is not an application-wide concurrency-bounded queue. If you need to cap the number of blocking operations, create an `ExecutorService` with an appropriate size and queue and wrap it with `Schedulers.from(executor)`. The application must manage the lifecycle of any executor it creates.

`Schedulers.single()` uses a single shared thread across subscriptions using that Scheduler. It is useful for lightweight sequential work, but one long blocking task will make every other task on that worker wait. `Schedulers.newThread()` creates a new worker instead of reusing a pool, so it is generally unsuitable when there are many short tasks.

On Android, applications often need to update the UI using RxAndroid's Scheduler:

~~~java
AndroidSchedulers.mainThread()
~~~

This is an additional Scheduler from the RxAndroid library, not part of RxJava core. For Java desktop or other UI frameworks, use the Scheduler provided by that platform.

## subscribeOn Schedules Subscription to the Source

`subscribeOn(scheduler)` schedules subscribing to the upstream source on the chosen Scheduler. For synchronous sources, the work taking place inside subscription typically also runs on that worker.

For example, reading a file with a synchronous API:

~~~java
Single<String> fileContent = Single.fromCallable(
        () -> Files.readString(path))
    .subscribeOn(Schedulers.io());
~~~

`Single.fromCallable` defers the `Files.readString` call until subscribe time and turns thrown exceptions into `onError`. `subscribeOn(Schedulers.io())` moves this call onto a worker meant for I/O. The thread calling `subscribe()` does not directly wait for the file read to finish.

If written as:

~~~java
Single<String> fileContent =
    Single.just(Files.readString(path))
        .subscribeOn(Schedulers.io());
~~~

then `Files.readString(path)` has already executed before `Single.just` receives its argument. `subscribeOn` cannot retroactively move an operation that already happened. For synchronous calls that can throw exceptions, place the call inside `fromCallable`, `fromSupplier`, or an appropriate deferred source.

`subscribeOn` also does not turn a blocking API into a non-blocking API. It only moves the work to an appropriate Scheduler so it does not occupy the subscribing thread, such as an event loop or UI thread. If the source is an asynchronous API that manages its own threads and callbacks, `subscribeOn` mainly schedules the registration step; it does not force every callback from that library to emit on the chosen worker.

In most pipelines, place one clear `subscribeOn` near the source. Multiple `subscribeOn` calls can appear in nested chains, but they can introduce extra scheduling steps and make it harder to tell where the source runs. Use `observeOn` when the goal is to shift signal processing after a specific boundary.

## observeOn Shifts Downstream Signal Processing

`observeOn(scheduler)` creates an asynchronous boundary: signals from this operator onward are scheduled for processing on the chosen Scheduler. Operators placed before `observeOn` still run on the upstream thread; operators placed after it run on the chosen Scheduler, unless another boundary is added later.

~~~java
Observable<Result> results = source
    .subscribeOn(Schedulers.io())
    .map(this::decode)
    .observeOn(Schedulers.computation())
    .map(this::calculate);
~~~

In the example:

- The source is subscribed to on `Schedulers.io()`.
- `decode` comes before `observeOn`, so it runs on the thread emitting signals from the source.
- `calculate` comes after `observeOn`, so it is processed on `Schedulers.computation()`.

If `decode` is also a heavy CPU computation, you can place `observeOn(Schedulers.computation())` before `decode`. Boundary placement should reflect the work you want to move, not just habit in placing operators.

You can switch again to update the UI:

~~~java
source
    .subscribeOn(Schedulers.io())
    .observeOn(Schedulers.computation())
    .map(this::buildViewModel)
    .observeOn(AndroidSchedulers.mainThread())
    .subscribe(view::render, view::showError);
~~~

Here, `buildViewModel` runs on the computation Scheduler, while `view.render` and `view.showError` run on the Android main thread. If you are not using Android, replace the last Scheduler with the corresponding UI Scheduler.

## Comparing subscribeOn and observeOn

The two operators address different needs:

| Criterion | `subscribeOn` | `observeOn` |
|---|---|---|
| Primary effect | Schedules subscribing to the upstream source | Schedules downstream signal processing |
| Typical placement | Near the source | Before a group of operators that need to run on a new Scheduler |
| Usage count | Usually once to establish where the source starts | Can be used multiple times to create execution boundaries |
| Example | Moving a synchronous JDBC call to an I/O worker | Moving results to a CPU worker and then to the UI thread |

A helpful mnemonic: `subscribeOn` answers “where do we subscribe and start the source?”, while `observeOn` answers “from here downward, where do we process signals?”.

Do not place `observeOn(Schedulers.io())` after a blocking source and assume the earlier blocking operation was moved. The source already ran during subscription before signals reached `observeOn`. To isolate a blocking call, use `subscribeOn` at the source.

## observeOn, Queues, and Backpressure

`observeOn` needs to transfer signals between two execution environments, so it uses a queue to hold elements waiting for downstream processing. This creates an asynchronous boundary and can increase memory usage if upstream emits faster than downstream consumes.

RxJava has two important API families:

- `Observable` does not support a backpressure protocol. If the source emits faster than downstream, queues in operators like `observeOn` can accumulate many elements.
- `Flowable` supports backpressure. `observeOn` coordinates demand and prefetch to fetch elements from upstream in batches while managing its queue per operator policy.

Example with `Flowable`:

~~~java
Flowable<Integer> processed = Flowable.range(1, 1_000_000)
    .observeOn(Schedulers.computation(), false, 128)
    .map(this::cpuHeavyTransform);
~~~

The `128` parameter is the prefetch size requested for `observeOn` in this example. It does not mean the entire pipeline ever uses exactly 128 elements of memory: downstream can request more via replenishment, and other operators may also have their own queues. Choose prefetch based on latency, element size, and actual processing speed.

If data can be dropped or conflated, choose an appropriate backpressure policy such as `onBackpressureDrop`, `onBackpressureLatest`, or `onBackpressureBuffer` before the corresponding processing boundary. If every element matters, control the source rate or design storage and queue limits. Changing Schedulers does not solve overload on its own.

## A Pipeline With Multiple Types of Work

Suppose an application loads an order list, computes total values, and updates the UI. You can split the pipeline by responsibility:

~~~java
Disposable subscription = Flowable.fromCallable(
        () -> legacyOrderClient.fetchOrders(customerId))
    .subscribeOn(Schedulers.io())
    .flatMapIterable(orders -> orders)
    .observeOn(Schedulers.computation())
    .map(this::calculateOrderSummary)
    .toList()
    .toFlowable()
    .observeOn(AndroidSchedulers.mainThread())
    .subscribe(
        view::renderSummaries,
        view::showError
    );
~~~

The snippet illustrates the boundaries:

1. `fromCallable` defers the synchronous API until subscribe.
2. `subscribeOn(io())` isolates the client's wait time.
3. `flatMapIterable` emits each order individually.
4. `observeOn(computation())` moves summary calculation to the CPU pool.
5. `toList()` collects summaries into a list after the source completes.
6. `observeOn(mainThread())` moves the final callback back to the UI thread.

If `fetchOrders` is already an asynchronous API returning a Publisher, do not wrap it in `fromCallable` or shift it to I/O just because it performs networking. Check the client's contract and place Schedulers according to the source's real behavior.

`toList()` holds the entire result in memory until upstream completes. If the list can be very large or needs incremental display, consider keeping the element stream and updating the UI in appropriate batches.

## Managing Subscriptions and Schedulers

`subscribe()` usually returns a `Disposable`. When the screen or component owning the pipeline no longer needs the result, cancel the subscription:

~~~java
private final CompositeDisposable disposables =
    new CompositeDisposable();

void loadScreen() {
    Disposable disposable = repository.load()
        .subscribeOn(Schedulers.io())
        .observeOn(AndroidSchedulers.mainThread())
        .subscribe(view::render, view::showError);

    disposables.add(disposable);
}

void clearScreen() {
    disposables.clear();
}
~~~

`dispose()` asks the subscription chain to stop receiving signals and cancel scheduled tasks if possible. A blocking call that has already started may not stop immediately; interruptibility depends on the source and the called API. Therefore, cancellation should be combined with timeouts, time limits, and cancellable I/O APIs when business logic requires it.

Shared Schedulers like `Schedulers.io()` and `Schedulers.computation()` are managed by RxJava. Normally, a subscription should not shut down global Schedulers upon completion. If the application creates its own Executor and wraps it with `Schedulers.from`, the application must manage that Executor's lifecycle according to its ownership scope.

When using `Scheduler.Worker` directly, a Worker is a disposable scheduling resource. Dispose the Worker when work finishes to release queues and scheduled tasks that are no longer needed.

## Testing Scheduling With TestScheduler

Tests that depend on time or Schedulers should not rely on `Thread.sleep`, because tests become slow and flaky. RxJava provides **TestScheduler** to control time and tasks explicitly.

Verify that `subscribeOn` defers running the source until the Scheduler triggers:

~~~java
TestScheduler scheduler = new TestScheduler();
AtomicInteger calls = new AtomicInteger();

Single<Integer> source = Single.fromCallable(calls::incrementAndGet)
    .subscribeOn(scheduler);

TestObserver<Integer> observer = source.test();

assertEquals(0, calls.get());
scheduler.triggerActions();

observer.assertResult(1);
assertEquals(1, calls.get());
~~~

Before `triggerActions`, the subscription has been registered, but the source task is still waiting on TestScheduler. Once scheduled actions are triggered, the source runs and emits the result.

Verify that `observeOn` creates a boundary for downstream callbacks:

~~~java
TestScheduler scheduler = new TestScheduler();

TestObserver<Integer> observer = Observable.just(1, 2, 3)
    .observeOn(scheduler)
    .test();

observer.assertNoValues();
scheduler.triggerActions();
observer.assertResult(1, 2, 3);
~~~

`Observable.just` emits synchronously, but notifications after `observeOn` are queued onto TestScheduler. Only after `triggerActions` does the observer receive the elements.

You can control time for a periodic source:

~~~java
TestScheduler clock = new TestScheduler();

TestObserver<Long> observer = Observable
    .interval(1, TimeUnit.SECONDS, clock)
    .take(2)
    .test();

observer.assertNoValues();
clock.advanceTimeBy(1, TimeUnit.SECONDS);
observer.assertValues(0L);
clock.advanceTimeBy(1, TimeUnit.SECONDS);
observer.assertResult(0L, 1L);
~~~

`advanceTimeBy` moves the virtual clock forward and runs due tasks. This testing approach verifies time-based behavior without real waiting.

To keep services easy to test, inject Schedulers via constructor or method parameters instead of calling `Schedulers.io()` directly in many places. In production you can pass real Schedulers; in tests pass `TestScheduler`. This lets you test both thread-switching locations and task execution timing.

## Common Mistakes

| Practice | Problem | Fix |
|---|---|---|
| Using `Schedulers.computation()` for blocking I/O | Ties up CPU workers while waiting on I/O | Use `Schedulers.io()` or a bounded Executor |
| Using `just(blockingCall())` then adding `subscribeOn` | The call already ran before subscribe | Use `fromCallable` |
| Using `observeOn` to move a blocking source | `observeOn` only affects downstream | Place `subscribeOn` at the source |
| Switching Schedulers at every operator | Creates unnecessary boundaries and queues | Switch only at responsibility boundaries |
| Assuming `Observable.observeOn` has backpressure | Observable has no demand protocol | Use Flowable or a data-bounding policy |
| Not disposing subscriptions when a screen closes | Callbacks can retain references to the view | Manage with `CompositeDisposable` per lifecycle |
| Calling `Thread.sleep` in tests | Slow and flaky tests | Use `TestScheduler` |

## Principles for Selecting Schedulers

Before placing Schedulers on an RxJava pipeline, determine:

1. Is the source synchronous, blocking, or already asynchronous?
2. Is the work mainly waiting on I/O or using CPU?
3. Which group of operators needs to run on the same execution environment?
4. Do we need to switch to a UI thread at the end of the pipeline?
5. Could `observeOn`'s queue accumulate many elements, and does the source support backpressure?
6. Who owns the subscription, Executor, or Worker and is responsible for disposing them?
7. Can Schedulers be injected to test with `TestScheduler`?

A Scheduler defines where tasks execute; `subscribeOn` schedules subscribing to and starting the source; `observeOn` shifts downstream signal processing. When boundaries are placed properly by work type, queues are controlled, and subscriptions are managed by application lifecycle, RxJava pipelines become predictable and less prone to bottlenecks.
