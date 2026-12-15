# Testing Termination, Exceptions, and No Missed Work in Fork/Join

## 1. Three Things to Prove When Testing Fork/Join

In Java, `ForkJoinPool` together with `ForkJoinTask`, `RecursiveTask<V>`, and `RecursiveAction` lets you split work into smaller branches and coordinate results. This helps CPU-bound divide-and-conquer problems, yet a "task finished" status can hide three distinct kinds of bugs:

- **Completion:** Were the root and every child task properly awaited? A task can `fork()` a child and return without calling `join()`.
- **Exceptions:** Did the task finish normally, fail, or get cancelled? `isDone()` is still `true` if a task threw an exception or was cancelled.
- **Coverage:** Was every intended element processed **exactly once**? A matching aggregate sum alone does not prove nothing was skipped or duplicated.

This lesson uses **Java 8 and Fork/Join APIs still applicable in modern Java**, with examples compatible with **JDK 17+**. It avoids legacy approaches. The focus is building test invariants and reliable exception/coverage collection independent of arbitrary thread scheduling.

Examples are JDK-tested with deterministic stdout. Examples that intentionally block tasks or omit `join()` are **bug-demonstrating experiments**, not production patterns.

## 2. Distinguishing Task State and Pool State

| API | Guarantee / Meaning | Do Not Infer |
| --- | --- | --- |
| `task.fork()` | Schedules task into Fork/Join so it can run | Does not guarantee task finished |
| `task.join()` | Waits for task completion; returns result or throws error | Has no timeout |
| `task.invoke()` | Executes/awaits task | Does not wait for forgotten children in code |
| `pool.invoke(root)` | Submits root task and awaits root's result/exception | Does not auto-join all descendants |
| `pool.execute(task)` | Submits task to pool | Does not wait for task |
| `pool.submit(task)` | Submits task and returns handle/future | Caller must wait if result is needed |
| `task.get()` | Waits per `Future` contract | Computation errors wrapped in `ExecutionException` |
| `task.get(timeout,u)` | Caps caller wait time | Timeout does not stop the task |
| `task.isDone()` | Task ended in any state | Includes success/failure/cancelled |
| `task.isCompletedNormally()` | Task finished without exception/cancellation | Applies to that task only |
| `task.isCompletedAbnormally()` | Task failed or was cancelled | Does not imply outputs were rolled back |
| `task.isCancelled()` | Task is in cancelled state | `compute` may never have run |
| `task.getException()` | `Throwable` or `CancellationException` if any | May be `null` |
| `pool.shutdown()` | Starts orderly shutdown of a private pool | Does not wait |
| `pool.awaitTermination(...)` | Waits for private pool termination after shutdown | Does not guarantee all items were submitted |
| `pool.awaitQuiescence(...)` | Waits/helps until quiescent state | Not proof of business coverage |

**Key takeaway:** `isDone() == true` is not equivalent to `isCompletedNormally() == true`. And `root.isCompletedNormally() == true` can still occur when the root **forks a child without joining**, because the status reflects only the root's own computation.

Regarding exceptions:

- `join()` or `invoke()` throws the task's unchecked exception (possibly with added stack trace frames).
- `get()` throws `ExecutionException` wrapping the computation error; inspect `getCause()`.
- Cancellation produces a `CancellationException`.
- `getException()` can be `null` if no error occurred or the task has not finished, so never dereference unconditionally.

## 3. Data-Partitioning Invariants to Avoid Missing Work

An easily verifiable strategy uses half-open intervals `[lo,hi)`. At each step:

```text
Parent range: [lo,                  hi)
Left range:   [lo,         mid)
Right range:               [mid, hi)
```

Pick `mid = lo + (hi-lo)/2` when splitting. Requirements:

1. The two subranges are disjoint.
2. Their union equals the parent range.
3. Each subrange is strictly smaller than the parent when splitting occurs.
4. There is a base condition `hi-lo <= THRESHOLD`.
5. Every index `i` in `[lo,hi)` is processed by a leaf **once**.

Common bugs:

```text
left=[lo,mid); right=[mid+1,hi)   -> skips mid
left=[lo,mid+1); right=[mid,hi)   -> processes mid twice
mid=lo; right=[lo,hi)             -> fails to shrink problem
```

The lines above are mathematical notation, not Java.

**To test accurately**, use an index-based structure such as `AtomicIntegerArray visits` and assert every `visits[i]==1`. Checking only a sum or leaf task count is insufficient: one skipped element and another run twice can yield the exact same count or sum.

## 4. Example 1 — `SumCoverageDemo`: Right Sum and Exactly-Once Index Visits

Create **`SumCoverageDemo.java`**:

```java
import java.util.concurrent.ForkJoinPool;
import java.util.concurrent.RecursiveTask;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicIntegerArray;

public class SumCoverageDemo {
    static class SumTask extends RecursiveTask<Long> {
        final int lo, hi;
        final AtomicIntegerArray visits;

        SumTask(int lo, int hi, AtomicIntegerArray visits) {
            this.lo = lo;
            this.hi = hi;
            this.visits = visits;
        }

        @Override
        protected Long compute() {
            if (hi - lo <= 32) {
                long sum = 0;
                for (int i = lo; i < hi; i++) {
                    visits.incrementAndGet(i);
                    sum += i;
                }
                return sum;
            }

            int mid = lo + (hi - lo) / 2;
            SumTask left = new SumTask(lo, mid, visits);
            SumTask right = new SumTask(mid, hi, visits);

            left.fork();
            long rightSum = right.compute();
            return left.join() + rightSum;
        }
    }

    public static void main(String[] args)
            throws Exception {
        int n = 1000;
        AtomicIntegerArray visits =
            new AtomicIntegerArray(n);

        ForkJoinPool pool = new ForkJoinPool(4);
        try {
            long sum = pool.invoke(
                new SumTask(0, n, visits)
            );

            int missing = 0;
            int duplicate = 0;
            for (int i = 0; i < n; i++) {
                if (visits.get(i) == 0) missing++;
                if (visits.get(i) > 1) duplicate++;
            }

            long expected = (long) n * (n - 1) / 2;
            System.out.println("sum=" + sum);
            System.out.println("expected=" + expected);
            System.out.println("missing=" + missing);
            System.out.println("duplicate=" + duplicate);
            System.out.println(
                "exactlyOnce=" +
                (missing == 0 && duplicate == 0)
            );
        } finally {
            pool.shutdown();
            if (!pool.awaitTermination(
                    5, TimeUnit.SECONDS)) {
                throw new IllegalStateException(
                    "pool did not terminate"
                );
            }
        }
    }
}
```

```bash
javac SumCoverageDemo.java
java SumCoverageDemo
```

Stdout:

```text
sum=499500
expected=499500
missing=0
duplicate=0
exactlyOnce=true
```

An independent formula computes `n*(n-1)/2`, casting `n` to `long` before multiplying. `AtomicIntegerArray` provides thread-safe test instrumentation. `pool.invoke` waits for the root, and the root calls `left.join()`, so it never returns before all valid recursive branches finish.

If `join()` is forgotten or boundaries are wrong, at least one of **result**, **missing**, or **duplicate** checks can fail. Still, exception/cancellation tests remain necessary because processing can abort mid-way due to errors.

## 5. Example 2 — `RecursiveAction` with Side Effects on a Result Array

`RecursiveAction` returns nothing from `compute()`. It can write to **disjoint** parts of an array, yet the caller must still wait completely and verify outputs.

Create **`ActionCoverageDemo.java`**:

```java
import java.util.concurrent.ForkJoinPool;
import java.util.concurrent.RecursiveAction;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicIntegerArray;

public class ActionCoverageDemo {
    static class Fill extends RecursiveAction {
        final int[] values;
        final AtomicIntegerArray visits;
        final int lo, hi;

        Fill(
            int[] values,
            AtomicIntegerArray visits,
            int lo,
            int hi
        ) {
            this.values = values;
            this.visits = visits;
            this.lo = lo;
            this.hi = hi;
        }

        @Override
        protected void compute() {
            if (hi - lo <= 16) {
                for (int i = lo; i < hi; i++) {
                    values[i] = i * i;
                    visits.incrementAndGet(i);
                }
                return;
            }

            int mid = (lo + hi) >>> 1;
            invokeAll(
                new Fill(values, visits, lo, mid),
                new Fill(values, visits, mid, hi)
            );
        }
    }

    public static void main(String[] args)
            throws Exception {
        int[] values = new int[100];
        AtomicIntegerArray visits =
            new AtomicIntegerArray(values.length);

        ForkJoinPool pool = new ForkJoinPool(3);
        try {
            Fill root = new Fill(
                values, visits, 0, values.length
            );
            pool.invoke(root);

            long sum = 0;
            int missing = 0;
            int duplicates = 0;

            for (int i = 0; i < values.length; i++) {
                sum += values[i];
                if (visits.get(i) == 0) missing++;
                if (visits.get(i) > 1) duplicates++;
            }

            System.out.println(
                "normal=" + root.isCompletedNormally()
            );
            System.out.println("squaresSum=" + sum);
            System.out.println("missing=" + missing);
            System.out.println("duplicates=" + duplicates);
        } finally {
            pool.shutdown();
            pool.awaitTermination(5, TimeUnit.SECONDS);
        }
    }
}
```

```bash
javac ActionCoverageDemo.java
java ActionCoverageDemo
```

Stdout:

```text
normal=true
squaresSum=328350
missing=0
duplicates=0
```

This computes the sum of squares from 0 to 99 while checking both normal root status and coverage. `invokeAll` conveniently forks/joins children **on normal paths**. However, if one child throws an exception, `invokeAll` can throw and other children may be cancelled or fail to finish normally. Therefore, a failing `invokeAll` **is not proof that every element ran**.

## 6. Asynchronous `submit`/`execute`: Must Have a Proper Wait Point

Wrong example when finalized output is required:

```java
// Anti-pattern:
pool.execute(task);
publishResult(output); // May run before compute().
```

Use `pool.invoke(task)` to submit and wait in one step, or `pool.execute(task); task.join();` when submitted asynchronously. `join` is the task-completion synchronization point; if a caller deadline is needed, use `get(timeout,unit)` and handle timeouts explicitly.

### Example 3 — `SubmitJoinDemo.java`

```java
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ForkJoinPool;
import java.util.concurrent.RecursiveTask;
import java.util.concurrent.TimeUnit;

public class SubmitJoinDemo {
    static class Slow extends RecursiveTask<String> {
        final CountDownLatch entered, release;

        Slow(
            CountDownLatch entered,
            CountDownLatch release
        ) {
            this.entered = entered;
            this.release = release;
        }

        @Override
        protected String compute() {
            entered.countDown();
            try {
                if (!release.await(
                        3, TimeUnit.SECONDS)) {
                    throw new IllegalStateException(
                        "gate"
                    );
                }
            } catch (InterruptedException ex) {
                Thread.currentThread().interrupt();
                throw new IllegalStateException(ex);
            }
            return "READY";
        }
    }

    public static void main(String[] args)
            throws Exception {
        ForkJoinPool pool = new ForkJoinPool(2);
        CountDownLatch entered =
            new CountDownLatch(1);
        CountDownLatch release =
            new CountDownLatch(1);
        Slow task = new Slow(entered, release);

        try {
            pool.execute(task);
            if (!entered.await(
                    3, TimeUnit.SECONDS)) {
                throw new IllegalStateException(
                    "not started"
                );
            }

            System.out.println(
                "beforeReleaseDone=" + task.isDone()
            );

            release.countDown();
            System.out.println("joined=" + task.join());
            System.out.println(
                "afterJoinDone=" + task.isDone()
            );
            System.out.println(
                "normal=" + task.isCompletedNormally()
            );
        } finally {
            release.countDown();
            pool.shutdown();
            pool.awaitTermination(5, TimeUnit.SECONDS);
        }
    }
}
```

```bash
javac SubmitJoinDemo.java
java SubmitJoinDemo
```

Stdout:

```text
beforeReleaseDone=false
joined=READY
afterJoinDone=true
normal=true
```

`CountDownLatch` here is solely for **coordinating timing in tests**. Do not use `sleep` or long latch waits in production Fork/Join computations; the pool is optimized for splitting CPU math and does not guarantee compensating for arbitrary unmanaged blocking.

## 7. Task Exceptions Must Be Observed

When a leaf throws `IllegalStateException`, the task does not finish normally, yet `isDone()` is still `true`. A caller checking only `isDone` misses the failure.

### Example 4 — `ForkExceptionDemo.java`

```java
import java.util.concurrent.ExecutionException;
import java.util.concurrent.ForkJoinPool;
import java.util.concurrent.RecursiveTask;
import java.util.concurrent.TimeUnit;

public class ForkExceptionDemo {
    static class Broken extends RecursiveTask<Integer> {
        @Override
        protected Integer compute() {
            throw new IllegalStateException("boom");
        }
    }

    public static void main(String[] args)
            throws Exception {
        ForkJoinPool pool = new ForkJoinPool(2);

        try {
            Broken task = new Broken();
            pool.execute(task);

            try {
                task.join();
            } catch (RuntimeException ex) {
                System.out.println(
                    "joinType=" +
                    ex.getClass().getSimpleName()
                );
            }

            System.out.println("done=" + task.isDone());
            System.out.println(
                "normal=" + task.isCompletedNormally()
            );
            System.out.println(
                "abnormal=" +
                task.isCompletedAbnormally()
            );
            System.out.println(
                "storedType=" +
                task.getException()
                    .getClass().getSimpleName()
            );

            try {
                task.get();
            } catch (ExecutionException ex) {
                System.out.println(
                    "getType=" +
                    ex.getClass().getSimpleName()
                );
                System.out.println(
                    "causeType=" +
                    ex.getCause()
                        .getClass().getSimpleName()
                );
            }
        } finally {
            pool.shutdown();
            pool.awaitTermination(5, TimeUnit.SECONDS);
        }
    }
}
```

```bash
javac ForkExceptionDemo.java
java ForkExceptionDemo
```

Stdout:

```text
joinType=IllegalStateException
done=true
normal=false
abnormal=true
storedType=IllegalStateException
getType=ExecutionException
causeType=IllegalStateException
```

This clearly proves **done does not mean success**. For `getException()` in general code, check for `null` when a task has not finished or finished normally; this example knows the task failed and safely reads the `Throwable`.

## 8. One Failing Task Should Not Skip Inspecting Other Tasks

This pattern can skip inspecting remaining tasks when full reporting is required:

```java
// Anti-pattern if collect-all is required:
for (ForkJoinTask<?> task : tasks) {
    task.join(); // One exception exits the loop.
}
```

Under a **collect-all** policy, inspect each task independently, keep joining remaining tasks, and aggregate errors. Under a **fail-fast** policy, other tasks can be cancelled, while clearly recording **PARTIAL/CANCELLED** status instead of full success.

### Example 5 — `JoinEveryTaskDemo.java`

```java
import java.util.Arrays;
import java.util.List;
import java.util.concurrent.ForkJoinPool;
import java.util.concurrent.ForkJoinTask;
import java.util.concurrent.RecursiveAction;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicInteger;

public class JoinEveryTaskDemo {
    public static void main(String[] args)
            throws Exception {
        ForkJoinPool pool = new ForkJoinPool(3);
        AtomicInteger successes =
            new AtomicInteger();

        try {
            List<RecursiveAction> tasks = Arrays.asList(
                new RecursiveAction() {
                    protected void compute() {
                        successes.incrementAndGet();
                    }
                },
                new RecursiveAction() {
                    protected void compute() {
                        throw new IllegalArgumentException(
                            "invalid"
                        );
                    }
                },
                new RecursiveAction() {
                    protected void compute() {
                        successes.incrementAndGet();
                    }
                }
            );

            for (RecursiveAction task : tasks) {
                pool.execute(task);
            }

            int failures = 0;
            int normals = 0;

            for (RecursiveAction task : tasks) {
                try {
                    task.join();
                } catch (RuntimeException ex) {
                    failures++;
                }
                if (task.isCompletedNormally()) {
                    normals++;
                }
            }

            System.out.println(
                "joinedCount=" + tasks.size()
            );
            System.out.println(
                "normalCount=" + normals
            );
            System.out.println(
                "failureCount=" + failures
            );
            System.out.println(
                "successSideEffects=" + successes.get()
            );
            System.out.println(
                "allDone=" +
                tasks.stream()
                    .allMatch(ForkJoinTask::isDone)
            );
        } finally {
            pool.shutdown();
            pool.awaitTermination(5, TimeUnit.SECONDS);
        }
    }
}
```

```bash
javac JoinEveryTaskDemo.java
java JoinEveryTaskDemo
```

Stdout:

```text
joinedCount=3
normalCount=2
failureCount=1
successSideEffects=2
allDone=true
```

All three tasks were joined/observed with **one failure**. Thus `allDone=true` and `failureCount=1` are both true. If business output requires all three tasks to succeed, the job must be marked **FAILED**, or reported **PARTIAL** per contract, never silently promoted to success.

### 8.1. Exception Occurring Between `fork` and `join`

Common pattern:

```java
left.fork();
long right = rightTask.compute();
return left.join() + right;
```

If `rightTask.compute()` throws an exception, `left.join()` never runs. The left branch may still be running or fail unobserved.

Solving this requires **exception-safe ownership**: explicitly define who waits for/cancels `left` when `right` fails, and whether both primary and secondary exceptions are preserved. `try/finally` can help, though `left.join()` inside `finally` may also throw and **mask the original exception**, so handle it and attach via `addSuppressed` if policy requires collecting both.

## 9. Parent Finishes Before Child: Missing-Join Bug

`pool.invoke(parent)` waits only for `parent`. If `parent` forks a child and returns without joining, `parent` can report **normal** while the child has not even finished executing.

### Example 6 — `OrphanTaskDemo.java`

```java
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ForkJoinPool;
import java.util.concurrent.RecursiveAction;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicInteger;

public class OrphanTaskDemo {
    static class Child extends RecursiveAction {
        final CountDownLatch started, release;
        final AtomicInteger visited;

        Child(
            CountDownLatch started,
            CountDownLatch release,
            AtomicInteger visited
        ) {
            this.started = started;
            this.release = release;
            this.visited = visited;
        }

        @Override
        protected void compute() {
            started.countDown();
            try {
                if (!release.await(
                        4, TimeUnit.SECONDS)) {
                    throw new IllegalStateException(
                        "timeout"
                    );
                }
            } catch (InterruptedException ex) {
                Thread.currentThread().interrupt();
                throw new IllegalStateException(ex);
            }
            visited.incrementAndGet();
        }
    }

    static class Parent extends RecursiveAction {
        final Child child;

        Parent(Child child) {
            this.child = child;
        }

        @Override
        protected void compute() {
            child.fork(); // INTENTIONAL BUG: missing child.join().
        }
    }

    public static void main(String[] args)
            throws Exception {
        ForkJoinPool pool = new ForkJoinPool(2);
        CountDownLatch started =
            new CountDownLatch(1);
        CountDownLatch release =
            new CountDownLatch(1);
        AtomicInteger visited = new AtomicInteger();

        Child child =
            new Child(started, release, visited);
        Parent parent = new Parent(child);

        try {
            pool.invoke(parent);
            if (!started.await(
                    3, TimeUnit.SECONDS)) {
                throw new IllegalStateException(
                    "child not started"
                );
            }

            System.out.println(
                "parentDone=" +
                parent.isCompletedNormally()
            );
            System.out.println(
                "childDoneBeforeRelease=" +
                child.isDone()
            );
            System.out.println(
                "visitedBeforeRelease=" +
                visited.get()
            );

            release.countDown();
            child.join();

            System.out.println(
                "childNormal=" +
                child.isCompletedNormally()
            );
            System.out.println(
                "visitedAfterJoin=" +
                visited.get()
            );
        } finally {
            release.countDown();
            pool.shutdown();
            pool.awaitTermination(5, TimeUnit.SECONDS);
        }
    }
}
```

```bash
javac OrphanTaskDemo.java
java OrphanTaskDemo
```

Stdout:

```text
parentDone=true
childDoneBeforeRelease=false
visitedBeforeRelease=0
childNormal=true
visitedAfterJoin=1
```

The test proves `parent` reported done **before** `child`. Only after releasing and calling `child.join()` is the work confirmed. Latches are used intentionally to reproduce the bug; this is not a production Fork/Join pattern.

## 10. Cancellation Can Mark a Task Done Without Running `compute`

`ForkJoinTask.cancel(...)` marks a task as cancelled. `isDone()` can be `true`, `isCancelled()` `true`, `isCompletedAbnormally()` `true`, and `join()` throws `CancellationException`.

Per the current `ForkJoinTask` contract, the `mayInterruptIfRunning` argument **has no effect in the default implementation**, because interruption is not how this class controls cancellation. Never assume `cancel(true)` immediately halts or rolls back every worker.

### Example 7 — `ForkCancellationDemo.java`

```java
import java.util.concurrent.CancellationException;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ForkJoinPool;
import java.util.concurrent.RecursiveTask;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicBoolean;

public class ForkCancellationDemo {
    static class Blocker extends RecursiveTask<Integer> {
        final CountDownLatch started, release;

        Blocker(
            CountDownLatch started,
            CountDownLatch release
        ) {
            this.started = started;
            this.release = release;
        }

        @Override
        protected Integer compute() {
            started.countDown();
            try {
                if (!release.await(
                        4, TimeUnit.SECONDS)) {
                    throw new IllegalStateException(
                        "timeout"
                    );
                }
            } catch (InterruptedException ex) {
                Thread.currentThread().interrupt();
                throw new IllegalStateException(ex);
            }
            return 7;
        }
    }

    public static void main(String[] args)
            throws Exception {
        ForkJoinPool pool = new ForkJoinPool(1);
        CountDownLatch started =
            new CountDownLatch(1);
        CountDownLatch release =
            new CountDownLatch(1);
        AtomicBoolean queuedRan =
            new AtomicBoolean();

        Blocker blocker =
            new Blocker(started, release);

        RecursiveTask<Integer> queued =
            new RecursiveTask<Integer>() {
                protected Integer compute() {
                    queuedRan.set(true);
                    return 9;
                }
            };

        try {
            pool.execute(blocker);
            if (!started.await(
                    3, TimeUnit.SECONDS)) {
                throw new IllegalStateException(
                    "not started"
                );
            }

            pool.execute(queued);
            System.out.println(
                "cancelled=" + queued.cancel(false)
            );

            try {
                queued.join();
            } catch (CancellationException ex) {
                System.out.println("joinCancelled=true");
            }

            release.countDown();
            System.out.println(
                "blocker=" + blocker.join()
            );
            System.out.println(
                "queuedRan=" + queuedRan.get()
            );
            System.out.println(
                "cancelStatus=" + queued.isCancelled()
            );
            System.out.println(
                "abnormal=" +
                queued.isCompletedAbnormally()
            );
        } finally {
            release.countDown();
            pool.shutdown();
            pool.awaitTermination(5, TimeUnit.SECONDS);
        }
    }
}
```

```bash
javac ForkCancellationDemo.java
java ForkCancellationDemo
```

Stdout:

```text
cancelled=true
joinCancelled=true
blocker=7
queuedRan=false
cancelStatus=true
abnormal=true
```

This proves a task can be **done/cancelled** without ever doing work. If a business job experiences cancellation, unprocessed items must be clearly classified with a retry/reconcile policy.

## 11. `get(timeout)` Does Not Automatically Cancel the Task

`Future.get(timeout,unit)` limits how long the caller waits. After `TimeoutException`, the task **can keep running** and still produce a result later.

### Example 8 — `ForkTimeoutDemo.java`

```java
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ForkJoinPool;
import java.util.concurrent.RecursiveTask;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.TimeoutException;

public class ForkTimeoutDemo {
    static class Slow extends RecursiveTask<Integer> {
        final CountDownLatch started, release;

        Slow(
            CountDownLatch started,
            CountDownLatch release
        ) {
            this.started = started;
            this.release = release;
        }

        @Override
        protected Integer compute() {
            started.countDown();
            try {
                if (!release.await(
                        4, TimeUnit.SECONDS)) {
                    throw new IllegalStateException(
                        "timeout"
                    );
                }
            } catch (InterruptedException ex) {
                Thread.currentThread().interrupt();
                throw new IllegalStateException(ex);
            }
            return 17;
        }
    }

    public static void main(String[] args)
            throws Exception {
        ForkJoinPool pool = new ForkJoinPool(1);
        CountDownLatch started =
            new CountDownLatch(1);
        CountDownLatch release =
            new CountDownLatch(1);
        Slow job = new Slow(started, release);

        try {
            pool.execute(job);
            if (!started.await(
                    3, TimeUnit.SECONDS)) {
                throw new IllegalStateException(
                    "not started"
                );
            }

            try {
                job.get(100, TimeUnit.MILLISECONDS);
            } catch (TimeoutException ex) {
                System.out.println(
                    "callerTimedOut=true"
                );
            }

            System.out.println(
                "doneAfterTimeout=" + job.isDone()
            );

            release.countDown();

            System.out.println(
                "eventually=" +
                job.get(3, TimeUnit.SECONDS)
            );
        } finally {
            release.countDown();
            pool.shutdown();
            pool.awaitTermination(5, TimeUnit.SECONDS);
        }
    }
}
```

```bash
javac ForkTimeoutDemo.java
java ForkTimeoutDemo
```

Stdout:

```text
callerTimedOut=true
doneAfterTimeout=false
eventually=17
```

`get(100ms)` times out, yet the task stays alive and yields `17` after `release`. In production, do not assume `isDone=false` always holds after every timeout because a task may finish moments later; the demo uses latches to enforce deterministic test ordering.

When a timeout means the caller no longer wants output, establish cancellation/deadline policies and version checks before publishing late results.

## 12. Properly Terminating a Private Pool

`shutdown()` tells the pool to stop accepting new tasks and finish accepted ones. `awaitTermination(timeout,unit)` waits for full pool termination; `isTerminated()` reflects final state. `awaitQuiescence` only means the pool temporarily has no running/waiting tasks per quiescence semantics; **it does not prove all expected data was submitted**.

### Example 9 — `PoolTerminationDemo.java`

```java
import java.util.concurrent.ForkJoinPool;
import java.util.concurrent.RecursiveTask;
import java.util.concurrent.RejectedExecutionException;
import java.util.concurrent.TimeUnit;

public class PoolTerminationDemo {
    static class Answer extends RecursiveTask<Integer> {
        protected Integer compute() {
            return 42;
        }
    }

    public static void main(String[] args)
            throws Exception {
        ForkJoinPool pool = new ForkJoinPool(2);
        Answer task = new Answer();

        try {
            System.out.println(
                "answer=" + pool.invoke(task)
            );
            System.out.println(
                "taskNormal=" +
                task.isCompletedNormally()
            );

            pool.shutdown();

            System.out.println(
                "shutdown=" + pool.isShutdown()
            );
            System.out.println(
                "terminated=" +
                pool.awaitTermination(
                    5, TimeUnit.SECONDS
                )
            );
            System.out.println(
                "isTerminated=" + pool.isTerminated()
            );

            try {
                pool.execute(new Answer());
            } catch (RejectedExecutionException ex) {
                System.out.println(
                    "rejectAfterShutdown=true"
                );
            }
        } finally {
            if (!pool.isShutdown()) {
                pool.shutdown();
            }
            pool.awaitTermination(5, TimeUnit.SECONDS);
        }
    }
}
```

```bash
javac PoolTerminationDemo.java
java PoolTerminationDemo
```

Stdout:

```text
answer=42
taskNormal=true
shutdown=true
terminated=true
isTerminated=true
rejectAfterShutdown=true
```

**Important limitation:** `ForkJoinPool.commonPool()` is not shut down by `shutdown()` or `shutdownNow()`; `awaitTermination` on the common pool is not proof that the pool terminated. When lifecycle control is needed, use a private pool and await termination.

`shutdownNow()` attempts to cancel/stop tasks; it does not undo data already written to files, DBs, or services. For critical business work, design **FAILED/PARTIAL/CANCELLED** states, checkpoints, and contract-driven recovery.

## 13. Stress-Testing 201 Sizes to Catch Boundary Bugs

Testing a single large array is not enough. Test `n=0`, `n=1`, `THRESHOLD-1`, `THRESHOLD`, `THRESHOLD+1`, odd `n`, non-divisible `n`, and multiple parallelism levels.

### Example 10 — `StressCoverageDemo.java`

```java
import java.util.concurrent.ForkJoinPool;
import java.util.concurrent.RecursiveTask;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicIntegerArray;

public class StressCoverageDemo {
    static class Count extends RecursiveTask<Long> {
        final int lo, hi;
        final AtomicIntegerArray visits;

        Count(
            int lo,
            int hi,
            AtomicIntegerArray visits
        ) {
            this.lo = lo;
            this.hi = hi;
            this.visits = visits;
        }

        @Override
        protected Long compute() {
            if (hi - lo <= 9) {
                long result = 0;
                for (int i = lo; i < hi; i++) {
                    visits.incrementAndGet(i);
                    result += i;
                }
                return result;
            }

            int mid = lo + (hi - lo) / 2;
            Count left =
                new Count(lo, mid, visits);

            left.fork();
            long right =
                new Count(mid, hi, visits).compute();

            return left.join() + right;
        }
    }

    public static void main(String[] args)
            throws Exception {
        ForkJoinPool pool = new ForkJoinPool(4);
        int failed = 0;

        try {
            for (int n = 0; n <= 200; n++) {
                AtomicIntegerArray visits =
                    new AtomicIntegerArray(n);

                long actual = pool.invoke(
                    new Count(0, n, visits)
                );

                long expected =
                    (long) n * (n - 1) / 2;

                if (actual != expected) {
                    failed++;
                }

                for (int i = 0; i < n; i++) {
                    if (visits.get(i) != 1) {
                        failed++;
                        break;
                    }
                }
            }

            System.out.println("cases=201");
            System.out.println(
                "failedCases=" + failed
            );
        } finally {
            pool.shutdown();
            pool.awaitTermination(5, TimeUnit.SECONDS);
        }
    }
}
```

```bash
javac StressCoverageDemo.java
java StressCoverageDemo
```

Stdout:

```text
cases=201
failedCases=0
```

201 sizes were tested with zero wrong results or missing/duplicate indices. This is not a formal proof for all inputs: combine tests across multiple thresholds, multiple parallelism levels, error injection, and partition-invariant checks.

## 14. Exception Policy: Fail-Fast or Collect-All?

When a child throws an error, define the **job's policy**:

**Fail-fast:** Exit with an error, optionally cancelling remaining work. Never return `SUCCESS` for partially processed output. Cancellation does not guarantee all running tasks are interrupted or side effects rolled back.

**Collect-all:** Every item gets a `SUCCESS`/`FAILED` outcome, all tasks are awaited/observed, and error statistics plus unfinished items are returned. If partial data is ineligible for publication, never publish it merely because some leaves succeeded.

Example application output:

```text
ItemResult:
  itemId
  status = SUCCESS | FAILED | CANCELLED
  data
  errorCode
```

This is an application-defined schema, not a built-in Java class.

When one branch's `compute` throws **before awaiting a forked sibling**, there is a risk the child remains unjoined. Use exception-safe completion ownership; if joining inside `finally`, note that an exception from `join` can mask the initial exception, so preserve primary/secondary errors per policy.

## 15. Concurrency Testing Practices to Avoid

### 15.1. Using `Thread.sleep` and Guessing a Task Finished

`Thread.sleep(100)` is not synchronization; CPU speed, GC, and thread scheduling make tests flaky. Use `join()` or `get(timeout)`, and `CountDownLatch`/barriers in tests reproducing races.

### 15.2. Comparing `System.out.println` Order Across Leaves

Fork/Join uses work stealing, so execution order is non-deterministic. Store outputs by ID/index and verify the result set; never hardcode log ordering as expected output.

### 15.3. Counting Leaves Without Knowing Which Leaves Ran

One leaf running twice and another skipped can yield the same total leaf-callback count. Instrument per ID/item.

### 15.4. Using `getQueuedTaskCount` as Business Coverage

`getQueuedTaskCount`/`getStealCount` are operational/scheduler metrics, not lists of processed items. Never use them to prove "nothing was missed."

### 15.5. Having `RecursiveAction` Write to an Unsynchronized `ArrayList`

`ArrayList` is not thread-safe. If leaves write to a shared collection, use a concurrent structure or proper synchronization; even better, have each leaf write to disjoint output regions whenever possible.

### 15.6. Nesting Slow I/O or Long Lock Waits Inside `ForkJoinTask`

Fork/Join suits splittable and mergeable work, and does not guarantee compensating for arbitrary external blocking. If blocking is unavoidable, study `ForkJoinPool.ManagedBlocker` and choose appropriate executors. Latches in demos are merely test-coordination tools with timeouts/`finally`, not production patterns.

## 16. `CountedCompleter` and Complex Completion

`CountedCompleter` supports task graphs with **pending completion counts**. If used:

- Verify pending count matches the exact number of branches needing completion.
- Ensure every branch follows the completion protocol properly.
- Propagate or record exceptions per contract.
- Never substitute root completion for data coverage.
- Test individual task/item IDs and failures occurring mid-decrement.

If a problem can be written using `RecursiveTask` by forking one branch, computing the other, and joining the forked branch, the simpler pattern is easier to verify. Do not pick `CountedCompleter` merely to avoid writing `join`.

## 17. Minimum Testing Matrix

| Test | Expectation |
| --- | --- |
| Empty input | Zero items processed, no index errors |
| Single-element input | Single item processed once |
| `THRESHOLD±1` | Splitting progresses properly |
| Odd sizes | No skipped or duplicated midpoint |
| Parallelism 1, 2, 4 | Consistent output and coverage |
| Normal `RecursiveTask` | `isCompletedNormally=true` and correct result |
| Normal `RecursiveAction` | All output regions completely written |
| Async `execute` | Not considered finished before waiting |
| `join` | Awaits completion and returns right result |
| Task throws exception | `isDone=true`, `isCompletedAbnormally=true` |
| `join`/`get` exception | Unchecked vs `ExecutionException` |
| Multiple tasks, one failure | Observe all 3 tasks without hiding errors |
| Parent forgets `join` | Parent done before child |
| Queued cancellation | Done/cancelled without running `compute` |
| `get(timeout)` | Caller times out; task may keep running |
| `shutdown` + `awaitTermination` | Private pool stopped |
| Stress `n=0..200` | No missing/duplicate items |
| Exception between `fork` and `join` | Sibling handled per policy |
| Partial output | Never mistaken for full success |

## 18. Common Mistakes

1. **Forgetting to join a child:** Parent can finish while child still runs. Fix with explicit ownership for every fork.
2. **Treating `isDone` as success:** Failures and cancellations are also done. Check `isCompletedNormally`.
3. **Believing `pool.invoke(root)` always waits for all descendants:** Not if the root has a bug forgetting children.
4. **Checking only a sum:** Use per-item coverage to catch skips/duplicates.
5. **Wrong `mid` boundaries:** Use `[lo,mid)` and `[mid,hi)`, and test boundaries.
6. **Missing base case:** Recursion never stops or fails to shrink.
7. **Swallowing exceptions in leaves:** Job may return partial results as success.
8. **First error halting the join loop:** Other tasks go unawaited/unobserved.
9. **Assuming `invokeAll` on error means all children finished:** The API does not promise every child succeeded.
10. **Equating cancelled with completed work:** A task can be cancelled before `compute` runs.
11. **Equating timeout with cancellation:** `get(timeout)` does not automatically stop the task.
12. **Calling `shutdown` without `awaitTermination`:** Private pools may still be running.
13. **Calling `commonPool.shutdown` to wait:** The common pool does not shut down that way.
14. **Using quiescence as proof of complete input:** Does not prove all items were submitted.
15. **Using `sleep` in tests:** Gives no scheduling guarantees; use latches/joins.
16. **Relying on worker log order:** Work stealing makes no ordering promises.
17. **Counting total leaves only:** Does not reveal which leaf/index was skipped.
18. **Overlapping writes to arrays/collections across workers:** Causes races and lost data.
19. **Exception before `sibling.join`:** Forked sibling may remain unawaited.
20. **Treating `shutdownNow` as rollback:** Prior side effects are not undone.
21. **Reusing a completed task as a fresh task:** Create a new task for each execution.
22. **Substituting scheduler metrics for invariants:** Measure exact item IDs.
23. **Putting long I/O inside Fork/Join workers:** Degrades performance and liveness.
24. **Checking only root normal status:** Still verify business outputs and coverage.

## 19. Review Checklist

1. Is the expected number of input items/IDs known?
2. Are there proper base cases for `n=0` and `n=1`?
3. Are the two subranges disjoint and covering the exact parent range?
4. Does every forked branch have a clear join or completion owner?
5. How are exceptions occurring between `fork` and `join` handled?
6. Does the caller await the root via appropriate `invoke`/`join`/`get`?
7. Are `done`, `normal`, `abnormal`, and `cancelled` distinguished?
8. Are all necessary exceptions propagated/collected?
9. Are fail-fast and collect-all policies clearly distinguished?
10. Are per-ID visit counts asserted accurately?
11. Are results compared against an independent reference?
12. Are odd `n` and `threshold±1` tested?
13. Are `parallelism=1` and `>1` tested?
14. Are flaky tests avoided by using latches/joins instead of `sleep`?
15. Are caller timeouts handled without assuming the task stopped?
16. Are private pools managed with `shutdown`/`awaitTermination`?
17. Are misunderstandings around common pool shutdown avoided?
18. Are partial data and side effects handled upon error/cancellation?
19. If using `CountedCompleter`, is the pending count tested?
20. Is using scheduler counters to claim business success avoided?

## 20. Review Questions

**1.** Does `root.isDone()` being `true` guarantee every child finished?

**Answer:** No, if the root forgot to join child tasks.

**2.** Does `task.isDone()` being `true` guarantee success?

**Answer:** No; it may have failed or been cancelled.

**3.** What tells you whether a task finished normally?

**Answer:** `isCompletedNormally()`.

**4.** How do `join` and `get` differ when a task throws an unchecked exception?

**Answer:** `join` throws the unchecked exception directly, while `get` typically wraps it in `ExecutionException`.

**5.** Why not compare only a sum?

**Answer:** Missing and duplicate elements can cancel out in some problems.

**6.** How do you properly partition `[lo,hi)`?

**Answer:** `[lo,mid)` and `[mid,hi)`.

**7.** When one branch throws before joining its sibling, what is the risk?

**Answer:** The sibling may remain unawaited and its error missed.

**8.** Does `invokeAll` throwing an error mean every child ran successfully?

**Answer:** No.

**9.** Can a task cancelled before running have `isDone=true`?

**Answer:** Yes.

**10.** Does `get(timeout)` stop the task automatically?

**Answer:** No.

**11.** Does `shutdown()` wait until the pool has completely stopped?

**Answer:** No; follow `shutdown` with `awaitTermination` for private pools.

**12.** Does `commonPool.shutdown` work like on a private pool?

**Answer:** No.

**13.** Does `isQuiescent` prove enough items were submitted?

**Answer:** No.

**14.** Why is `CountDownLatch` better than `sleep` for testing races?

**Answer:** It intentionally coordinates the exact observation point.

**15.** How do you prove each item was processed exactly once?

**Answer:** Check `visits[i]==1` for every index/ID.

**16.** Why should leaf log order not be an expected test output?

**Answer:** Work-stealing does not guarantee execution order.

**17.** If a task finishes normally yet its output is missing items, may it report `SUCCESS`?

**Answer:** No; business invariants must be verified.

**18.** Why not use `getQueuedTaskCount` instead of coverage checks?

**Answer:** That is a scheduler metric, not a record of processed items.

**19.** When a leaf fails, what are the two primary policies?

**Answer:** Fail-fast or collect-all with explicit partial/error status.

**20.** Why test sizes around the threshold?

**Answer:** To catch range-splitting, midpoint, and base-case bugs.

## 21. Official, Currently Applicable Oracle Documentation

- [`ForkJoinTask` — Oracle Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/concurrent/ForkJoinTask.html): `fork`, `join`, `invoke`, `get`, `isDone`, `isCompletedNormally`, `isCompletedAbnormally`, `cancel`.
- [`ForkJoinPool` — Oracle Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/concurrent/ForkJoinPool.html): `invoke`, `execute`, `submit`, `shutdown`, `awaitTermination`, `awaitQuiescence`, and the common pool.
- [`RecursiveTask` — Oracle Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/concurrent/RecursiveTask.html): recursive tasks returning results.
- [`RecursiveAction` — Oracle Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/concurrent/RecursiveAction.html): recursive tasks returning `void`.
- [`CountedCompleter` — Oracle Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/concurrent/CountedCompleter.html): pending counts and completion rules.
- [`Future` — Oracle Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/concurrent/Future.html): timeouts, cancellation, and errors.
- [`AtomicIntegerArray` — Oracle Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/concurrent/atomic/AtomicIntegerArray.html): concurrency-safe index instrumentation.

**Remember:** The three things to verify in Fork/Join are **proper termination**, **observed exceptions/cancellations**, and **no missed or duplicate items**. A done root, terminated pool, or quiescent pool does not prove those three by itself. Use disjoint partitions, clear join ownership, transparent error policies, and per-item coverage tests to know results are truly complete.