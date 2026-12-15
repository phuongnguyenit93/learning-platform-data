# CompletableFuture.runAsync and supplyAsync in Java

`CompletableFuture` is the asynchronous programming API in `java.util.concurrent`, introduced in **Java 8** and still supported across modern Java versions. The two most common static methods to **initiate an asynchronous task** are `runAsync(...)` and `supplyAsync(...)`:

- **`runAsync(Runnable)`**: runs an action that **produces no return value** for the future. The result is `CompletableFuture<Void>`, completing normally with `null`.
- **`supplyAsync(Supplier<U>)`**: runs a function that **produces a value of type U**. The result is `CompletableFuture<U>` containing the value returned by the supplier.

Both have overloads accepting an `Executor` to control where the task executes. If no executor is passed, they use `CompletableFuture`'s default asynchronous execution policy, typically `ForkJoinPool.commonPool()`.

~~~java
CompletableFuture<Void> action =
    CompletableFuture.runAsync(
        () -> System.out.println("Log recorded")
    );

CompletableFuture<Integer> answer =
    CompletableFuture.supplyAsync(() -> 21 * 2);
~~~

This is an illustrative snippet requiring `import java.util.concurrent.CompletableFuture`. Tasks may be scheduled and run on different threads; **do not assume** which of the two output lines will appear first if multiple threads print to the console. In real applications, **keep a reference to the future** to handle success, errors, and completion timing.

This article belongs to the **CompletableFuture** section of Java 8, thoroughly explaining how to choose between `runAsync`/`supplyAsync`, executor contracts, retrieving results, chaining stages, errors, timeouts, cancellation, thread pool bounds, shared data safety, and a complete Java example. The knowledge below remains current and does not rely on deprecated APIs.

## 1. Quick Comparison Table of the Two Methods

| Criterion | `runAsync` | `supplyAsync` |
| --- | --- | --- |
| Accepted functional interface | `Runnable` | `Supplier<U>` |
| Functional method | `void run()` | `U get()` |
| Returned future | `CompletableFuture<Void>` | `CompletableFuture<U>` |
| Value on success | `null`, since `Void` holds no task result | Value `U` returned by supplier, **may be null** |
| Suitable tasks | Sending signals, logging/metrics, actions needing no return value | Computation, loading data, service calls needing a response |
| Has `Executor` overload? | Yes | Yes |
| If callback throws error | Future completes **exceptionally** | Future completes **exceptionally** |
| Chaining next steps | `thenRun`, `thenCompose`, `whenComplete`... | `thenApply`, `thenCompose`, `thenAccept`, `thenCombine`... |

The four basic API signatures:

~~~java
static CompletableFuture<Void> runAsync(Runnable runnable)
static CompletableFuture<Void> runAsync(
    Runnable runnable, Executor executor)

static <U> CompletableFuture<U> supplyAsync(
    Supplier<U> supplier)
static <U> CompletableFuture<U> supplyAsync(
    Supplier<U> supplier, Executor executor)
~~~

These signatures are **API descriptions**, not declarations you can write freely outside a class. `Runnable` belongs to `java.lang`; `Supplier` belongs to `java.util.function`; `Executor` and `CompletableFuture` belong to `java.util.concurrent`.

**Practical question:** once the task finishes, does the next step need **data produced by it**? If yes, choose `supplyAsync`. If you only need to know whether the task **completed or failed**, `runAsync` expresses the intent more clearly.

## 2. `runAsync`: Executing an Action with a `Void` Result

A task that does not need to return data:

~~~java
AtomicInteger sent = new AtomicInteger();

CompletableFuture<Void> sendTask =
    CompletableFuture.runAsync(() -> {
        sent.incrementAndGet();
    });

sendTask.join(); // Wait for completion or throw CompletionException.
System.out.println(sent.get()); // 1 if there are no other writers.
~~~

This is **illustrative code** requiring imports `CompletableFuture` and `AtomicInteger`. `AtomicInteger` is used because if multiple tasks update the same variable, the increment must be thread-safe; `CompletableFuture`'s thread safety **does not** automatically make incrementing a plain integer variable atomic.

### 2.1. Why `CompletableFuture<Void>`?

`runAsync` takes a `Runnable` whose `run()` method returns `void`. There is no business result type to store in the future, so the future is typed as `CompletableFuture<Void>`. Upon **normal** completion:

~~~java
CompletableFuture<Void> done =
    CompletableFuture.runAsync(() -> { });

Void result = done.join();
// result == null
~~~

Here `null` is the legitimate value of type `Void`, not a sign that the task has not run. Distinguish:

- **Not completed yet:** `isDone() == false`.
- **Succeeded:** `join()` returns `null`.
- **Failed:** `join()` throws `CompletionException` carrying the original cause (with `CancellationException` in some cancellation cases).

Do not use `join() == null` to jump to the conclusion that a future has not completed; `join()` itself will block if needed.

### 2.2. Side effects do not mean safe “fire and forget”

If the job is writing an audit record, sending an email, or updating critical data, **you cannot just call `runAsync`, discard the future**, and trust the task will complete before the process/request ends.

~~~java
// Design to avoid when the task outcome matters:
CompletableFuture.runAsync(() -> writeAuditRecord());
~~~

This is a non-standalone counter-example; `writeAuditRecord` is application-defined. If the callback throws an exception, the future holds a failed state while the application holds no reference to observe it. If the JVM exits or the request is cancelled, submitting the task is no guarantee it will complete, nor does it automatically retry, create a transaction, or confirm delivery with external systems.

If the action requires delivery guarantees or durability, consider a queue/job system, transactional outbox, idempotency, and proper monitoring beyond an in-JVM `CompletableFuture`.

## 3. `supplyAsync`: Computing and Returning a Value via a Future

When work needs to produce data:

~~~java
CompletableFuture<Integer> result =
    CompletableFuture.supplyAsync(() -> 40 + 2);

int value = result.join();
// value == 42
~~~

`Supplier<U>.get()` returns a value of type `U`. Java infers the type argument from the lambda or call context.

~~~java
CompletableFuture<String> account =
    CompletableFuture.supplyAsync(() -> "A-100");

CompletableFuture<List<String>> names =
    CompletableFuture.supplyAsync(
        () -> Arrays.asList("An", "Bình", "Chi"));
~~~

These are illustrative snippets requiring imports `CompletableFuture`, `List`, and `Arrays`. `CompletableFuture<U>` holds **a value to be produced in the future**, not a `U` ready when the method is called.

### 3.1. A supplier returning `null` can still be a success

~~~java
CompletableFuture<String> empty =
    CompletableFuture.supplyAsync(() -> null);

boolean normal = empty.join() == null;
// normal == true; the supplier completed normally.
~~~

Do not use `future.join() == null` as a “no result yet” state if the supplier is allowed to return null. If business logic needs to distinguish “data not found” from “not completed yet,” define an appropriate result type such as `Optional<T>`, a sealed result model, or an explicit domain state; `CompletableFuture` only represents **the computation**, not the business meaning of `null`.

### 3.2. Do not use `runAsync` just to smuggle data out into a shared field

~~~java
// Counter-example: side effect on shared variable is harder to manage.
AtomicReference<String> holder = new AtomicReference<>();

CompletableFuture<Void> task =
    CompletableFuture.runAsync(
        () -> holder.set("loaded"));
~~~

This snippet uses `AtomicReference` to avoid part of the visibility problem, yet the design still has **two places** to read: the future and the holder. If the goal is to get `"loaded"`, use:

~~~java
CompletableFuture<String> task =
    CompletableFuture.supplyAsync(() -> "loaded");
~~~

When `join()` returns, the result is already inside the future itself. Flowing data through the pipeline is clearer and involves less shared mutable state.

## 4. Where Tasks Execute: Default commonPool or a Dedicated Executor?

### 4.1. Not passing an `Executor`

~~~java
CompletableFuture<Integer> work =
    CompletableFuture.supplyAsync(() -> 42);
~~~

With standard `CompletableFuture`, `*Async` methods without an explicit executor typically use `ForkJoinPool.commonPool()`. The class documentation also notes that if the common pool does not support a parallelism level greater than one, a **new thread per async task** may be used. Therefore, **never promise** a thread name, pool size, or absolute execution order solely from calling `supplyAsync`.

`ForkJoinPool.commonPool()` is a JVM-wide shared pool, also used by other tasks/frameworks. It fits many short computational tasks, but it is not an “infinite thread source” to push all blocking work into.

### 4.2. Passing an explicit `Executor`

~~~java
ExecutorService ioPool =
    Executors.newFixedThreadPool(4);

try {
    CompletableFuture<String> task =
        CompletableFuture.supplyAsync(
            () -> "data", ioPool);

    System.out.println(task.join()); // data
} finally {
    ioPool.shutdown();
}
~~~

This illustrative code requires imports `ExecutorService`, `Executors`, and `CompletableFuture`. Using a dedicated `Executor` can help:

- Control **concurrency levels**, preventing one component from exhausting the commonPool.
- Separate CPU-bound workloads from blocking I/O.
- Configure thread naming rules, exception handling, metrics, queues, and rejection policies via a suitable executor.
- Provide a clear point to manage **lifecycle** and application-level shutdown.

**Never create a new `newFixedThreadPool` per request and forget to shut it down**. In services, executors are typically managed at the component/application level with clear capacity, backpressure, and lifecycle configuration.

### 4.3. Blocking I/O scenarios

`supplyAsync(() -> jdbcCall())` works at the API level, but when `jdbcCall()` blocks a thread for a long time, pushing thousands of calls into commonPool can cause contention or starvation for other work. Configure an appropriate executor for blocking I/O, bound connections/concurrency, set timeouts, and establish load-rejection policies.

With **Java 21+**, virtual threads are a current option worth considering for many blocking I/O tasks when libraries are compatible, such as `Executors.newVirtualThreadPerTaskExecutor()`. That API **does not exist in Java 8**; the runnable example in this article still uses a Java 8 executor. Virtual threads also do not erase database/network limits, do not turn tasks into non-blocking I/O, and do not automatically create backpressure.

### 4.4. CommonPool has daemon workers: completion must be observed

ForkJoinPool workers are typically daemon threads. A Java program can exit if main no longer keeps the process alive, even if async tasks are unfinished. Therefore, in command-line examples, call `join()`/`get()` before exiting; in services, manage task lifetimes per application lifecycle and durability requirements.

**Never call `ForkJoinPool.commonPool().shutdown()` to “clean up” your own tasks.** The common pool is a global resource; normal shutdown calls do not behave the same as on application-created pools.

## 5. Asynchronous Initiation Does Not Mean Every Later Step Runs on Another Thread

A future returns quickly and represents a task still running or already completed. However, code calling `join` will **block until a result is ready** if not yet completed:

~~~java
CompletableFuture<Integer> future =
    CompletableFuture.supplyAsync(() -> expensiveCalculation());

// Do independent work while the task computes.
doOtherWork();

// Only wait here if still unfinished.
int value = future.join();
~~~

This is a non-standalone illustrative snippet; `expensiveCalculation`/`doOtherWork` are application-defined. Calling `join()` immediately makes the caller-observed flow effectively synchronous: there is no automatic concurrency advantage if there is nothing to overlap.

### 5.1. `thenApply` differs from `thenApplyAsync`

~~~java
CompletableFuture<Integer> number =
    CompletableFuture.supplyAsync(() -> 21);

CompletableFuture<Integer> doubled =
    number.thenApply(x -> x * 2);
~~~

`thenApply` is a **dependent stage** executed when the source stage completes normally. It **does not guarantee** another thread is created or the task is scheduled onto a separate pool. Non-async actions may be executed by the thread that completed the previous stage or the thread calling the relevant completion method. Avoid relying on thread names or timing order.

If you want the continuation action to be **scheduled asynchronously**:

~~~java
CompletableFuture<Integer> doubledAsync =
    number.thenApplyAsync(x -> x * 2);
~~~

The overload without an executor uses that stage's default asynchronous execution facility; the overload with an executor lets you choose where it runs:

~~~java
CompletableFuture<Integer> doubledOnPool =
    number.thenApplyAsync(x -> x * 2, executor);
~~~

This is an illustrative snippet; `executor` must be supplied. Do not assume callbacks of `thenApply`/`thenAccept`/`whenComplete` always run on commonPool; when thread policy matters, select the appropriate `Async(..., executor)` overload.

## 6. How to Chain Follow-Up Steps with `runAsync` and `supplyAsync`

### 6.1. Chaining after `runAsync`

~~~java
CompletableFuture<Void> action =
    CompletableFuture.runAsync(() -> saveMessage());

CompletableFuture<Void> after =
    action.thenRun(() -> recordCompletion());
~~~

Illustrative code; `saveMessage` and `recordCompletion` belong to the application. `thenRun` takes no input value, fitting because the `runAsync` upstream produces no result. If `action` completes exceptionally, the dependent `thenRun` usually does not run and downstream enters an error state per the `CompletionStage` contract.

### 6.2. Transforming a `supplyAsync` result with `thenApply`

~~~java
CompletableFuture<String> upper =
    CompletableFuture.supplyAsync(() -> "java")
        .thenApply(String::toUpperCase);
// Result after completion: "JAVA"
~~~

`thenApply` takes the upstream value and returns a new value. The downstream future's type may differ from upstream:

~~~java
CompletableFuture<Integer> length =
    CompletableFuture.supplyAsync(() -> "java")
        .thenApply(String::length);
// Result: 4
~~~

No `join` is needed between the two steps. Only `join/get` at a **boundary where synchronicity is truly required**, or continue returning the future to higher calling layers.

### 6.3. Using `thenAccept` when only consuming the result

~~~java
CompletableFuture<Void> printed =
    CompletableFuture.supplyAsync(() -> "ready")
        .thenAccept(value -> System.out.println(value));
~~~

`thenAccept` receives the upstream result and performs a `Consumer<T>` action, returning a `Void` future. By contrast, `thenRun` simply runs an action **without receiving** the result, suitable when the value is not needed.

For important side effects, still retain/observe `printed` to know whether downstream completed and whether any error occurred; `thenAccept` does not make sending data to an external system transactional.

### 6.4. `thenCompose` for steps returning another future

Suppose after obtaining userId, an async API must be called to fetch the profile:

~~~java
CompletableFuture<String> profile =
    CompletableFuture.supplyAsync(() -> "user-7")
        .thenCompose(userId ->
            CompletableFuture.supplyAsync(
                () -> "profile:" + userId
            )
        );
~~~

`thenCompose` **flattens** a `CompletionStage<U>` returned by the callback into a downstream `CompletableFuture<U>`. Using `thenApply` with a future-returning callback yields **`CompletableFuture<CompletableFuture<String>>`**, which is usually awkward unless nested futures are intentionally desired.

**Do not call `join` inside `thenCompose` just to extract the second task's result**. Return the future so the pipeline composes itself, reducing the risk of blocking stage-processing threads.

### 6.5. `thenCombine` and `allOf` for independent tasks

When two independent results are needed:

~~~java
CompletableFuture<String> a =
    CompletableFuture.supplyAsync(() -> "JAVA");

CompletableFuture<Integer> b =
    CompletableFuture.supplyAsync(() -> 42);

CompletableFuture<String> combined =
    a.thenCombine(b, (text, num) -> text + ":" + num);
// Result: "JAVA:42"
~~~

`thenCombine` waits for **both stages to complete normally**, then combines their results.

When there are multiple tasks of varying types, `CompletableFuture.allOf(a, b, ...)` returns a **`CompletableFuture<Void>`** that completes after all passed futures complete; if one future fails, the overall result also fails. `allOf` **does not aggregate values automatically**; after the barrier succeeds, access `a.join()`, `b.join()`, or combine them via an appropriate stage.

## 7. Exception Handling: Failed Tasks Do Not Vanish Just Because They Run Async

For both `Runnable.run` and `Supplier.get`, if an exception is thrown inside the task, the future typically completes **exceptionally**. The future can pass through the pipeline, where downstream stages lacking an appropriate handler may also complete with errors.

~~~java
CompletableFuture<Integer> future =
    CompletableFuture.supplyAsync(() -> {
        throw new IllegalArgumentException("bad input");
    });
~~~

The snippet above is illustrative: because the lambda only throws, when explicit generic typing is needed you can write `CompletableFuture.<Integer>supplyAsync(...)`.

**Seeing no stack trace on the console does not mean the task succeeded.** If you do not observe the future, errors can be silently missed at the business layer.

### 7.1. How do `join` and `get` differ?

| Method | On success | While future is pending | When task fails |
| --- | --- | --- | --- |
| `join()` | Returns `T` or `null` for `Void` | Waits | Throws unchecked `CompletionException` containing original cause; cancellation gives `CancellationException` |
| `get()` | Returns `T` | Waits, interruptible | Throws checked `ExecutionException`; also `InterruptedException` |
| `get(timeout, unit)` | Returns `T` | Waits up to a duration | May throw checked `TimeoutException`/`ExecutionException`/`InterruptedException` |

`get(timeout, unit)` has existed since Java 8 and is a way to bound **caller wait time**, not a guarantee that the background task stops. When catching `InterruptedException`, usually restore the thread's interrupt flag or propagate the error appropriately, depending on application policy.

### 7.2. `exceptionally`: replacing an error result with a fallback

~~~java
CompletableFuture<String> safe =
    CompletableFuture.<String>supplyAsync(() -> {
        throw new IllegalStateException("service unavailable");
    }).exceptionally(error -> "fallback");

// safe.join() == "fallback"
~~~

The `exceptionally` callback only runs when upstream completes exceptionally, receives a `Throwable`, and returns a fallback of **the same type T**. It does not retry the original task; it only converts the error outcome into a fallback outcome per your logic.

With `runAsync` returning `CompletableFuture<Void>`, the `exceptionally` handler must return `Void`, typically `null` if marking the error as handled:

~~~java
CompletableFuture<Void> safeRun =
    CompletableFuture.runAsync(() -> {
        throw new IllegalStateException("failed");
    }).exceptionally(error -> {
        System.err.println("Action failed: " + error);
        return null;
    });
~~~

This illustrates how to handle a failure; when production requires auditing, log errors with context and avoid returning `null` to mask critical failures.

### 7.3. `handle` and `whenComplete`

- **`handle((value, error) -> ...)`** runs on both success and failure, can **produce a new result**, and transitions from exceptional to normal if the handler returns normally.
- **`whenComplete((value, error) -> ...)`** also runs in both scenarios to **observe** or perform side effects. It is **not** a default recovery mechanism; downstream continues carrying upstream's result or error, aside from the rule when the callback itself throws.
- **`exceptionally`** handles the failure branch and provides a fallback of the same type.

~~~java
CompletableFuture<Integer> parsed =
    CompletableFuture.supplyAsync(() -> 5)
        .handle((value, error) ->
            error == null ? value * 2 : -1);
// Success result: 10
~~~

Do not place non-repeatable side effects inside callbacks when business-layer retries exist; `CompletableFuture` does not automatically guarantee end-to-end exactly-once execution with databases or remote services.

### 7.4. Checked exceptions inside lambdas

`Runnable.run` and `Supplier.get` **do not declare checked exceptions**. Lambdas directly calling `Files.readAllBytes(...)` or an API that `throws IOException` must handle them internally or wrap checked exceptions into unchecked exceptions.

~~~java
CompletableFuture<String> text =
    CompletableFuture.supplyAsync(() -> {
        try {
            return Files.readString(path);
        } catch (IOException ex) {
            throw new UncheckedIOException(ex);
        }
    }, executor);
~~~

**This is a Java 11+ illustration**, not Java 8 code, because `Files.readString` appeared after Java 8. For Java 8 compatibility, use `new String(Files.readAllBytes(path), StandardCharsets.UTF_8)` or an appropriate API. `path` and `executor` are supplied by the application; relevant imports are needed. On failure, the outer future can still carry a `CompletionException` whose inner cause is `UncheckedIOException`.

For new code running on JDK 17+, `Files.readString` is current and valid, but version milestones must be stated clearly instead of misattributing all APIs to Java 8.

## 8. Timeouts, Cancellation, and the Limits of “Cancelling a Task”

### 8.1. Java 8: wait deadlines with `get(timeout, unit)`

~~~java
try {
    String value = future.get(2, TimeUnit.SECONDS);
} catch (TimeoutException ex) {
    // Caller waited past the allowed deadline.
}
~~~

This snippet is illustrative, requiring `future` and imports; checked exceptions `InterruptedException` and `ExecutionException` must also be handled or declared on the enclosing method. `get(timeout)` **only limits wait duration**; it does not set a timeout on I/O inside the supplier and does not guarantee the task stopped.

### 8.2. Java 9+ has `orTimeout` and `completeOnTimeout`

Since **Java 9**, `CompletableFuture` adds:

~~~java
future.orTimeout(2, TimeUnit.SECONDS);

future.completeOnTimeout(
    fallbackValue, 2, TimeUnit.SECONDS);
~~~

This is Java 9+ illustrative code, not a Java 8 API. `orTimeout` causes **that future itself** to complete exceptionally with `TimeoutException` if not done within the limit. `completeOnTimeout` causes the future to complete normally with the fallback value if unfinished. Both methods return `this CompletableFuture`.

**Important:** a future ending due to timeout **does not mean** the running task, socket, database query, or HTTP request has been interrupted/stopped. A future-level timeout differs from an I/O-layer timeout. Configure proper timeouts/cancellation in the I/O library and have a resource management strategy.

### 8.3. `cancel(true)` does not mean the thread will be interrupted

The `CompletableFuture.cancel(boolean mayInterruptIfRunning)` documentation states that the `mayInterruptIfRunning` parameter **has no effect in this implementation**, because interruption is not used to control execution. If the future is uncompleted, cancel completes it exceptionally with `CancellationException`, and dependent stages observe that state.

Therefore, **do not design**:

~~~java
future.cancel(true);
// Wrong if assuming: the supplier definitely stopped immediately.
~~~

This is illustrative code. To stop actual work, the task and I/O library must support cooperative cancellation, timeouts at the source, or interrupt mechanisms on an appropriate executor; do not rely on `CompletableFuture.cancel` as a “kill thread” command.

### 8.4. No automatic retry on error

`runAsync` and `supplyAsync` submit work per call; they do not rerun automatically when a callback fails. If business logic requires retries, explicitly design attempt counts, backoff, concurrency limits, and idempotency. For side-effecting actions like payments or sending emails, uncontrolled retries can cause duplicate events.

## 9. Thread Safety of Data Inside Tasks

`CompletableFuture` is a thread-safe completion coordination object, but **callbacks you write** can manipulate arbitrary state:

~~~java
int[] counter = {0};

CompletableFuture<Void> a =
    CompletableFuture.runAsync(() -> counter[0]++);

CompletableFuture<Void> b =
    CompletableFuture.runAsync(() -> counter[0]++);

CompletableFuture.allOf(a, b).join();
~~~

This is a counter-example regarding shared mutable state: `counter[0]++` is a non-atomic read-increment-write operation. Two tasks may both read 0 and write 1, losing one increment. Waiting with `allOf` ensures tasks finished, but **does not fix the race condition that already happened**.

An alternative:

~~~java
AtomicInteger counter = new AtomicInteger();

CompletableFuture<Void> a =
    CompletableFuture.runAsync(counter::incrementAndGet);

CompletableFuture<Void> b =
    CompletableFuture.runAsync(counter::incrementAndGet);

CompletableFuture.allOf(a, b).join();
// counter.get() == 2 if there are no other operations.
~~~

`AtomicInteger.incrementAndGet` is an atomic update operation. The method reference returns int yet can be used in a `Runnable` context, where the return value is ignored; for clarity, write `() -> counter.incrementAndGet()`.

**Preferred design:** instead of shared mutable state, return results from `supplyAsync` and combine them via `thenCombine`/`allOf` or safe collectors. When multiple tasks modify files, maps, lists, databases, or sockets concurrently, each resource still has its own concurrency contract.

### 9.1. Shared `List`/`Map` is not automatically thread-safe

~~~java
List<String> results = new ArrayList<>();

CompletableFuture<Void> task =
    CompletableFuture.runAsync(() -> results.add("value"));
~~~

If only one task uses the list and main reads after join, the case may be valid; however, **multiple concurrent tasks calling `add` on the same `ArrayList`** is not thread-safe. Let each task return its own result via `supplyAsync`, use concurrent data structures, or collect results in one stage after all upstreams complete.

### 9.2. Do not block a pool waiting for tasks on the same pool

A design prone to deadlock/starvation when the executor is bounded:

~~~java
// COUNTER-EXAMPLE: single-thread pool where task A waits for task B
// while B also needs that same pool's thread.
ExecutorService single = Executors.newSingleThreadExecutor();

CompletableFuture<String> a =
    CompletableFuture.supplyAsync(() -> {
        CompletableFuture<String> b =
            CompletableFuture.supplyAsync(
                () -> "B", single);
        return b.join(); // May wait forever.
    }, single);
~~~

This is a counter-example—**do not run as a demo** because it can hang without bounds and cleanup mechanisms. The pool has only one worker; A holds the worker waiting for B, while B cannot start until A releases the worker.

Use `thenCompose` to connect futures, design non-blocking tasks, or organize executors appropriately. Having more threads may mask a particular example, but **does not replace designing to avoid dependency cycles**.

## 10. Complete Java Program with Thread-Schedule-Independent Output

Save the program as **`RunSupplyAsyncDemo.java`**. The code uses only APIs available since Java 8, so it compiles and runs on JDK 17+; it does not use `now()`, sleep, or thread names in expected stdout.

~~~java
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.CompletionException;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.atomic.AtomicInteger;

public class RunSupplyAsyncDemo {

    public static void main(String[] args) {
        ExecutorService executor =
                Executors.newFixedThreadPool(3);

        AtomicInteger actions = new AtomicInteger();
        AtomicInteger handledErrors = new AtomicInteger();

        try {
            // runAsync: perform work producing no result.
            CompletableFuture<Void> action =
                    CompletableFuture.runAsync(
                        () -> actions.incrementAndGet(),
                        executor
                    );

            // supplyAsync: produce an Integer result.
            CompletableFuture<Integer> number =
                    CompletableFuture.supplyAsync(
                        () -> 21 * 2,
                        executor
                    );

            // After supplyAsync, thenApply transforms the value.
            CompletableFuture<String> upper =
                    CompletableFuture.supplyAsync(
                        () -> "java",
                        executor
                    ).thenApply(String::toUpperCase);

            // thenCombine: combine two independent futures.
            CompletableFuture<String> combined =
                    upper.thenCombine(
                        number,
                        (word, n) -> word + ":" + n
                    );

            // thenCompose: chain the next task without
            // creating CompletableFuture<CompletableFuture<String>>.
            CompletableFuture<String> composed =
                    number.thenCompose(n ->
                        CompletableFuture.supplyAsync(
                            () -> "value=" + n,
                            executor
                        )
                    );

            // Recover from a supplier failure with a fallback.
            CompletableFuture<String> recovered =
                    CompletableFuture.<String>supplyAsync(
                        () -> {
                            throw new IllegalArgumentException(
                                "unavailable");
                        },
                        executor
                    ).exceptionally(error -> "fallback");

            // runAsync can also report errors.
            CompletableFuture<Void> handledAction =
                    CompletableFuture.runAsync(
                        () -> {
                            throw new IllegalStateException(
                                "cannot-write");
                        },
                        executor
                    ).exceptionally(error -> {
                        handledErrors.incrementAndGet();
                        return null;
                    });

            // Every future in the barrier is handled
            // or expected to complete normally.
            CompletableFuture<Void> barrier =
                    CompletableFuture.allOf(
                        action,
                        number,
                        upper,
                        combined,
                        composed,
                        recovered,
                        handledAction
                    );

            barrier.join();

            System.out.println("actionCount="
                    + actions.get());
            System.out.println("runValueIsNull="
                    + (action.join() == null));
            System.out.println("number=" + number.join());
            System.out.println("upper=" + upper.join());
            System.out.println("combined="
                    + combined.join());
            System.out.println("composed="
                    + composed.join());
            System.out.println("recovered="
                    + recovered.join());
            System.out.println("handledErrors="
                    + handledErrors.get());
            System.out.println("barrierValueIsNull="
                    + (barrier.join() == null));

            // Example without executor: uses
            // CompletableFuture's default async policy.
            CompletableFuture<String> defaultTask =
                    CompletableFuture.supplyAsync(
                        () -> "default");
            System.out.println("defaultResult="
                    + defaultTask.join());

            // Verify root error via CompletionException.
            CompletableFuture<String> failed =
                    CompletableFuture.<String>supplyAsync(
                        () -> {
                            throw new IllegalArgumentException(
                                "invalid");
                        },
                        executor
                    );

            try {
                failed.join();
            } catch (CompletionException ex) {
                System.out.println("failureCause="
                    + ex.getCause().getClass().getSimpleName());
            }
        } finally {
            executor.shutdown();
        }
    }
}
~~~

Compile and run:

~~~bash
javac -encoding UTF-8 RunSupplyAsyncDemo.java
java RunSupplyAsyncDemo
~~~

**Deterministic output** after awaiting all futures:

~~~text
actionCount=1
runValueIsNull=true
number=42
upper=JAVA
combined=JAVA:42
composed=value=42
recovered=fallback
handledErrors=1
barrierValueIsNull=true
defaultResult=default
failureCause=IllegalArgumentException
~~~

### Exact explanation of each result

1. `actionCount=1`: one `runAsync` calls `AtomicInteger.incrementAndGet`; `barrier.join` ensures the update completed before printing.
2. `runValueIsNull=true`: `CompletableFuture<Void>` from `runAsync` completes normally with `null`; there is no value `U`.
3. `number=42`: `supplyAsync` runs a supplier returning `21*2`, and the future stores the Integer value.
4. `upper=JAVA`: `thenApply(String::toUpperCase)` receives the `"java"` supplier result; not a `runAsync` somehow producing a value.
5. `combined=JAVA:42`: `thenCombine` waits for both sources and combines them; task completion order does not affect the final string.
6. `composed=value=42`: `thenCompose` launches the second supplier after receiving 42 and returns a flat future.
7. `recovered=fallback`: the supplier intentionally throws `IllegalArgumentException`, and `exceptionally` returns a replacement String. The exception is not treated as an “original” success.
8. `handledErrors=1`: the error of the `runAsync` task is observed via `exceptionally` on its future, and the handler returns `null` so the recovery stage completes normally.
9. `barrierValueIsNull=true`: `allOf` returns `CompletableFuture<Void>` as a barrier, not an aggregated list of values.
10. `defaultResult=default`: the task without an executor returns a fixed String; thread names are not printed because scheduling depends on the runtime.
11. `failureCause=IllegalArgumentException`: `join` on the failed future throws `CompletionException`, and `getCause()` carries the exception thrown by the supplier.

**Safety notes:** the program prints to stdout only on main after the necessary `join`s. The self-created executor is shut down in `finally`. There is no waiting on futures inside workers of the same pool that would cause deadlock; callbacks are short and data passes through futures rather than mutating a shared `ArrayList`.

This demonstrates **API correctness**, not a speed benchmark. Seeing no concurrency bugs in a single run is no proof that another system is thread-safe.

## 11. Application Lifecycle and Resources

### 11.1. Bounded concurrency and backpressure

If a service receives high request volume and each request calls `supplyAsync` multiple times, task queues can grow rapidly. `Executors.newFixedThreadPool(n)` fixes the number of workers but uses an **unbounded queue** in the standard implementation; fixed thread counts do not automatically bound the number of waiting tasks.

In production, consider:

- Concurrent task counts matched to CPU, DB connections, or service quotas.
- `Executor`/`ThreadPoolExecutor` with bounded queues and explicit rejection policies.
- Request/concurrency limits, backpressure, and queue monitoring.
- Timeouts at the I/O library level, not only future completion.
- Valid propagation of trace/context information into tasks.
- Graceful shutdown mechanisms and awaiting critical tasks to complete.

Do not use `CompletableFuture` as a **durable job queue**: it coordinates computation within the current runtime, not persisting tasks across process crashes.

### 11.2. Error handling must have an endpoint

If a future fails and nobody calls `join/get` or attaches an error handler, business errors can be overlooked. Design should identify who is responsible for observing errors: service layer, API controller, batch job, or scheduler.

A common approach is returning `CompletableFuture<T>` to the caller so the caller decides recovery, timeouts, or mapping to HTTP errors, rather than calling `join` immediately inside the service and losing asynchronicity at the calling layer.

### 11.3. Context, transactions, and security

Async tasks may run on different threads. Values relying on `ThreadLocal`, such as certain request/security/transaction contexts, **do not automatically propagate completely** to workers. When trace ID, tenant ID, user identity, or transaction scopes are needed, pass data safely and explicitly into callbacks or use propagation mechanisms supported by your framework.

Do not assume the calling thread's transaction automatically covers all DB operations submitted via `supplyAsync`. Check your transaction manager and resource contracts; you may need to open transactions on the worker or restructure boundaries.

## 12. Common Practical Mistakes

### Mistake 1 — Choosing `runAsync` when a return value is needed

If you want to load a profile, do not store the profile in a shared field and create a `CompletableFuture<Void>`. Use `supplyAsync` returning `CompletableFuture<Profile>`, letting subsequent stages receive the profile directly.

### Mistake 2 — Thinking `supplyAsync` returns `T` immediately

~~~java
// Type mismatch:
// String text = CompletableFuture.supplyAsync(() -> "data");

// Correct:
CompletableFuture<String> future =
    CompletableFuture.supplyAsync(() -> "data");
~~~

At call time, you only have a **future of the result**. The real value may not have been computed yet.

### Mistake 3 — Thinking every `thenApply` stage runs on a different thread

`thenApply` promises no separate executor. If a stage callback is expensive and needs its own scheduling policy, use `thenApplyAsync(..., executor)`, while weighing context-switch overhead.

### Mistake 4 — Calling `join()` at every step

~~~java
// Easily turns the pipeline sequential/blocking:
String a = CompletableFuture
    .supplyAsync(() -> fetchA()).join();

String b = CompletableFuture
    .supplyAsync(() -> fetchB()).join();
~~~

This is illustrative code; `fetchA`/`fetchB` are application-defined. Task B is only submitted after A finishes. If they are independent, submit both futures first and then use `thenCombine`/`allOf`; only `join` when the result is genuinely needed at a boundary.

### Mistake 5 — Submitting unbounded blocking I/O to commonPool

Long blocking tasks can occupy workers and impact other tasks using commonPool. Use an appropriate executor for blocking, combined with timeouts, connection pools, and backpressure.

### Mistake 6 — Ignoring the future from `runAsync`

A failed action can leave an exceptional future that the caller never observes. If the side effect is important, track failures, use retries/idempotency or an appropriate job system; do not equate submit = completed.

### Mistake 7 — Guessing console print order from `runAsync` call order

Submitting two async tasks in order does not mean threads process or finish them in that order. If business ordering is needed, chain dependent stages or use an executor/queue with appropriate semantics.

### Mistake 8 — Using a shared `ArrayList` or `int` variable without synchronization

`CompletableFuture`'s thread safety only protects the future mechanism, not application state. Use `AtomicInteger`, immutable data, concurrent collections, proper locking, or per-future results.

### Mistake 9 — Assuming `allOf` automatically returns a list of results

`allOf` returns `CompletableFuture<Void>`. After the barrier succeeds, access individual futures or create a stage combining values; handle per-component exceptions per business rules.

### Mistake 10 — Using `thenApply` with a future-returning function and forgetting to flatten

When a callback returns `CompletableFuture<U>`, `thenApply` creates a nested future. `thenCompose` keeps the pipeline flat without blocking a worker with `join`.

### Mistake 11 — Thinking `get(timeout)` stops the task or `cancel(true)` always interrupts

`get(timeout)` limits caller wait time; `CompletableFuture.cancel` completes the future in cancelled state and does not use its boolean argument to interrupt the task. To stop I/O, support cancellation at the source and apply resource policies.

### Mistake 12 — Retrying side effects without idempotency

If a task sends a payment and times out at the future layer, resending can cause two transactions even if the first still ran. Use idempotency keys, I/O timeouts, and handle uncertain outcomes.

### Mistake 13 — Assuming `Runnable`/`Supplier` accept checked exceptions directly

These functional interfaces do not declare checked exceptions. Handle or wrap them properly while preserving the root cause for error reporting/debugging.

### Mistake 14 — Forgetting to shut down self-created executors

The application may keep threads alive or leak resources. Reuse executors at the application level and shut them down per lifecycle; do not create unbounded new pools per request.

### Mistake 15 — Equating asynchronous with non-blocking

Async submission code may not block at initiation time, but `join/get` blocks the caller. Blocking I/O inside callbacks still blocks worker threads. Do not assume `CompletableFuture` turns synchronous JDBC into a non-blocking driver.

### Mistake 16 — Not knowing the version milestones of newer utilities

`runAsync/supplyAsync/thenCompose/allOf` exist since Java 8. `orTimeout`, `completeOnTimeout`, `delayedExecutor` exist since Java 9; virtual-thread-per-task executor belongs to Java 21+. When writing Java 8 teaching material, clearly label newer APIs as extensions rather than slipping them into code claimed to run on Java 8.

## 13. Practical Application Design Suggestions

### 13.1. A CPU-bound computation

~~~java
CompletableFuture<Long> hash =
    CompletableFuture.supplyAsync(
        () -> calculateHash(input),
        cpuExecutor);
~~~

This is illustrative; `calculateHash`, `input`, and `cpuExecutor` are supplied by the application. Control concurrency based on core counts and algorithm cost; never assume more workers are always faster.

### 13.2. A blocking query returning a result

~~~java
CompletableFuture<Customer> customer =
    CompletableFuture.supplyAsync(
        () -> repository.findCustomer(customerId),
        ioExecutor);
~~~

This is a pseudocode example using application types. The future result represents the query's return value. Configure timeouts, transactions, and connection pools on the query side; if the repository returns null when no customer is found, define a clear null policy.

### 13.3. An action returning no result

~~~java
CompletableFuture<Void> persisted =
    CompletableFuture.runAsync(
        () -> metrics.incrementCounter("accepted"),
        executor);
~~~

This is illustrative with `metrics` supplied by the application. On normal completion, the future has no result; on failure, the caller's logging/observation policy must be defined. Do not call `persisted.join()` immediately if the calling layer wants to remain asynchronous.

### 13.4. Two independent tasks whose results need combining

~~~java
CompletableFuture<User> user =
    CompletableFuture.supplyAsync(
        () -> loadUser(id), executor);

CompletableFuture<List<Order>> orders =
    CompletableFuture.supplyAsync(
        () -> loadOrders(id), executor);

CompletableFuture<UserView> view =
    user.thenCombine(orders,
        (u, list) -> new UserView(u, list));
~~~

This example is pseudocode with application domain types. Both tasks can be submitted upfront and combined downstream. Do not claim they are guaranteed to execute simultaneously; actual concurrency depends on executor capacity and resources.

### 13.5. Running a follow-up task dependent on the previous result

~~~java
CompletableFuture<Order> created =
    lookupCustomerAsync(customerId)
        .thenCompose(customer -> createOrderAsync(customer));
~~~

This example is pseudocode. `thenCompose` expresses the dependency and avoids nested futures. Each async method can choose its own executor, and calling layers can keep composing without blocking immediately.

## 14. Testing Without Depending on Timing or Thread Order

Good tests verify **values and completion states**, without hardcoding thread names or log ordering from multiple workers.

- **`runAsync`:** assert a thread-safe action ran after `join()`; assert the future completed normally with `null` result.
- **`supplyAsync`:** assert the returned value is correct and of the expected result type.
- **Exceptions:** assert `join` throws `CompletionException` with the appropriate cause, and test `exceptionally` fallback with and without errors.
- **Stage chains:** test `thenApply`, `thenCompose`, `thenCombine` with deterministic data; do not assume scheduler order.
- **Multithreading:** use `CountDownLatch` to synchronize start times when testing contention; do not use sleep as a means to assert completion.
- **Executors:** use a test executor or a small managed pool; always clean up so non-daemon threads do not hang tests.
- **Timeouts:** use controllable work sources and reasonable deadlines; verify both future status and I/O cancellation if the application requires it.
- **Side effects:** avoid treating “no exception thrown” as proof a task ran exactly once in a distributed system.
- **Reproducibility:** use immutable data/atomic counters; await via Future/barriers; never require two workers to print to the console in a specific order.

If a concurrency test fails intermittently, do not “fix” it by increasing `Thread.sleep`; investigate unsynchronized dependencies, executor starvation, or actual race conditions.

## 15. Pre-Production Checklist

1. **Does the task return a result?** No → `runAsync` with `CompletableFuture<Void>`; yes → `supplyAsync` with `CompletableFuture<U>`.
2. **Who is responsible for monitoring the future?** Never ignore failures of important actions.
3. **Which executor?** Common pool or workload-separated executor? Are concurrency/queues bounded?
4. **Is there blocking I/O?** Needs I/O timeouts, connection limits, and appropriate pools/lifecycle.
5. **Is `join/get` called too early?** Block only at boundaries needing results, and avoid blocking workers waiting on tasks in the same pool.
6. **What happens after the task?** `thenApply`, `thenAccept`, `thenRun`, `thenCompose`, `thenCombine`, or `allOf`?
7. **Does callback thread placement need control?** Use `...Async(..., executor)` when scheduling policy matters.
8. **How are errors handled?** `exceptionally`/`handle`/`whenComplete`, contextual logging, and domain-specific fallbacks.
9. **Are there checked exceptions?** Handle or wrap while preserving the original cause.
10. **What do timeouts/cancellations guarantee?** Distinguish caller wait timeout, future completion, and actually stopping tasks/I/O.
11. **Is there shared mutable state?** `CompletableFuture` does not replace `AtomicInteger`, concurrent collections, or transactions.
12. **Must tasks survive restarts?** If yes, use a dedicated scheduler/queue/outbox, not just in-heap CompletableFutures.
13. **Executor lifecycle?** Do not arbitrarily shut down or create the common pool; custom pools must be managed and closed properly.
14. **Which version are the APIs from?** Java 8 parts and Java 9+/21+ parts must be distinguished.
15. **Has it been measured under load?** Going async does not automatically boost throughput, especially if the bottleneck is DB/network. Check latency, throughput, queues, thread utilization, and backpressure.

**Remember:** `runAsync` represents **a completed action with no return value**, while `supplyAsync` represents **an asynchronous computation producing a value**. Both return `CompletableFuture` to observe completion, receive errors, and compose pipelines. Safety and performance depend on **executors, workloads, side effects, waiting strategies, resource lifecycles, and error handling**, not merely on the word “Async.” These principles remain true in modern Java.

## Official Documentation

- [Oracle Java SE 26 — CompletableFuture: runAsync, supplyAsync, dependent stages, completion, cancellation, and timeouts](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/concurrent/CompletableFuture.html)
- [Oracle Java SE 26 — CompletionStage: thenApply/thenCompose/thenCombine contracts, normal and exceptional completion](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/concurrent/CompletionStage.html)
- [Oracle Java SE 26 — ForkJoinPool: commonPool, worker threads, and limits of blocking I/O](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/concurrent/ForkJoinPool.html)
- [Oracle Java SE 26 — ExecutorService: lifecycle, shutdown, Future](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/concurrent/ExecutorService.html)
- [Oracle Java SE 26 — Runnable and Supplier](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/function/Supplier.html)
- [Oracle Java SE 26 — Executors: available factory methods, including virtual-thread executor in newer Java](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/concurrent/Executors.html)
