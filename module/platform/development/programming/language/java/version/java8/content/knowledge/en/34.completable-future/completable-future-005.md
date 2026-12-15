# CompletableFuture: Async Variants and Executor Selection in Java

**`CompletableFuture`** is one of Java 8's core APIs for representing **a result that will complete in the future**, composing processing steps, merging multiple tasks, and handling errors without necessarily blocking a thread at every step. Across methods like `thenApply`, `thenApplyAsync`, and `thenApplyAsync(fn, executor)`, **the `Async` suffix and the `Executor` argument directly affect where the callback is scheduled**.

This is not merely a matter of typing fewer or more characters. Choosing the wrong variant can force a thread finishing I/O to run heavy computations, cause contention on the shared thread pool, create mutual waiting scenarios, or inadvertently make resources hard to shut down. Choosing right helps isolate work, bound resources, keep latency more predictable, and simplify testing.

This Knowledge article explains **`Async` variants**, **default Executor rules**, **when to pass a dedicated Executor**, **the `thenApply` / `thenCompose` / `thenCombine` / `handle` / `whenComplete` families**, **thread starvation**, **backpressure**, **shutdown**, **context propagation**, still-current Java 9+/21+ features, and multiple standalone Java 17+ examples. The core APIs are Java 8 compatible; deprecated approaches are not used as primary implementation paths.

## 1. Model: Dependent Stages and Where Callbacks Run

A `CompletableFuture<T>` is both a completable `Future<T>` and implements `CompletionStage<T>` to declare follow-up processing steps:

```java
CompletableFuture<Integer> result =
        CompletableFuture.completedFuture(10)
                .thenApply(x -> x + 2)
                .thenApply(x -> x * 3);

// result.join() == 36
```

The snippet above sits inside a method with `import java.util.concurrent.CompletableFuture`. Each `thenApply` creates a **new stage** with its own result; using `thenApply` **does not mean automatically spawning a new thread**.

Three independent questions:
1. **What does the callback do?** Maps a value (`thenApply`), consumes without returning a value (`thenAccept`), runs a Runnable without receiving a value (`thenRun`), composes a future (`thenCompose`), or combines two futures (`thenCombine`)?
2. **When is the callback allowed to run?** After the preceding stage **completes normally**, or after any completion state in the error-handling family.
3. **Where is the callback dispatched?** Non-Async variant, Async using the default executor, or Async using a supplied executor.

**Async does not change the mathematical computation of the callback; it changes the callback's execution/scheduling mechanism.** Meanwhile, `thenCompose` and `thenCombine` change how stages are combined; choose them based on data dependencies, not just threading.

## 2. Three Variants to Distinguish

Suppose `source` has type `CompletableFuture<Integer>`:

| Form | Where callback executes | Meaning |
| --- | --- | --- |
| `source.thenApply(fn)` | May run on the thread completing `source`, a thread calling completion, or the registering caller if source is already done | **Non-Async**, no guarantee of switching to a separate pool |
| `source.thenApplyAsync(fn)` | The stage's **default asynchronous execution facility**, which for standard `CompletableFuture` is typically `ForkJoinPool.commonPool()` | Scheduled asynchronously, but **does not specify a dedicated pool** |
| `source.thenApplyAsync(fn, executor)` | Submits callback to caller-supplied `executor` | Controls scheduling policy via the Executor |

Sample forms:

```java
CompletableFuture<Integer> source =
        CompletableFuture.completedFuture(10);

CompletableFuture<Integer> direct =
        source.thenApply(x -> x + 1);

CompletableFuture<Integer> defaultAsync =
        source.thenApplyAsync(x -> x + 1);

CompletableFuture<Integer> explicitAsync =
        source.thenApplyAsync(x -> x + 1, executor);
```

The illustrative snippet assumes `executor` is declared and active. Do not deduce that `direct` always runs on the exact thread that created `source`; non-Async rules **do not guarantee a single thread**. Also do not deduce that `Async` creates **a new thread per stage**: depending on the Executor, the task may run on an existing worker, a virtual thread, or even immediately on the caller if a direct `Runnable::run` Executor is used.

**The Async suffix only has meaning together with the Executor chosen by the method.** By itself, it does not guarantee parallel execution, strict isolation, faster speed, or completion order matching registration order.

## 3. Two Source Forms: `supplyAsync` and `runAsync`

`CompletableFuture` creates source tasks with two common factories:

```java
CompletableFuture<Integer> value =
        CompletableFuture.supplyAsync(() -> 42);

CompletableFuture<Void> sideEffect =
        CompletableFuture.runAsync(() -> {
            // A Runnable returning no data.
        });
```

- `supplyAsync(Supplier<T>)` takes a function **returning a value** and returns `CompletableFuture<T>`.
- `runAsync(Runnable)` takes work returning no value and returns `CompletableFuture<Void>`.
- Each method has an overload taking an `Executor`, such as `supplyAsync(supplier, ioExecutor)` or `runAsync(action, executor)`.
- Both factories submit work to an Executor; they differ from `completedFuture(value)`, which creates an **already completed** future and does not submit a task.

**There is no default reason to create a `CompletableFuture` just to replace a tiny synchronous call.** If a simple multiplication needs an immediate result, `supplyAsync(() -> a*b).join()` can be slower than calling it directly due to scheduling plus waiting overhead.

`CompletableFuture` delivers value when it can **compose non-blocking pipelines**, run multiple independent tasks, or preserve an asynchronous API across layers.

## 4. Non-Async Variant: Which Thread Can Run the Callback?

`CompletableFuture` documentation specifies that callbacks of **non-Async** dependent stages may be executed by the thread completing the previous stage or a caller of a completion method. If the previous stage **is already completed**, the callback very often runs immediately on the registering thread.

```java
String caller = Thread.currentThread().getName();

boolean observedInline =
        CompletableFuture.completedFuture(10)
                .thenApply(x ->
                        Thread.currentThread().getName()
                                .equals(caller))
                .join();
```

This illustrative snippet is for **observing** a `completedFuture` case in a concrete execution; it does not establish a contract that “`thenApply` always runs on the main thread” across all timings/races.

This matters when:
- Callback is **lightweight**, purely computational, non-blocking: `thenApply` is usually suitable, avoiding new task submission overhead.
- Callback is **heavy or blocking**: non-Async can stall the thread completing the previous stage (event loop, request-handling thread, I/O callback thread). Consider `thenApplyAsync(..., executor)`.
- Thread-affinity is needed (UI thread or resource-owning thread): do not count on non-Async; use an executor/dispatcher matching the application's contract.
- Stage already completed before registration: the callback may execute **immediately inside the `thenApply` call**, not “sometime later.”

Never claim “non-Async definitely runs on the source's worker”: even if the source was created via `supplyAsync(..., pool)`, the thread executing a non-Async dependent can vary depending on races and when the callback was attached.

## 5. Async Variant Without Executor: Where Is the Default?

With standard `CompletableFuture`, async methods without an Executor use the **default asynchronous execution facility**. In JDK documentation, that is `ForkJoinPool.commonPool()` when the common pool has adequate parallelism. In configurations where the common pool does not support at least two parallel threads, the implementation may use a separate thread per async task instead; therefore, **never hardcode thread names in tests**.

Key points:

```java
CompletableFuture<Integer> stage =
        CompletableFuture.completedFuture(10)
                .thenApplyAsync(x -> x + 2);
```

- Java may **schedule on the shared common pool**, which does not belong exclusively to this pipeline.
- A long-blocking task can contend for resources with other tasks also using the common pool.
- Other libraries or parts of the program may also use the common pool.
- Nothing guarantees tasks run in callback registration order.
- Completion time and execution time depend on the scheduler, queues, and system load.
- Using this variant makes sense for short, non-significantly-blocking work when sharing the common pool is acceptable.

Since **Java 9**, `CompletableFuture.defaultExecutor()` can be overridden in subclasses to change the default facility for instance async methods. That is an advanced extensibility hook, **not something that happens merely because the root was created with a custom Executor**.

**Never arbitrarily call `ForkJoinPool.commonPool().shutdown()`** to terminate a pipeline. The common pool is a shared resource; dedicated executors are what you actively manage the lifecycle of.

## 6. Async Variant with Executor: Controlling Execution Boundaries

If you know a task involves I/O, is CPU-intensive, needs isolation, concurrency bounds, or thread naming, explicitly pass an Executor:

```java
ExecutorService ioPool =
        Executors.newFixedThreadPool(8);

CompletableFuture<String> data =
        CompletableFuture.supplyAsync(
                () -> fetchFromService(), ioPool);

CompletableFuture<Integer> size =
        data.thenApplyAsync(
                String::length, cpuPool);
```

This is an **illustrative snippet inside a method**, with `fetchFromService()`, `cpuPool`, and pool lifecycle management supplied by the application. The number 8 is only an example, **not a universal sizing rule**.

An `Executor` is an interface for **how a Runnable is submitted for execution** (`execute(Runnable)`). `ExecutorService` extends it with shutdown management, submission, awaiting completion, etc. `Executors` provides several factories; `ThreadPoolExecutor` offers more granular queue/capacity/rejection configuration.

When passing an executor to `thenApplyAsync(fn, executor)`, you only specify **that callback's executor**; you **do not automatically move the entire pipeline** or all child stages onto that executor. If the callback returns a `CompletableFuture` created on a different pool, the work inside it still runs on its own executor.

### A suitable Executor does not automatically mean a new thread

An Executor may:
- Dispatch into a `ThreadPoolExecutor`.
- Use a `ForkJoinPool`.
- Use an event-dispatching thread.
- Create a virtual thread per task (Java 21+).
- Run inline on the caller, such as `Runnable::run`.

Therefore, **Async = has an Executor submission policy**, not a promise that the callback runs on a fresh OS thread or definitely runs in parallel with the source. If running off the caller thread is required, use an executor whose contract satisfies that requirement.

## 7. Java Program: non-Async, thenApplyAsync, thenAcceptAsync, and thenRunAsync

Create the file `VariantBasicsDemo.java`:

```java
import java.util.concurrent.*;
import java.util.concurrent.atomic.*;

public class VariantBasicsDemo {
    public static void main(String[] args) {
        ExecutorService worker =
                Executors.newSingleThreadExecutor(
                        r -> new Thread(r, "demo-worker"));

        try {
            String caller = Thread.currentThread().getName();

            boolean inline =
                    CompletableFuture.completedFuture(10)
                            .thenApply(v ->
                                    Thread.currentThread()
                                            .getName().equals(caller))
                            .join();

            int transformed =
                    CompletableFuture.completedFuture(10)
                            .thenApplyAsync(v -> v + 5, worker)
                            .join();

            String asyncName =
                    CompletableFuture.completedFuture(10)
                            .thenApplyAsync(
                                    v -> Thread.currentThread()
                                            .getName(), worker)
                            .join();

            AtomicInteger accepted = new AtomicInteger();
            CompletableFuture<Void> accept =
                    CompletableFuture.completedFuture(12)
                            .thenAcceptAsync(accepted::set, worker);
            accept.join();

            AtomicReference<String> ran =
                    new AtomicReference<>();
            CompletableFuture<Void> end =
                    CompletableFuture.completedFuture(99)
                            .thenRunAsync(
                                    () -> ran.set(
                                            Thread.currentThread()
                                                    .getName()),
                                    worker);
            end.join();

            System.out.println("inline on caller = " + inline);
            System.out.println(
                    "thenApplyAsync value = " + transformed);
            System.out.println("explicit worker = " + asyncName);
            System.out.println(
                    "thenAcceptAsync value = " + accepted.get());
            System.out.println(
                    "thenRunAsync worker = " + ran.get());
        } finally {
            worker.shutdown();
        }
    }
}
```

Compile/run with JDK 17+:

```bash
javac -encoding UTF-8 VariantBasicsDemo.java
java VariantBasicsDemo
```

Tested output:

```text
inline on caller = true
thenApplyAsync value = 15
explicit worker = demo-worker
thenAcceptAsync value = 12
thenRunAsync worker = demo-worker
```

`inline on caller = true` is the observed result **when the `completedFuture` source is already completed**. It does not turn non-Async into a thread-affinity contract. Callbacks passed `worker` run on the executor creating threads named `demo-worker`, so stdout can be verified without depending on common-pool thread names.

- `thenApplyAsync`: receives `T` → returns `U`.
- `thenAcceptAsync`: receives `T` → returns no value; result is `CompletableFuture<Void>`.
- `thenRunAsync`: receives no result and returns no result; runs only when the previous stage completes normally.
- All of them have non-Async variants and Async variants without an executor.

## 8. Choosing an Executor Based on Workload Characteristics

Practical criteria:

| Workload type | Option to consider | Why? |
| --- | --- | --- |
| Small non-blocking transformations | `thenApply` / non-Async | Avoid unnecessary scheduling overhead |
| Significant CPU-bound work | Executor bounded by CPU resources | Separate from I/O threads; control contention |
| Blocking I/O waits (blocking JDBC/HTTP) | Dedicated I/O executor, bounded concurrency, or Java 21+ virtual threads | Avoid tying up common pool with waits |
| Truly non-blocking async I/O | Continue with appropriate CompletionStage/callbacks | No need to wrap in `supplyAsync(...).join()` |
| Multiple tenants / workflows with different SLAs | Isolated executors/queues/bulkheads | One tenant does not stall everyone |
| UI or framework event loops | Framework-supplied executor/dispatcher | Callbacks return to the right thread/loop per contract |
| Work with deadlines and backpressure | Executor managing queues/rejection/timeouts | Prevent unbounded queue growth and hidden latency |

**There is no single “best pool size” for every application.** For CPU-bound work, start from available CPU capacity and measure in practice; for blocking I/O, consider connection counts, wait times, upstream resources, and allowed concurrency. More threads do not magically give a database more connections.

When there are two distinct categories of work, a sensible design is often **`ioPool`** for I/O-waiting tasks and **`cpuPool`** for CPU transformations, configured with queues, pending task limits, timeouts, monitoring, and lifecycle management.

## 9. Java Program: Two Separate Executors for Sources and Combining

Create `SupplyAndCombineDemo.java`:

```java
import java.util.Locale;
import java.util.concurrent.*;
import java.util.concurrent.atomic.AtomicInteger;

public class SupplyAndCombineDemo {
    public static void main(String[] args) {
        AtomicInteger ioSeq = new AtomicInteger();
        AtomicInteger cpuSeq = new AtomicInteger();

        ExecutorService io = Executors.newFixedThreadPool(
                2, r -> new Thread(
                        r, "io-" + ioSeq.incrementAndGet()));

        ExecutorService cpu = Executors.newFixedThreadPool(
                2, r -> new Thread(
                        r, "cpu-" + cpuSeq.incrementAndGet()));

        try {
            CompletableFuture<String> word =
                    CompletableFuture.supplyAsync(
                            () -> "Java", io);
            CompletableFuture<Integer> number =
                    CompletableFuture.supplyAsync(
                            () -> 4, io);

            CompletableFuture<String> combined =
                    word.thenCombineAsync(
                            number,
                            (w, n) -> w.toUpperCase(Locale.ROOT)
                                    + "-" + n,
                            cpu);

            CompletableFuture<String> tested =
                    combined.thenApplyAsync(
                            v -> Thread.currentThread()
                                    .getName().startsWith("cpu-")
                                    + " " + v,
                            cpu);

            System.out.println(
                    "combine result = " + tested.join());

            CompletableFuture<Void> ran =
                    CompletableFuture.runAsync(() -> {}, io);
            ran.join();

            System.out.println(
                    "runAsync completed = " + ran.isDone());
        } finally {
            io.shutdown();
            cpu.shutdown();
        }
    }
}
```

```bash
javac -encoding UTF-8 SupplyAndCombineDemo.java
java SupplyAndCombineDemo
```

```text
combine result = true JAVA-4
runAsync completed = true
```

The two source tasks may complete in **any order**; `thenCombineAsync` only runs the combining callback **after both sources complete normally** and submits it to `cpu`. We print the final value without assuming which task `io-1` always ran first.

`thenCombineAsync(other, fn, cpu)` also illustrates that **the combined stage's Executor** need not match the executor of the two sources. If either source failed, the combined stage can complete exceptionally; exception propagation must be handled at the appropriate layer.

## 10. A Crucial Misconception: The Source Executor Does Not Automatically “Inherit” to Subsequent Async Stages

Code snippet:

```java
CompletableFuture<String> root =
        CompletableFuture.supplyAsync(
                () -> fetch(), customExecutor);

CompletableFuture<String> later =
        root.thenApplyAsync(String::trim);
```

This illustrative snippet has `fetch()` and `customExecutor` managed by the application. **`later` does not automatically inherit `customExecutor` merely because `root` was created with `supplyAsync(..., customExecutor)`.**

With standard `CompletableFuture`, `thenApplyAsync(fn)` queries **the stage's default async executor**, typically the common pool, not “the executor that ran the previous source.” To use the same custom executor for the callback:

```java
CompletableFuture<String> later =
        root.thenApplyAsync(String::trim, customExecutor);
```

This is also why thread naming and stage logging **are insufficient to deduce** which pool an entire chain resides on. Pass the executor intentionally at **every boundary requiring control**.

There is an option to subclass `CompletableFuture` (Java 9+) overriding `defaultExecutor()` and `newIncompleteFuture()`, but that is a specialized subclass override mechanism, **not CompletableFuture's default behavior**. In application code, it is usually clearer to be explicit with Executor-parameterized overloads rather than relying on subtle subclassing.

## 11. Java Program: Custom Source, Yet Following Async Uses Default

Create `DefaultExecutorDemo.java`:

```java
import java.util.concurrent.*;

public class DefaultExecutorDemo {
    public static void main(String[] args) {
        ExecutorService rootExecutor =
                Executors.newSingleThreadExecutor(
                        r -> new Thread(r, "custom-root"));

        try {
            CompletableFuture<String> root =
                    CompletableFuture.supplyAsync(
                            () -> "OK", rootExecutor);

            CompletableFuture<String> noArg =
                    root.thenApplyAsync(
                            v -> Thread.currentThread().getName());

            CompletableFuture<String> explicit =
                    root.thenApplyAsync(
                            v -> Thread.currentThread().getName(),
                            rootExecutor);

            System.out.println("root value = " + root.join());
            System.out.println(
                    "default continuation on custom-root = " +
                            noArg.join().equals("custom-root"));
            System.out.println(
                    "explicit continuation thread = " +
                            explicit.join());
        } finally {
            rootExecutor.shutdown();
        }
    }
}
```

```bash
javac -encoding UTF-8 DefaultExecutorDemo.java
java DefaultExecutorDemo
```

```text
root value = OK
default continuation on custom-root = false
explicit continuation thread = custom-root
```

We **do not print the default thread name** (common pool thread names vary by configuration/JDK). We only verify that it **is not the worker named `custom-root`**, whereas the overload passed the executor runs on the custom worker.

**This is observed behavior with standard CompletableFuture and the test environment's common pool.** When using a custom subclass overriding `defaultExecutor()`, or a very specialized Executor, evaluate its corresponding contract; do not extrapolate from this measurement that “every system has the exact same thread name.”

## 12. `thenApply` vs. `thenCompose`: Mapping vs. Flattening Futures

Do not choose `thenComposeAsync` just because it sounds “more parallel.” The core distinction is **the callback's return type**.

Suppose `lookupAsync(id)` returns `CompletableFuture<User>`. Going from `id` to another future:

```java
CompletableFuture<CompletableFuture<User>> nested =
        idFuture.thenApply(id -> lookupAsync(id));
```

Because the callback returns `CompletableFuture<User>`, `thenApply` creates a **future nested inside a future**.

If you want the final pipeline to return `CompletableFuture<User>` directly:

```java
CompletableFuture<User> flat =
        idFuture.thenCompose(id -> lookupAsync(id));
```

`thenCompose` **flattens** the returned stage, conceptually analogous to `flatMap`; do not block with `join()` inside the callback.

There are two variants when controlling where the stage-creating function runs:

```java
idFuture.thenComposeAsync(id -> lookupAsync(id));
idFuture.thenComposeAsync(id -> lookupAsync(id), executor);
```

The function `id -> lookupAsync(id)` is scheduled according to the async facility or specified executor. However, **work inside the future returned by `lookupAsync` still executes on its own executor/mechanism**; `thenComposeAsync(..., cpuPool)` does not automatically move all of `lookupAsync`'s I/O onto `cpuPool`.

These are illustrative snippets inside a service where `User`, `idFuture`, `lookupAsync`, and `executor` already exist. The runnable example immediately following uses integers to demonstrate the types/results.

## 13. Java Program: Nested Future vs. Flattened Future

Create `ComposeVsApplyDemo.java`:

```java
import java.util.concurrent.*;

public class ComposeVsApplyDemo {
    public static void main(String[] args) {
        ExecutorService one =
                Executors.newSingleThreadExecutor(
                        r -> new Thread(r, "compose-worker"));

        try {
            CompletableFuture<CompletableFuture<Integer>> nested =
                    CompletableFuture.completedFuture(3)
                            .thenApply(
                                    v -> CompletableFuture.supplyAsync(
                                            () -> v * 10, one));

            CompletableFuture<Integer> flat =
                    CompletableFuture.completedFuture(3)
                            .thenComposeAsync(
                                    v -> CompletableFuture.supplyAsync(
                                            () -> v * 10, one),
                                    one);

            System.out.println(
                    "nested type contains future = " +
                            (nested.join()
                                    instanceof CompletableFuture));
            System.out.println(
                    "nested value = " + nested.join().join());
            System.out.println(
                    "flattened value = " + flat.join());
        } finally {
            one.shutdown();
        }
    }
}
```

```bash
javac -encoding UTF-8 ComposeVsApplyDemo.java
java ComposeVsApplyDemo
```

```text
nested type contains future = true
nested value = 30
flattened value = 30
```

`nested.join().join()` appears only in **main to illustrate the nested type**, not inside a worker callback; it waits for outer then inner. In real applications, using `thenCompose` avoids nested future handling.

The `flat` example does not deadlock on the single-thread executor because the `thenComposeAsync` callback **creates and returns the inner future immediately** without calling `join()` on it on the same worker. The inner task runs after the outer callback yields the worker back.

**Dangerous counter-example:** calling `CompletableFuture.supplyAsync(..., sameSingleThreadExecutor).join()` **inside** a task currently occupying that executor's sole thread. The inner task has no free worker to run, the outer task keeps waiting, causing **thread starvation deadlock**.

## 14. Other Combinator Families and Async Variants

From `CompletionStage` there are these method families:

| Purpose | Non-Async | Async default | Async explicit |
| --- | --- | --- | --- |
| Transform `T → U` | `thenApply(fn)` | `thenApplyAsync(fn)` | `thenApplyAsync(fn, ex)` |
| Consume `T → void` | `thenAccept(action)` | `thenAcceptAsync(action)` | `thenAcceptAsync(action, ex)` |
| Run Runnable after success | `thenRun(action)` | `thenRunAsync(action)` | `thenRunAsync(action, ex)` |
| Compose dependent future | `thenCompose(fn)` | `thenComposeAsync(fn)` | `thenComposeAsync(fn, ex)` |
| Combine **two** normal results | `thenCombine(other, fn)` | `thenCombineAsync(other, fn)` | `thenCombineAsync(other, fn, ex)` |
| Consume two results | `thenAcceptBoth(other, action)` | `thenAcceptBothAsync(other, action)` | `thenAcceptBothAsync(other, action, ex)` |
| When both normal, run Runnable | `runAfterBoth(other, action)` | `runAfterBothAsync(other, action)` | `runAfterBothAsync(other, action, ex)` |
| Pick first **normal** result | `applyToEither(other, fn)` | `applyToEitherAsync(other, fn)` | `applyToEitherAsync(other, fn, ex)` |
| Either normal → consume | `acceptEither(other, action)` | `acceptEitherAsync(other, action)` | `acceptEitherAsync(other, action, ex)` |
| Either completes normal → run Runnable | `runAfterEither(other, action)` | `runAfterEitherAsync(other, action)` | `runAfterEitherAsync(other, action, ex)` |
| Observe normal/error | `whenComplete(action)` | `whenCompleteAsync(action)` | `whenCompleteAsync(action, ex)` |
| Map both result/error to value | `handle(fn)` | `handleAsync(fn)` | `handleAsync(fn, ex)` |

Distinctions:
- `thenCombine` requires **both sources to complete normally** in order to use both values.
- `applyToEither` serves the first **normal result**; handling of exceptional completion follows `CompletionStage` rules, so do not assume “whichever future finishes first even with an error” always wins.
- `CompletableFuture.anyOf(...)` returns a future completing with **any first source**, including exceptional completion, and typically returns `CompletableFuture<Object>`; different in type and meaning from `applyToEither`.
- `CompletableFuture.allOf(...)` creates a `CompletableFuture<Void>` completing when **all** participating futures complete; to retrieve values, access the individual source futures or use a typed combiner.
- `thenRun` receives no result; if the value is needed, choose `thenAccept`/`thenApply` accordingly.

**Not every factory or helper has its own `Async` overload**. `allOf` and `anyOf` are themselves completion aggregators and do not accept an `Executor`; to process results on a specific pool, chain `thenRunAsync`/`thenApplyAsync` with an executor afterward as needed.

## 15. Choosing Sensibly Between Synchronous, Non-Async, and Async

Example pipeline:
1. Call service to fetch record (blocking I/O).
2. Normalize returned data with a very lightweight operation.
3. Perform significant CPU computation.
4. Persist result to an external system.

A sensible design is:

```java
CompletableFuture<Result> pipeline =
        CompletableFuture.supplyAsync(
                () -> fetchBlocking(), ioExecutor)
                .thenApply(raw -> normalize(raw))
                .thenApplyAsync(data -> compute(data), cpuExecutor)
                .thenCompose(data -> persistAsync(data));
```

This is **illustrative design code** inside a class with application-owned `Result`, `fetchBlocking`, `normalize`, `compute`, `persistAsync`, `ioExecutor`, and `cpuExecutor`. Key points:
- `fetchBlocking` sits on a dedicated I/O executor rather than defaulting to the common pool.
- Lightweight `normalize` uses non-Async to avoid an unnecessary hop.
- CPU-heavy `compute` is dispatched to a bounded `cpuExecutor`.
- `persistAsync` **already returns a CompletionStage**, so `thenCompose` is used without calling `join` inside a worker.
- The callback invoking `persistAsync` may run on `compute`'s completion thread; if **initiating** the I/O itself blocks significantly, redesign the executor boundary.

If `persistAsync` is genuinely asynchronous non-blocking, there is no need to wrap it in `supplyAsync(() -> persistAsync(...).join())`. That turns potentially non-blocking work into **occupying a thread just to wait**, defeating the pipeline's goal.

## 16. Failed Outcomes: Which Callbacks Run, Which Are Skipped?

`CompletableFuture` has **normal completion** (success) and **exceptional completion** (failure or cancellation). Effects:

- `thenApply` / `thenApplyAsync` / `thenAcceptAsync` / `thenComposeAsync` run their primary action **only when the upstream stage succeeds**. If upstream fails, the dependent stage normally completes exceptionally without running the success function.
- `whenComplete` / `whenCompleteAsync` receive `(value, throwable)` to **observe** both success and error; not the primary API to replace errors with fallbacks.
- `handle` / `handleAsync` receive `(value, throwable)`, **transforming either success or error into a new value** that may have a different type.
- `exceptionally(fn)` runs only on failure and can produce a fallback of the same type.
- `exceptionallyAsync(fn)` and `exceptionallyComposeAsync(fn)` were added in JDKs newer than Java 8 (Java 12+): still current APIs, though they **do not compile on Java 8**.
- `join()` may throw `CompletionException` (or `CancellationException` for cancellation); `get()` uses checked exceptions like `ExecutionException` / `InterruptedException`.

```java
CompletableFuture<Integer> failed =
        CompletableFuture.supplyAsync(
                () -> {
                    throw new IllegalStateException("bad");
                }, executor);

CompletableFuture<String> recovered =
        failed.handleAsync((value, error) ->
                error != null ? "fallback" : "ok:" + value,
                executor);
```

This is an illustrative snippet inside a method with an externally managed `executor`.

**Async changes where the error-handling callback runs, not automatically turning an error into success.** If `whenCompleteAsync` is used to log an error, that stage normally retains its exceptional completion; `handleAsync` or `exceptionally` is what produces a proper fallback.

## 17. Java Program: `handleAsync`, `whenCompleteAsync`, and Skipped Callbacks

Create `ErrorsAndCallbacksDemo.java`:

```java
import java.util.concurrent.*;
import java.util.concurrent.atomic.*;

public class ErrorsAndCallbacksDemo {
    public static void main(String[] args) {
        ExecutorService worker =
                Executors.newSingleThreadExecutor(
                        r -> new Thread(r, "error-worker"));

        try {
            AtomicInteger observed = new AtomicInteger();
            AtomicBoolean mapped = new AtomicBoolean();

            CompletableFuture<Integer> failed =
                    CompletableFuture.supplyAsync(
                            () -> {
                                throw new IllegalStateException(
                                        "boom");
                            },
                            worker);

            CompletableFuture<String> handled =
                    failed.handleAsync(
                            (v, ex) ->
                                    ex == null ? "ok" : "fallback",
                            worker);

            CompletableFuture<Integer> watched =
                    failed.whenCompleteAsync(
                            (v, ex) -> observed.incrementAndGet(),
                            worker);

            CompletableFuture<Integer> skipped =
                    failed.thenApplyAsync(
                            v -> {
                                mapped.set(true);
                                return v + 1;
                            },
                            worker);

            String kind = "none";
            try {
                watched.join();
            } catch (CompletionException ex) {
                kind = ex.getCause()
                        .getClass().getSimpleName();
            }

            try {
                skipped.join();
            } catch (CompletionException ignored) {
                // Demonstrating that the success callback was skipped.
            }

            System.out.println(
                    "handled = " + handled.join());
            System.out.println(
                    "watched error cause = " + kind);
            System.out.println(
                    "observer count = " + observed.get());
            System.out.println(
                    "thenApplyAsync ran = " + mapped.get());
        } finally {
            worker.shutdown();
        }
    }
}
```

```bash
javac -encoding UTF-8 ErrorsAndCallbacksDemo.java
java ErrorsAndCallbacksDemo
```

```text
handled = fallback
watched error cause = IllegalStateException
observer count = 1
thenApplyAsync ran = false
```

Explanation:
- `failed` throws `IllegalStateException` inside the Supplier, so the future completes exceptionally.
- `handleAsync` is submitted to `worker` and produces the fallback `"fallback"`.
- `whenCompleteAsync` still runs to record one observation, yet **does not swallow the source error**; `watched.join()` still throws `CompletionException` with cause `IllegalStateException`.
- `thenApplyAsync` does not run its lambda because upstream failed, so `mapped` remains false.

The example catches intentionally in a small program to print results. In production code, never catch `CompletionException` and stay silent without an appropriate error policy.

## 18. Executors for CPU-Bound and Blocking I/O: Choose by Workload Characteristics, Not by Name

**CPU-bound**: computation tasks using the CPU continuously. Creating thousands of platform threads usually does not make calculations faster; bound contention based on real cores, container quotas, and workload profile. `ForkJoinPool`/`Executors.newFixedThreadPool`/application pools depending on needs; benchmark with representative loads.

**Blocking I/O**: tasks spending most time waiting on sockets, databases, files, or external services. Using the common pool for many long-blocking tasks can starve other stages of workers. Options include:
- A **dedicated Executor** for I/O work, with bounded running/queued task limits.
- **Truly asynchronous** APIs if the library already returns a non-blocking stage/publisher, without blocking a worker to call `join()`.
- **Virtual threads (Java 21+)** for many suitable blocking operations, paired with semaphores/connection limits so external services are not overwhelmed.

Do not mistake `Executors.newCachedThreadPool()` for a hard-bounded pool: it can grow thread counts with load. `newFixedThreadPool(n)` bounds workers but defaults to an **unbounded capacity queue** in that factory, so backlogs can grow excessively if upstream submits work faster than it can be processed.

A production solution must evaluate **capacity**, **queues**, **rejection**, **rate limiting**, **bulkheads**, **timeouts**, as well as downstream service constraints. Thread count does not equate to connection count or infinite throughput.

## 19. Thread Starvation Deadlock: Calling `join()` in the Wrong Place

An important counter-example with a single-thread executor:

```java
ExecutorService single =
        Executors.newSingleThreadExecutor();

CompletableFuture<Integer> outer =
        CompletableFuture.supplyAsync(() -> {
            CompletableFuture<Integer> inner =
                    CompletableFuture.supplyAsync(
                            () -> 7, single);
            return inner.join(); // DANGEROUS!
        }, single);

// outer.join() may wait forever.
```

**Do not run this snippet** as an automated test: it illustrates deadlock. `single`'s lone worker is running `outer`, while `inner` sits in the same executor's queue. `outer` waits for `inner`, and `inner` has no worker to run.

A better way:

```java
CompletableFuture<Integer> safe =
        CompletableFuture.completedFuture(0)
                .thenCompose(unused ->
                        CompletableFuture.supplyAsync(
                                () -> 7, single));
```

Here `thenCompose` **returns the inner future** instead of calling `join` on it inside the task holding the worker. `safe.join()` can be called at an intentional boundary (e.g., main/test), rather than blocking a thread dispatching onto the same starvable pool.

Even on multi-thread fixed pools, **thread starvation** can still occur if all workers wait on dependent tasks queued in the same pool. Do not “fix” this by arbitrarily increasing pool size while keeping unsafe blocking dependency patterns.

## 20. Rejection, Queues, and Backpressure

An Executor can **reject tasks** when shutting down or at capacity; `ThreadPoolExecutor` can use `RejectedExecutionHandler` to decide policy. Production-style pattern (**illustrative configuration snippet requiring lifecycle management and monitoring**):

```java
ThreadPoolExecutor executor = new ThreadPoolExecutor(
        2, 4,
        30, TimeUnit.SECONDS,
        new ArrayBlockingQueue<>(100),
        Executors.defaultThreadFactory(),
        new ThreadPoolExecutor.AbortPolicy());
```

Snippet inside a method with `import java.util.concurrent.*;`. Meaning:
- At least 2 core threads, at most 4 workers.
- Queue with capacity for 100 tasks.
- Once capacity is exhausted, `AbortPolicy` can throw `RejectedExecutionException`.
- `keepAliveTime` applies to workers exceeding core size per pool rules.
- This is **not a universally optimal configuration**; benchmark and monitor according to load and task duration.

Do not rely on `CompletableFuture` always **absorbing `RejectedExecutionException` into a failed future**: errors when `Executor.execute` rejects a task may surface at registration/callback-handoff time or via exceptional completion depending on execution path. Test your library/runtime and enforce capacity controls.

Other rejection policies like `CallerRunsPolicy` can execute tasks on the caller to slow down producers, yet shift execution thread and caller latency. **Never pick a policy without evaluating its impact on request threads/event loops**.

Bounding **pending tasks** also matters: a huge queue can make the application wait a long time despite fixed thread counts. Often it is better to return an overload error or throttle producers earlier rather than piling up thousands of tasks only to time out.

## 21. Executor Lifecycle: Who Creates It Closes It?

An `ExecutorService` created via `Executors` holds thread/queue resources. In small examples:

```java
ExecutorService executor =
        Executors.newFixedThreadPool(2);
try {
    CompletableFuture<Integer> task =
            CompletableFuture.supplyAsync(
                    () -> 42, executor);
    System.out.println(task.join());
} finally {
    executor.shutdown();
}
```

Snippet inside a method with `import java.util.concurrent.*`. `shutdown()` requests **stopping acceptance of new tasks** while letting already-submitted tasks continue; it **does not automatically wait for all tasks to finish**. For services needing full lifecycle control, use `awaitTermination`/cancellation per policy and ensure no callers are still submitting tasks.

Key principles:
- If a component **creates its own executor**, that component needs a shutdown policy.
- If **injected with a shared executor**, never unilaterally shut it down when a single future finishes.
- Do not close an executor immediately after `supplyAsync` if the pipeline still has unscheduled `thenApplyAsync(..., sameExecutor)` stages; subsequent stages may be rejected.
- Never call shutdown on the common pool.
- In web/server applications, executors are usually managed by the container/framework; use the framework's lifecycle hooks.
- Consider keeping executors **reusable** instead of creating a new pool per request; constant pool creation adds overhead and is hard to control.

Modern JDKs also support `ExecutorService.close()` / try-with-resources in supported versions; the complete programs here use **`try/finally + shutdown()`** for compatibility and transparency on JDK 17+. `close()` has completion-waiting semantics different from `shutdown()`, so when upgrading JDKs, read the specific contract rather than treating them as simple synonyms.

## 22. Timeouts Do Not Automatically Stop Underlying Work

`CompletableFuture.orTimeout(timeout, unit)` (Java 9+) **completes the future with a TimeoutException if unfinished by the deadline**. `completeOnTimeout(value, timeout, unit)` (Java 9+) supplies a fallback value if unfinished.

Remember:
- Both methods **mutate the receiver CompletableFuture itself** and return it, unlike `thenApply` which creates an independent new stage.
- Future-level timeouts **do not automatically cancel underlying I/O** or guarantee thread interruption.
- `cancel(true)` on `CompletableFuture` has **exceptional completion** semantics; the `mayInterruptIfRunning` parameter **does not control interruption** of underlying work like some `FutureTask` implementations.
- With real I/O, combine HTTP client/driver timeouts, genuine cancellation, end-to-end deadlines, and resource handling.

`CompletableFuture.delayedExecutor(delay, unit, executor)` (Java 9+) returns an **Executor wrapper that delays task submission** to the target executor, without requiring `Thread.sleep` inside a worker. The component triggering the delay does not mean the Supplier runs on that timer thread; the Supplier is submitted to the base executor per contract.

For a one-off delay needing no dedicated executor, the `delayedExecutor(delay, unit)` overload uses the default async facility.

**Never use timeouts as a backpressure mechanism in place of concurrency limits.** Source tasks can keep running after the result future times out, continuing to hold connections or resources.

## 23. Java Program: delayedExecutor with Dedicated Executor and Shutdown

Create `DelayedAndShutdownDemo.java`:

```java
import java.util.concurrent.*;

public class DelayedAndShutdownDemo {
    public static void main(String[] args) {
        ExecutorService ex =
                Executors.newSingleThreadExecutor(
                        r -> new Thread(r, "delay-worker"));

        try {
            Executor delayed =
                    CompletableFuture.delayedExecutor(
                            0, TimeUnit.MILLISECONDS, ex);

            CompletableFuture<String> f =
                    CompletableFuture.supplyAsync(
                            () -> Thread.currentThread().getName(),
                            delayed);

            System.out.println("delayed worker = " + f.join());

            System.out.println("delayed value = " +
                    CompletableFuture.supplyAsync(
                                    () -> 41, delayed)
                            .thenApplyAsync(v -> v + 1, ex)
                            .join());
        } finally {
            ex.shutdown();
        }

        System.out.println(
                "executor shutdown = " + ex.isShutdown());
    }
}
```

```bash
javac -encoding UTF-8 DelayedAndShutdownDemo.java
java DelayedAndShutdownDemo
```

```text
delayed worker = delay-worker
delayed value = 42
executor shutdown = true
```

Delay is set to **0** so the sample runs fast and independently of scheduler timing. With delays > 0, start time can be later than the configured value due to scheduling and load; never use it to promise nanosecond-accurate execution.

Executor `ex` is scoped to `main` and finished before shutdown. **Do not adopt the pattern of shutting down an executor right after supplyAsync without awaiting dependent stages** in production applications; every continuation needing the executor must have a chance to be scheduled before the pool closes.

## 24. ThreadLocal, MDC, Security Context, and Tracing

Frameworks often store context in `ThreadLocal` or execution-context-bound mechanisms:
- Request ID/correlation ID.
- Logging MDC.
- Security principal.
- Transaction context.
- Locale/tenant.
- OpenTelemetry tracing span.

When hopping from the caller thread to an Executor thread via `thenApplyAsync`, **never assume ThreadLocal context travels along automatically**. A worker may be reused across requests and retain stale values from a prior request if code does not reset it properly.

**Illustrative wrapper pattern** example:

```java
String requestId = RequestContext.currentId();

CompletableFuture<String> stage =
        upstream.thenApplyAsync(value -> {
            String previous = RequestContext.currentId();
            try {
                RequestContext.setId(requestId);
                return service.process(value);
            } finally {
                RequestContext.setId(previous);
            }
        }, executor);
```

This is a **non-standalone illustrative snippet**: `RequestContext`, `upstream`, and `service` are hypothetical application APIs. The idea is to **capture context before switching threads**, set it inside the worker, and restore the prior state in `finally`. In real frameworks, prefer dedicated integration/context-propagation libraries rather than scattering hand-rolled wrappers everywhere.

**Never pass a thread-bound JDBC transaction onto another worker** and assume it remains valid. Only the framework's resource/transaction contract determines whether processing can move across threads.

## 25. Virtual Threads (Java 21+) Are a Modern Option, Not a Replacement for Every Pool

Since Java 21, virtual threads are a stable feature. `Executors.newVirtualThreadPerTaskExecutor()` creates an executor using a **new virtual thread for each task**:

```java
// Runs only on JDK 21+; DOES NOT compile on Java 17.
try (ExecutorService io =
        Executors.newVirtualThreadPerTaskExecutor()) {

    CompletableFuture<String> f =
            CompletableFuture.supplyAsync(
                    () -> blockingRead(), io);

    System.out.println(f.join());
}
```

This is a **JDK 21+ design snippet** assuming application-defined `blockingRead()` and `import java.util.concurrent.*;`, not a standalone Java 17 program. Well-suited for many blocking I/O tasks that scale well when used properly.

Understand:
- Virtual threads **do not make CPU computations inherently faster**.
- A task-per-thread executor **does not bound task counts** just because they are virtual threads; you still need to limit requests to databases/upstreams based on capacity.
- Do not use `ThreadLocal` as a per-request heavy resource cache without considering task/thread counts.
- Pinning scenarios or native blocking depending on JDK/framework can affect benefits; measure and keep runtimes updated.
- `CompletableFuture` can still compose pipelines; virtual threads sometimes allow simpler blocking code without needing to wrap everything in `supplyAsync`.

Specifically, this **exists since Java 21**, not Java 8; keep versions clearly separated so Java 8 learners do not think the method exists on older compilers. This is a current implementation option today, not a legacy API.

## 26. Testing Async CompletableFutures Without Lucky Timing

Tests using `Thread.sleep(100)` and assuming “the callback definitely ran” often turn flaky on slower schedulers or CI machines.

Instead:
1. Create a dedicated executor with deterministic thread names if verifying **executor selection**.
2. Use `CompletableFuture.completedFuture(value)` when only testing a callback on an already-ready stage.
3. Use `new CompletableFuture<>()` to control completion timing in tests.
4. Use `CountDownLatch` or `Phaser` when coordinating ordering between threads, but **never block a worker waiting for work residing on that same executor**.
5. Use `join()` at the **test boundary** to ensure required results are ready before asserting.
6. Never assert specific common-pool thread names or independent scheduling order.
7. Use `try/finally` to shut down executors once all stages needing them have completed.
8. Verify both **normal completion** and **exceptional completion**, confirming callbacks ran or were skipped.
9. For timeouts, use clear test timeouts and artificially controlled completion instead of exact millisecond sleeps.
10. Run load/integration tests to catch queue buildup, rejections, and thread starvation, since unit tests for correct values do not prove production won't bottleneck.

Example inside a test method:

```java
CompletableFuture<Integer> source =
        new CompletableFuture<>();
CompletableFuture<Integer> stage =
        source.thenApplyAsync(x -> x * 2, executor);

source.complete(21);
int result = stage.join();
// result == 42
```

**This is an illustrative snippet** needing an active `executor`. The result is 42, with no requirement depending on how many milliseconds the callback took. If asserting the execution thread, use the thread name produced by the test executor's `ThreadFactory` rather than relying on common-pool scheduling.

## 27. API Design Practices Across Layers

An API returning `CompletableFuture<T>` generally should not secretly dictate every thread in the system. Choose among these strategies:
- **Inject an Executor** into the service, using explicit overloads on steps owned by the service.
- Allow callers to pass an Executor in specialized APIs if the use case genuinely needs caller-driven thread policy.
- Keep transformations non-blocking in the pipeline; switch executors only at **resource-intensive boundaries**.
- If using a framework (web/reactive/event loop), adhere to the framework's scheduler/dispatch policy instead of creating pools per call.
- Document whether an API may complete **synchronously/inline**, blocking potential, exception propagation, cancellation, and who owns the executor.
- Place timeouts/capacity limits at I/O edges rather than timing out only the final stage.
- Avoid equating “an API returns CompletableFuture” with “genuinely asynchronous and non-blocking”: a method might complete the future immediately, or block before returning the future.

Pattern example:

```java
class ProfileService {
    private final Executor ioExecutor;
    private final Executor cpuExecutor;

    ProfileService(
            Executor ioExecutor, Executor cpuExecutor) {
        this.ioExecutor = ioExecutor;
        this.cpuExecutor = cpuExecutor;
    }

    CompletableFuture<String> loadProfile(String userId) {
        return CompletableFuture.supplyAsync(
                        () -> fetchBlocking(userId),
                        ioExecutor)
                .thenApply(String::trim)
                .thenApplyAsync(
                        value -> transform(value),
                        cpuExecutor);
    }

    // fetchBlocking(...) and transform(...) are business methods
    // to be implemented by the application as required.
}
```

This is **illustrative architectural code, not a standalone runnable class** because two business methods remain unimplemented. The service **does not shut down** injected executors because ownership belongs to the caller/container. Lifecycle and error handling are configured at the authoritative layer.

## 28. Common Mistakes and Fixes

| Mistake | Consequence | Better approach |
| --- | --- | --- |
| Assuming `thenApply` always runs on main thread | Callback may run on completion thread | Do not rely on thread-affinity |
| Assuming `thenApplyAsync` definitely spawns a new thread | Executor may reuse workers or run inline | Understand the Executor contract |
| Assuming custom executor in `supplyAsync` auto-inherits | `thenApplyAsync` without executor may use common pool | Pass explicit executor where needed |
| Pushing heavy blocking I/O onto common pool | Starves workers needed by other tasks | Dedicated I/O executor / non-blocking API / suitable virtual threads |
| Calling `join()` inside a callback on the same single-thread pool | Thread starvation deadlock | `thenCompose` and never block workers |
| Using `thenApply` when lambda returns a future | `CompletableFuture<CompletableFuture<T>>` | `thenCompose`/`thenComposeAsync` |
| Using `thenCombineAsync` for dependent data | Unnecessary parallelization attempt | `thenCompose` if task 2 depends on task 1 |
| Using `thenRunAsync` when upstream result is needed | Runnable receives no value | `thenAcceptAsync`/`thenApplyAsync` |
| Assuming `whenCompleteAsync` turns error into fallback | Observer stage remains exceptional | `handleAsync`/`exceptionally` |
| Not testing error paths | Success callbacks can be silently skipped | Test exceptional completion |
| `allOf` expecting a collected list of values | `allOf` has type `Void` | Read child futures after completion |
| `anyOf` expecting only normal completion | May complete exceptionally from first source | Pick the right combinator |
| Failing to shut down self-created executor | Thread/resource leak | `shutdown/awaitTermination` lifecycle |
| Shutting down a shared injected executor | Breaks other components | Only the owner shuts down the executor |
| Shutting down before dependent async stages submit | `RejectedExecutionException` / failed pipeline | Await pipeline completion or orchestrate lifecycle |
| Using `newFixedThreadPool(n)` believing queue is bounded | Factory queue can be unbounded | Configure bounded queues and backpressure |
| Ignoring rejection policy | Dropped tasks or pushed-back latency on callers | Handle backpressure/rejection explicitly |
| Using sleep to synchronize async tests | Flaky and slow | Completion, latches, join at boundary |
| Not capturing/restoring tracing context | Lost request IDs or leaked context | Context propagation |
| `orTimeout` assuming I/O stops | Future timeout does not guarantee cancelling underlying task | Timeout/cancellation in the source library |
| Using virtual threads for CPU-bound work to “speed up CPU” | Adds no CPU capacity | Benchmark load and bound tasks properly |

These issues are not solved merely by renaming `thenApply` to `thenApplyAsync`. You need to understand **stage architecture**, **task flow**, **executor ownership**, and **resource bounds**.

## 29. Decision Checklist for Choosing a Stage's Executor

Before writing a callback `fn`, ask:

1. **Does it need the previous stage's result?** If yes, choose `thenApply` or `thenCompose` depending on whether it returns a future.
2. **Is `fn` too lightweight to warrant dispatching to another pool?** If lightweight, non-blocking, and without thread-affinity requirements, non-Async is usually a sensible starting point.
3. **Does `fn` perform blocking I/O?** If yes, look for a real async API or a bounded I/O executor; never default to the common pool.
4. **Is `fn` heavily CPU-bound?** Consider a CPU executor with parallelism bounded appropriately to hardware/quotas.
5. **Must `fn` run on a special thread/dispatcher?** Pass the exact Executor provided by the framework.
6. **Is there any risk the callback waits on a future queued on the same pool?** Avoid `join`/`get` inside workers whenever possible; use compose.
7. **What happens when the executor is full/shutting down?** Define rejection, backpressure, and error propagation.
8. **Who closes the `ExecutorService`?** Only the owner shuts it down; other callers just use it.
9. **Must context/logging/security be propagated?** Never assume `ThreadLocal` follows automatically.
10. **What if the task fails or times out?** Use `handle`/`whenComplete` in their proper roles and timeouts at the underlying I/O layer.
11. **Is a Java 8 runtime required?** Only use Java 8 APIs, avoiding `delayedExecutor`/`orTimeout` (Java 9+) or virtual threads (Java 21+) if unsupported by the runtime.
12. **Has real load been measured?** Monitor thread counts, queue length, rejected tasks, latency, p95/p99, and CPU.

If after these questions **there is no clear requirement to switch threads**, a simple non-Async transformation is usually sufficient. If there are resource requirements, an **explicit Executor** makes dependencies easier to control and test.

## 30. Self-Check Exercises

**Q1.** How does `thenApply` differ from `thenApplyAsync`?  
**Answer:** Both transform a result into a new stage, but non-Async specifies no new executor and may run on the completion/caller thread; Async uses the default async execution facility.

**Q2.** Does `thenApplyAsync(fn, executor)` guarantee running on a new thread?  
**Answer:** No. It submits the task to the supplied executor; the executor may reuse threads or run directly depending on its contract.

**Q3.** Does `supplyAsync(supplier, ioPool).thenApplyAsync(fn)` necessarily use `ioPool` for `fn`?  
**Answer:** No. With standard `CompletableFuture`, Async methods without an executor use the default async executor, usually the common pool.

**Q4.** When `fn` is a tiny, non-blocking string normalization, which method should be tried?  
**Answer:** `thenApply(fn)` is usually enough; avoid extra scheduling unless thread coordination is required.

**Q5.** When `fn` makes long blocking JDBC calls, should it default to the common pool?  
**Answer:** No. Consider a bounded I/O executor, a truly non-blocking API, or JDK 21+ virtual threads; account for connection pools and backpressure.

**Q6.** What type does `thenApply(x -> loadAsync(x))` produce?  
**Answer:** A future nested inside a future. `thenCompose(x -> loadAsync(x))` flattens it into the result future.

**Q7.** Does `thenComposeAsync(fn, cpuPool)` force the inner future returned by `fn` to run on `cpuPool`?  
**Answer:** No. Only the stage-creating callback uses `cpuPool`; the inner future runs under its own executor/mechanism.

**Q8.** Why can `join` inside a single-thread executor deadlock when the child task also targets that pool?  
**Answer:** The sole worker is occupied waiting; the child task sits waiting for a free worker in the same queue.

**Q9.** When is `thenCombineAsync` used?  
**Answer:** When both normal results from two stages are needed; the combining callback can be run on a specified executor.

**Q10.** Does `whenCompleteAsync` automatically recover an error into success?  
**Answer:** No. It is for observing success/error; `handleAsync` can map to a fallback.

**Q11.** Does `CompletableFuture.allOf` return a list of values from the sources?  
**Answer:** No; it returns `CompletableFuture<Void>` completing when all source futures complete.

**Q12.** Does `cancel(true)` on a `CompletableFuture` always interrupt a running task?  
**Answer:** No. `CompletableFuture` cancellation is exceptional completion; the `mayInterruptIfRunning` parameter does not control the underlying computation per contract.

**Q13.** Why not create a new `Executors.newFixedThreadPool` for every request?  
**Answer:** It incurs thread creation/teardown overhead and complicates lifecycle and resource management. Use managed/reused pools.

**Q14.** Does `newFixedThreadPool(n)` bound the number of pending tasks?  
**Answer:** That factory uses an unbounded queue by contract; if a bounded queue is needed, configure one explicitly.

**Q15.** Is `CompletableFuture.delayedExecutor` in Java 8?  
**Answer:** No, it is a Java 9+ API. It remains current and has an overload taking a base executor.

**Q16.** Is `Executors.newVirtualThreadPerTaskExecutor()` in Java 17?  
**Answer:** No, it arrived in Java 21; useful for many suitable blocking I/O workloads, though it does not limit concurrency automatically.

**Q17.** Why should tests avoid asserting common-pool thread names?  
**Answer:** Thread names and counts depend on environment, runtime, and pool configuration; tests should assert values and use dedicated test executors if needed.

**Q18.** If `supplyAsync` fails, does a subsequent `thenApplyAsync` invoke its lambda?  
**Answer:** No, the normal transformation lambda is not invoked; the dependent stage completes exceptionally unless a recovery step precedes it.

**Q19.** Should a framework-injected executor in a service be shut down inside `whenComplete`?  
**Answer:** No, if the service does not own the executor; lifecycle belongs to the framework or composition root.

**Q20.** Is there a fixed formula for sizing CPU executor threads vs. I/O executor threads?  
**Answer:** There is no single formula for all workloads. Start from CPU quotas, I/O wait times, and downstream limits, and measure real load, queues, and rejections.

## 31. Key Takeaways

- **Non-Async** (`thenApply`, `thenCompose`, `thenCombine`...) does not guarantee a separate thread; callbacks may run on the previous stage's completion thread or the caller.
- **Async without an Executor** uses the default async execution facility, usually `ForkJoinPool.commonPool()` on standard CompletableFuture; **a custom Executor at the root is not inherited automatically**.
- **Async with an Executor** (`thenApplyAsync(fn, executor)`, `thenComposeAsync(fn, executor)`...) lets you explicitly choose where to dispatch callbacks. **It does not equate to always creating a new thread**.
- **`supplyAsync`** creates a future with a value; **`runAsync`** creates a `Void` future. `thenApply` maps, `thenCompose` flattens nested futures, `thenCombine` combines two results.
- **`handleAsync` recovers by mapping success/error; `whenCompleteAsync` observes without swallowing errors**. Success-only dependent callbacks are skipped when upstream fails.
- Choose executors based on **CPU-bound work, blocking I/O, isolation, queues, rejection, and lifecycle**; avoid blocking `join()` on the same pool needed to run child tasks.
- **Never shut down the common pool, never shut down an injected pool, and never create a new pool per request.** Manage shutdown, backpressure, timeouts, and context propagation.
- **Java 9+/21+ add `delayedExecutor`, timeout helpers, and virtual threads**, but keep versions distinct so Java 8 code does not misuse them.
- Test using controllable completions and dedicated executors; never depend on sleeps or common-pool thread names.

### Applicable Official Documentation

- [Oracle Java SE 26 — `CompletableFuture`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/concurrent/CompletableFuture.html): non-Async policy, default executor, supply/run/thenApply/thenCompose, cancellation, and timeouts.
- [Oracle Java SE 27 — `CompletionStage`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/CompletionStage.html): Async variants, combining, and exceptional completion.
- [Oracle Java SE 26 — `Executor`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/concurrent/Executor.html) and [`ExecutorService`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/concurrent/ExecutorService.html): execution contracts and lifecycle management.
- [Oracle Java SE 26 — `Executors`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/concurrent/Executors.html): single/fixed thread pools, virtual thread executor (JDK 21+).
- [Oracle Java SE 27 — `ThreadPoolExecutor`](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/ThreadPoolExecutor.html): bounded queues, sizing, rejection policies.
- [Oracle Java SE 26 — `ForkJoinPool`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/concurrent/ForkJoinPool.html): common pool and work-stealing model.
- [Oracle Java SE 26 — `CompletionException`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/concurrent/CompletionException.html), [`RejectedExecutionException`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/concurrent/RejectedExecutionException.html), [`TimeoutException`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/concurrent/TimeoutException.html).
