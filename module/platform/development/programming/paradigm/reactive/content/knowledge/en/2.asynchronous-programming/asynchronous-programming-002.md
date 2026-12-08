# Blocking and Non-Blocking: Distinguishing from Synchronous and Asynchronous

## Why Separate These Two Concepts?

In Java programming, the terms *blocking*, *non-blocking*, *synchronous*, and *asynchronous* often appear together. They describe two different dimensions:

- **Blocking vs. non-blocking** describes how the calling thread must wait for a result. A blocking call holds the thread at the call site until the operation finishes or the wait condition is satisfied. A non-blocking call returns control to the calling thread without forcing that thread to stand by waiting for the operation to complete.
- **Synchronous vs. asynchronous** describes how and when the result is delivered relative to the call. With the synchronous approach, the result is provided within the execution flow of the call. With the asynchronous approach, the operation is initiated and the result is notified or processed later, typically via a callback, future, event, or data stream.

Therefore, "asynchronous" should not be used as a synonym for "non-blocking." An asynchronous API can still be used in a blocking manner if the program calls `get()` or `join()` to wait for the result. Conversely, a synchronous operation may complete very quickly and incur negligible waiting time, even though it still returns its result directly within the call.

## Two Independent Axes

The two pairs of terms can be viewed as two classification axes:

| Classification | Question to Answer | Common Indicators |
|---|---|---|
| Blocking / non-blocking | Must the calling thread stop and wait? | `Thread.sleep`, `Future.get`, blocking I/O operations; APIs returning control immediately |
| Synchronous / asynchronous | Is the result handled within the current call or notified later? | Direct return value; callback, `CompletionStage`, event |

Four combinations are possible:

| Combination | Interpretation | Typical Example |
|---|---|---|
| Synchronous, blocking | The call performs work and the calling thread waits until a result is available | Reading a file with a blocking I/O API and receiving contents via the return value |
| Asynchronous, non-blocking | Launches work and returns control; the result arrives through a completion mechanism | `CompletableFuture.supplyAsync(...).thenApply(...)` |
| Asynchronous, blocking at consumption | Work is launched asynchronously, yet the calling thread waits for the result | Calling `future.get()` or `future.join()` immediately after creating the future |
| Synchronous, non-blocking | The call executes immediately on the current thread and returns at once without waiting on external work | Looking up an in-memory data structure and returning the result immediately |

"Non-blocking" does not mean no work is performed; it means the call does not hold the thread waiting for a completion condition. "Synchronous" also does not mean slow; it describes the relationship between the call and the result.

## Blocking: The Calling Thread Is Held

A blocking operation prevents the calling thread from continuing to subsequent statements until the wait condition is met. The following example uses `Future.get()`:

```java
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;

public class BlockingExample {
    public static void main(String[] args) throws Exception {
        ExecutorService executor = Executors.newSingleThreadExecutor();
        try {
            Future<String> future = executor.submit(() -> {
                Thread.sleep(1_000);
                return "loading completed";
            });

            System.out.println("Starting to wait for result");
            String result = future.get(); // The main thread waits here.
            System.out.println(result);
        } finally {
            executor.shutdown();
        }
    }
}
```

The task runs on an executor, yet `get()` forces the `main` thread to wait until the future completes. Running work on another thread does not automatically make the entire calling flow non-blocking. Where waiting happens in the program is what must be checked.

Blocking APIs remain useful when a simple sequential flow is needed, when wait times are controlled, or at a boundary where waiting is intentional. However, if many requests simultaneously occupy threads waiting on I/O, the number of required threads can surge, resources sit idle without making progress, and system-wide latency can increase.

## Non-Blocking: Returning Control to Continue

A non-blocking API lets the calling thread continue other work while the operation is being processed. Results are usually delivered via callbacks, futures, or event streams. With `CompletableFuture`, processing steps can be chained without calling `get()` in between:

```java
import java.util.concurrent.CompletableFuture;

public class NonBlockingExample {
    public static void main(String[] args) {
        CompletableFuture<String> result = CompletableFuture
            .supplyAsync(() -> loadData())
            .thenApply(data -> data.toUpperCase())
            .thenApply(value -> "Result: " + value);

        result.thenAccept(System.out::println);
        System.out.println("Calling thread registered continuation");
    }

    private static String loadData() {
        return "reactive streams";
    }
}
```

Subsequent steps are registered onto the completion chain. The calling thread does not need to fetch the result by waiting on `get()` or `join()`. The print order between the status message and the result depends on when the task finishes; you should not rely on a fixed order between them.

`CompletableFuture` does not inherently make every inner function non-blocking. If `loadData()` calls a blocking I/O API, the thread executing the task is still held while I/O waits. The blocking work has merely been moved to another thread. To achieve a non-blocking design at the I/O layer, you need APIs and drivers that support non-blocking I/O while avoiding synchronous wait points inside the processing chain.

## Reading Future and CompletionStage Behavior Accurately

`Future` represents a result that may become available in the future. It does not guarantee that every way of accessing that result is non-blocking:

| API | Behavior to Understand |
|---|---|
| `future.isDone()` | Checks status; does not wait for completion |
| `future.get()` | Blocks until a result, cancellation, or error occurs; timeout overloads bound the wait time |
| `future.cancel(...)` | Requests cancellation; does not guarantee the task stops immediately |
| `stage.thenApply(...)` | Registers a transformation to run when the previous stage completes |
| `stage.thenAccept(...)` | Registers an action that consumes the result |
| `stage.thenCompose(...)` | Chains a stage dependent on the previous stage's result, avoiding nested stages |
| `stage.join()` | Retrieves the result by waiting; exceptions are represented using `CompletionException` |

`thenApply` and `thenAccept` do not promise that the callback always runs on a separate thread. Variants without the `Async` suffix may run on the thread that completed the previous stage or on the calling thread if the stage is already complete at registration time. `thenApplyAsync` variants execute the callback asynchronously via the chosen executor; if no executor is passed, `CompletableFuture`'s default executor mechanism is used. Choose an executor suited to the workload and manage its resources.

## Connection to Reactive Programming

In Reactive Streams, a `Publisher` emits signals to a `Subscriber` according to the subscription and demand contract. Describing a pipeline declaratively or returning `Mono`/`Flux` does not automatically guarantee that every operation inside is non-blocking. You must inspect the data source, operators, schedulers, and how the result is consumed.

Example with Reactor:

```java
import reactor.core.publisher.Mono;
import reactor.core.scheduler.Schedulers;

Mono<String> pipeline = Mono.fromCallable(() -> blockingRead())
    .subscribeOn(Schedulers.boundedElastic())
    .map(String::toUpperCase);

pipeline.subscribe(
    value -> System.out.println("Received: " + value),
    error -> System.err.println("Error: " + error.getMessage())
);
```

`fromCallable` defers invoking the function until subscription occurs. `subscribeOn` shifts source execution to the specified scheduler. `boundedElastic` is suitable for isolating a bounded set of blocking tasks with wait times, but it does not turn `blockingRead()` into non-blocking I/O; the thread executing the task still waits inside that function. Organizing it this way prevents occupying threads dedicated to event handling or low-latency work.

In a Reactor application, avoid calling blocking methods such as `block()`, `blockFirst()`, or `blockLast()` on threads that must not block, especially event-loop threads. These methods can be useful at integration boundaries or in certain tests, yet placing them in the middle of a pipeline forfeits non-blocking benefits and can cause stalls or deadlocks depending on system structure.

### Backpressure Does Not Equal Non-Blocking

Backpressure is a mechanism for regulating the amount of data a `Subscriber` is ready to receive via demand (`request(n)`). It coordinates production and consumption rates, limiting how overwhelmed the receiver can get. Non-blocking describes the fact that the calling thread does not sit waiting. The two concepts complement an effective reactive design, yet they solve different problems: backpressure regulates data demand; non-blocking avoids holding threads while waiting.

## How to Evaluate an API in Practice

When examining an API or pipeline segment, check each aspect in order:

1. **When does the call return control?** If the calling thread must wait for I/O, a lock, a semaphore, or a future result, that point has blocking behavior.
2. **How does the result arrive?** A direct return value usually indicates synchronous behavior; callbacks, futures, or signals indicate asynchronous behavior.
3. **Where does the work actually run?** Check executors, schedulers, event loops, and how they are configured. Shifting work to another thread does not eliminate the blocking nature of the offloaded function.
4. **Are there hidden blocking points in the pipeline?** Look for `get()`, `join()`, `block()`, blocking I/O calls, lock waits, and synchronous APIs invoked inside callbacks.
5. **How does concurrent load affect it?** Evaluate held threads, queue bounds, timeouts, task cancellation, backpressure, and error handling.

For instance, an HTTP client returning `CompletableFuture<Response>` has an asynchronous interface. If the caller layer immediately invokes `join()`, the caller thread still blocks. If the future's callback executes a synchronous JDBC query, that callback also blocks whichever thread runs it. To understand end-to-end behavior, trace every step from initiation to result consumption.

## Comparing Usage Patterns

Suppose you need to load a user profile and convert the name to uppercase. Retrieving the result by waiting synchronously:

```java
CompletableFuture<String> future = CompletableFuture.supplyAsync(
    () -> fetchUserName(userId)
);

String upperName = future.join(); // Current thread waits here.
render(upperName);
```

Chaining asynchronous processing steps:

```java
CompletableFuture<Void> completion = CompletableFuture
    .supplyAsync(() -> fetchUserName(userId))
    .thenApply(String::toUpperCase)
    .thenAccept(this::render);

completion.exceptionally(error -> {
    logFailure(error);
    return null;
});
```

In the second snippet, the current thread registers the processing chain and can proceed with other work. `completion` still represents the completion state of the chain; if another place calls `completion.join()`, that site creates a blocking point again. Error handling is also attached to the chain so errors are not silently dropped.

## Common Misconceptions

- **"Running on a thread pool is non-blocking."** A thread pool only decides where execution occurs. A task calling `Thread.sleep()` or blocking I/O still occupies a pool thread while waiting.
- **"Returning a Future means non-blocking."** A Future represents a result that will be available; `get()` and `join()` still block.
- **"Non-blocking means not waiting anywhere."** A system can still have queues, latency, and completion delays. The distinction is that the calling thread is not held waiting at that operation.
- **"Asynchronous is always faster than synchronous."** Asynchronous execution carries coordination, context-switching, and state-management overhead. The right choice depends on load, workload type, and latency requirements.
- **"Reactive means non-blocking."** A reactive pipeline can contain blocking calls. You must choose appropriate sources, drivers, and schedulers, and avoid blocking event-processing threads.

When designing Java systems, explicitly describe both dimensions: whether an operation returns control immediately, and whether the result is delivered synchronously or asynchronously. Making this distinction helps select APIs, executors, and schedulers that match workload characteristics while catching blocking points early before they degrade concurrency.
