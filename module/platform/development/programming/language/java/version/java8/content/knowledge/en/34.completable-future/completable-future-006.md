# Completion Threads and Next-Step Execution Context in CompletableFuture

## 1. Lesson Objectives

In Java, `CompletableFuture` represents a **result that will be available in the future** and allows registering dependent processing steps. However, **a `CompletableFuture` does not own a fixed thread**. The question “which thread does the `thenApply` callback run on?” depends on the upstream's completion state, registration timing, whether the method is non-async or Async, and the Executor.

This article belongs to the **CompletableFuture** topic and explains two things accurately:

- **Completion thread**: the thread that causes a stage to complete, such as calling `complete` or executing the Supplier in `supplyAsync`.
- **Next-step execution context**: the thread/Executor, `ThreadLocal`, and request/MDC/security context present when a dependent callback is executed.

The core principles of `CompletableFuture` from Java 8 **still apply today**. The six standalone Java examples in this article are compiled and run with Java 17, verifying stdout rather than guessing from scheduling order.

After this lesson, you will be able to accurately explain non-async callback execution, Async/default executor/custom executor variants, already-completed sources, awaiting dependent stages, `ThreadLocal` context propagation, error handling, compose and combine, avoiding blocking/deadlock, and choosing pools suited to workloads.

## 2. Concepts to Distinguish

| Concept | Meaning | Do not assume |
|---|---|---|
| CompletableFuture<T> | Result that can complete normally or exceptionally | Has one owning thread for life |
| CompletionStage<T> | Dependency relationship model between stages | Each stage spawns a thread |
| Completion | Transition to holding a result or error | All callbacks have finished when root completes |
| Dependent action | Function, Consumer, or Runnable running when dependency condition is met | Runs on the registering thread |
| Non-async | `thenApply`, `thenAccept`, `thenRun`, `thenCompose`, `handle`... | Always runs on main or a specific pool |
| Async | `thenApplyAsync` and similar methods | Must create a new thread |
| Executor | Mechanism to submit, queue, and execute Runnables | Guaranteed to run on a different thread |
| Execution context | `ThreadLocal`, MDC, trace/tenant, security/transaction context | Automatically travels with `CompletableFuture` across threads |

**Stage completion** and **dependent action completion** are two distinct events. In a pipeline with Async steps or stages depending on multiple sources, `root.isDone()` is not enough to know all processing has finished.

## 3. Which Thread Runs Non-Async Continuations?

Oracle's `CompletableFuture` JavaDoc states that **non-async** dependent completion actions may be executed by the **thread completing the current CompletableFuture**, or by **another caller of a completion method**.

Example:

~~~java
// Code snippet; requires import java.util.concurrent.*.
CompletableFuture<String> source = new CompletableFuture<>();

CompletableFuture<String> downstream = source.thenApply(
        data -> data.toUpperCase());

source.complete("ready");
~~~

If `downstream` was registered before `source` completed, in a simple control flow the thread calling `source.complete` may execute the callback. If the callback does heavy work or blocks, the `complete` call may spend time running the callback before returning.

If `source` **is already completed before registration**, `thenApply` may execute the callback **immediately on the registering thread**. This is common OpenJDK behavior, though the JavaDoc **does not guarantee a fixed thread identity** for all non-async continuations.

Do not write logic requiring a callback to run on a specific thread. Avoid relying on thread-local state, a thread-bound transaction, or an event loop when you do not control the completion path.

### Registering before vs. after completion

~~~text
Case A:                        Case B:
main registers thenApply       worker already called complete(source)
worker thread completes        main registers thenApply
callback may run               callback may run
on worker                      immediately on main

Same thenApply API, yet different execution contexts.
~~~

The key word is **may**, not **must**. The JavaDoc grants no thread affinity for non-async continuations. In races between multiple callers, behavior can vary, and you can only rely on completion conditions guaranteed by the API.

## 4. Runnable Example 1 — Callback Before and After Completion

Create the file **CompletionThreadDemo.java**:

~~~java
import java.util.concurrent.*;
import java.util.concurrent.atomic.*;

public class CompletionThreadDemo {
    public static void main(String[] args) throws InterruptedException {
        CompletableFuture<String> source = new CompletableFuture<>();
        CompletableFuture<String> early = source.thenApply(
                text -> Thread.currentThread().getName() + ":" + text.toUpperCase());
        Thread completer = new Thread(
                () -> source.complete("ready"), "completer-thread");
        completer.start();
        completer.join();
        System.out.println("early=" + early.join());
        AtomicReference<String> lateOutput = new AtomicReference<>();
        Thread registrant = new Thread(() -> {
            lateOutput.set(source.thenApply(text ->
                    Thread.currentThread().getName() + ":" + text).join());
        }, "registrant-thread");
        registrant.start();
        registrant.join();
        System.out.println("late=" + lateOutput.get());
        System.out.println("source=" + source.join());
    }
}
~~~

Run:

~~~text
javac --release 17 CompletionThreadDemo.java
java CompletionThreadDemo
~~~

Verified stdout on Java 17:

~~~text
early=completer-thread:READY
late=registrant-thread:ready
source=ready
~~~

**Explanation:** `early` is registered while `source` has no result yet; in this scenario the callback runs on `completer-thread`. `late` is registered from `registrant-thread` **after** `source` has already completed; the callback runs immediately on the registering thread. The two threads are explicitly named and registration order is controlled so this can be clearly observed. **This is not a universal guarantee that non-async callbacks always run on these exact two threads** in every implementation.

### Does a `complete` call wait for the whole pipeline?

Do not infer that `complete(source)` returning means every arbitrary dependent stage has finished. An Async stage may still sit in a queue, a `thenCombine` may still wait for a second upstream, or a `thenCompose` may wait for an inner stage. Call **`join`/`get` on the final step's future**, or pass the exact dependent futures to `allOf` to await them.

## 5. Distinguishing `thenApply` Variants

### `thenApply(fn)` — non-async

~~~java
// Code snippet.
CompletableFuture<Integer> length =
        source.thenApply(String::length);
~~~

The callback is triggered when `source` completes **normally**, without specifying a separate Executor. It may run on the completing thread or another completion caller per contract. Unsuitable for enforcing a fixed thread.

### `thenApplyAsync(fn)` — default async executor

~~~java
// Code snippet.
CompletableFuture<Integer> length =
        source.thenApplyAsync(String::length);
~~~

For standard **`CompletableFuture`**, Async methods without an Executor use **`ForkJoinPool.commonPool()`**. If the common pool does not support a parallelism of at least 2, the Javadoc allows creating a new Thread per task. Thread names, worker counts, start times, and scheduling policies are not things to hardcode.

Since Java 9, subclasses may override `defaultExecutor()` for Async instance methods, so do not assume every future in the system uses the same default pool if subclasses are involved.

### `thenApplyAsync(fn, executor)` — supplied Executor

~~~java
// Code snippet.
CompletableFuture<Integer> length =
        source.thenApplyAsync(String::length, businessExecutor);
~~~

This lets the application control the thread pool, queue, worker count, rejection policy, and lifecycle. However, `Executor` is an **interface for executing a Runnable**, not a promise that the task definitely runs on a different thread.

### Async does not equate to new Thread

~~~java
// Code snippet illustrating a direct Executor.
Executor direct = Runnable::run;
CompletableFuture<String> done =
        CompletableFuture.completedFuture("x");

CompletableFuture<String> value = done.thenApplyAsync(
        text -> Thread.currentThread().getName() + ":" + text,
        direct);
~~~

If executed from main, the direct Executor runs the Runnable right on main. Even a `ThreadPoolExecutor` configured with `CallerRunsPolicy` can execute tasks on the caller thread upon saturation. Thus, **Async expresses a task-submission mechanism**, not a guarantee of a fresh physical thread or always differing from the registering thread.

## 6. Corresponding Methods

| Non-async | Default Async | Explicit-Executor Async |
|---|---|---|
| thenApply(fn) | thenApplyAsync(fn) | thenApplyAsync(fn, ex) |
| thenAccept(fn) | thenAcceptAsync(fn) | thenAcceptAsync(fn, ex) |
| thenRun(action) | thenRunAsync(action) | thenRunAsync(action, ex) |
| thenCompose(fn) | thenComposeAsync(fn) | thenComposeAsync(fn, ex) |
| thenCombine(other, fn) | thenCombineAsync(other, fn) | thenCombineAsync(other, fn, ex) |
| handle(fn) | handleAsync(fn) | handleAsync(fn, ex) |
| whenComplete(action) | whenCompleteAsync(action) | whenCompleteAsync(action, ex) |

Choose the right **semantics** first, then choose the scheduling mechanism:

- `thenApply`: transforms T into U, only when upstream succeeds.
- `thenAccept`: consumes result T, returns a Void stage.
- `thenRun`: executes a Runnable without receiving value T.
- `thenCompose`: function returns `CompletionStage<U>`, flattens nested futures.
- `thenCombine`: waits for both upstreams to complete normally and combines their values.
- `handle`: handles both success/error and can change the outcome.
- `whenComplete`: observes result/error, generally preserves the original outcome.

The `Async` suffix does not alter the callback's business rules; it alters how it is dispatched for execution.

## 7. Runnable Example 2 — Executor, Pipeline, and Direct Executor

Create the file **ExecutorSelectionDemo.java**:

~~~java
import java.util.concurrent.*;

public class ExecutorSelectionDemo {
    private static ExecutorService namedPool(String name) {
        return Executors.newSingleThreadExecutor(r -> new Thread(r, name));
    }

    public static void main(String[] args) {
        ExecutorService pool = namedPool("business-executor");
        try {
            CompletableFuture<String> source = new CompletableFuture<>();
            CompletableFuture<String> chain = source
                    .thenApplyAsync(v -> Thread.currentThread().getName()
                            + ":" + v.toUpperCase(), pool)
                    .thenApply(v -> Thread.currentThread().getName() + "|" + v);
            source.complete("hello");
            System.out.println("chain=" + chain.join());

            Executor direct = Runnable::run;
            String inline = CompletableFuture.completedFuture("x")
                    .thenApplyAsync(v ->
                            Thread.currentThread().getName() + ":" + v, direct)
                    .join();
            System.out.println("direct=" + inline);

            String defaultAsync = CompletableFuture.completedFuture(10)
                    .thenApplyAsync(n -> "result=" + (n + 2))
                    .join();
            System.out.println("defaultAsync=" + defaultAsync);
        } finally {
            pool.shutdown();
        }
    }
}
~~~

Run:

~~~text
javac --release 17 ExecutorSelectionDemo.java
java ExecutorSelectionDemo
~~~

Stdout:

~~~text
chain=business-executor|business-executor:HELLO
direct=main:x
defaultAsync=result=12
~~~

**Explanation:**

1. The first `thenApplyAsync` stage is submitted to `business-executor`. In this demo, it runs on a worker named by the `ThreadFactory`.
2. The subsequent **non-async** `thenApply` also runs on that worker **in this execution**, because that worker completed the previous stage. Do not treat this as a thread-affinity guarantee.
3. `thenApplyAsync` with the direct Executor runs immediately on `main`, yielding `direct=main:x`.
4. `thenApplyAsync` without an Executor returns 12. The demo intentionally **does not print the default thread name** since JDK/common pool environments can differ.
5. `finally` calls `shutdown` to ensure the pool is not leaked. In real applications, pools are usually owned by a service container or top-level component; do not create and close a separate pool per request.

### Does a chain belong to one thread from start to finish?

No. A non-async stage may continue on the worker that just finished the preceding stage, but if a stage is completed by a different thread or an Async boundary is added, the execution context can change. A multi-future chain **is not like a synchronous function call on a single thread**. When clear workload partitioning is needed, use Async overloads with an Executor at control points.

## 8. `supplyAsync`, `runAsync`, and Work-Creation Flow

~~~java
// Code snippet; loadData and transform are application-defined business functions.
CompletableFuture<String> loaded =
        CompletableFuture.supplyAsync(() -> loadData(), ioExecutor);

CompletableFuture<String> transformed =
        loaded.thenApply(value -> transform(value));
~~~

- `supplyAsync` runs a Supplier on the executor and completes with a value.
- `runAsync` runs a Runnable on the executor and completes a `CompletableFuture<Void>`.
- Creating a future on `main` does **not** mean the Supplier executes on `main`.
- A non-async callback attached before `loaded` completes may run right on the thread completing the Supplier.
- If the callback is attached after completion, it may run inline on the registering caller.
- If `transform` is heavy or blocking, consider `thenApplyAsync(transform, processingExecutor)` so you do not inadvertently tie up an I/O worker.

Do not assume one shared Executor suits every job. The common pool is a JVM-wide resource used by many libraries and modules; short CPU-oriented tasks can fit well, while long blocking I/O or excessive queued tasks can starve workers. For synchronous I/O that can block threads, use a dedicated executor and bound concurrency/queues; prefer truly asynchronous I/O APIs when available.

### Why not create an Executor per stage?

Creating a new `ExecutorService` for every `thenApplyAsync` or every request can cause uncontrolled thread growth and resource leaks. Executors should have a clear **lifecycle**, load bounds, shutdown policy, and monitoring. Distinguish **CPU-bound** work (computation) from **I/O-bound** work (waiting on DB/network/files).

## 9. ThreadLocal, MDC, and Request Context Do Not Automatically Travel with a Future

A continuation often needs more than the value T:

- Trace ID, correlation ID, or request ID.
- Tenant ID, user context, authenticated principal.
- Logging MDC, span/observation tracing context.
- Locale, `ZoneId`, or business configuration.
- Transaction/session context.
- `ThreadLocal`s owned by application code or frameworks.

**`CompletableFuture` makes no promise to automatically transfer thread-bound values onto the thread executing a continuation.** `ThreadLocal` stores data per thread. When switching to an executor worker, `TRACE.get()` on the worker may be null or a stale value.

~~~java
// Code snippet, TRACE is ThreadLocal<String>.
TRACE.set("req-42");
CompletableFuture<String> traced =
        CompletableFuture.completedFuture("task")
                .thenApplyAsync(x -> TRACE.get(), executor);
~~~

If the executor uses a separate worker, the result may be null. If using a direct Executor, the result may be `req-42`. **Using Async or non-async does not itself define a propagation mechanism.**

### The issue with `InheritableThreadLocal`

`InheritableThreadLocal` can inherit data when a new thread is created, but thread-pool workers **are reused**. A worker may be created before a request and serve many different requests. Hence, inheritance at thread creation time does not ensure the right data per task; it even risks retaining context from an old request.

In multi-tenant applications, wrong request context not only muddles logs but can also cause resource isolation or authorization bugs. Never read tenant/principal from an arbitrary `ThreadLocal` when running continuations on a reused pool.

## 10. Safe Context Passing: Immutable Parameters or Snapshot/Restore

**Prefer** explicitly passing needed business data via parameters:

~~~java
// Code snippet; requires defining process in the real application.
record RequestContext(String traceId, String tenantId) {}

RequestContext context = new RequestContext("req-42", "tenant-A");
CompletableFuture<String> next =
        source.thenApplyAsync(v -> process(v, context), executor);
~~~

An immutable value object makes dependencies explicit and easy to test, without requiring callbacks to run on any specific thread.

**If a framework requires `ThreadLocal` or MDC**, capture it at the right moment, temporarily set context on the worker, and restore/clear it in `finally`:

~~~java
// Code snippet; TRACE is ThreadLocal<String>, useTrace is a business function.
String snapshot = TRACE.get();

CompletableFuture<String> next = source.thenApplyAsync(v -> {
    String previous = TRACE.get();
    try {
        if (snapshot == null) TRACE.remove();
        else TRACE.set(snapshot);
        return useTrace(v);
    } finally {
        if (previous == null) TRACE.remove();
        else TRACE.set(previous);
    }
}, executor);
~~~

Why is restore/clear mandatory?

- Thread pools reuse workers for other requests.
- If the callback throws an exception without `finally`, context can linger on the worker.
- If the thread already had prior context, it must be restored to its original state rather than cleared blindly.
- Capture the request's immutable context, not a mutable object that could be altered from another thread.

### Do not copy transaction context blindly

Transactions, JDBC connections, security/session contexts, or request-scoped objects can have their own lifecycles and thread-bound resources. Copying a `ThreadLocal` does not make them thread-safe or guarantee the transaction remains valid. Follow your framework's contract; if using a maintained context-propagation library, enable it at the proper boundary.

## 11. Runnable Example 3 — ThreadLocal on a Worker and Context Restoration

Create the file **ThreadLocalContextDemo.java**:

~~~java
import java.util.concurrent.*;

public class ThreadLocalContextDemo {
    private static final ThreadLocal<String> TRACE = new ThreadLocal<>();

    private static String withTrace(String snapshot, java.util.function.Supplier<String> work) {
        String previous = TRACE.get();
        try {
            if (snapshot == null) TRACE.remove();
            else TRACE.set(snapshot);
            return work.get();
        } finally {
            if (previous == null) TRACE.remove();
            else TRACE.set(previous);
        }
    }

    public static void main(String[] args) {
        ExecutorService pool = Executors.newSingleThreadExecutor(
                r -> new Thread(r, "context-worker"));
        try {
            TRACE.set("req-42");
            String snapshot = TRACE.get();
            String without = CompletableFuture.completedFuture("task")
                    .thenApplyAsync(v -> String.valueOf(TRACE.get()), pool).join();
            String with = CompletableFuture.completedFuture("task")
                    .thenApplyAsync(v -> withTrace(snapshot, () -> TRACE.get()), pool)
                    .join();
            String after = CompletableFuture.completedFuture("task")
                    .thenApplyAsync(v -> String.valueOf(TRACE.get()), pool).join();

            System.out.println("caller=" + TRACE.get());
            System.out.println("without=" + without);
            System.out.println("with=" + with);
            System.out.println("after=" + after);
        } finally {
            TRACE.remove();
            pool.shutdown();
        }
    }
}
~~~

Run:

~~~text
javac --release 17 ThreadLocalContextDemo.java
java ThreadLocalContextDemo
~~~

Stdout:

~~~text
caller=req-42
without=null
with=req-42
after=null
~~~

**Analysis:** Main has `req-42`. Worker `context-worker` is a different thread and does not automatically have main's `TRACE`. The callback wrapped with `withTrace` captures the `req-42` snapshot and uses it temporarily; `finally` restores the prior value, so the next callback sees `null`. The worker does not alter main's `ThreadLocal`. This demonstrates a simple `ThreadLocal`; real MDC, security context, and tracing contexts should use framework-appropriate propagation rather than trying to “copy all ThreadLocals.”

### Submission context differs from execution context

- **Registration/submission context**: the environment present when the callback is registered or submitted to an executor.
- **Execution context**: the environment present on the thread actually executing the callback.
- **Business context**: the request's business data, which should exist stably regardless of scheduler.

The first two contexts may differ. Do not rely on reasoning like “non-async definitely has context, Async definitely lacks context”; no such promise exists in `CompletableFuture`'s contract.

## 12. Async Boundary: May Queue Rather Than Run Immediately

An upstream stage completing does not mean an Async continuation has already run. If the Executor is busy, the continuation may wait in a queue.

~~~java
// Code snippet.
CompletableFuture<String> queued =
        CompletableFuture.completedFuture("A")
                .thenApplyAsync(String::toLowerCase, executor);
~~~

If the executor has only one worker and that worker is blocked, `queued` cannot run until the worker is free. Therefore:

- **Upstream complete**: input data is ready.
- **Continuation scheduled**: task has been handed to the Executor per the Executor's policy.
- **Continuation executing**: worker/caller begins running the lambda.
- **Dependent stage complete**: lambda finishes normally or exceptionally; value/error is published.

These moments do not necessarily coincide. Queue wait time is part of **end-to-end latency**. If you measure only the time inside the callback, you miss queue latency.

### Async does not guarantee immediate execution

The Executor may be busy, hit queue limits, reject tasks, or use caller-runs policies. Define overload policies, especially for SLA-bound APIs. Do not call `isDone` immediately after creating a stage to conclude the system is “stuck”; pending state can be normal.

## 13. Runnable Example 4 — Waiting in a Single-Thread Executor's Queue

Create the file **QueueHandoffDemo.java**:

~~~java
import java.util.concurrent.*;

public class QueueHandoffDemo {
    public static void main(String[] args) throws InterruptedException {
        ExecutorService pool = Executors.newSingleThreadExecutor(
                r -> new Thread(r, "queue-worker"));
        CountDownLatch running = new CountDownLatch(1);
        CountDownLatch release = new CountDownLatch(1);
        try {
            CompletableFuture<Void> blocking = CompletableFuture.runAsync(() -> {
                running.countDown();
                try {
                    release.await();
                } catch (InterruptedException e) {
                    Thread.currentThread().interrupt();
                    throw new IllegalStateException(e);
                }
            }, pool);
            running.await();
            CompletableFuture<String> queued = CompletableFuture.completedFuture("A")
                    .thenApplyAsync(v -> Thread.currentThread().getName() + ":" + v, pool);
            System.out.println("queuedDoneBeforeRelease=" + queued.isDone());
            release.countDown();
            System.out.println("queuedValue=" + queued.join());
            blocking.join();
        } finally {
            release.countDown();
            pool.shutdown();
        }
    }
}
~~~

Run:

~~~text
javac --release 17 QueueHandoffDemo.java
java QueueHandoffDemo
~~~

Stdout:

~~~text
queuedDoneBeforeRelease=false
queuedValue=queue-worker:A
~~~

**Why is stdout deterministic in this example?**

1. The single-thread Executor has only one worker.
2. The first task starts running, signals `running`, and waits on `release`.
3. Main awaits `running.await()` to ensure the worker is occupied before registering `queued`.
4. `queued` is submitted to the same busy pool, so it has not completed before `release`.
5. After `release`, the worker processes `queued` and returns `queue-worker:A`.
6. `finally` always releases the latch before shutdown to avoid hanging the worker if an exception occurs.

`CountDownLatch` provides controlled ordering in tests instead of using `Thread.sleep` and hoping tasks ran on time. Never intentionally block workers indefinitely in real applications; proper queue capacity, timeouts, and backpressure are required.

## 14. `thenCompose`: Inner Stage May Complete in a Different Context

`thenCompose` is used when a function returns `CompletionStage<U>`:

~~~java
// Code snippet; fetchAsync returns CompletionStage<Data>.
CompletableFuture<Result> result =
        source.thenCompose(id -> fetchAsync(id))
              .thenApply(data -> transform(data));
~~~

If `source` completes on worker A, `thenCompose`'s function may run on worker A. However, the inner future returned by `fetchAsync` may complete on worker B. The following `thenApply`, if non-async, may be triggered by completion on worker B. **`thenCompose` does not guarantee all callbacks share the same thread**, nor does it provide a shared executor for the inner stage.

If you want `transform` to run under a dedicated policy, use `thenApplyAsync(..., processorExecutor)`.

### `thenApply` creates nested futures if the function returns a future

~~~java
// Code snippet:
CompletableFuture<CompletableFuture<Integer>> nested =
        source.thenApply(n ->
                CompletableFuture.completedFuture(n * 10));

CompletableFuture<Integer> flattened =
        source.thenCompose(n ->
                CompletableFuture.completedFuture(n * 10));
~~~

Both can end up with the same final value yet have **different types**. With `nested`, you must track both outer and inner futures to get the result; with `thenCompose`, the resulting stage already “flattens” the inner stage. This difference concerns **completion dependency**, not meaning “`thenCompose` runs on a different thread.”

## 15. `thenCombine` and Multi-Source Stages

`thenCombine` requires both upstream stages to complete normally before running the combining function:

~~~java
// Code snippet:
CompletableFuture<Integer> combined =
        first.thenCombine(second, Integer::sum);
~~~

If the two upstreams are completed by different workers, the non-async callback may execute on whichever completion thread applies given the dependency state; it is not “always run on first's executor” or “always run on second's worker.” If both were already completed before registration, it may run inline on the registering caller.

To select an Executor for the combining function, use **`thenCombineAsync(second, fn, executor)`**.

### `allOf` awaits only the exact futures passed in

~~~java
// Code snippet.
CompletableFuture<String> root = CompletableFuture.completedFuture("x");
CompletableFuture<Integer> branch =
        root.thenApplyAsync(String::length, executor);

CompletableFuture.allOf(root);   // Root only.
CompletableFuture.allOf(branch); // Awaits the branch stage.
~~~

Calling `allOf(root)` **does not automatically await** Async dependent branches. An initial future completing does not mean the entire dependency graph has completed. When awaiting a task with side effects or final computation, pass the exact future representing that step to `allOf` and handle its result/error.

### Do not rely on the ordering of multiple dependent callbacks

Two branches depending on the same source:

~~~java
// Code snippet:
CompletableFuture<Integer> a = source.thenApply(x -> x + 1);
CompletableFuture<Integer> b = source.thenApply(x -> x * 2);
~~~

Do not assume `a` is always called before `b` just because `a` was registered first. When business logic requires **sequentiality**, create a real dependency chain: `source.thenApply(...).thenApply(...)`. When independent calculations are needed, fan-out can work well, provided you await all relevant branches and handle errors.

## 16. Runnable Example 5 — Compose, Combine, and Fan-Out

Create the file **CompositionAndFanoutDemo.java**:

~~~java
import java.util.concurrent.*;

public class CompositionAndFanoutDemo {
    public static void main(String[] args) {
        ExecutorService pool = Executors.newSingleThreadExecutor(
                r -> new Thread(r, "combine-worker"));
        try {
            CompletableFuture<Integer> source = CompletableFuture.completedFuture(3);
            CompletableFuture<CompletableFuture<Integer>> nested =
                    source.thenApply(n -> CompletableFuture.completedFuture(n * 10));
            CompletableFuture<Integer> flat =
                    source.thenCompose(n -> CompletableFuture.completedFuture(n * 10));
            CompletableFuture<String> combined = flat.thenCombineAsync(
                    CompletableFuture.completedFuture(7),
                    (a, b) -> Thread.currentThread().getName() + ":" + (a + b),
                    pool);
            CompletableFuture<Integer> plusOne = source.thenApply(n -> n + 1);
            CompletableFuture<Integer> timesTwo = source.thenApply(n -> n * 2);
            CompletableFuture.allOf(nested, flat, combined, plusOne, timesTwo).join();

            System.out.println("nested=" + nested.join().join());
            System.out.println("flat=" + flat.join());
            System.out.println("combined=" + combined.join());
            System.out.println("plusOne=" + plusOne.join());
            System.out.println("timesTwo=" + timesTwo.join());
        } finally {
            pool.shutdown();
        }
    }
}
~~~

Run:

~~~text
javac --release 17 CompositionAndFanoutDemo.java
java CompositionAndFanoutDemo
~~~

Stdout:

~~~text
nested=30
flat=30
combined=combine-worker:37
plusOne=4
timesTwo=6
~~~

**Explanation:**

1. `thenApply` with a function returning `CompletableFuture` produces a nested future; `nested.join().join()` unwraps both layers.
2. `thenCompose` returns a flattened stage; `flat.join()` returns 30.
3. `thenCombineAsync` with a dedicated executor runs the addition function on `combine-worker` in this example, producing `combine-worker:37`.
4. The `plusOne` and `timesTwo` branches are independent, yielding 4 and 6; never use execution order as a logical condition.
5. `allOf` waits for the exact listed futures, including important dependent futures.
6. If a branch completes exceptionally, `allOf` can also complete exceptionally; to know individual branch errors, inspect each branch's outcome.

## 17. Which Callbacks Run When Upstream Fails?

A `CompletableFuture` can:

- Complete normally with a value T, including `null` per contract.
- Complete exceptionally due to a `Throwable`.
- Be cancelled; for `CompletableFuture`, cancellation is a form of exceptional completion.

Different continuations handle outcomes differently:

| Callback | When upstream is normal | When upstream fails | Primary action |
|---|---|---|---|
| thenApply(fn) | Calls fn | Does not call fn | Maps data |
| thenAccept(fn) | Calls fn | Does not call fn | Consumes value |
| thenRun(action) | Runs action | Does not run action | Runs input-free task |
| exceptionally(fn) | No fallback needed | Calls fn to recover | Returns replacement T |
| handle(fn) | Calls fn with value/error | Calls fn with value/error | Transforms outcome |
| whenComplete(action) | Observes value | Observes error | Observational side effect |

### `exceptionally`: recovering from errors

~~~java
// Code snippet:
CompletableFuture<Integer> safe =
        source.exceptionally(ex -> -1);
~~~

If `source` fails, `safe` can complete normally with `-1`. Never use a “success value” fallback to mask errors that must be reported at the system boundary, especially security or invalid-data errors.

### `handle`: handling both branches and returning a new result

~~~java
// Code snippet.
CompletableFuture<String> label =
        source.handle((value, error) ->
                error == null ? "success:" + value : "failure");
~~~

`handle` can return a new type U and transform either normal or exceptional outcomes into another outcome.

### `whenComplete`: observing the outcome

~~~java
// Illustrative code snippet; logCompletion is a business function.
CompletableFuture<Integer> observed =
        source.whenComplete((value, error) ->
                logCompletion(value, error));
~~~

`whenComplete` typically preserves the upstream result/error; it is **not** designed as an outcome-recovery tool like `handle`. If the observation action itself throws an exception, the JDK applies specific exception-precedence rules; it is best to ensure observation callbacks cannot accidentally break the pipeline.

### Context and threads of error-handling callbacks

- Non-async `exceptionally`, `handle`, and `whenComplete` follow completion-dependent thread rules.
- `handleAsync` and `whenCompleteAsync` allow dispatching work to the default async facility or an explicit Executor.
- `exceptionallyAsync` was added in **Java 12**. If Java 8 source compatibility is needed, do not use it without stating the version requirement.

**Note:** Choosing an Async variant is no substitute for proper exception handling. A callback can itself throw an error, causing the dependent stage to complete exceptionally; monitor the returned future.

## 18. Runnable Example 6 — Success-Only, `exceptionally`, `handle`, and `whenComplete`

Create the file **OutcomeStageDemo.java**:

~~~java
import java.util.concurrent.*;
import java.util.concurrent.atomic.AtomicBoolean;

public class OutcomeStageDemo {
    public static void main(String[] args) {
        CompletableFuture<Integer> source = new CompletableFuture<>();
        AtomicBoolean successCallbackRan = new AtomicBoolean(false);
        AtomicBoolean sawError = new AtomicBoolean(false);

        CompletableFuture<Integer> successOnly = source.thenApply(n -> {
            successCallbackRan.set(true);
            return n * 2;
        });
        CompletableFuture<Integer> recovered = source.exceptionally(ex -> -1);
        CompletableFuture<String> handled = source.handle((v, ex) ->
                ex == null ? "ok:" + v : "error:handled");
        CompletableFuture<Integer> observed = source.whenComplete(
                (v, ex) -> sawError.set(ex != null));

        source.completeExceptionally(new IllegalArgumentException("bad"));
        System.out.println("successCallbackRan=" + successCallbackRan.get());
        System.out.println("successOnlyExceptional=" + successOnly.isCompletedExceptionally());
        System.out.println("recovered=" + recovered.join());
        System.out.println("handled=" + handled.join());
        System.out.println("whenCompleteSawError=" + sawError.get());
        System.out.println("observedExceptional=" + observed.isCompletedExceptionally());
    }
}
~~~

Run:

~~~text
javac --release 17 OutcomeStageDemo.java
java OutcomeStageDemo
~~~

Stdout:

~~~text
successCallbackRan=false
successOnlyExceptional=true
recovered=-1
handled=error:handled
whenCompleteSawError=true
observedExceptional=true
~~~

**Reading the output:**

- `source` is completed exceptionally.
- The `thenApply` callback is success-only so it does not run, and `successOnly` is marked exceptionally completed.
- `exceptionally` recovers the failure with value `-1`.
- `handle` converts the error state into the string `error:handled`.
- `whenComplete` observes the exception, while `observed` still completes exceptionally.
- Callbacks were registered before completion, yet thread identity from a single run must not be treated as a production guarantee.

### `join`, `get`, and recognizing errors

- **`join()`** returns the result, or throws `CompletionException` (unchecked) for normal errors; cancellation may throw `CancellationException`.
- **`get()`** declares checked exceptions such as `InterruptedException` and `ExecutionException`.
- With wrapper exceptions, inspect **`cause`** to identify the original error instead of logging only the wrapper name.
- If you create a dependent future and **discard** it, errors inside the callback may go unhandled at the program boundary. Return or monitor the **final future** of the pipeline.

### Cancel does not necessarily interrupt work

With `CompletableFuture`, `cancel(boolean mayInterruptIfRunning)` behaves as exceptional completion. Per the JavaDoc, the `mayInterruptIfRunning` parameter **is not used to control processing** in `CompletableFuture`. Therefore, **`cancel(true)` does not guarantee interrupting a thread** executing a Supplier or I/O call. To stop actual work, use cooperative cancellation, I/O timeouts, or cancellation mechanisms supported by the framework/task source.

## 19. Blocking I/O and Deadlocks Inside an Executor

A severe risk occurs when a worker of a single-thread pool calls `join` to wait for another task **submitted to that very same pool**:

~~~java
// COUNTER-EXAMPLE: can deadlock with a single-thread pool.
CompletableFuture<String> outer =
        CompletableFuture.supplyAsync(() -> {
            CompletableFuture<String> inner =
                    CompletableFuture.supplyAsync(
                            () -> "ok", singleThreadExecutor);
            return inner.join();
        }, singleThreadExecutor);
~~~

If `outer` occupies the sole worker and `inner` must queue, `inner` cannot run until the worker is free; `outer` never releases the worker because it is waiting for `inner`. That is a resource-wait cycle.

**Solution:** Do not block inside callbacks when you can chain futures with `thenCompose`. Let the pipeline describe dependencies instead of holding a worker while waiting:

~~~java
// Code snippet; never call join from a worker waiting on work in the same pool.
CompletableFuture<String> flattened =
        CompletableFuture.completedFuture("start")
                .thenCompose(x ->
                        CompletableFuture.supplyAsync(
                                () -> x + "-ok", singleThreadExecutor));
~~~

Also avoid unnecessary blocking on the common pool, event loops, request handlers, or bounded pools. Some `ForkJoinPool` mechanisms have managed blocking, yet you should not assume all blocking I/O is automatically detected or safely compensated with extra workers.

**`join` is not always wrong.** At CLI/test boundaries where the caller genuinely needs to wait for the final result, `join` can be appropriate. What is dangerous is blocking **the very resource** needed to complete the awaited result.

## 20. Choosing an Executor Matched to the Workload

| Work type | How to think about Executors | Risks to control |
|---|---|---|
| Lightweight, pure data mapping | Non-async may suffice | Callback may run on completing thread |
| Heavy CPU-bound | Pool with concurrency matched to CPU | Too many runnables, CPU contention |
| Blocking JDBC/HTTP/file | Bounded I/O pool or true async I/O | Blocked workers, saturated queues |
| Accessing shared rate-limited resource | Concurrency-limited executor/bulkhead | Overloading external service |
| Logging/tracing callbacks | Avoid long-blocking side effects | Missing context, logging throwing errors |
| Request/transaction-sensitive | Explicit context passing, framework boundaries | Wrong security/tenant, expired session |
| Scheduled with timeouts | Timeouts at I/O source and clear lifecycle | Future times out while real work keeps running |

**The common pool is not inherently wrong by default.** It suits certain short, CPU-oriented tasks. However, it is a JVM-shared resource; pushing long blocking I/O onto it can impact other pipelines. Base choices on latency/queue/saturation/throughput measurements, not on whether a method name contains `Async`.

In Java 21+, applications also gain virtual-thread executors, yet the principle that **completion stages differ from execution contexts** and the need for safe context passing remain unchanged. This article does not require virtual threads APIs to understand `CompletableFuture` from Java 8.

## 21. Common Mistakes

### 21.1. Assuming `thenApply` always runs on main

Wrong. If a worker completes the source, the non-async callback may run on that worker. If the stage already completed before registration, the callback may run inline on the registering caller.

### 21.2. Assuming `thenApply` always runs on the thread completing source

Wrong. The contract allows different completion callers; under different timing, the callback may run on the registering thread. Never build implicit thread affinity.

### 21.3. Assuming Async always spawns a new thread

Wrong. The Executor may reuse workers or run inline. `Runnable::run` is the clearest example.

### 21.4. Assuming every `thenApplyAsync` uses the common pool

Wrong. Overloads with an Executor parameter use that Executor. Subclasses may override `defaultExecutor` for instance methods starting in Java 9.

### 21.5. Assuming an entire chain stays on one worker

Wrong. `thenCompose` may depend on an inner stage completing on a different pool; Async boundaries can switch workers; non-async has no fixed thread affinity.

### 21.6. Blocking request threads or completion threads with heavy callbacks

Non-async actions can run right when `complete` is called. Blocking callbacks can slow upstream callers and cause starvation.

### 21.7. Calling `join` on the sole worker needed to produce the result

Can deadlock. Use `thenCompose` or design resources to avoid waiting cycles.

### 21.8. Reading `ThreadLocal`/MDC as fixed request context

Breaks when continuations switch threads. Pass immutable context or use snapshot/restore propagation.

### 21.9. Failing to clear `ThreadLocal` on reused workers

Easily leaks data across requests/tenants. Use `try/finally` and properly clear/restore context.

### 21.10. Copying thread-bound transactions mechanically

Insufficient to transfer JDBC transactions, sessions, or security contexts. Follow official lifecycles and framework contracts.

### 21.11. Relying on registration order of dependent callbacks

There is no general ordering guarantee for sibling callbacks. Use a dependency chain when sequentiality is required.

### 21.12. Treating `source.isDone()` as meaning all side effects finished

You must await the corresponding dependent futures, especially with Async queues, `thenCombine`, or `thenCompose`.

### 21.13. Discarding callback futures

Callback errors may be recorded only on the dependent future; if unobserved, the program loses observability. Retain the final future and handle errors.

### 21.14. Confusing `exceptionally`, `handle`, and `whenComplete`

`exceptionally` recovers errors; `handle` transforms both success/error; `whenComplete` observes outcomes and generally does not recover errors.

### 21.15. Thinking `cancel(true)` guarantees interrupting the computation

No such guarantee exists for `CompletableFuture`. Cooperative cancellation and real I/O timeouts are needed.

### 21.16. Creating a new pool per request without shutting it down

Causes thread and memory leaks. Manage lifecycles at the service/container level.

### 21.17. Using `Thread.sleep` to test races

Sleeps depend on hardware/CI and guarantee no ordering. `CountDownLatch` or intentionally completed futures make tests deterministic.

### 21.18. Forgetting saturation and rejection policies

Executors can fill queues or reject tasks. Handle errors and apply backpressure/ingress limits per SLA, rather than just adding `thenApplyAsync`.

## 22. Production Readiness Checklist

1. Which callbacks must run only after success, and which need errors too?
2. Are non-async callbacks used only for short, non-blocking actions when protecting completion threads?
3. Where workload isolation is needed, are Async variants used with a managed Executor?
4. Do pools have appropriate worker bounds, queue bounds, timeouts, and rejection policies?
5. Is immutable request/tenant/trace context passed explicitly?
6. If `ThreadLocal`/MDC is used, is it captured properly and restored/cleared in `finally`?
7. Have `join`/`get` calls inside workers needed to produce awaited results been eliminated?
8. Is the final dependent future monitored, not just the root?
9. Are the exact right branches awaited via `allOf` or dependent stages?
10. Is `thenCompose` distinguished from `thenApply` returning nested futures?
11. Are pre/post-completion registration and success/failure/cancellation tested?
12. Have dependencies on sibling callback ordering or incidental thread names been avoided?
13. Are latches/test executors used instead of sleeps to control timing?
14. Are queue wait times separated from execution times when measuring latency?
15. Are Executors shut down by their owners and rejected task counts monitored?

## 23. Review Questions

**Q1:** Which thread does `thenApply` run on?

*Answer:* It is not fixed. It may run on the thread completing the stage or another completion caller. When registered after completion, it may run immediately on the registering thread.

**Q2:** What does `thenApplyAsync` without an Executor use?

*Answer:* For standard `CompletableFuture`, the default async facility is typically `ForkJoinPool.commonPool`; there is a thread-per-task fallback when the common pool does not support parallelism of at least two.

**Q3:** Does Async always run on a different thread?

*Answer:* No. A direct Executor or `CallerRunsPolicy` can run immediately on the caller thread.

**Q4:** Why avoid using `ThreadLocal` to determine the tenant inside a continuation?

*Answer:* Continuations can switch threads, leaving the value null or belonging to the wrong request. Pass authenticated context as data or use managed propagation.

**Q5:** Which method should be used if a callback returns `CompletionStage`?

*Answer:* `thenCompose` to flatten nested futures.

**Q6:** Does non-async `thenCombine` always run on `first`'s executor?

*Answer:* No. It depends on completions and has no fixed thread affinity.

**Q7:** Does `allOf(root)` wait for `root.thenApplyAsync(...)`?

*Answer:* No. You must pass the dependent future into `allOf` if you want to wait for it.

**Q8:** When `source` fails, does the `thenApply` callback run?

*Answer:* No. Success-only dependent stages complete exceptionally.

**Q9:** What is the difference between `exceptionally` and `whenComplete`?

*Answer:* `exceptionally` can recover an error into a value; `whenComplete` primarily observes the outcome and usually preserves the original error.

**Q10:** Does calling `cancel(true)` always interrupt the Supplier?

*Answer:* No. `CompletableFuture.cancel` is an exceptional completion and does not guarantee interrupting the source work.

**Q11:** Why can `join` on a single-thread executor deadlock?

*Answer:* The sole worker is blocked waiting for another task that also must run on that same worker.

**Q12:** How can you test a callback being queued in an Executor?

*Answer:* Use a single-thread executor and a `CountDownLatch` keeping the worker busy, register the Async continuation, and check pending status before releasing; do not use sleeps to guess.

**Q13:** Is non-async always faster than Async?

*Answer:* There is no universal answer. Non-async avoids scheduling overhead in some cases but can hold completion threads longer, whereas Async incurs queue/dispatch overhead. Measure the actual workload.

**Q14:** Should an `ExecutorService` be created per request?

*Answer:* Usually no. Use pools with managed lifecycles and load bounds; only create separate pools with clear justification and shut them down properly.

**Q15:** When should a multi-branch graph be turned into a sequential chain?

*Answer:* When side effects or computations have mandatory ordering relationships. Express order via a dependent chain, not by callback registration order.

## 24. Applying in Real-World Architectures

**Web/API servers:** Never block event-loop/request threads with `join` if the framework uses a non-blocking model. Protect security and tenant contexts. For synchronous JDBC/HTTP, separately account for blocking pools and concurrency.

**Data processing:** Use `thenApply` for light mapping steps and `thenApplyAsync(..., executor)` when heavy steps need isolation. Monitor queues and saturation, not just computation time.

**Logging/tracing:** Capture trace IDs at the proper boundary, pass via immutable context or a maintained library's propagation, and restore/clear MDC in worker pools. Logging callbacks should not unexpectedly fail pipelines.

**Batch/CLI:** Joining the final future at the boundary to wait for results is reasonable once exceptions are handled and pools are shut down; never place a `join` waiting on the same pool inside a worker.

**Multi-tenant:** Tenant context must travel with the authenticated request; do not trust a `ThreadLocal` that can be corrupted by reuse or thread-hopping.

## Current Oracle JavaDoc References

- Java SE 25 — CompletableFuture and non-async/async policies, cancel: https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/CompletableFuture.html
- Java SE 25 — CompletionStage and semantics of dependent stages: https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/CompletionStage.html
- Java SE 25 — Executor, `execute(Runnable)` contract: https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/Executor.html
- Java SE 25 — ExecutorService, shutdown and lifecycle: https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/ExecutorService.html
- Java SE 25 — `ForkJoinPool.commonPool`: https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/ForkJoinPool.html
- Java SE 25 — ThreadLocal: https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/ThreadLocal.html
- Java SE 25 — CountDownLatch: https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/CountDownLatch.html
- Java SE 25 — ThreadPoolExecutor and CallerRunsPolicy: https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/ThreadPoolExecutor.html
- Java SE 25 — CompletionException: https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/CompletionException.html

**Conclusion:** `CompletableFuture` describes results and dependency relationships, with no fixed owning thread. **Non-async** actions may run on the thread completing the stage or another completion caller; **Async** actions are dispatched via the default facility or a chosen Executor, without mandating a different physical thread. **`ThreadLocal`/MDC/security contexts do not automatically follow pipelines**; immutable data or controlled propagation is required. Choose Executors by workload, avoid blocking/deadlocks, monitor the exact dependent futures, and test concurrency behavior using deterministic synchronization points.
