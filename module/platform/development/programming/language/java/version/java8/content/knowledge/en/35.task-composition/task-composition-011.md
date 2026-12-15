# Cancelling Futures and the Limits of Interrupting Underlying Work in Java

**`CompletableFuture.cancel(...)` does not mean "stop the running thread".** In Java, **a future being cancelled at the result-state level** and **an I/O, CPU, or remote task actually stopping work** are two different things. Distinguishing them properly prevents resource leaks, requests still running after timeouts, orphaned child tasks, and false assumptions when building `CompletableFuture` pipelines.

This topic belongs to **Task Composition** in Java 8, focusing on:
- Cancellation contracts across `Future`, `FutureTask`, and `CompletableFuture`.
- `cancel(true)` / `cancel(false)`, `CancellationException`, `isCancelled`, `isDone`, and `isCompletedExceptionally`.
- Propagation of **failure state** from parent futures to dependent stages vs. the limits of **propagating task-cancellation commands**.
- Cancelling child futures, `thenCompose`, `allOf`, `anyOf`, timeouts, and racing completions.
- Thread interruption mechanics in `ExecutorService.submit`, cooperative cancellation, checkpoints, cleanup, and I/O.
- Designing APIs with clear ownership/cancel handles and testing behavior without relying on `Thread.sleep`.
- APIs that still apply in modern Java; distinguishing Java 8 features from Java 9+.

The Java 17+ programs in this lesson are **standalone classes** with `javac`/`java` commands and verified stdout. Advanced snippets meant only as in-method illustrations are marked clearly rather than pretending to be standalone programs.

## 1. Two Things to Cancel: The Result and the Work

An asynchronous system usually involves at least two entities:

1. **Future/CompletionStage**: an object representing the value or error *to be published* to consumers.
2. **Underlying work**: the computation, HTTP request, database query, background job, process, or downstream chain actually consuming resources.

For plain `CompletableFuture`, those two entities **do not have a mandatory default cancellation-control link**. You can cancel *the right to receive the result* before the actual logic stops executing.

Example:

```java
CompletableFuture<String> result =
        CompletableFuture.supplyAsync(() -> slowWork(), executor);

boolean accepted = result.cancel(true);
```

This is a design snippet **inside a service**, with `slowWork()` and `executor` supplied by the application. With standard `CompletableFuture`, `accepted` may return true and `result.isCancelled()` becomes true, **yet there is no guarantee that `slowWork` stopped or was interrupted**.

Semantics to distinguish in logs:

| Observed | What can be concluded | What **cannot** yet be concluded |
| --- | --- | --- |
| `cancel(...)` returns true | The future is now in cancelled state per its contract | The worker has stopped |
| `future.isDone() == true` | The future reached a terminal state (success/error/cancel) | Side effects/I/O have finished |
| `future.isCancelled() == true` | The future was cancelled | Upstream/remote tasks were cancelled |
| `future.isCompletedExceptionally() == true` | Future failed or was cancelled | The cause is necessarily cancellation |
| `future.join()` throws `CancellationException` | This future's result was cancelled | Any thread received an interrupt |
| `Future.cancel(true)` on a standard task | May request interrupting the worker if supported by implementation | The task stopped immediately |

A **proper cancellation flow** normally includes: publishing cancelled state to callers, requesting task termination via a mechanism the task understands, releasing resources, and reconciling actual state. **Cancelling a future is not a rollback.**

## 2. Roles of `Future`, `FutureTask`, and `CompletableFuture`

`Future<V>` is the interface for asynchronous results, predating Java 8. `cancel(boolean mayInterruptIfRunning)` **attempts** to cancel a task per the implementation's contract.

`FutureTask<V>` is an implementation directly tied to the `Callable`/`Runnable` it wraps. Typical futures returned by `ExecutorService.submit(...)` normally support requesting **interruption of a running task** when `cancel(true)` is called.

`CompletableFuture<T>`, introduced in Java 8, implements both `Future<T>` and `CompletionStage<T>`. However, it **does not directly control the computation that completes it** the way `FutureTask` does, because a `CompletableFuture` can be completed by `complete`, another callback, an aggregate stage, an external event, or `supplyAsync`.

| Component | Purpose | `cancel(true)` in essence |
| --- | --- | --- |
| `Future` | Interface for tracking results and requesting cancellation | Implementation-dependent; may request interrupt |
| `FutureTask` | Represents and controls a specific `Callable`/`Runnable` | May interrupt the executing worker while running |
| Standard `CompletableFuture` | Composable stage and result state | **Exceptional completion with `CancellationException`; does not use `mayInterruptIfRunning` to control tasks** |
| `CompletionStage` | Interface declaring dependent processing steps | No `cancel` method on the interface; needs proper permission/handle to cancel |
| `ExecutorService` | Manages where tasks are submitted and executor lifecycle | `submit` returns `Future`; `shutdownNow` attempts to stop tasks without guarantees |
| I/O library returning specialized `CompletableFuture` | May attach request-specific cancellation hooks | **Depends on library contract**, does not apply automatically to every `CompletableFuture` |

Key theoretical point: **the `Future` interface does not guarantee every implementation has the same thread-control capabilities**. Read the contract of the **concrete object** before relying on interruption.

## 3. What Does `CompletableFuture.cancel(boolean)` Do?

Java 8+ documentation for `CompletableFuture` specifies: if not already completed, calling `cancel(mayInterruptIfRunning)` completes the future **exceptionally** with `CancellationException`. Per the API:

- `mayInterruptIfRunning` **has no effect** in the standard `CompletableFuture` implementation; interrupts are not used to control processing.
- In terms of result state, `cancel` is equivalent to `completeExceptionally(new CancellationException())`.
- `isCancelled()` becomes true; `isDone()` is true; `isCompletedExceptionally()` is true.
- A future that already succeeded **does not become cancelled** just because `cancel` is called late.
- **Incomplete** dependent `CompletableFuture` stages typically complete exceptionally with `CompletionException` wrapping `CancellationException`.
- Calling `complete(value)` **after cancellation wins** cannot replace the locked-in result and returns false.
- Multiple threads may call `complete`, `completeExceptionally`, and `cancel` concurrently; only the first state wins on an incomplete future (aside from special state-forcing APIs like `obtrudeValue` not used in normal flows).

```java
CompletableFuture<Integer> f = new CompletableFuture<>();
boolean cancelled = f.cancel(true);

System.out.println(cancelled);                  // true
System.out.println(f.isDone());                 // true
System.out.println(f.isCancelled());            // true
System.out.println(f.isCompletedExceptionally()); // true
System.out.println(f.complete(42));            // false
```

This is an **in-method illustrative snippet** with no underlying worker. It demonstrates future state, **not any thread receiving an interrupt**.

### `cancel(true)` vs. `cancel(false)` on CompletableFuture

For standard `CompletableFuture`, **the two boolean values do not differ in ability to interrupt computation**. The parameter exists because the class implements `Future`; the Javadoc explicitly states the value has no effect in this implementation.

**Do not interpret calling `cancel(true)` as automatically cancelling an HTTP/DB request if you merely obtained a `CompletableFuture` from `supplyAsync`.** If an API provider defines a special cancellation contract (such as the default `HttpClient`), evaluate that case specifically: see the I/O section below.

## 4. States and Exceptions to Distinguish

`CompletableFuture` typically presents these observable states:

| State | `isDone()` | `isCancelled()` | `isCompletedExceptionally()` | `join()` |
| --- | --- | --- | --- | --- |
| Incomplete | false | false | false | Waits |
| Completed normally | true | false | false | Returns value |
| Completed with normal exception | true | false | true | Typically throws `CompletionException` |
| Directly cancelled | true | true | true | Throws `CancellationException` |
| Dependent stage failed due to cancelled parent | true | **usually false** | true | `CompletionException` with cause `CancellationException` |

The last row describes a typical `thenApply` chain: the dependent stage **completed exceptionally by propagation**, not necessarily by direct `cancel`. Cause wrapping depth can vary with error-handling stages or custom implementations; do not guess exception classes across layers without verifying.

**`get()` and `join()` differ:**
- `get()` declares checked `InterruptedException`/`ExecutionException`, and can throw `CancellationException` if cancelled.
- `join()` does not force callers to handle checked exceptions; on stage failure it typically throws `CompletionException`, whereas direct cancellation can throw `CancellationException`.
- `get(timeout, unit)` limits **caller wait time**, without issuing task cancellation.
- `CancellationException` does not mean the application stopped all side effects.

In error handling, preserve the distinction between "user intentionally cancelled" and "task failed due to bug/network" when the domain cares, instead of catching generic `RuntimeException` and treating everything as a timeout.

## 5. What Does Cancelling a Source Future Do to Dependent Stages?

A pipeline:

```java
CompletableFuture<Integer> source =
        new CompletableFuture<>();

CompletableFuture<Integer> mapped =
        source.thenApply(v -> v * 2);

CompletableFuture<String> recovered =
        source.handle((value, error) ->
                error == null ? "success" : "fallback");
```

An in-method illustrative snippet, with no executor/worker yet. If `source.cancel(true)` wins before `source` completes:
- `source` transitions to cancelled state.
- `mapped` does not run the "`v * 2`" lambda because `source` did not succeed; `mapped` typically completes exceptionally with `CompletionException` wrapping `CancellationException`.
- `recovered` runs `handle` because `handle` accepts both result and error; it may **convert cancellation into a fallback** depending on logic.
- `mapped.isCancelled()` is **not necessarily true**, because it only received a dependent failure rather than direct cancellation.
- No interrupt call is made solely because of that propagation.

### State Propagation ≠ Interruption Propagation

The word "propagation" is easily misunderstood. The Javadoc states incomplete dependent futures receive **exceptional completion**. It **does not say** all running background tasks in the pipeline are stopped, nor that I/O APIs automatically receive a matching `cancel`.

If a pipeline stage has already started running, upstream completing exceptionally **does not undo work already done**, reverse database writes, or guarantee cancelling out-of-process requests.

## 6. Java Program: Cancelling Parent, Child State, and `handle`

Create `CancellationGraphDemo.java`:

```java
import java.util.concurrent.*;

public class CancellationGraphDemo {
    public static void main(String[] args) throws Exception {
        CompletableFuture<Integer> root =
                new CompletableFuture<>();

        CompletableFuture<Integer> mapped =
                root.thenApply(v -> v * 2);

        CompletableFuture<String> recovered =
                root.handle((v, e) ->
                        e == null ? "value-" + v : "fallback");

        boolean cancelled = root.cancel(true);

        System.out.println("cancel returned = " + cancelled);
        System.out.println(
                "root cancelled = " + root.isCancelled());
        System.out.println("root done = " + root.isDone());
        System.out.println(
                "root exceptional = " +
                        root.isCompletedExceptionally());

        System.out.println(
                "mapped cancelled = " + mapped.isCancelled());
        System.out.println(
                "mapped exceptional = " +
                        mapped.isCompletedExceptionally());

        try {
            root.join();
        } catch (CancellationException ex) {
            System.out.println(
                    "root join = CancellationException");
        }

        try {
            mapped.join();
        } catch (CompletionException ex) {
            System.out.println(
                    "mapped join cause = " +
                            ex.getCause().getClass().getSimpleName());
        }

        try {
            root.get();
        } catch (CancellationException ex) {
            System.out.println(
                    "root get = CancellationException");
        }

        System.out.println(
                "handle recovery = " + recovered.join());
        System.out.println(
                "late completion accepted = " + root.complete(42));

        CompletableFuture<Integer> completed =
                CompletableFuture.completedFuture(9);

        System.out.println(
                "cancel completed = " + completed.cancel(true));
        System.out.println(
                "completed value = " + completed.join());
    }
}
```

Run on JDK 17+:

```bash
javac -encoding UTF-8 CancellationGraphDemo.java
java CancellationGraphDemo
```

Verified output:

```text
cancel returned = true
root cancelled = true
root done = true
root exceptional = true
mapped cancelled = false
mapped exceptional = true
root join = CancellationException
mapped join cause = CancellationException
root get = CancellationException
handle recovery = fallback
late completion accepted = false
cancel completed = false
completed value = 9
```

This program is deterministic because `root` is completed **only after dependents are registered**. `mapped.isCancelled() == false` does not mean that stage succeeded: it **completed exceptionally**, as the next line shows.

`handle recovery = fallback` also serves as a reminder that **catching cancellation and returning a fallback is a business choice**, not always appropriate. If a user cancels an order, silently turning its status into "processed by default" can violate intent.

## 7. Does Cancelling a Child Stage Automatically Cancel the Parent?

**There is no default backward propagation rule in plain `CompletableFuture` graphs.** If you write:

```java
CompletableFuture<Integer> parent =
        new CompletableFuture<>();
CompletableFuture<Integer> child =
        parent.thenApply(x -> x + 1);
```

and then call `child.cancel(true)`, that resolves only **child's result**. `parent` may keep waiting on I/O, holding connections, or computing; other dependents of `parent` do not automatically switch to cancelled just because one child was cancelled.

A design reason: **a parent can have multiple consumers**. Cancelling one branch cannot blindly cancel a shared source that other branches still need.

Diagram:

```text
             ┌── child A  ← cancel(A)
source ──────┤
             └── child B  ← still needs source

cancel(child A)
  ≠ cancel(source)
  ≠ cancel(child B)
  ≠ interrupt(source worker)
```

If an application wants "stop shared computation when all consumers cancel", it must **design explicit ownership, reference counting, or cancellation tokens**. `CompletableFuture` does not solve that merely by having a `cancel` method.

## 8. `thenCompose`: Cancelling the Outer Future Does Not Mean Cancelling the Inner Future

`thenCompose` flattens an inner future:

```java
CompletableFuture<Integer> inner =
        new CompletableFuture<>();

CompletableFuture<Integer> outer =
        CompletableFuture.completedFuture(1)
                .thenCompose(v -> inner);
```

`outer` represents `inner`'s result in the pipeline. However, calling `outer.cancel(true)` **is not a contract that automatically calls `inner.cancel(true)`**.

Similarly, cancelling one pipeline stage does not walk backward to every upstream source by default. If inner I/O has its own cancel handle, the application must retain that handle and invoke it intentionally at the right ownership boundary.

Some libraries return `CompletableFuture` subclasses with special cancellation overrides/hooks; **do not generalize those library behaviors into rules of standard `CompletableFuture`**.

## 9. Java Program: Cancelling Child, Sibling, and Composed Result

Create `ChildCancellationDemo.java`:

```java
import java.util.concurrent.*;

public class ChildCancellationDemo {
    public static void main(String[] args) {
        CompletableFuture<Integer> parent =
                new CompletableFuture<>();

        CompletableFuture<Integer> first =
                parent.thenApply(v -> v + 1);

        CompletableFuture<Integer> second =
                parent.thenApply(v -> v * 10);

        System.out.println(
                "child cancelled = " + first.cancel(true));
        System.out.println(
                "parent done after child cancel = " +
                        parent.isDone());

        System.out.println(
                "parent complete = " + parent.complete(3));
        System.out.println(
                "sibling value = " + second.join());
        System.out.println(
                "cancelled child still cancelled = " +
                        first.isCancelled());

        CompletableFuture<Integer> upstream =
                CompletableFuture.completedFuture(7);
        CompletableFuture<Integer> inner =
                new CompletableFuture<>();

        CompletableFuture<Integer> composed =
                upstream.thenCompose(v -> inner);

        System.out.println(
                "composed cancelled = " + composed.cancel(true));
        System.out.println(
                "inner done after composed cancel = " +
                        inner.isDone());
        System.out.println(
                "inner complete = " + inner.complete(70));
        System.out.println(
                "composed remains cancelled = " +
                        composed.isCancelled());
    }
}
```

```bash
javac -encoding UTF-8 ChildCancellationDemo.java
java ChildCancellationDemo
```

```text
child cancelled = true
parent done after child cancel = false
parent complete = true
sibling value = 30
cancelled child still cancelled = true
composed cancelled = true
inner done after composed cancel = false
inner complete = true
composed remains cancelled = true
```

The output proves **two asymmetric propagation directions**: cancelling a child does not cancel parent or sibling; cancelling a stage flattened via `thenCompose` does not auto-cancel `inner`. This matters if `inner` holds a long network request: **cancelling the loading screen** does not mean the real request stopped.

## 10. `supplyAsync(...)` Does Not Turn `CompletableFuture` Into `FutureTask`

Example:

```java
ExecutorService worker =
        Executors.newSingleThreadExecutor();

CompletableFuture<String> cf =
        CompletableFuture.supplyAsync(
                () -> blockingCall(), worker);
```

This is an illustrative snippet with an application-defined `blockingCall()` and owned `worker`. `supplyAsync` submits the Supplier to the Executor and returns a future, yet **the returned future is not a direct `FutureTask` handle from `ExecutorService.submit`**.

If you call `cf.cancel(true)`:
- `cf` immediately transitions to cancelled state.
- An already-running Supplier can **continue executing**.
- `cancel(true)` on plain `CompletableFuture` **is not designed to call `Thread.interrupt()`** on that worker.
- If the Supplier later finishes computing a result, it **cannot overwrite** `CompletableFuture`'s cancelled state.
- Side effects of the Supplier (file writes, DB writes, HTTP requests, sent messages) **are not automatically rolled back**.

In some cases where a task has not started yet and the future is already completed/cancelled, the implementation may skip running the task body; however, **do not treat that optimization as a guarantee that the underlying task never starts or stops in every race**. Safe designs require the task's own cancellation mechanism.

## 11. Java Program: Cancelling CompletableFuture While the Worker Keeps Waiting

Create `CancelDoesNotInterruptDemo.java`:

```java
import java.util.concurrent.*;
import java.util.concurrent.atomic.AtomicBoolean;

public class CancelDoesNotInterruptDemo {
    public static void main(String[] args) throws Exception {
        ExecutorService worker =
                Executors.newSingleThreadExecutor();

        CountDownLatch started = new CountDownLatch(1);
        CountDownLatch release = new CountDownLatch(1);
        CountDownLatch finished = new CountDownLatch(1);
        AtomicBoolean interrupted = new AtomicBoolean(false);

        try {
            CompletableFuture<String> cf =
                    CompletableFuture.supplyAsync(() -> {
                        started.countDown();
                        try {
                            release.await();
                            return "finished";
                        } catch (InterruptedException ex) {
                            interrupted.set(true);
                            Thread.currentThread().interrupt();
                            return "interrupted";
                        } finally {
                            finished.countDown();
                        }
                    }, worker);

            if (!started.await(2, TimeUnit.SECONDS)) {
                throw new AssertionError(
                        "worker not started");
            }

            System.out.println(
                    "cf cancel true = " + cf.cancel(true));
            System.out.println(
                    "cf isCancelled = " + cf.isCancelled());
            System.out.println(
                    "worker finished before release = " +
                            (finished.getCount() == 0));

            release.countDown();

            if (!finished.await(2, TimeUnit.SECONDS)) {
                throw new AssertionError(
                        "worker not finished");
            }

            System.out.println(
                    "worker observed interrupt = " +
                            interrupted.get());

            try {
                cf.join();
            } catch (CancellationException ex) {
                System.out.println(
                        "cf join = CancellationException");
            }
        } finally {
            release.countDown();
            worker.shutdownNow();
        }
    }
}
```

```bash
javac -encoding UTF-8 CancelDoesNotInterruptDemo.java
java CancelDoesNotInterruptDemo
```

```text
cf cancel true = true
cf isCancelled = true
worker finished before release = false
worker observed interrupt = false
cf join = CancellationException
```

The program uses `CountDownLatch` to be certain the Supplier **has started** before calling `cancel`. Thus output does not depend on early/late task scheduling. `cancel(true)` cancels the future's result, yet the worker stays at `release.await()` until `main` explicitly releases the latch; it **never sees an interrupt from `cf.cancel`**.

`finally` releasing the latch and calling `shutdownNow` is only cleanup in case the test fails. The `shutdownNow` at the end is **separate** from `cf.cancel(true)`; do not cite it as evidence that `CompletableFuture` supports interruption.

## 12. `Future` from `ExecutorService.submit` Can Request Interruption

In contrast to `CompletableFuture.supplyAsync`, when using:

```java
Future<String> task =
        executor.submit(() -> doBlockingWork());
```

the standard `Future` returned by `ExecutorService.submit` holds a handle managing the submitted `Runnable`/`Callable` (typically a `FutureTask` or equivalent).

Per the `Future.cancel(boolean)` contract:
- If not yet started, successful cancellation may **prevent the task from running**.
- If already started, `cancel(true)` **attempts to interrupt** the thread running the task when the implementation knows that thread.
- `cancel(false)` requests cancelling **the result/continuation** without **requesting interruption of the running thread**; an already-started task may keep running.
- Races can occur between task completion and cancellation.
- Even when an interrupt is delivered successfully, **there is no guarantee the task stops immediately**: code may ignore interrupted status, be blocked in a non-interruptible API, or be inside special native/blocking code.

`Future.cancel(true)` is **not** `Thread.stop()` and does not perform rollbacks. It is a cooperative request with interruption-aware code and blocking APIs.

Note that once a task is cancelled, `Future.get()` throws `CancellationException` instead of returning the `Callable`'s value even while the worker is still finishing or cleaning up.

## 13. Java Program: `submit`, `cancel(true)`, and Observable Interruption

Create `SubmittedFutureInterruptDemo.java`:

```java
import java.util.concurrent.*;
import java.util.concurrent.atomic.AtomicBoolean;

public class SubmittedFutureInterruptDemo {
    public static void main(String[] args) throws Exception {
        ExecutorService ex =
                Executors.newSingleThreadExecutor();

        CountDownLatch started = new CountDownLatch(1);
        CountDownLatch observed = new CountDownLatch(1);
        AtomicBoolean sawInterrupt = new AtomicBoolean();

        try {
            Future<String> f = ex.submit(() -> {
                started.countDown();
                try {
                    new CountDownLatch(1).await();
                    return "unreachable";
                } catch (InterruptedException e) {
                    sawInterrupt.set(true);
                    observed.countDown();
                    Thread.currentThread().interrupt();
                    return "stopped";
                }
            });

            if (!started.await(2, TimeUnit.SECONDS)) {
                throw new AssertionError("not started");
            }

            System.out.println(
                    "submit cancel true = " + f.cancel(true));

            if (!observed.await(2, TimeUnit.SECONDS)) {
                throw new AssertionError(
                        "interrupt not observed");
            }

            System.out.println(
                    "submitted task saw interrupt = " +
                            sawInterrupt.get());
            System.out.println(
                    "submit cancelled = " + f.isCancelled());

            try {
                f.get();
            } catch (CancellationException e) {
                System.out.println(
                        "submit get = CancellationException");
            }
        } finally {
            ex.shutdownNow();
        }
    }
}
```

```bash
javac -encoding UTF-8 SubmittedFutureInterruptDemo.java
java SubmittedFutureInterruptDemo
```

```text
submit cancel true = true
submitted task saw interrupt = true
submit cancelled = true
submit get = CancellationException
```

This example **deliberately uses an interrupt-aware blocking operation** (`CountDownLatch.await()`) to illustrate `cancel(true)` on a `Future` returned by `submit`. Once `main` confirms the task started, `cancel(true)` requests interruption; the worker catches `InterruptedException` and signals the `observed` latch.

For an arbitrary `Callable` such as a CPU loop that never checks interrupts, or I/O without clear interruption support, **you cannot cite this stdout as a promise that every task stops on cancel**.

## 14. Interruption Is a Cooperative Signal, Not Forced Termination

`Thread.interrupt()` is primarily a mechanism to **set the interrupted flag** and cause certain blocking operations to respond with `InterruptedException`. Examples:
- `Thread.sleep(...)`.
- `Object.wait(...)`.
- `CountDownLatch.await(...)`.
- `BlockingQueue.put/take(...)`.
- Many `java.util.concurrent` lock/wait operations.

CPU-bound loops must **actively check**:

```java
while (!Thread.currentThread().isInterrupted()) {
    doSmallUnitOfWork();
}
```

This is an illustrative snippet with an application-supplied `doSmallUnitOfWork()`; **do not run an unconditional loop** on `main`. Design checkpoints, cleanup, and valid status/cancellation return handling.

Two easily confused APIs:
- `Thread.currentThread().isInterrupted()` checks the status **without clearing the flag**.
- `Thread.interrupted()` (static) reads and **clears** the current thread's flag.

When catching `InterruptedException` in a method that cannot declare throwing it further, usually restore the status:

```java
try {
    queue.take();
} catch (InterruptedException ex) {
    Thread.currentThread().interrupt();
    // Exit/cancel or return appropriate status.
}
```

This is an in-method snippet with `queue` supplied. **Do not just restore the flag and keep looping endlessly**; the thread must still exit or follow an explicit policy. When possible, letting the exception propagate upward to a boundary that knows how to handle it is also good practice.

Never arbitrarily call `interrupt` on threads belonging to a shared thread pool you do not own: the interrupt flag/cleanup can disrupt other work or worker lifecycle depending on the implementation.

## 15. Cooperative Cancellation: A Token Independent of Future State

A clean mechanism for long tasks is a **cancellation token**:

- `AtomicBoolean cancelled` or a thread-safe primitive recording cancellation intent.
- The worker checks the token at sensible checkpoints between steps.
- If the worker is waiting on an interrupt-supporting blocking API, a task handle can send an interrupt to wake it up.
- For I/O/remote tasks, use the provider's cancellation API, timeouts, or close resources per contract.
- The worker proactively cleans up resources in `finally` and exits.

A token **does not stop a task by itself**: if the worker never reads the token, toggling `AtomicBoolean` does nothing. Tokens enable **cooperative** cancellation, while not replacing interrupts during long blocking waits.

When sharing a token across multiple workers, mind ownership: cancelling one branch must not flip a token for a source **shared with other consumers**, unless the entire group agrees to stop.

`AtomicBoolean` lets multiple threads observe the flag safely. A plain `boolean` without proper synchronization may lack visibility under the Java Memory Model.

## 16. Java Program: Cancellation Token at a Deterministic Checkpoint

Create `CooperativeTokenDemo.java`:

```java
import java.util.concurrent.*;
import java.util.concurrent.atomic.AtomicBoolean;

public class CooperativeTokenDemo {
    static final class Token {
        final AtomicBoolean stopped =
                new AtomicBoolean();

        void cancel() {
            stopped.set(true);
        }

        boolean isCancelled() {
            return stopped.get();
        }
    }

    public static void main(String[] args) throws Exception {
        ExecutorService ex =
                Executors.newSingleThreadExecutor();
        Token token = new Token();

        CountDownLatch started = new CountDownLatch(1);
        CountDownLatch check = new CountDownLatch(1);

        try {
            Future<String> task = ex.submit(() -> {
                started.countDown();

                if (!check.await(2, TimeUnit.SECONDS)) {
                    throw new AssertionError(
                            "release timed out");
                }

                if (token.isCancelled()) {
                    return "stopped cooperatively";
                }
                return "work completed";
            });

            if (!started.await(2, TimeUnit.SECONDS)) {
                throw new AssertionError(
                        "worker not started");
            }

            token.cancel();
            check.countDown();

            System.out.println(
                    "token cancelled = " +
                            token.isCancelled());
            System.out.println(
                    "worker result = " +
                            task.get(2, TimeUnit.SECONDS));
        } finally {
            check.countDown();
            ex.shutdownNow();
        }
    }
}
```

```bash
javac -encoding UTF-8 CooperativeTokenDemo.java
java CooperativeTokenDemo
```

```text
token cancelled = true
worker result = stopped cooperatively
```

Here **`task.cancel(...)` is not called**. The worker receives the signal via the token and returns a result string meaning "stopped cooperatively". Hence `Future.get()` **returns normally**, unlike a genuinely cancelled `FutureTask` (where `get()` throws `CancellationException`).

Lesson: **the stop signal to a task, the future's state, and how the API reports results are separate decisions**. In production, you might standardize on `CancellationException` or a result enum rather than a descriptive string, as long as it is consistent and tested.

## 17. `allOf` and `anyOf` Do Not Automatically Stop Sources

Two `CompletableFuture` combinators:

`CompletableFuture.allOf(a, b)`:
- Returns a `CompletableFuture<Void>` that completes once **all** sources complete.
- If a source fails, the aggregate completes exceptionally per the API contract.
- Cancelling the **aggregate** does not automatically call `cancel` on `a` and `b` in standard `CompletableFuture`.
- If you want **fail-fast and cancelling the rest**, design a dedicated mechanism; `allOf` is not an auto-cancelling task scope.

`CompletableFuture.anyOf(a, b)`:
- Completes when **one** source completes, with that source's result/error.
- **Does not automatically stop the losing task** once a winner finishes.
- Cancelling the aggregate does not mean sending interrupts to all sources either.

Specifically, **"race for the first result" and "race then cancel losers" are two distinct requirements**. If a losing task has side effects, evaluate whether cancelling it is even safe, and remember calling cancel never guarantees side effects have not already happened.

With futures from multiple libraries, you can only enforce a cancellation policy when you own or know the cancellation handle of each source.

## 18. Java Program: Cancelling Aggregate While Letting Sources Continue

Create `AggregateCancellationDemo.java`:

```java
import java.util.concurrent.*;

public class AggregateCancellationDemo {
    public static void main(String[] args) {
        CompletableFuture<Integer> a =
                new CompletableFuture<>();
        CompletableFuture<Integer> b =
                new CompletableFuture<>();
        CompletableFuture<Void> all =
                CompletableFuture.allOf(a, b);

        System.out.println(
                "all cancelled = " + all.cancel(true));
        System.out.println(
                "a cancelled = " + a.isCancelled());
        System.out.println(
                "b cancelled = " + b.isCancelled());

        System.out.println(
                "a complete = " + a.complete(2));
        System.out.println(
                "b complete = " + b.complete(3));
        System.out.println(
                "all still cancelled = " + all.isCancelled());

        CompletableFuture<Integer> left =
                new CompletableFuture<>();
        CompletableFuture<Integer> right =
                new CompletableFuture<>();
        CompletableFuture<Object> any =
                CompletableFuture.anyOf(left, right);

        left.complete(7);

        System.out.println(
                "any value = " + any.join());
        System.out.println(
                "loser still incomplete = " + !right.isDone());
        System.out.println(
                "loser complete = " + right.complete(9));
    }
}
```

```bash
javac -encoding UTF-8 AggregateCancellationDemo.java
java AggregateCancellationDemo
```

```text
all cancelled = true
a cancelled = false
b cancelled = false
a complete = true
b complete = true
all still cancelled = true
any value = 7
loser still incomplete = true
loser complete = true
```

The pattern uses incomplete `CompletableFuture`s to control ordering precisely without thread scheduling dependencies. `all.cancel(true)` **does not cancel `a` or `b`**. Once `any` has `left`'s result, `right` stays pending and can complete afterward.

If these were two real HTTP requests, **the losing task could still be consuming network/server resources** even after the aggregate got its result. When losers must be cancelled, retain each request handle and cancel individually.

## 19. Timeout Has at Least Three Different Meanings

In Java, "timeout" does not always cancel the task.

| API | What happens on expiration | Auto-stops underlying work? |
| --- | --- | --- |
| `future.get(timeout, unit)` | Caller stops **waiting** and gets `TimeoutException` | **No** |
| `cf.orTimeout(timeout, unit)` (Java 9+) | **`cf` itself** completes exceptionally with `TimeoutException` if incomplete | **Not by default** |
| `cf.completeOnTimeout(value, timeout, unit)` (Java 9+) | **`cf` itself** completes normally with fallback | **Not by default** |
| HTTP client/driver timeout | Library-dependent: may request stopping I/O / closing stream | Read the specific contract |
| `Future.cancel(true)` | Requests task cancellation, may interrupt | Best effort, **not guaranteed** |
| End-to-end business deadline | Expiration rule for the entire request/transaction | Must be enforced at every appropriate layer |

Both `orTimeout` and `completeOnTimeout` **return the receiver `CompletableFuture` itself**, without creating an independent timeout future like `thenApply` does. Thus they can affect **every consumer** observing the same shared source future.

Example:

```java
CompletableFuture<String> shared = fetchAsync();

// This is the same future. Timeout can affect every consumer.
CompletableFuture<String> timed =
        shared.orTimeout(500, TimeUnit.MILLISECONDS);
```

In-method snippet with `fetchAsync()` and `import java.util.concurrent.*`. If `shared` is used by multiple consumers, one consumer calling `orTimeout` on the shared future can cause other consumers to see `TimeoutException`. If per-view timeouts are needed, design independent wrapper stages and clear policies instead of mutating the shared source.

**Timeout results, cancellation, and resource cleanup must work together**: after a caller receives `TimeoutException`, underlying HTTP/DB requests can still keep running unless an appropriate cancellation mechanism exists.

## 20. Java Program: `orTimeout` Does Not Interrupt a Running Supplier

Create `TimeoutNoStopDemo.java`:

```java
import java.util.concurrent.*;
import java.util.concurrent.atomic.AtomicBoolean;

public class TimeoutNoStopDemo {
    public static void main(String[] args) throws Exception {
        ExecutorService ex =
                Executors.newSingleThreadExecutor();

        CountDownLatch started = new CountDownLatch(1);
        CountDownLatch release = new CountDownLatch(1);
        CountDownLatch finished = new CountDownLatch(1);
        AtomicBoolean interrupted = new AtomicBoolean();

        try {
            CompletableFuture<Integer> cf =
                    CompletableFuture.supplyAsync(() -> {
                        started.countDown();
                        try {
                            release.await();
                            return 42;
                        } catch (InterruptedException e) {
                            interrupted.set(true);
                            Thread.currentThread().interrupt();
                            return -1;
                        } finally {
                            finished.countDown();
                        }
                    }, ex);

            if (!started.await(2, TimeUnit.SECONDS)) {
                throw new AssertionError(
                        "worker not started");
            }

            CompletableFuture<Integer> returned =
                    cf.orTimeout(0, TimeUnit.MILLISECONDS);

            System.out.println(
                    "orTimeout same object = " +
                            (cf == returned));

            try {
                cf.join();
            } catch (CompletionException e) {
                System.out.println(
                        "timeout cause = " +
                                e.getCause()
                                        .getClass().getSimpleName());
            }

            System.out.println(
                    "worker finished before release = " +
                            (finished.getCount() == 0));

            release.countDown();

            if (!finished.await(2, TimeUnit.SECONDS)) {
                throw new AssertionError(
                        "worker not finished");
            }

            System.out.println(
                    "worker saw interrupt = " +
                            interrupted.get());
            System.out.println(
                    "future exceptional after worker finish = " +
                            cf.isCompletedExceptionally());
        } finally {
            release.countDown();
            ex.shutdownNow();
        }
    }
}
```

```bash
javac -encoding UTF-8 TimeoutNoStopDemo.java
java TimeoutNoStopDemo
```

```text
orTimeout same object = true
timeout cause = TimeoutException
worker finished before release = false
worker saw interrupt = false
future exceptional after worker finish = true
```

The program uses a **0-millisecond** timeout to explicitly trigger state transition immediately after the worker starts. It does not depend on sleep timing or scheduler load. `cf.orTimeout(...)` yields `TimeoutException`, while the worker stays **waiting on the latch** until we call `release.countDown()`.

This clearly shows that **timing out future state does not automatically stop computation**. When the worker finishes and returns 42, `cf`'s exceptional state was already locked in, so 42 cannot overwrite it.

`completeOnTimeout(fallback, ...)` differs in its **published result** (success fallback) yet likewise does not automatically stop the underlying Supplier.

## 21. When Using `get(timeout)`, `join()`, and Handling Interruption

`Future.get(timeout, unit)` fits when a caller must block for at most a bounded duration. On expiration:
- It throws `TimeoutException`.
- The future may remain pending, and underlying work may continue running.
- To request cancelling the task, the caller must **explicitly call `cancel`** (on a supporting implementation) or send a separate cancellation token/provider request.

`CompletableFuture.join()` has no timeout overload in Java 8; `get(timeout, unit)` is commonly used when bounding caller wait time. Newer JDKs have `orTimeout`, which as shown mutates **future state**, unlike a simple `get(timeout)`.

**Interrupting the waiting caller does not mean interrupting the worker**:
- `Future.get()`/`get(timeout)` can throw `InterruptedException` if the **waiting thread** is interrupted.
- The waiting thread being interrupted does not automatically tell a worker elsewhere to cancel.
- If the application decides to cancel when the caller is interrupted, call cancel on the right handle, preserve interrupt status per policy, and clean up necessary resources.
- `join()` uses unchecked exceptions and does not declare `InterruptedException`; do not confuse it with `get()`'s interruptible waiting contract.

Never call `get`/`join` inside a task on a **single-thread executor** when the awaited result can only run on that same executor: that creates a **thread-starvation deadlock**. Use non-blocking stage composition (`thenCompose`, `thenCombine`) where appropriate.

## 22. I/O Is Where You Must Read the Provider's Contract

A `CompletableFuture` may represent:
- A custom Supplier running on an executor.
- A callback triggered when an RPC finishes.
- A Future bridged from another library.
- An HTTP exchange where the provider retains a cancel handle.
- A blocking JDBC query on a separate thread.

**There is no universal cancel button guaranteed to stop all of these.**

A notable officially documented case: `java.net.http.HttpClient.sendAsync(...)` in the **default HttpClient implementation** can return a cancellable future; the Javadoc states calling `cancel(true)` on that cancellable future **attempts to cancel the HTTP exchange** and release resources. However:
- There is no guarantee the request was not already sent or processed by the server.
- Cancellation may be processed asynchronously.
- HTTP/1.1 may close the connection abruptly; HTTP/2 may reset the stream.
- This is a **special mechanism of the `HttpClient` implementation**, not a general contract that `CompletableFuture.supplyAsync(...).cancel(true)` interrupts arbitrary Suppliers.

For blocking JDBC, inspect `Statement.cancel()`, query timeouts, connection timeouts, and driver responsiveness; do not infer from `CompletableFuture` cancellation that the DB stopped the query. For message/file APIs, look for library-provided cancellation or close handles. Some providers do not support cancelling in-flight requests at all.

**Do not use `Thread.stop()` to force termination**, because it can corrupt invariants/synchronization state and is unsuitable for modern design. Use cooperative interruption, provider cancellation, and explicit resource management.

## 23. Cancellation Does Not Roll Back Side Effects

Suppose a task performs:
1. Write a row to the database.
2. Send an email.
3. Compute a result.
4. Complete the future.

If the caller cancels between steps 2 and 3:
- The future may report cancelled.
- The DB row and email **may already exist**.
- Naive retries can cause duplicate side effects.
- You cannot check `isCancelled()` alone and conclude "the transaction never happened".

Techniques required in relevant domains:
- **Idempotency keys** for retryable operations.
- Clear DB transaction boundaries, recognizing that a local transaction does not roll back an already-executed HTTP call.
- **Compensating actions** when the business allows reversing committed operations.
- Explicit states such as **cancel requested**, **cancelling**, **stopped**, **completed**, and **unknown/compensation needed** when tracking long jobs.
- Establishing operation ownership before issuing shared cancellations.
- Deadlines and token checks at safe stopping points.

**Cancellation is a request to alter execution flow**, not a guarantee that "no consequences occurred". In payment/ordering systems, distinguishing UI-request cancellation from business-transaction cancellation is critical.

## 24. Designing Cancellation APIs With Clear Ownership

For application-created work, you can wrap handles:

```text
JobHandle<T>
  ├── CompletableFuture<T> result     // Publishes result
  ├── CancellationToken token         // Cooperative stop signal
  ├── Future<?> taskHandle             // If submitted via ExecutorService.submit
  └── close/cancel resourceHandle      // If provider has its own API
```

This is an architectural sketch; not every job must have all four fields.

An application-defined `JobHandle.cancel()` method can:
1. Record `cancelRequested` in a thread-safe manner.
2. Signal the worker via the token.
3. If owning a `FutureTask`, consider `taskHandle.cancel(true)`.
4. If owning a provider request, invoke its cancel/abort/close API per contract.
5. Publish cancelled/failed outcome to consumers when policy dictates.
6. Return request-accepted status, **without claiming the worker has stopped until observed**.

**Do not keep only the `CompletableFuture` and discard all underlying handles** if active cancellation is a feature requirement. Conversely, do not cancel a shared source just because one caller no longer wants the result.

Coordinating tasks must know who owns the root cancellation token. If multiple branches can cancel independently, design "consumer ownership" or reference counting so one consumer cannot abort work needed by others.

## 25. Races: Completion and Cancellation Competing

`CompletableFuture` allows multiple threads to race to complete it:

```java
boolean a = cf.complete(value);
boolean b = cf.cancel(true);
```

Illustrative snippet with `cf` and `value` defined. **One of the operations** wins if they race while the future is incomplete. Never rely on code order across two threads to guess which will win on every run.

- `complete(value)` returns true if that call transitioned the future from incomplete to normally completed.
- `cancel` transitions the future to cancelled state when possible; `cancel`'s return value specifically means "the future is now cancelled", not mechanically identical to `complete`'s return value.
- `completeExceptionally(ex)` can win the race as another failure outcome.
- A caller may find `cancel` was too late because the task already finished normally.
- Even when cancel wins the result state, worker side effects may continue.

To prevent races from corrupting business data, **check cancellation at commit boundaries**, keep transactions/idempotency intact, and never treat one boolean return value as proof of the entire system's state.

`obtrudeValue`/`obtrudeException` (special `CompletableFuture` APIs) can forcibly overwrite observed values after completion for recovery cases, yet should not be used to "revive" cancelled tasks: dependent stages may already have observed the old state, creating inconsistency.

## 26. Cancelling Mid-Pipeline: Why Cancel Propagation and Failure Propagation Must Be Separated

Consider a pipeline:

```text
source supplyAsync ── thenApply ── thenCompose(inner IO)
       │                  │               │
       │                  └── metrics      └── request provider
       └── shared by other consumers
```

When cancelling:
- **Final stage:** usually only the final future changes state; source and inner tasks do not automatically receive cancel commands.
- **Source:** incomplete dependents can receive exceptional completion; underlying source Supplier may keep running.
- **Inner I/O:** if the provider has a cancel handle, invoke it under that request's ownership rather than assuming outer cancellation propagates there.
- **A metrics branch:** cancelling that branch should only drop metrics if policy permits, not blindly cancel the entire source.

**Error propagation in a completion graph is not equivalent to a cancellation-scoping tree.** Java 8 `CompletableFuture` focuses on result dependencies; it does not enforce ownership/cancellation scopes like "cancelling a parent stops every child and resource".

If business logic requires a scope where all child tasks must stop when the scope ends, use an appropriate lifecycle framework/rules and test it, rather than relying solely on `thenCompose`/`allOf`.

## 27. Executor Shutdown Is Not a Substitute for Future Cancellation

For `ExecutorService`:
- `shutdown()`: stops accepting new tasks while letting submitted tasks continue; **does not mean immediate stop**.
- `shutdownNow()`: attempts to stop running tasks (typically via interrupt), prevents queued tasks from starting, and returns the queued list; **does not guarantee running tasks have terminated**.
- `awaitTermination(timeout, unit)`: waits until the executor actually terminates or times out.
- `ExecutorService.close()` in modern JDKs has its own lifecycle semantics; do not confuse it with cancelling a single stage.

Never shut down an **injected/shared** executor just because one request/future was cancelled. That breaks other requests and causes `RejectedExecutionException` for dependent stages still needing scheduling.

Conversely, if you **create a pool locally for a job**, the owner must ensure closing and bounded waiting, especially if workers ignore interrupts. Cleanup pattern:

```java
executor.shutdown();
try {
    if (!executor.awaitTermination(
            5, TimeUnit.SECONDS)) {
        executor.shutdownNow();
    }
} catch (InterruptedException e) {
    executor.shutdownNow();
    Thread.currentThread().interrupt();
}
```

This is an in-method snippet assuming the closing component owns `executor`; it is not a recipe for closing shared server pools. After `shutdownNow`, further waiting or monitoring may still be needed if confirmation of termination is required.

## 28. Testing Cancellation Without Lucky `sleep` Timing

Testing cancellation is tricky around **races** and timing. Instead of "sleep 50ms then cancel":
- Use `CountDownLatch started` to confirm the worker **actually started**.
- Use `CountDownLatch release` to hold the worker at a controlled blocking point.
- Use `AtomicBoolean interrupted`/`CountDownLatch finished` to observe interrupts and worker exit.
- Set **finite timeouts** when awaiting latches to avoid hanging test suites forever.
- In `finally`, always release latches and shut down test executors.
- Test **future state** and **worker/resource state** separately.
- Test parent/child/sibling and `thenCompose` inner futures.
- Test that `allOf`/`anyOf` aggregates do not cancel sources/losers by default.
- Test `Future.submit cancel(true)` with an interrupt-aware blocking operation.
- Test `CompletableFuture.supplyAsync cancel(true)` with the same latch-waiting scenario, observing **no interrupt**.
- Test `get(timeout)` vs. `orTimeout`, plus tasks finishing just before deadline.
- Verify cancellation produces no new side effects past a safe stopping point; for network/DB, write integration tests against real providers.
- Verify cleanup and repeated cancellation do not leak or corrupt state.

**Do not assert exact milliseconds from `Thread.sleep`.** The examples in this lesson establish synchronization conditions so stdout is reliable and check results only after state is confirmed.

For queues/schedulers, test capacity/rejection in isolated environments. Do not test by flooding the common pool with thousands of infinitely blocking tasks, which can affect the entire test suite.

## 29. Common Mistakes and Fixes

| Mistake | Problem | Better approach |
| --- | --- | --- |
| Calling `cf.cancel(true)` thinking the worker is guaranteed interrupted | Standard `CompletableFuture` ignores `mayInterruptIfRunning` | Keep dedicated task/provider cancel handles |
| Checking `cf.isDone()` and assuming resources are freed | Future may be cancelled while worker still runs | Track worker completion/cleanup |
| Seeing `dependent.isCancelled() == false` and assuming no error | Dependent may be exceptional due to parent cancellation | Check `isCompletedExceptionally`/cause |
| Cancelling a child without cancelling an owned source when needed | Underlying task keeps running | Ownership and explicit cancellation |
| Cancelling a child and stopping a shared source | Breaks other consumers via wrong propagation | Separate shared vs. owned scopes |
| Cancelling a composed future thinking inner future cancelled | No mandatory backward propagation | Hold the inner handle |
| Calling `allOf.cancel` thinking components were cancelled | Aggregate is just a result stage | Cancel sources explicitly per policy |
| `anyOf` finishing and thinking losers stopped | Losers may keep running / causing side effects | Actively cancel losers when safe |
| `orTimeout` thinking the Supplier stopped | Timeout only locks in CF state | Provider timeouts/cancellation/tokens |
| `get(timeout)` throwing `TimeoutException` thinking future cancelled | Timeout only bounds caller wait | Decide cancellation separately |
| Catching `CancellationException` and always turning it into success | Hides user cancellation intent | Explicit policy, recover only when appropriate |
| Catching `InterruptedException` and ignoring the flag | Task may keep running instead of stopping | Propagate or restore + exit |
| Using `Thread.interrupted()` when only inspecting | Static API clears the interrupt flag | `isInterrupted()` |
| Treating `Future.cancel(true)` as forced stop | Interruption is only a signal | Cooperative checkpoints and cleanup |
| Using `Thread.stop()` to force-stop tasks | Unsafe for invariants/resources | Never use; use interruption/provider cancel |
| Shutting down a shared pool when one future cancels | Kills other requests | Only the owner manages executor shutdown |
| Not closing self-created executors | Thread/resource leaks | `shutdown`/`awaitTermination` |
| Task cancelled after DB write assuming transaction rolled back | Side effects may already be committed | Idempotency/transactions/compensation |
| Testing only with `sleep` | Flaky under scheduler variance | Latches and finite timeouts |
| Reading future results without distinguishing `get`/`join` | Different checked/unchecked exceptions | Handle exception boundaries properly |
| Using an `AtomicBoolean` token without worker checks | Token cannot interrupt computation itself | Checkpoints and interruptible waits |
| Calling cancel on a bridged future without checking provider contract | Bridge may cancel only the view | Use provider's official cancellation API |
| Ignoring cancellation during retries | Retries can re-run a just-cancelled task | Check token/deadline before retrying |
| Treating `HttpClient.sendAsync` defaults as universal for all `CompletableFuture` | That provider has special cancellation | Rely on each library's specific Javadoc |

**Do not scatter `cancel(true)` across every branch as a "safety measure" without clear ownership and policy.** Accidentally cancelling a shared request can be worse than letting work finish.

## 30. Process for Designing Proper Task Cancellation in Production

Before writing code, answer these questions:

1. **Who requested cancellation?** User leaving the page, server timeout, shutdown, upstream failure, or a consumer no longer needing results?
2. **Who owns the work?** Dedicated source or shared across multiple subscribers?
3. **What is the cancellation goal?** Merely reject the result, ask the worker to stop, cancel a remote request, roll back a transaction, or release resources?
4. **Which handle actually has authority?** `CompletableFuture`, `FutureTask`, token, `HttpClient` response, JDBC `Statement`, subscription, or resource handle?
5. **Has the task started?** If not, scheduling may be prevented; if running, cooperative stop is needed.
6. **Where is it safe to stop?** Between steps, before commit, after cleanup, during retry/backoff?
7. **Could side effects have already occurred?** Add idempotency/compensation where needed.
8. **If the task ignores interrupts, what is the plan?** Timeouts, provider resource close, monitoring, and isolation.
9. **How do dependent stages receive cancellation?** Propagate exception, skip, recover, or cancel the whole scope?
10. **Are result state and worker state kept distinct?** Never report "stopped" solely because `isCancelled()==true`.
11. **Is it easy to test?** Inject executors/tokens or latches, avoiding sleep/timing dependencies.
12. **Who closes resources?** Executor ownership, connections, files, transactions, and listeners.
13. **Is cancellation reason logged?** User cancel, timeout, and system shutdown need distinct metrics.
14. **Are there version requirements?** `CompletableFuture.cancel` exists since Java 8; `orTimeout`/`completeOnTimeout` are Java 9+, and provider libraries have their own semantics.

A good cancellation API does not have to **stop every thread instantaneously**; what matters is an **honest contract**: "cancellation requested", "result no longer published", "task stopped", and "resources freed" are milestones that can differ.

## 31. Self-Check Questions

**Q1.** Must `CompletableFuture.cancel(true)` interrupt an already-running Supplier in `supplyAsync`?  
**Answer:** No. The `mayInterruptIfRunning` parameter has no effect in standard `CompletableFuture`.

**Q2.** After `cf.cancel(true)` returns true, what does `cf.isDone()` return?  
**Answer:** true, because cancel is a terminal result state; it does not prove the worker stopped.

**Q3.** When source `cf` is cancelled, what state can an incomplete `cf.thenApply(...)` enter?  
**Answer:** Completed exceptionally with `CompletionException` wrapping `CancellationException`; the dependent may have `isCancelled()==false`.

**Q4.** What does `join()` on a directly cancelled `CompletableFuture` usually throw?  
**Answer:** `CancellationException`.

**Q5.** Can `handle(...)` on a cancelled stage return a fallback?  
**Answer:** Yes, if the callback is designed to turn errors into values, though doing so must follow business policy.

**Q6.** Does cancelling a dependent stage automatically cancel its parent and siblings?  
**Answer:** No, backward cancellation does not apply by default.

**Q7.** Does cancelling a stage flattened via `thenCompose` guarantee the inner future stops?  
**Answer:** No. If the inner task must stop, hold a dedicated handle or cancellation token.

**Q8.** Is cancelling `allOf(a,b)` equivalent to `a.cancel(true); b.cancel(true);`?  
**Answer:** No. Standard `CompletableFuture` does not auto-cancel sources that way.

**Q9.** Does `anyOf` completing early stop the losers?  
**Answer:** No. Other futures may remain active.

**Q10.** How can a `Future` from `ExecutorService.submit` differ from `CompletableFuture`?  
**Answer:** It can directly manage the `Callable`/`Runnable` and attempt to interrupt the worker on `cancel(true)`.

**Q11.** Does `Future.cancel(true)` guarantee computation stops immediately?  
**Answer:** No. Interruption requires cooperative code/APIs and may be insufficient for some I/O.

**Q12.** When catching `InterruptedException` without rethrowing it, what handling is usually needed?  
**Answer:** Restore the flag via `Thread.currentThread().interrupt()` and exit/follow the appropriate cancellation flow.

**Q13.** Does `get(timeout)` cancel the `Future` automatically?  
**Answer:** No. It only bounds the caller's wait time and can throw `TimeoutException`.

**Q14.** Do `orTimeout`/`completeOnTimeout` create a new future separate from the source?  
**Answer:** No. They return the receiver `CompletableFuture` itself, mutating the receiver's state on expiration.

**Q15.** Once `orTimeout` fires, does a Supplier waiting on a latch automatically receive an interrupt?  
**Answer:** Not by default. Task or provider cancellation signals are required.

**Q16.** Why does cancellation not mean database rollback?  
**Answer:** Committed side effects can persist even if the future's result is cancelled.

**Q17.** Why is an `AtomicBoolean` token insufficient to break an infinitely blocking I/O read?  
**Answer:** The worker cannot check the token while blocked; provider timeouts/cancel/close or supported interruption are needed.

**Q18.** How can Java's default `HttpClient` differ from standard `CompletableFuture`?  
**Answer:** Futures from `sendAsync` have a special cancellable contract that attempts to cancel the HTTP exchange; still, there is no guarantee the server did not already receive/process the request.

**Q19.** Should you call `shutdownNow` on the application-wide executor when one user cancels a request?  
**Answer:** No. A shared executor serves many requests; only the owner manages shutdown.

**Q20.** Which test distinguishes "future cancelled" from "worker not interrupted"?  
**Answer:** Use a latch confirming the worker started, cancel the future, verify the worker is still waiting and the interrupt flag is false, then release and confirm the worker finishes.

## 32. Summary

- **`CompletableFuture.cancel` is primarily exceptional completion of a result**, not a command stopping underlying computation. `mayInterruptIfRunning` is not used by standard `CompletableFuture` to interrupt.
- **Propagation across dependent stages is primarily state propagation**: parent cancellation can fail incomplete dependents; child cancellation does not automatically cancel parent/sibling/inner tasks.
- **`allOf`/`anyOf` do not automatically manage cancellation of all sources**; fail-fast or cancelling losers requires real handles and explicit policy.
- **`ExecutorService.submit` returns a `Future` that can request interruption** per implementation, yet interruption remains cooperative rather than a hard stop.
- **`get(timeout)` only bounds waiting; `orTimeout`/`completeOnTimeout` mutate the `CompletableFuture` itself**, without automatically stopping arbitrary I/O or workers.
- **Cooperative tokens, provider cancellation, deadlines, cleanup, and ownership** are necessary when the goal is genuinely stopping tasks or freeing resources.
- **Future cancelled ≠ worker stopped ≠ request undone ≠ DB rolled back.** Measure and report each state accurately.
- Standard Java 8+ APIs remain current; when using Java 9+ additions or I/O library APIs, check versions and concrete contracts.

### Currently Applicable Official API Documentation

- [`CompletableFuture` (Java SE 26)](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/concurrent/CompletableFuture.html): `cancel`, `join`, `get`, `isCancelled`, dependent completion, `orTimeout`, and `completeOnTimeout`.
- [`Future` (Java SE 26)](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/concurrent/Future.html): `cancel(mayInterruptIfRunning)`, `get(timeout)`, and cancellation state contracts.
- [`FutureTask` (Java SE 26)](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/concurrent/FutureTask.html): directly cancellable computation.
- [`ExecutorService` (Java SE 26)](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/concurrent/ExecutorService.html): `submit`, `shutdown`, `shutdownNow`, `awaitTermination`.
- [`CompletionStage` (Java SE 26)](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/concurrent/CompletionStage.html): `thenApply`, `thenCompose`, `handle`, `whenComplete`, and dependent stage semantics.
- [`Thread` (Java SE 26)](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/Thread.html): `interrupt`, `isInterrupted`, `interrupted`.
- [`CancellationException`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/concurrent/CancellationException.html), [`CompletionException`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/concurrent/CompletionException.html), and [`TimeoutException`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/concurrent/TimeoutException.html).
- [`HttpClient` (Java SE 26)](https://docs.oracle.com/en/java/javase/26/docs/api/java.net.http/java/net/http/HttpClient.html): `sendAsync` and special cancellation contract of HTTP exchanges.
