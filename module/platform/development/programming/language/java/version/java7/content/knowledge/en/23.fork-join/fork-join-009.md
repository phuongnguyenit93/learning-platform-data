# Fork/Join in Java: Exception Handling, Cancellation, and Completion Status

## 1. Goal: Knowing When a ForkJoinTask Truly Succeeds

**Fork/Join** appeared in Java 7 and remains an important concurrency API in **Java 17+**. `ForkJoinPool` uses *work stealing* to execute divide-and-conquer tasks, typically `RecursiveTask<V>` (which returns a result) and `RecursiveAction` (which returns no result). Both are `ForkJoinTask`s supporting `fork()`, `join()`, `cancel()`, and status inspection methods.

The core takeaway of **"Exception Handling, Cancellation, and Completion Status"**: **`isDone() == true` does not mean a task succeeded**. A task can:

- Complete normally with a result.
- Terminate abnormally due to a `RuntimeException` or `Error`.
- Be marked cancelled, either before starting or while its body is still running.

A data-processing system must understand the difference between **task state**, **computed result**, **whether a worker is still executing**, and **business resource state**. By default, `cancel(true)` on `ForkJoinTask` **does not interrupt** the worker as many mistakenly assume from `FutureTask`.

This lesson focuses on Fork/Join exceptions, cancellation, and status using APIs applicable to Java 17+, keeping obsolete practices out of the workflow.

## 2. Basic Mechanism and Where Exceptions Appear

`RecursiveTask<Integer>` commonly splits a range and computes in parallel:

```java
static final class SumTask extends RecursiveTask<Integer> {
    private final int from, to;

    SumTask(int from, int to) {
        this.from = from;
        this.to = to;
    }

    @Override
    protected Integer compute() {
        if (to - from <= 2) {
            int total = 0;
            for (int i = from; i < to; i++) {
                total += i;
            }
            return total;
        }

        int mid = (from + to) >>> 1;
        SumTask left = new SumTask(from, mid);
        left.fork();

        int rightResult = new SumTask(mid, to).compute();
        return left.join() + rightResult;
    }
}
```

This is an illustrative inner class inside a class importing `java.util.concurrent.RecursiveTask`; a complete `main` is in section 12.

- `left.fork()` merely **schedules the task to potentially run asynchronously**, without awaiting the result.
- `right.compute()` computes one branch directly on the current thread.
- `left.join()` waits for the left task to complete and retrieves its result or throws an error.
- If the right branch throws before `left.join()`, the left branch may still be running. This is why a policy for reclaiming subtasks on root failure is needed.
- Using a threshold avoids forking tiny tasks. Fork/Join fits CPU-bound computations with independent or cleanly synchronized state.

If a `compute()` throws an error, `ForkJoinTask` records abnormal completion; the caller only observes the error when waiting via `join/get/invoke` or checking status flags after completion. `fork()` returning does not mean "succeeded."

## 3. Official ForkJoinTask Status Table

Java SE 17 provides `isDone()`, `isCompletedNormally()`, `isCompletedAbnormally()`, `isCancelled()`, and `getException()`.

| Final Outcome | `isDone` | `isCompletedNormally` | `isCompletedAbnormally` | `isCancelled` | `getException` |
| --- | --- | --- | --- | --- | --- |
| Success | true | true | false | false | null |
| `compute` threw an error | true | false | true | false | Throwable from computation |
| Cancelled successfully | true | false | true | true | CancellationException |
| Not yet finished | false | false | false | false | Usually null |

This table describes settled task states. While threads run concurrently, state can change between consecutive flag reads. To obtain reliable outcomes, use `join()` or `get()` to await completion before classifying.

### 3.1. `isDone()`

Returns `true` when the task has finished *in any of the three terminal states*. Also true if the task was cancelled **without ever executing**. Hence:

```java
if (task.isDone()) {
    // Insufficient to declare success.
}
```

`isDone` does not prove all child tasks succeeded, does not prove data was cleanly committed, and when cancellation occurs mid-body it does not guarantee the body has exited yet.

### 3.2. `isCompletedNormally()`

`true` if the task completed **without cancellation and without throwing an exception**. This is the task-level success signal. Even so, `compute()` could still contain logic bugs, wrong numbers, or catch errors and return a fallback, so business-level verification is still required.

### 3.3. `isCompletedAbnormally()`

`true` if the task was **cancelled or threw an exception**. This is not solely a "computation error indicator." To classify, check `isCancelled()` first; if not cancelled yet abnormal, inspect `getException()`.

### 3.4. `isCancelled()`

`true` when the task was marked cancelled before completing normally. A cancelled task might never have started; alternatively, its body might still be performing side effects after this flag turns true.

### 3.5. `getException()`

Returns the Throwable if the task ended via exception, `CancellationException` if cancelled, or `null` if there was no error **or the task has not finished yet**. Therefore **`getException()==null` is not enough to conclude success**.

### 3.6. Classification Pattern After Waiting

```java
try {
    Integer result = task.join();
    // Reaching here means task.join returned normally.
} catch (CancellationException cancelled) {
    // Cancelled, not an ordinary computation failure.
} catch (RuntimeException failed) {
    // Unchecked computation error; inspect cause/context.
}
```

In this example, `task` is a submitted `ForkJoinTask<Integer>` and `CancellationException` is imported. `Error` is not a `RuntimeException`; do not arbitrarily catch `Throwable` to silently ignore severe failures.

## 4. `join()` and `get()` Have Different Contracts

### 4.1. `join()`

`join()` awaits task completion and returns the result. When the task fails, `join()` throws an unchecked exception (`RuntimeException` or `Error`), **without wrapping it in `ExecutionException`**. When cancelled, it throws `CancellationException`.

Additionally, `join()` **does not abort early with `InterruptedException` when the calling thread is interrupted**. Inside a Fork/Join tree, `join()` is usually natural; at system boundaries needing deadlines or interruptible waits, `get(timeout, unit)` may fit better.

### 4.2. `get()`

`ForkJoinTask` implements `Future`, so `get()` follows `Future` semantics:

- Normal completion → returns the value.
- `compute()` threw an error → throws `ExecutionException`, retrieve cause via `getCause()`.
- Task cancelled → throws **`CancellationException` directly**, not `ExecutionException`.
- Waiting thread interrupted under documented conditions → `InterruptedException`.

```java
try {
    Integer value = task.get();
    System.out.println(value);
} catch (InterruptedException interrupted) {
    Thread.currentThread().interrupt();
    // Propagate/cleanup appropriately.
} catch (ExecutionException failed) {
    Throwable underlying = failed.getCause();
    // Log/rethrow root error appropriately.
} catch (CancellationException cancelled) {
    // Task was cancelled.
}
```

This snippet goes inside a method importing `java.util.concurrent.*`. Do not catch only `ExecutionException` assuming you have also handled cancellation.

### 4.3. `get(timeout, unit)`

```java
try {
    Integer value = task.get(2, TimeUnit.SECONDS);
} catch (TimeoutException timedOut) {
    // Wait timed out; does not automatically cancel the task.
}
```

This is only an illustrative excerpt needing handling for `InterruptedException`/`ExecutionException`/`CancellationException`. `TimeoutException` **does not mean the task was cancelled**. If work must stop after a timeout, the application must explicitly cancel and ensure workers/subtasks reach a safe state.

### 4.4. `invoke()` and `pool.invoke(root)`

`ForkJoinTask.invoke()` attempts to execute the task on the calling thread and waits, returning the result or throwing an unchecked exception. `ForkJoinPool.invoke(task)` submits a root task to the pool and awaits it; if the task hits an unchecked exception/Error, it is rethrown to the caller.

### 4.5. Comparison Table

| API | Waits? | When Task Fails | When Task Is Cancelled | Effect |
| --- | --- | --- | --- | --- |
| `fork` | No | Does not surface computation errors here | Not a cancellation result | Schedules subtask |
| `join` | Yes | `RuntimeException`/`Error` | `CancellationException` | Collects results inside tree |
| `get` | Yes | `ExecutionException` | `CancellationException` | Future-style wait |
| `get(timeout, unit)` | With deadline | `ExecutionException` | `CancellationException` | Distinguishes timeout |
| `invoke` | Yes | Unchecked | `CancellationException` | Starts and awaits |
| `quietlyJoin` | Yes | Does not throw task error | Does not throw task cancellation | Collects status afterward |

Do not blindly carry over patterns from `CompletableFuture.join()`, `FutureTask.cancel(true)`, or `Thread.interrupt` to `ForkJoinTask` simply due to similar method names.

## 5. How Are Computation Errors Propagated?

### 5.1. Runtime Error at a Leaf

```java
static final class FailingTask extends RecursiveTask<Integer> {
    @Override
    protected Integer compute() {
        throw new IllegalArgumentException("invalid leaf");
    }
}
```

After submitting to `ForkJoinPool`, this task has status:

```text
isDone                  true
isCompletedNormally     false
isCompletedAbnormally   true
isCancelled             false
getException            IllegalArgumentException
```

`task.get()` wraps the error in `ExecutionException`, whereas `task.join()` throws the unchecked error. The complete example in section 12 verifies both without relying on worker scheduling order.

### 5.2. Errors from Invalid Input

When `compute()` receives input violating invariants, throw an unchecked exception with a helpful message/cause instead of silently returning 0:

```java
if (from < 0 || to < from) {
    throw new IllegalArgumentException("Invalid range");
}
```

A task catching exceptions and returning 0 gets marked completed normally, even though the business result may be wrong. Only use fallbacks when designed as an explicit stateful result.

### 5.3. Checked Exceptions Inside `compute()`

`RecursiveTask.compute()` does not declare checked exceptions such as `IOException`. You **cannot** override it as `protected Integer compute() throws IOException`; that will not compile.

If an operation genuinely throws a checked exception:
- Catch and wrap it in an unchecked exception with a clear **cause**.
- Or consider a more suitable abstraction/executor, especially if the task is primarily blocking I/O.
- Never catch and swallow the error or turn it into success.

`ForkJoinTask` ideally executes short, independent leaf computations. Javadoc advises limiting synchronization and blocking I/O; `ForkJoinPool.ManagedBlocker` is designed for specialized blocking needing pool cooperation.

### 5.4. `Error` Differs from `RuntimeException`

An `Error` can signal a severe failure. Never write `catch (Throwable ignored) { return 0; }` just to keep a task "succeeding." Use `finally` for cleanup and let severe errors propagate; at outer boundaries, log/report per policy.

### 5.5. Preserving Error Details at the Caller

For `ExecutionException`, preserve `getCause()` for diagnostics. When logging, record exception type, sufficient context, and task id/partition without leaking sensitive data. Never write unit tests comparing entire stack traces, as stack traces can vary when errors propagate across worker threads.

## 6. Cancelling Tasks: `cancel(false)` and `cancel(true)`

### 6.1. Default `ForkJoinTask.cancel(boolean)` **Does Not Interrupt Workers**

Per Oracle Java SE 17 docs, `mayInterruptIfRunning` **has no effect** in the default `ForkJoinTask` implementation because cancellation **does not use interrupts to control workers**. Thus:

```java
boolean accepted = task.cancel(true);
```

`true` only means the task is in the cancelled state after the call. You cannot claim `Thread.interrupt` was delivered, `compute()` exited, or side effects rolled back.

### 6.2. Cancelling Before Start

If the task has not been submitted yet, `cancel(false)` normally succeeds immediately; per contract, it is marked:

- `isDone()==true`.
- `isCancelled()==true`.
- `isCompletedAbnormally()==true`.
- `getException()` is `CancellationException`.
- `join()`/`get()` throw `CancellationException`.
- The body **need not run** to reach the done state.

This clearly proves `isDone` does not mean `compute()` executed to completion.

### 6.3. Cancelling While Already Running

If a worker has already entered `compute()`, cancellation can **mark the task done/cancelled before the body actually exits**. Code in the worker may keep writing to shared data/files after the caller observes `isDone()==true`.

To stop cleanly, use **cooperative cancellation**: a shared `AtomicBoolean`/`volatile` flag that leaf tasks check at sensible points and then deliberately return/fail. If shared resources exist, wait until worker bodies truly exit before releasing them.

### 6.4. Cancellation Is Not Rollback

`cancel(true)` does not:
- Undo bytes already written.
- Roll back database transactions.
- Interrupt a running `ForkJoinTask` under default behavior.
- Synchronously cancel all subtasks.
- Close `ForkJoinPool`.
- Guarantee all workers have stopped accessing data.

If side effects matter to business logic, use staging, transactions, idempotency, compensation, or cleanup policies independent of cancellation state.

### 6.5. Cancellation Can Fail

If a task has already completed or cannot be cancelled for another reason, `cancel(...)` can return `false`. When completion and cancellation race, classify the final status rather than logging "cancelled" merely because a cancel call was issued.

Never re-`fork()` an old task object while its lifecycle is not safely reset. To retry, normally create a **new task instance**.

## 7. Running Cancellation Example: Separating Task State from Body

Section 12 includes `ControlledTask`, using:
- `started` latch confirming the worker has started.
- `release` latch pausing the body so the caller can perform cancellation.
- `stopRequested` (`AtomicBoolean`) for cooperative stopping.
- `bodyFinished` latch confirming `compute()` has exited its body.

Test flow:

```text
ForkJoinPool worker       Main thread
-----------------         --------------------------
started.countDown()
release.await(...) ------> started.await(...) returns
                          stopRequested.set(true)
                          running.cancel(true) -> true
                          running.isDone() -> true
release.countDown() <----- release.countDown()
reads stopRequested=true
exits body, countDown
                          bodyFinished.await(...) -> true
                          workerInterrupted=false
                          running.get() throws CancellationException
```

Latches with timeouts are only for **controlled testing**, not a CPU-bound pattern to copy into production. In real code, break work into short loops, periodically poll a stop flag, and avoid blocking workers.

Lesson learned: **`ForkJoinTask` cancelled state can precede the actual stopping of worker code**. Therefore, never free shared buffers/resources immediately just because `isDone()==true` during cancellation.

## 8. Handling Exceptions from Subtasks and `invokeAll`

### 8.1. When One Branch Fails, Another May Still Be Running

Suppose:

```java
LeftTask left = new LeftTask(...);
left.fork();

int right = computeRight();  // May throw an exception.
int leftValue = left.join();
return leftValue + right;
```

This is **pseudocode**, not a standalone runnable program. If `computeRight()` throws before `left.join()`, the left branch may remain pending. The root task propagates the exception while the sibling keeps touching shared data.

Do not arbitrarily close child resources or publish results when the root throws; establish a strategy for reclamation, cooperative cancellation, and confirming tasks reached a safe state.

### 8.2. `ForkJoinTask.invokeAll(...)` Encountering an Exception

Per Java 17 Javadoc, `ForkJoinTask.invokeAll` forks and joins a group of tasks. If a task throws an exception:
- The method can rethrow that unchecked exception.
- Remaining tasks **may** be cancelled.
- Individual task states **are not guaranteed on abnormal return**; some may have finished, some cancelled, or some unprocessed.
- If multiple tasks fail, the method may throw any one of the exceptions.

Thus, never interpret "`invokeAll` threw an exception" as "all siblings have definitely stopped." Check each task and enforce cleanup/quiescence if mutable state is shared.

### 8.3. An Observation Pattern

```java
try {
    ForkJoinTask.invokeAll(tasks);
} catch (RuntimeException failure) {
    for (ForkJoinTask<?> task : tasks) {
        if (task.isCancelled()) {
            // Cancelled.
        } else if (task.isCompletedAbnormally()) {
            Throwable why = task.getException();
            // Failed.
        } else if (!task.isDone()) {
            // No terminal state yet.
        }
    }
}
```

This is an illustrative snippet where `tasks` is a valid collection. It **only snapshots states at check time** and does not force running tasks to stop.

### 8.4. Design Tips When Wanting All Results

- For pure computation tasks: each child returns a value; root merges only once all results are present.
- If one child fails: decide fail-fast vs. collect-all up front.
- If collect-all is needed, await each child with matching semantics and aggregate errors; do not expect `invokeAll` to finish all siblings on exceptional paths.
- If tasks have side effects: use cooperative stop/resource ownership rather than letting root exit and orphan a child.
- For transactions, rollback/abort belongs to the transaction manager, not automatic `cancel`.

## 9. `quietlyJoin` and Manual Completion APIs

### 9.1. `quietlyJoin()` Does Not Throw Task Exceptions

`quietlyJoin()` awaits a task without returning its result or throwing task exceptions/cancellation. It is helpful when waiting for several tasks in order to inspect flags afterward. However, calling `quietlyJoin` and then ignoring `getException` and `isCancelled` **swallows errors**.

### 9.2. `complete(V)`

`complete(value)` marks a task completed normally with the supplied value if not already cancelled/aborted. It is an advanced API for asynchronous/custom tasks, not a way to paper over a broken computation by forcing success. If the body has side effects, completing early can mismatch completion state and resource safety.

### 9.3. `completeExceptionally(Throwable)`

`completeExceptionally(ex)` records abnormal completion. Per Javadoc, if given a checked exception that is neither `RuntimeException` nor `Error`, the exception thrown on join may be a `RuntimeException` wrapping the original cause. This API suits manually completed tasks, not standard divide-and-conquer code.

### 9.4. `reinitialize()` and Retries

`reinitialize()` is an advanced API with strict preconditions: the task must not have been forked yet, or must have completed with all outstanding joins finished. For retries, a safer and easier-to-verify choice is **creating a new task** rather than resetting a task object while workers or callers may still reference it.

## 10. Distinguishing Task Cancellation from Pool Shutdown

### 10.1. Cancelling a Single Task

`task.cancel(false)` affects only that task's state. Other tasks in `ForkJoinPool` can keep running; children forked by a root do not automatically form an all-or-nothing cancellation transaction.

### 10.2. Shutting Down a Private Pool

`ForkJoinPool pool = new ForkJoinPool(2)` creates a pool owned by the current scope. When work finishes:

```java
pool.shutdown();

try {
    if (!pool.awaitTermination(5, TimeUnit.SECONDS)) {
        pool.shutdownNow();
        if (!pool.awaitTermination(5, TimeUnit.SECONDS)) {
            throw new IllegalStateException("Pool still running");
        }
    }
} catch (InterruptedException interrupted) {
    pool.shutdownNow();
    Thread.currentThread().interrupt();
    throw interrupted;
}
```

This snippet assumes task results were already handled and imports are present. The 5-second timeout is an example, not a standard for every workload. `shutdown()` does not wait for termination itself; `shutdownNow()` is only best-effort cancel/stop.

### 10.3. Never Shut Down `commonPool()` Like a Private Pool

`ForkJoinPool.commonPool()` is a shared runtime-managed pool; calling `shutdown()` and `shutdownNow()` on the common pool **does not alter its run state** per Oracle Java SE 17. Do not treat `commonPool` as a per-request closeable resource.

### 10.4. `awaitQuiescence` Does Not Replace Business Outcomes

`awaitQuiescence` tries to wait/assist until the pool becomes quiescent per contract, yet it does not inspect whether any task threw an exception, was cancelled, produced partial results, or left side effects. To verify root task success, always use `join/get` and report failures.

## 11. Writing Non-Flaky Status Tests

Concurrency tests easily turn flaky when relying on `Thread.sleep(100)` before checking flags, because scheduling varies by machine. Section 12 uses deterministic steps:

1. A `SumTask` summing 1 to 8 as 36, with no side effects.
2. A `FailingTask` always throwing `IllegalArgumentException`. Caller calls `get()` to await the failure, then verifies `join()` and status flags.
3. An **unsubmitted** `RecursiveTask` cancelled with `cancel(false)` to prove cancelled-before-start has `isDone=true`.
4. A started `ControlledTask` using timeout latches to pause the worker at a known point; caller sets `stopRequested`, calls `cancel(true)`, releases the latch, and awaits `bodyFinished`.
5. Private `ForkJoinPool(2)` shut down and `awaitTermination` called in `finally`.
6. Output relies on statuses, exceptions, and fixed values — never worker thread names or sleeps.

**Note:** blocking latches are solely for small tests with deadlines, not ordinary CPU-bound Fork/Join algorithms. Production uses cooperative checks, small chunks, and avoids unnecessary blocking.

## 12. Tested Standalone Java 17+ Program

Save as **`ForkJoinCompletionDemo.java`**:

```java
import java.util.concurrent.*;
import java.util.concurrent.atomic.AtomicBoolean;

public final class ForkJoinCompletionDemo {
    static void check(boolean condition, String label) {
        if (!condition) throw new AssertionError(label);
    }

    static final class SumTask extends RecursiveTask<Integer> {
        private final int from, to;
        SumTask(int from, int to) {
            this.from = from;
            this.to = to;
        }
        @Override protected Integer compute() {
            if (to - from <= 2) {
                int total = 0;
                for (int i = from; i < to; i++) total += i;
                return total;
            }
            int mid = (from + to) >>> 1;
            SumTask left = new SumTask(from, mid);
            left.fork();
            int right = new SumTask(mid, to).compute();
            return left.join() + right;
        }
    }

    static final class FailingTask extends RecursiveTask<Integer> {
        @Override protected Integer compute() {
            throw new IllegalArgumentException("invalid leaf");
        }
    }

    static final class ControlledTask extends RecursiveTask<Integer> {
        final CountDownLatch started = new CountDownLatch(1);
        final CountDownLatch release = new CountDownLatch(1);
        final CountDownLatch bodyFinished = new CountDownLatch(1);
        final AtomicBoolean stopRequested = new AtomicBoolean(false);
        final AtomicBoolean workerInterrupted = new AtomicBoolean(false);
        final AtomicBoolean exitedCooperatively = new AtomicBoolean(false);

        @Override protected Integer compute() {
            started.countDown();
            try {
                if (!release.await(5, TimeUnit.SECONDS)) {
                    throw new IllegalStateException("test latch timeout");
                }
                if (stopRequested.get()) {
                    exitedCooperatively.set(true);
                    return -1;
                }
                return 42;
            } catch (InterruptedException ex) {
                workerInterrupted.set(true);
                Thread.currentThread().interrupt();
                return -2;
            } finally {
                bodyFinished.countDown();
            }
        }
    }

    public static void main(String[] args) throws Exception {
        ForkJoinPool pool = new ForkJoinPool(2);
        try {
            SumTask normal = new SumTask(1, 9);
            int sum = pool.invoke(normal);
            check(sum == 36, "sum");
            System.out.println("normal.result=" + sum);
            System.out.println("normal.done=" + normal.isDone());
            System.out.println("normal.completedNormally="
                    + normal.isCompletedNormally());
            System.out.println("normal.abnormal="
                    + normal.isCompletedAbnormally());

            FailingTask failed = new FailingTask();
            pool.execute(failed);
            String getCause;
            try {
                failed.get();
                throw new AssertionError("get must fail");
            } catch (ExecutionException expected) {
                getCause = expected.getCause().getClass().getSimpleName();
                check(expected.getCause() instanceof IllegalArgumentException,
                        "Unexpected get cause");
            }
            String joinThrown;
            try {
                failed.join();
                throw new AssertionError("join must fail");
            } catch (IllegalArgumentException expected) {
                joinThrown = expected.getClass().getSimpleName();
            }
            System.out.println("failed.getCause=" + getCause);
            System.out.println("failed.joinThrows=" + joinThrown);
            System.out.println("failed.done=" + failed.isDone());
            System.out.println("failed.completedNormally="
                    + failed.isCompletedNormally());
            System.out.println("failed.abnormal="
                    + failed.isCompletedAbnormally());
            System.out.println("failed.exceptionType="
                    + failed.getException().getClass().getSimpleName());

            RecursiveTask<Integer> notStarted = new RecursiveTask<>() {
                @Override protected Integer compute() {
                    return 99;
                }
            };
            boolean accepted = notStarted.cancel(false);
            check(accepted, "cancel before start");
            System.out.println("cancelBeforeStart.accepted=" + accepted);
            System.out.println("cancelBeforeStart.done=" + notStarted.isDone());
            System.out.println("cancelBeforeStart.cancelled="
                    + notStarted.isCancelled());
            System.out.println("cancelBeforeStart.abnormal="
                    + notStarted.isCompletedAbnormally());
            System.out.println("cancelBeforeStart.exceptionType="
                    + notStarted.getException().getClass().getSimpleName());
            try {
                notStarted.join();
                throw new AssertionError("cancelled join must fail");
            } catch (CancellationException expected) {
                System.out.println("cancelBeforeStart.joinThrows="
                        + expected.getClass().getSimpleName());
            }

            ControlledTask running = new ControlledTask();
            pool.execute(running);
            try {
                check(running.started.await(5, TimeUnit.SECONDS),
                        "worker did not start");
                running.stopRequested.set(true);
                boolean cancelled = running.cancel(true);
                check(cancelled, "running cancellation");
                System.out.println("running.cancelAccepted=" + cancelled);
                System.out.println("running.taskDoneAfterCancel="
                        + running.isDone());
            } finally {
                running.release.countDown();
            }
            check(running.bodyFinished.await(5, TimeUnit.SECONDS),
                    "body did not finish");
            check(running.exitedCooperatively.get(), "cooperative stop");
            System.out.println("running.workerInterrupted="
                    + running.workerInterrupted.get());
            System.out.println("running.cooperativeStop="
                    + running.exitedCooperatively.get());
            System.out.println("running.cancelled=" + running.isCancelled());
            try {
                running.get();
                throw new AssertionError("cancelled get must fail");
            } catch (CancellationException expected) {
                System.out.println("running.getThrows="
                        + expected.getClass().getSimpleName());
            }
        } finally {
            pool.shutdown();
            if (!pool.awaitTermination(5, TimeUnit.SECONDS)) {
                pool.shutdownNow();
                if (!pool.awaitTermination(5, TimeUnit.SECONDS)) {
                    throw new IllegalStateException("pool still running");
                }
            }
        }
        System.out.println("pool.terminated=" + pool.isTerminated());
        System.out.println("checks=PASS");
    }
}
```

Compile and run with JDK 17+:

```bash
javac -encoding UTF-8 ForkJoinCompletionDemo.java
java ForkJoinCompletionDemo
```

**Exact verified stdout from running the program:**

```text
normal.result=36
normal.done=true
normal.completedNormally=true
normal.abnormal=false
failed.getCause=IllegalArgumentException
failed.joinThrows=IllegalArgumentException
failed.done=true
failed.completedNormally=false
failed.abnormal=true
failed.exceptionType=IllegalArgumentException
cancelBeforeStart.accepted=true
cancelBeforeStart.done=true
cancelBeforeStart.cancelled=true
cancelBeforeStart.abnormal=true
cancelBeforeStart.exceptionType=CancellationException
cancelBeforeStart.joinThrows=CancellationException
running.cancelAccepted=true
running.taskDoneAfterCancel=true
running.workerInterrupted=false
running.cooperativeStop=true
running.cancelled=true
running.getThrows=CancellationException
pool.terminated=true
checks=PASS
```

### 12.1. Sum Result

`SumTask(1,9)` adds `1+2+3+4+5+6+7+8=36`. After `pool.invoke`, `normal.isCompletedNormally` is `true` and `normal.isCompletedAbnormally` is `false`. Worker schedules can differ across runs, while the computed sum stays constant.

### 12.2. Unchecked Error and Two Retrieval Styles

`FailingTask` throws `IllegalArgumentException("invalid leaf")`. `failed.get()` throws `ExecutionException` whose `getCause()` is `IllegalArgumentException`. `failed.join()` throws `IllegalArgumentException` directly without wrapping in `ExecutionException`. Thus `failed.done=true`, `failed.completedNormally=false`, `failed.abnormal=true`, and `getException()` yields the exact error type.

### 12.3. Cancel Before Scheduling

Task `notStarted` was never run before `cancel(false)`; `isDone=true`, `isCancelled=true`, and both `getException` and `join` yield `CancellationException`. This proves a terminal task state is not evidence that the body ever ran.

### 12.4. Cancel While Body Is Running

`ControlledTask` starts on a worker and waits on a latch. The caller sets the stop flag and invokes `cancel(true)`. `running.taskDoneAfterCancel=true` is observed **before** the worker is released from the latch. Next, `bodyFinished.await` confirms the body exited. `running.workerInterrupted=false` confirms default cancellation did not send an interrupt in this run; `running.cooperativeStop=true` shows the worker read the flag and exited.

Even though `compute()` returned an internal sentinel, the task's state remains cancelled, so `running.get()` throws `CancellationException`. Never treat that sentinel as a valid result.

### 12.5. Pool Shutdown

The pool belongs to `main`'s scope, calling `shutdown` in `finally` followed by `awaitTermination`. Because it is a custom pool and the demo tasks exited, `pool.terminated=true`. `commonPool()` is never shut down.

## 13. Testing Failures and Boundary Cases

| Test Case | Expectation | Common Mistake |
| --- | --- | --- |
| Normal `RecursiveTask` | Done=true, Normally=true, Abnormally=false | Asserting only Done |
| `compute` throws `IllegalArgumentException` | Abnormally=true, Cancelled=false | Confusing with cancellation |
| `join` after failure | Throws `RuntimeException`/`Error` | Catching only `ExecutionException` |
| `get` after failure | `ExecutionException` with right cause | Losing cause |
| `get` after cancellation | Direct `CancellationException` | Mistakenly catching `ExecutionException` |
| Cancel before start | Done=true, Cancelled=true despite never running | Treating Done as executed |
| Cancel while running | Status cancelled before body may finish | Reusing resources prematurely |
| Default `cancel(true)` | Does not use interrupt for control | Assuming worker received interrupt |
| `get(timeout)` expires | Timeout does not auto-cancel | Assigning Cancelled status |
| `getException()==null` before completion | Do not conclude success | Recording false success |
| `invokeAll` when one task fails | Sibling states are not guaranteed | Assuming all are done |
| `quietlyJoin` after task fails | Does not throw; must check status manually | Swallowing error |
| `pool.shutdown` | Initiates shutdown, does not block until finished | Assuming terminated immediately |
| `pool.shutdownNow` | Best effort | Assuming workers definitely stopped |
| `commonPool.shutdown` | Does not alter common pool run state | Treating common pool as job-owned |
| Checked exception in `compute` | Must wrap with cause or use fitting API | Overriding `compute throws IOException` |
| Retry same task object | Unsafe if task unfinished / joins pending | Re-forking arbitrarily |

### 13.1. Do Not Rely on Sleep to Synchronize Tests

`Thread.sleep(100)` does not prove a task started or finished; scheduling varies across machines. Use latches with deadlines in tests, `Future.get`, or status checks after awaiting completion to verify behavior.

### 13.2. One Sibling Failing Does Not Prove All Siblings Stopped

When root sees a failure in one branch, other branches may still be running. Never close shared data solely because root threw; base cleanup policy on child ownership and cooperative stopping.

### 13.3. Errors Caught and "Made to Disappear"

If `compute()` catches all exceptions and returns a default value, the task gets marked normal despite corrupted data. If fallback behavior is genuinely required, return a result carrying failure/fallback metadata rather than hiding the exception.

### 13.4. Timeout Expired Yet Worker Still Running

`get(timeout,unit)` timing out does not mean it is safe to destroy resources. Account for remaining work, send a stop signal if supported, and wait for a safe state.

## 14. Code Review Checklist

- [ ] Separate success/failure/cancel; never use `isDone` as success.
- [ ] Distinguish `isCompletedNormally` from `isCompletedAbnormally`.
- [ ] Check `isCancelled` before classifying abnormal exceptions.
- [ ] Never treat `getException()==null` as completed normally before the task finishes.
- [ ] Catch `join` and `get` under their distinct exception models.
- [ ] Handle `get(timeout)` separately from cancellation.
- [ ] When using `quietlyJoin`, always inspect statuses afterward.
- [ ] Errors are not caught and silently replaced with 0.
- [ ] `ExecutionException.getCause` is preserved when logging or propagating.
- [ ] Do not fork a child and abandon it when the other branch may fail.
- [ ] `invokeAll` failures are handled by inspecting each task's individual state.
- [ ] `cancel(true)` is not assumed to interrupt workers by default.
- [ ] When side effects exist, provide a cooperative stop flag and confirm body exit.
- [ ] Do not rely on cancellation to assume file/database rollback.
- [ ] Do not reuse a task object while lifecycle or joins remain unclear.
- [ ] Fork/Join tasks do not contain arbitrary long blocking I/O.
- [ ] Custom pools are shut down and awaited by their rightful owner.
- [ ] Never shut down `commonPool` as a private resource.
- [ ] Tests use latches/timeouts, not sleep-based guesses.
- [ ] Java 17+ code and stdout are verified on a real JDK.

## 15. Review Questions

**Q1.** Does `isDone()==true` always mean success?  
**Answer:** No. It is also true when a task failed or was cancelled.

**Q2.** Does `isCompletedAbnormally()` distinguish failure from cancellation?  
**Answer:** No. Also check `isCancelled` and `getException`.

**Q3.** Is `getException()==null` enough to confirm success?  
**Answer:** No. The task might not have finished yet.

**Q4.** What does `join()` throw if the task hits a `RuntimeException`?  
**Answer:** The unchecked error, not `ExecutionException`.

**Q5.** What does `get()` throw when the task fails?  
**Answer:** `ExecutionException` whose cause is the computation's error.

**Q6.** What does `get()` throw when the task was cancelled?  
**Answer:** `CancellationException` directly.

**Q7.** Does `get(timeout)` throwing `TimeoutException` mean the task was cancelled?  
**Answer:** No. It is merely the caller's wait deadline.

**Q8.** Does `join()` throw `InterruptedException` when the caller is interrupted?  
**Answer:** No, per `ForkJoinTask.join` contract.

**Q9.** Does `ForkJoinTask.cancel(true)` interrupt the worker by default?  
**Answer:** No. The `mayInterruptIfRunning` parameter has no effect in the default implementation.

**Q10.** Why can a cancelled task still mutate data?  
**Answer:** Its body may have started and not yet exited when cancelled, so cooperative stopping is required.

**Q11.** Does `invokeAll` throwing an error guarantee all children stopped?  
**Answer:** No. Javadoc states individual task states are not guaranteed upon abnormal return.

**Q12.** Does `quietlyJoin` make a failed task succeed?  
**Answer:** No. It simply suppresses throwing the task's error; status must be checked.

**Q13.** Should you retry by re-forking a running task?  
**Answer:** No. Create a new task or reinitialize only when full API preconditions are met.

**Q14.** Does `shutdownNow` roll back side effects?  
**Answer:** No. It is best effort; resource transactions belong to application logic.

**Q15.** Should `commonPool` be shut down like a private pool after each request?  
**Answer:** No. The Java API treats the common pool as runtime-shared, and shutdown calls do not alter its run state.

**Q16.** Why prefer CPU-bound tasks over blocking I/O in Fork/Join?  
**Answer:** Prolonged worker blocking reduces pool forward progress; use a proper abstraction or `ManagedBlocker` when justified.

## 16. Conclusion and Official Documentation

When using **Fork/Join**, clearly distinguish:

- **Success:** `isCompletedNormally()==true`, `join/get` return the result.
- **Failure:** `isCompletedAbnormally()==true` and `isCancelled()==false`; `getException` holds the Throwable, `join` throws unchecked, and `get` wraps the error in `ExecutionException`.
- **Cancellation:** `isCancelled()==true`, `join/get` throw `CancellationException`, and `cancel(true)` by default **does not interrupt the worker**.
- **Timeout:** wait deadline expired; does not mark the task cancelled.
- **Siblings/pool:** one failed task does not guarantee other tasks stopped, and cancellation does not replace resource management or owner-controlled shutdown.

The control workflow is **observe exact status → preserve cause → handle cooperative cancellation → await worker body/resource safety → clean up and shut down owned pools**.

Valid Java SE 17 official documentation:

- [Oracle `ForkJoinTask`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/concurrent/ForkJoinTask.html): `fork`, `join`, `get`, status checks, `cancel`, `invokeAll`, `getException`, `completeExceptionally`.
- [Oracle `ForkJoinPool`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/concurrent/ForkJoinPool.html): work stealing, custom/common pools, lifecycle, and `awaitTermination`.
- [Oracle `RecursiveTask`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/concurrent/RecursiveTask.html): result-bearing `compute()`.
- [Oracle `RecursiveAction`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/concurrent/RecursiveAction.html): non-returning tasks.
- [Oracle `Future`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/concurrent/Future.html): `get`, cancellation, and timeouts.
- [Oracle `ExecutionException`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/concurrent/ExecutionException.html): checked wrapper for failures in `get`.
- [Oracle `CancellationException`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/concurrent/CancellationException.html): retrieving results of cancelled tasks.