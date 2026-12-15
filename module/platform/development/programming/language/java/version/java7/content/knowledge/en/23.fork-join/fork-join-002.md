# Java 7 — Fork/Join: ForkJoinPool and the Work-Stealing Mechanism

## 1. What Will You Understand After This Lesson?

`ForkJoinPool` belongs to `java.util.concurrent`, was introduced in Java 7, and **remains a current parallel processing mechanism on Java 17+**. Its defining feature is *work-stealing*: when a worker runs out of tasks, it can look for and take work from another worker's task queue, dynamically balancing load for splittable computations.

This lesson focuses on `ForkJoinPool` itself and the work-stealing mechanism; you will:

1. Explain the problem work-stealing solves and distinguish **thread**, **task**, **worker**, **pool**, and **parallelism**.
2. Distinguish **splittable CPU-bound work** from I/O or long-blocking tasks that are unsuitable.
3. Understand a worker's local queue, default LIFO-like behavior on fork/join, and how other workers *steal* tasks.
4. Explain the workflow of **forking one branch, computing the other, then joining** instead of spawning unbounded threads.
5. Use `ForkJoinPool`, `ForkJoinTask`, `RecursiveTask<V>`, and `RecursiveAction`.
6. Use `invoke`, `submit`, `execute`, `fork`, and `join` in the right context.
7. Distinguish `join()` from `Future.get()` regarding errors, interruption, and timeouts.
8. Know how to choose a **splitting threshold (threshold/granularity)** based on computation cost and benchmarking.
9. Distinguish a private pool from `ForkJoinPool.commonPool()`, lifecycle, and the impact of sharing it with parallel streams/`CompletableFuture`.
10. Understand that `asyncMode=true` enables **local FIFO scheduling for event-style forked tasks that are never joined**, not "enabling async across all of Java."
11. Read `getStealCount()`, `getQueuedTaskCount()`, and `getQueuedSubmissionCount()` and know they are **estimates**, not for asserting a fixed number of steals.
12. Understand the consequences when tasks block on I/O/synchronization and the limited role of `ForkJoinPool.ManagedBlocker`.
13. Manage exceptions, cancellation, shutdown, data correctness, and memory visibility.
14. Run Java 17+ programs and verify against tested stdout.

**Parent topic:** Fork/Join. **Direct topic:** ForkJoinPool and the work-stealing mechanism. All core APIs remain usable on modern Java; Java 17 examples do not recommend deprecated APIs.

## 2. Why Does Fork/Join Exist?

Suppose you need to sum an array of 10 million integers, analyze millions of pixels, search a tree structure, or perform a transformation on **independent** data regions.

Sequential approach:

```text
One thread:
  [entire dataset] ----------------> [result]
```

Divide-and-conquer approach:

```text
                    [initial array]
                   /               \
             [left half]         [right half]
             /       \           /        \
         [block A] [block B] [block C]  [block D]
             \       /           \        /
             [left sum]         [right sum]
                   \               /
                     [final sum]
```

With Fork/Join, **a new OS thread is not created for each block**. Blocks are lightweight `ForkJoinTask`s processed by a coordinated number of workers in a `ForkJoinPool`.

### 2.1. Three Conditions That Make the Model Suitable

- **Splittable:** a large problem decomposes into relatively independent subproblems.
- **Has a stopping point:** below a threshold size, compute sequentially instead of forking further.
- **Has a valid combine operation:** results from independent regions can be combined into the final result.

A task that cannot be split or spends most of its time waiting on network/disk/DB will not necessarily benefit from ForkJoinPool.

### 2.2. Concurrency vs. Parallelism

**Concurrency:** multiple tasks exist and make interleaved progress; they do not necessarily execute at the exact same instant.

**Parallelism:** multiple computations execute across CPU cores at the exact same time.

ForkJoinPool provides concurrency/scheduling mechanisms that exploit parallelism when conditions allow. Results remain correct and still run on a single-core machine, though that does not mean it is always faster than sequential execution.

## 3. The ForkJoinPool Model

`ForkJoinPool` is an `ExecutorService` specialized for managing `ForkJoinTask`s. Components:

| Component | Role |
| --- | --- |
| `ForkJoinPool` | Accepts submissions, manages workers, scheduling, and metrics |
| `ForkJoinWorkerThread` | Worker thread executing tasks |
| `ForkJoinTask<V>` | Lightweight task with result/lifecycle, supporting fork/join |
| `RecursiveTask<V>` | Recursive task **with a return value** |
| `RecursiveAction` | Recursive task **without a return result** |
| `CountedCompleter<T>` | Completion mechanism with multi-task dependencies, suited for advanced patterns |
| `commonPool()` | JVM-wide shared pool configured by runtime |
| `parallelism` | Target parallelism level, **not simply task count** |
| `getStealCount()` | Number of tasks executed by another worker (estimate) |

**Task ≠ thread.** There can be tens of thousands of tasks with only a few workers. How work is split and scheduled depends on the pool, CPU availability, blocking, and runtime.

### 3.1. The Pool Does Not Guarantee Exactly N Threads at All Times

`new ForkJoinPool(4)` sets **target parallelism=4**. This does not mean exactly 4 threads are created immediately; worker threads are created, activated, or parked based on work demand. In certain managed blocking situations, the pool may use compensation; do not rely on count=4 as an invariant of the live thread count at every instant.

### 3.2. Common Mechanism: Workers Find Their Own Work

A worker can:

1. Take a task from its own queue.
2. Run that task.
3. When a task `fork`s subtasks, add those subtasks to the appropriate queue.
4. If the worker runs out of work, look for available tasks from other workers or external submissions.
5. While waiting on a `join`, help execute tasks to assist overall progress.
6. If no work remains available, wait until new work arrives.

Having a worker **take work from another worker's queue** is *work-stealing*. It reduces the need to funnel every task through a single shared queue and helps balance load when computation branches have uneven lengths.

## 4. How Is Work-Stealing Visualized?

Suppose the pool has workers W1, W2, W3:

```text
W1: computing left branch
    local tasks: [A][B][C]

W2: computing right branch
    local tasks: [D]

W3: finished previous branch and is idle
    local tasks: []

                 ┌─────────────┐
W3 seeks work -->│ W1's deque  │ ---> takes a stealable task
                 └─────────────┘

W1 and W3 can process different branches.
```

A `fork` usually does **not** force a task to run immediately on another thread. It makes the task eligible for scheduling. The worker that created the task may run it later, or another worker may pick it up when needed.

### 4.1. Why Is a Deque (Double-Ended Queue) Useful?

In the default fork/join model:

- The worker owning the queue normally processes local work in **LIFO** order at one end (close to the call stack, prioritizing newly created work).
- A stealing worker normally takes from the **opposite end** to reduce contention and typically steals a branch that may be large enough.
- Behavior of external submissions and other scheduling modes does not have to mirror worker queues identically.

This is a **mental model**, not a public API letting you manage both ends of the deque directly. Do not assume task A always finishes before B or that the steal count is fixed; concurrent scheduling is non-deterministic.

### 4.2. Why Is Local LIFO Often Good for Divide and Conquer?

When a task splits into left/right, executes one branch right away, and forks the other, related data often stays warm in cache. Processing close to the current recursion tree reduces overhead compared to round-tripping every task through a global queue.

An idle worker can steal an unstarted branch. If that branch is large enough, it can split further into subtasks; hence work-stealing suits unbalanced task trees.

### 4.3. Work-Stealing Does Not Guarantee Steals Occur

If there is only one worker, or tasks finish too fast before another worker becomes idle, **zero steals may occur**. Do not write a test like:

```java
if (pool.getStealCount() == 0)
    throw new AssertionError("ForkJoinPool broken");
```

This is an **anti-pattern**. A steal count of 0 can be completely normal. Instead of forcing a steal count, check **computation results, absence of data races, completion status, and measured performance**.

## 5. Lifecycle of a ForkJoinTask

A task is created, submitted/forked, executed, and then completes normally or abnormally:

```text
NEW TASK
   |
   +-- pool.invoke(task) --------> starts/waits ---> RESULT
   |
   +-- pool.submit(task) --------> Future/ForkJoinTask
   |                                   |
   |                              get()/join()
   |
   +-- task.fork() --------------> queued/eligible
                                       |
                              compute()/run()
                                       |
                           normal / exception / cancellation
```

Methods:

- `fork()`: arranges for the task to execute asynchronously in the enclosing computation's pool (or the common pool if not inside a pool).
- `join()`: waits for the task to finish and returns the result or throws an unchecked exception.
- `invoke()`: starts the task (possibly on the current thread) and awaits its result.
- `invokeAll(...)`: forks/joins a group of tasks per contract.
- `isDone()`: finished in some way, **including cancelled or failed**.
- `isCompletedNormally()`, `isCompletedAbnormally()`, `isCancelled()`: distinguish outcomes.

A `ForkJoinTask` can contain subtasks across many levels. Algorithm design must ensure each task reaches completion or reports errors clearly.

### 5.1. Why Not Fork Everything and Wait Immediately?

```java
right.fork();
return right.join();
```

This illustrative snippet is inefficient: forking and immediately joining without doing other useful work can add pointless scheduling overhead. In a two-branch split, typically:

```java
left.fork();
R rightValue = right.compute();
R leftValue  = left.join();
return combine(leftValue, rightValue);
```

This is **Java-like pseudocode**: `R` and `combine` are illustrative symbols, not a standalone compilable class. One branch is forked, the other is computed directly, and then the results are joined. This utilizes the current worker and gives the forked branch a chance to be stolen.

## 6. RecursiveTask<V> — Computations Returning a Result

`RecursiveTask<V>` extends `ForkJoinTask<V>`. You override:

```java
@Override
protected V compute() {
    // If small: compute sequentially and return.
    // If large: fork, compute the other branch, join, combine.
}
```

This is a **generic illustrative snippet**, not a standalone compilable class. In a full program, `V` is replaced by a concrete type, such as `Long`.

### 6.1. Correct Divide-and-Conquer Pattern

```text
compute(range):
   if range.size <= THRESHOLD:
       return sequential(range)
   mid = middle(range)
   left  = new Task(leftRange)
   right = new Task(rightRange)
   left.fork()
   rightResult = right.compute()
   leftResult  = left.join()
   return combine(leftResult,rightResult)
```

Characteristics:

1. **Has a threshold** so tasks are not spawned indefinitely.
2. Branches operate on **independent or read-only data**.
3. `fork()` creates work that another worker can process.
4. `join()` retrieves the result after the task completes, without reading shared results before completion.
5. The combine function uses an operation matching business semantics.

For sum, the two halves do not overlap and addition is associative when free of side effects. For floating-point, summation order can affect rounding error (see section 25).

## 7. Program A — RecursiveSumDemo.java

This program sums integers from 1 to 100,000 using a pool with target parallelism 4. Each leaf processes at most 1,000 elements. Subtasks are counted with `AtomicInteger` to verify the binary-split tree structure; it does **not** count threads.

```java
import java.util.concurrent.ForkJoinPool;
import java.util.concurrent.RecursiveTask;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicInteger;

public final class RecursiveSumDemo {
    static final class SumTask extends RecursiveTask<Long> {
        static final AtomicInteger created = new AtomicInteger();

        final long[] values;
        final int from, to, threshold;

        SumTask(long[] v, int f, int t, int cutoff) {
            values = v;
            from = f;
            to = t;
            threshold = cutoff;
            created.incrementAndGet();
        }

        protected Long compute() {
            if (to - from <= threshold) {
                long sum = 0;
                for (int i = from; i < to; i++) sum += values[i];
                return sum;
            }

            int mid = (from + to) >>> 1;
            SumTask left = new SumTask(
                    values, from, mid, threshold);
            SumTask right = new SumTask(
                    values, mid, to, threshold);

            left.fork();
            long rightValue = right.compute();
            return rightValue + left.join();
        }
    }

    public static void main(String[] args) throws Exception {
        long[] data = new long[100000];
        for (int i = 0; i < data.length; i++) data[i] = i + 1L;

        ForkJoinPool pool = new ForkJoinPool(4);
        try {
            long actual = pool.invoke(
                    new SumTask(data, 0, data.length, 1000));
            long expected = (long) data.length *
                    (data.length + 1) / 2;

            System.out.println("actual=" + actual);
            System.out.println("expected=" + expected);
            System.out.println("matches=" + (actual == expected));
            System.out.println("tasksCreated=" +
                    SumTask.created.get());
            System.out.println("parallelism=" +
                    pool.getParallelism());
        } finally {
            pool.shutdown();
            if (!pool.awaitTermination(5, TimeUnit.SECONDS))
                throw new IllegalStateException(
                        "pool not terminated");
        }
    }
}
```

Compile and run:

```bash
javac --release 17 -encoding UTF-8 RecursiveSumDemo.java
java RecursiveSumDemo
```

**Verified stdout:**

```text
actual=5000050000
expected=5000050000
matches=true
tasksCreated=255
parallelism=4
```

### 7.1. Why Is the Result 5,000,050,000?

Formula for the sum from 1 to N:

\[
\sum_{i=1}^{N}i = \frac{N(N+1)}{2}
\]

With N=100,000 → 5,000,050,000, which exceeds `Integer.MAX_VALUE`, so `long` and `RecursiveTask<Long>` are used. In the formula, cast `(long) data.length` **before multiplication** so `int` arithmetic does not overflow.

### 7.2. Why Are There 255 Tasks?

Each split halves until a leaf is ≤ 1,000 elements. For 100,000 elements:

- 7 levels of splitting are needed: 100,000 / 2⁷ ≈ 781.25.
- There are 128 leaves, each with at most 1,000 elements.
- A full binary tree has 127 internal nodes.
- Total task objects: 128 + 127 = **255**.

This number reflects the **deterministic tree decomposition of the code**, not the number of stolen tasks or workers that ran.

### 7.3. Where Is Work-Stealing Happening?

`left.fork()` makes the left task available for the pool to process. The current worker proceeds with `right.compute()`. Another idle worker may steal the left work; if not, the current worker can still process it when `left.join()` is needed. Thus the code is correct **whether steals happen or not**.

### 7.4. Why Shouldn't Tasks Write to a Shared long sum?

If leaves all write `sharedSum += localSum`, there is a data race unless synchronized. In the `RecursiveTask` pattern, each leaf returns its own result and the parent combines after `join`; no shared mutable sum is needed. This is an advantage for correctness.

### 7.5. Why Can't the Threshold Always Be 1000?

1,000 is merely an illustrative value. With very cheap operations, too small a threshold makes task creation/scheduling overhead outweigh parallel gains. With heavy per-element computation, the threshold can be smaller. Benchmark with real data, CPU, and JVM.

## 8. RecursiveAction — Splittable Tasks Without Returning a Result

`RecursiveAction` is a `ForkJoinTask<Void>` for processing logic that returns no data. For example, transforming an array **across non-overlapping regions**.

Principles:

- Each task modifies only its own region.
- Child regions must be disjoint to avoid data races.
- The parent waits via `join` before treating the full transformation as finished.
- Do not read an array currently being modified by workers without synchronization/completion.
- Use a threshold so you do not create a task per character in large workloads.

## 9. Program B — RecursiveActionDemo.java

```java
import java.util.concurrent.*;
import java.util.concurrent.atomic.AtomicInteger;

public final class RecursiveActionDemo {
    static final class UpperAction extends RecursiveAction {
        static final AtomicInteger leaves = new AtomicInteger();

        final char[] arr;
        final int from, to;

        UpperAction(char[] a, int f, int t) {
            arr = a;
            from = f;
            to = t;
        }

        protected void compute() {
            if (to - from <= 2) {
                leaves.incrementAndGet();
                for (int i = from; i < to; i++)
                    arr[i] = Character.toUpperCase(arr[i]);
                return;
            }

            int mid = (from + to) >>> 1;
            UpperAction left = new UpperAction(arr, from, mid);
            UpperAction right = new UpperAction(arr, mid, to);

            left.fork();
            right.compute();
            left.join();
        }
    }

    public static void main(String[] args) throws Exception {
        char[] data = "forkjoin".toCharArray();
        ForkJoinPool pool = new ForkJoinPool(2);

        try {
            pool.invoke(new UpperAction(data, 0, data.length));
            System.out.println("result=" + new String(data));
            System.out.println("leaves=" + UpperAction.leaves.get());
            System.out.println("length=" + data.length);
        } finally {
            pool.shutdown();
            if (!pool.awaitTermination(5, TimeUnit.SECONDS))
                throw new IllegalStateException();
        }
    }
}
```

Run:

```bash
javac --release 17 -encoding UTF-8 RecursiveActionDemo.java
java RecursiveActionDemo
```

**Verified stdout:**

```text
result=FORKJOIN
leaves=4
length=8
```

### 9.1. Correctness Through Non-Overlapping Regions

The 8-character array is split into 4 leaves of 2 characters each. The left and right tasks receive ranges `[from,mid)` and `[mid,to)`, so they never modify shared indices. After `pool.invoke(...)`, all required tasks have completed; only then does main print the uppercased array.

**Example limitation:** `Character.toUpperCase(char)` illustrates ASCII `forkjoin`. Full Unicode case folding can change code point/character counts; do not use this simple transformation as a general-purpose Unicode text processor.

## 10. Fork, Compute, Join: Choosing the Right Order

Common pattern:

```java
left.fork();
Result rightResult = right.compute();
Result leftResult = left.join();
return combine(leftResult, rightResult);
```

This is pseudocode; `Result`/`combine` must be defined in a real program. Idea: fork one branch, compute the other on the current worker, then join.

### 10.1. Why Is Forking Both Branches Often Unnecessary?

```java
left.fork();
right.fork();
return left.join() + right.join();
```

This is an arithmetic illustrative snippet. It can work, but it adds scheduling overhead for both branches even though the current worker could directly compute one branch. In divide and conquer, **fork one, compute one, join one** is usually preferred.

### 10.2. Join Is Not an Unconditional Sleep

`ForkJoinTask.join()` can cause the worker to **assist in executing related work** instead of passively waiting. JDK documentation designs the mechanism so joining tasks in the pool is more efficient than waiting on a regular `Future.get`.

However, it does not guarantee every dependency graph will make progress. Deadlock can still occur if the design has cyclic waits, holds a lock then joins a task needing that lock, or has unmanaged external blocking.

### 10.3. Join in a Sensible Order

With multiple forked subtasks, Javadoc advises joining newer/more recently forked tasks in an order aligned with the recursion stack in certain cases to leverage local queues. Still, **correctness of the result** must not depend on a specific execution schedule.

## 11. Threshold/Granularity Is Central to Performance

A common issue: "I used ForkJoinPool, so why is my program slower?"

Total time is not just computation:

```text
Total cost ≈ useful computation
           + task creation
           + scheduling/stealing
           + synchronization/join
           + memory/cache/GC overhead
```

If you create a task for the tiniest element, overhead can overwhelm the actual work. Conversely, if the threshold is too large, there are too few tasks to distribute across workers and load imbalance easily arises.

### 11.1. How to Choose a Threshold?

- Start with a reliable **sequential baseline**.
- Measure the cost of processing one leaf.
- Pick a threshold that creates enough tasks to utilize cores without generating excessive task counts.
- Consider runtime skew across branches: uneven branches are where work-stealing helps.
- Use varying data sizes and CPU counts, warm up/JIT, and avoid drawing conclusions from a single run.
- Measure throughput, latency, GC, memory, context switching, and *estimated* steal count.

**There is no 1,000 or 10,000 threshold that is right for every problem.** Threshold is a design/benchmarking decision.

## 12. Program C — ThresholdGranularityDemo.java

The same sum 1..16 with two different thresholds: threshold 16 computes directly in a single leaf; threshold 2 creates 8 leaves. The results must be equal, while the task counts differ.

```java
import java.util.concurrent.*;
import java.util.concurrent.atomic.AtomicInteger;

public final class ThresholdGranularityDemo {
    static final class Sum extends RecursiveTask<Integer> {
        final int lo, hi, cutoff;
        final AtomicInteger leaves;

        Sum(int a, int b, int c, AtomicInteger l) {
            lo = a;
            hi = b;
            cutoff = c;
            leaves = l;
        }

        protected Integer compute() {
            if (hi - lo <= cutoff) {
                leaves.incrementAndGet();
                int s = 0;
                for (int i = lo; i < hi; i++) s += i;
                return s;
            }

            int mid = (lo + hi) >>> 1;
            Sum l = new Sum(lo, mid, cutoff, leaves);
            Sum r = new Sum(mid, hi, cutoff, leaves);

            l.fork();
            int result = r.compute();
            return result + l.join();
        }
    }

    public static void main(String[] args) throws Exception {
        ForkJoinPool pool = new ForkJoinPool(2);
        try {
            AtomicInteger coarse = new AtomicInteger();
            AtomicInteger fine = new AtomicInteger();

            int sumCoarse = pool.invoke(
                    new Sum(1, 17, 16, coarse));
            int sumFine = pool.invoke(
                    new Sum(1, 17, 2, fine));

            System.out.println("coarseSum=" + sumCoarse);
            System.out.println("coarseLeaves=" + coarse.get());
            System.out.println("fineSum=" + sumFine);
            System.out.println("fineLeaves=" + fine.get());
            System.out.println("sameResult=" +
                    (sumCoarse == sumFine));
        } finally {
            pool.shutdown();
            if (!pool.awaitTermination(5, TimeUnit.SECONDS))
                throw new IllegalStateException();
        }
    }
}
```

Run:

```bash
javac --release 17 -encoding UTF-8 ThresholdGranularityDemo.java
java ThresholdGranularityDemo
```

**Verified stdout:**

```text
coarseSum=136
coarseLeaves=1
fineSum=136
fineLeaves=8
sameResult=true
```

### 12.1. Lessons Learned

Task granularity affects the **number of leaves**, and therefore typically affects overhead. Yet the correct result remains 136. Do not infer "8 leaves is faster than 1 leaf" from this program; it **does not measure throughput**. With only 16 numbers, running sequentially is usually simpler and more appropriate.

### 12.2. Avoiding Uncontrolled Tree Growth

With too small a threshold, task count can grow proportionally to `O(N / threshold)`. Even with a finite number of workers, tasks still consume objects, queues, cache, and GC. You must have a base case and not fork subproblems smaller than acceptable scheduling cost.

## 13. Three Entry APIs to the Pool: invoke, submit, execute

| ForkJoinPool API | Semantics | When to Use |
| --- | --- | --- |
| `invoke(task)` | Starts task, **waits for completion**, and returns result or error | Main/entry point wanting the result immediately |
| `submit(task)` | Places task into pool, returns `ForkJoinTask`/`Future` to await later | Want to keep a handle and possibly do other work |
| `execute(task)` | Schedules execution, returns no result handle | Fire-and-track via a separate signal/application state |
| `ForkJoinTask.fork()` | Inside a task, schedules a subtask for the pool to process | Split work inside `compute()` |
| `ForkJoinTask.join()` | Waits for subtask and gets its result | Combine results of forked branches |

**Context difference:** From a thread outside the pool, typically `pool.invoke/submit/execute`; inside a fork/join computation, typically `fork/join`.

### 13.1. Do Not Use execute and Forget Results/Errors

`execute(Runnable)` does not return a `Future`. If the application needs to know when it finishes or whether an error occurred, use `submit`/`invoke` or a separate synchronization/application result mechanism. Avoid "fire-and-forget" on critical work without monitoring.

## 14. Program D — PoolExecutionApiDemo.java

```java
import java.util.concurrent.*;

public final class PoolExecutionApiDemo {
    public static void main(String[] args) throws Exception {
        ForkJoinPool pool = new ForkJoinPool(2);
        try {
            RecursiveTask<Integer> task =
                    new RecursiveTask<>() {
                protected Integer compute() {
                    return 20 + 22;
                }
            };

            int invoked = pool.invoke(task);

            Future<String> future =
                    pool.submit(() -> "submitted");

            CountDownLatch finished = new CountDownLatch(1);
            pool.execute(finished::countDown);
            boolean executeDone =
                    finished.await(5, TimeUnit.SECONDS);

            boolean inside = pool.submit(
                    () -> ForkJoinTask.getPool() == pool)
                    .get(5, TimeUnit.SECONDS);

            System.out.println("invokeResult=" + invoked);
            System.out.println("submitResult=" +
                    future.get(5, TimeUnit.SECONDS));
            System.out.println("executeCompleted=" + executeDone);
            System.out.println("insidePool=" + inside);
            System.out.println("mainInsidePool=" +
                    ForkJoinTask.inForkJoinPool());
        } finally {
            pool.shutdown();
            if (!pool.awaitTermination(5, TimeUnit.SECONDS))
                throw new IllegalStateException();
        }
    }
}
```

Run:

```bash
javac --release 17 -encoding UTF-8 PoolExecutionApiDemo.java
java PoolExecutionApiDemo
```

**Verified stdout:**

```text
invokeResult=42
submitResult=submitted
executeCompleted=true
insidePool=true
mainInsidePool=false
```

### 14.1. Meaning of inForkJoinPool

`ForkJoinTask.inForkJoinPool()` indicates whether the current thread is a `ForkJoinWorkerThread` executing a computation inside a pool. On the demo's main thread, it is false; inside a callable executed by the pool, it is true.

### 14.2. Future from submit

`submit` has overloads for `ForkJoinTask`, `Callable`, and `Runnable`. When you need to wait with a timeout or distinguish `ExecutionException`, use `Future.get(timeout,unit)`. For `ForkJoinTask`, `join` is the primary mechanism inside recursive algorithms.

## 15. Default Scheduling and asyncMode

`ForkJoinPool` has the constructor:

```java
new ForkJoinPool(
    parallelism,
    ForkJoinPool.defaultForkJoinWorkerThreadFactory,
    null,
    asyncMode);
```

This is an illustrative snippet; `parallelism` must be a valid number >0, and `asyncMode` is a boolean.

`asyncMode=false` (default):
- Scheduling for forked tasks typically behaves like a **local stack / LIFO**.
- Fits the fork → compute → join pattern of divide and conquer.

`asyncMode=true`:
- Enables **local FIFO scheduling** for *forked tasks that are never joined*.
- Described by Javadoc as potentially suitable for **event-style asynchronous tasks**.
- **Does not turn the pool into a nonblocking I/O framework**.
- Does not promise global FIFO across all workers/submissions, nor does it make `Future.get()` nonblocking.
- Do not set it to true hoping every recursive computation will run faster.

### 15.1. Why Not Use asyncMode as a General Performance Switch?

Local FIFO and LIFO have trade-offs in locality, depth-first behavior, and latency across different task types. Choosing a mode must be based on **workload type**, not because "async sounds more modern."

## 16. Program E — AsyncModeDemo.java

```java
import java.util.concurrent.*;

public final class AsyncModeDemo {
    public static void main(String[] args) throws Exception {
        ForkJoinPool regular = new ForkJoinPool(2);

        ForkJoinPool async = new ForkJoinPool(
            2,
            ForkJoinPool.defaultForkJoinWorkerThreadFactory,
            null,
            true);

        try {
            System.out.println("regularAsyncMode=" +
                    regular.getAsyncMode());
            System.out.println("eventAsyncMode=" +
                    async.getAsyncMode());
            System.out.println("regularParallelism=" +
                    regular.getParallelism());
            System.out.println("eventParallelism=" +
                    async.getParallelism());
            System.out.println("eventResult=" +
                    async.submit(() -> 6 * 7)
                         .get(5, TimeUnit.SECONDS));
        } finally {
            regular.shutdown();
            async.shutdown();
            if (!regular.awaitTermination(5, TimeUnit.SECONDS) ||
                !async.awaitTermination(5, TimeUnit.SECONDS))
                throw new IllegalStateException();
        }
    }
}
```

Run:

```bash
javac --release 17 -encoding UTF-8 AsyncModeDemo.java
java AsyncModeDemo
```

**Verified stdout:**

```text
regularAsyncMode=false
eventAsyncMode=true
regularParallelism=2
eventParallelism=2
eventResult=42
```

The result `getAsyncMode=true` only confirms the configured mode; it does not prove a global execution order. Do not assert that "a task submitted earlier always runs earlier" because work-stealing and concurrency can change completion order.

## 17. Metrics: Observing Work-Stealing Without Fabricating Numbers

`ForkJoinPool` provides these metrics:

| Method | Meaning | Caveat |
| --- | --- | --- |
| `getParallelism()` | Target parallelism level | Not the live thread count at every instant |
| `getPoolSize()` | Number of worker threads started and not yet terminated | Varies at runtime |
| `getActiveThreadCount()` | Estimate of workers executing/stealing | May overestimate |
| `getRunningThreadCount()` | Estimate of workers not blocked in join/managed sync | May overestimate |
| `getStealCount()` | Estimate of tasks completed by another worker | May underestimate when the pool is busy |
| `getQueuedTaskCount()` | Estimate of tasks in local worker queues | Excludes pending external submissions |
| `getQueuedSubmissionCount()` | Estimate of unstarted external submissions | Distinct from local queued tasks |
| `hasQueuedSubmissions()` | Whether external submissions are waiting | Snapshot, racy |
| `isQuiescent()` | Workers appear idle / unable to find work | May not reflect instantaneously |
| `toString()` | Snapshot for observation | Not stable for parsing as a protocol |

### 17.1. Steal Count Is Not Total Task Objects

Suppose a computation creates 255 task objects. Do not infer `getStealCount()==255`. Many tasks may be executed by the owner worker itself, or stolen by another worker. Only when actual work-stealing occurs under suitable runtime conditions does the steal count increase.

### 17.2. Why Does queuedTaskCount Differ from queuedSubmissionCount?

- **Local queued tasks** are tasks workers have forked that are waiting in worker queues.
- **External submissions** are tasks submitted by threads outside the pool that have not yet started executing.

Counting them separately helps diagnose task granularity and producer pressure, though both are **estimates at read time** that can change right after printing.

### 17.3. Do Not Use Metrics as Correctness Conditions

A valid test must assert arithmetic results, absence of data races, and completion of all required tasks. Metrics are only for tuning. Do not put `getStealCount() > 0` as a pass condition in CI because scheduling is not guaranteed.

## 18. Program F — PoolMetricsDemo.java

```java
import java.util.concurrent.*;
import java.util.*;

public final class PoolMetricsDemo {
    static final class Sum extends RecursiveTask<Long> {
        final int from, to;
        final Set<String> seen;

        Sum(int f, int t, Set<String> threads) {
            from = f;
            to = t;
            seen = threads;
        }

        protected Long compute() {
            if (to - from <= 128) {
                seen.add(Thread.currentThread().getName());
                long s = 0;
                for (int i = from; i < to; i++) s += i + 1L;
                return s;
            }

            int mid = (from + to) >>> 1;
            Sum a = new Sum(from, mid, seen);
            Sum b = new Sum(mid, to, seen);

            a.fork();
            long bs = b.compute();
            return bs + a.join();
        }
    }

    public static void main(String[] args) throws Exception {
        ForkJoinPool pool = new ForkJoinPool(4);
        Set<String> seen = ConcurrentHashMap.newKeySet();

        try {
            long result = pool.invoke(new Sum(0, 4096, seen));

            System.out.println("sum=" + result);
            System.out.println("sumCorrect=" +
                    (result == 8390656L));
            System.out.println("observedWorkersPositive=" +
                    (!seen.isEmpty()));
            System.out.println("stealMetricNonnegative=" +
                    (pool.getStealCount() >= 0));
            System.out.println("queuedTasksNonnegative=" +
                    (pool.getQueuedTaskCount() >= 0));
            System.out.println("queuedSubmissionsNonnegative=" +
                    (pool.getQueuedSubmissionCount() >= 0));
            System.out.println("runningCountNonnegative=" +
                    (pool.getRunningThreadCount() >= 0));
        } finally {
            pool.shutdown();
            if (!pool.awaitTermination(5, TimeUnit.SECONDS))
                throw new IllegalStateException();
        }
    }
}
```

Run:

```bash
javac --release 17 -encoding UTF-8 PoolMetricsDemo.java
java PoolMetricsDemo
```

**Verified stdout:**

```text
sum=8390656
sumCorrect=true
observedWorkersPositive=true
stealMetricNonnegative=true
queuedTasksNonnegative=true
queuedSubmissionsNonnegative=true
runningCountNonnegative=true
```

### 18.1. Why Not Print the Actual Steal Number in Expected Output?

The value of `getStealCount()` varies across runs, core counts, OS scheduling, JIT, task durations, and pool load. Printing a specific number and asserting it would **fabricate a guarantee that does not exist in the Java API**.

Instead, the demo only checks non-negativity, the correct sum result, and that at least one worker executed a leaf task. In production you can log the actual steal count for observation, but do not use it as a golden output.

### 18.2. The Pool Need Not Use All Four Workers

`parallelism=4` does not force four threads to run concurrently if the workload is small or the OS scheduler decides otherwise. Do not rely on thread names in `seen` for output order or as a condition like `seen.size()==4`.

## 19. Blocking Work and Starvation Risk

`ForkJoinPool` is best suited for **CPU-bound, splittable work with minimal external blocking**.

Tasks such as:

- Waiting on HTTP/DB.
- Long synchronous file reads.
- Calling `Thread.sleep` to "hold a slot."
- Waiting on a lock/synchronized block held by another task in the same pool.
- Waiting on a `CountDownLatch` whose signal is only fired by a task still queued in the same pool.

can exhaust forward progress if too many workers get blocked. Work-stealing **cannot steal a blocked thread**; it only helps idle workers find queued tasks.

### 19.1. Why Does Fork/Join Handle Join Blocking Better, Yet Not Every Kind of Blocking?

The pool recognizes certain waiting/join situations within fork/join and can coordinate to continue executing subtasks. However, **arbitrary I/O or synchronization operations** may lie outside the pool's ability to detect or compensate threads.

Javadoc warns that the pool **does not guarantee keeping enough runnable workers** under uncontrolled blocking. For network/database I/O tasks, a separate executor/async framework with bounded concurrency and deadlines is usually more appropriate.

## 20. ManagedBlocker: Helping the Pool Recognize Potentially Blocking Sections

`ForkJoinPool.ManagedBlocker` has two methods:

- `isReleasable()`: returns true if no further blocking is needed; may be called multiple times.
- `block()`: actually waits if necessary; returns true when no further blocking is needed.

`ForkJoinPool.managedBlock(blocker)` allows the pool to **potentially** spawn/activate a spare worker to maintain parallelism while a worker must block.

**There is no guarantee that exactly one new worker is created every time.** This is a mechanism to help the pool respond better in some cases, not a substitute for non-blocking architecture or load control.

### 20.1. Correct Pattern

```java
ForkJoinPool.managedBlock(new ForkJoinPool.ManagedBlocker() {
    public boolean isReleasable() {
        return conditionAlreadySatisfied();
    }

    public boolean block() throws InterruptedException {
        waitForCondition();
        return true;
    }
});
```

This is **illustrative pseudocode**; `conditionAlreadySatisfied` and `waitForCondition` must be defined. `isReleasable` must be safe to query repeatedly. Do not write a busy-wait loop waiting on the network instead of blocking with proper timeouts/protocols.

## 21. Program G — ManagedBlockDemo.java

This program has a single-worker pool and a `CountDownLatch` as the wait condition. The main thread detects when the worker has entered `block()` and then releases the latch. The demo verifies **`managedBlock` completes properly**, without asserting that the pool always creates a second worker.

```java
import java.util.concurrent.*;

public final class ManagedBlockDemo {
    static final class LatchBlocker
            implements ForkJoinPool.ManagedBlocker {
        final CountDownLatch gate;
        final CountDownLatch entered;

        LatchBlocker(CountDownLatch g, CountDownLatch e) {
            gate = g;
            entered = e;
        }

        public boolean isReleasable() {
            return gate.getCount() == 0;
        }

        public boolean block() throws InterruptedException {
            entered.countDown();
            gate.await();
            return true;
        }
    }

    public static void main(String[] args) throws Exception {
        ForkJoinPool pool = new ForkJoinPool(1);
        CountDownLatch gate = new CountDownLatch(1);
        CountDownLatch entered = new CountDownLatch(1);

        try {
            Future<String> pending = pool.submit(() -> {
                ForkJoinPool.managedBlock(
                        new LatchBlocker(gate, entered));
                return "released";
            });

            boolean enteredBlock =
                    entered.await(5, TimeUnit.SECONDS);
            gate.countDown();
            String result = pending.get(5, TimeUnit.SECONDS);

            System.out.println("enteredBlock=" + enteredBlock);
            System.out.println("result=" + result);
        } finally {
            gate.countDown();
            pool.shutdown();
            if (!pool.awaitTermination(5, TimeUnit.SECONDS))
                throw new IllegalStateException();
        }
    }
}
```

Run:

```bash
javac --release 17 -encoding UTF-8 ManagedBlockDemo.java
java ManagedBlockDemo
```

**Verified stdout:**

```text
enteredBlock=true
result=released
```

### 21.1. Why Does the Latch Not Deadlock Here?

The worker enters `managedBlock` and signals `entered`. The main thread (outside the pool) awaits the signal, then calls `gate.countDown()` to release the worker. The release condition **does not depend on a task that can only run on the blocked worker itself**.

If main were replaced by another task inside the same pool, the dependency graph would need careful analysis; `ManagedBlocker` can assist with compensation, but must not be used to mask logical wait cycles.

### 21.2. When Should ManagedBlocker Be Used?

Some synchronizers/queues fit this model; Java docs give examples using `ReentrantLock` or `BlockingQueue`. Still, consider a **dedicated executor for blocking I/O**, as it can be simpler and reduce resource exhaustion risk.

## 22. join() and get(): Abnormal Completion

`ForkJoinTask` is also a `Future`. However:

| Case | `task.join()` | `task.get()` |
| --- | --- | --- |
| Success | Returns result V | Returns V |
| Task throws RuntimeException | Rethrows unchecked exception/Error | Wraps in `ExecutionException` |
| Task cancelled | `CancellationException` | `CancellationException` |
| Caller interrupted | Does not abort wait with `InterruptedException` | `InterruptedException` |
| Timeout | `join` has no timeout | `get(timeout,unit)` supports timeout |
| Used in recursive compute | Usually appropriate | Unnecessary for simple subtask waits |
| Used at application boundary | Can be used | Future contract is sometimes easier to handle |

### 22.1. Do Not Treat isDone as "Success"

`isDone()==true` means the task ended **regardless** of whether it was normal, exceptional, or cancelled. Check the outcome:

- `isCompletedNormally()`.
- `isCompletedAbnormally()`.
- `isCancelled()`.
- `getException()` when diagnostics are needed.

### 22.2. Cancellation Does Not Guarantee Worker Interruption

`ForkJoinTask.cancel(boolean mayInterruptIfRunning)` should not be understood as a mechanism guaranteeing immediate interruption of a computation running in the pool. Documentation contrasts this with many blocking `FutureTask` implementations: fork/join tasks do not necessarily use interrupts to control execution.

For long-running CPU tasks, if cooperative cancellation is needed, design flags/tokens and controlled checkpoints; do not simply call `cancel(true)` and claim all side effects have stopped.

## 23. Program H — FailureAndCancellationDemo.java

```java
import java.util.concurrent.*;

public final class FailureAndCancellationDemo {
    public static void main(String[] args) throws Exception {
        ForkJoinPool pool = new ForkJoinPool(2);

        try {
            RecursiveTask<Integer> failing =
                    new RecursiveTask<>() {
                protected Integer compute() {
                    throw new IllegalStateException("boom");
                }
            };

            ForkJoinTask<Integer> sent = pool.submit(failing);
            boolean joinThrows = false, getWraps = false;

            try {
                sent.join();
            } catch (IllegalStateException e) {
                joinThrows = true;
            }

            try {
                sent.get();
            } catch (ExecutionException e) {
                getWraps = e.getCause()
                        instanceof IllegalStateException;
            }

            RecursiveTask<Integer> unused =
                    new RecursiveTask<>() {
                protected Integer compute() {
                    return 7;
                }
            };
            unused.cancel(true);
            boolean canceled = unused.isCancelled();

            boolean cancellationJoin = false;
            try {
                unused.join();
            } catch (CancellationException e) {
                cancellationJoin = true;
            }

            System.out.println("joinPropagatedUnchecked=" +
                    joinThrows);
            System.out.println("getWrappedCause=" + getWraps);
            System.out.println("cancelledTaskFlag=" + canceled);
            System.out.println("cancelledJoinThrows=" +
                    cancellationJoin);
        } finally {
            pool.shutdown();
            if (!pool.awaitTermination(5, TimeUnit.SECONDS))
                throw new IllegalStateException();
        }
    }
}
```

Run:

```bash
javac --release 17 -encoding UTF-8 FailureAndCancellationDemo.java
java FailureAndCancellationDemo
```

**Verified stdout:**

```text
joinPropagatedUnchecked=true
getWrappedCause=true
cancelledTaskFlag=true
cancelledJoinThrows=true
```

### 23.1. Why Do Both join and get Observe the Failure?

The task was `submit`ted and completed abnormally. `join` propagates the unchecked failure, whereas `get` follows the Future contract with `ExecutionException`. A task's outcome can be observed by both methods after completion.

### 23.2. Avoiding Misunderstandings About cancel

The `unused` task in the example **was never submitted to the pool**. Calling `cancel(true)` sets the cancelled state and `join` throws `CancellationException`; it is not a test proving a running CPU task gets interrupted immediately. Production requires cooperative cancellation if business logic demands it.

## 24. commonPool(): The Shared Pool and Caveats

`ForkJoinPool.commonPool()` returns a **shared pool**, often suitable for short CPU-bound tasks without special isolation needs.

Characteristics:

- Can be used by ForkJoinTasks that are `fork`ed without belonging to a specific pool.
- Can be used by parallel streams and `CompletableFuture` async stages per their respective mechanisms.
- Target parallelism is affected by CPU count, JVM flags/properties, and the runtime environment.
- It is a shared resource: one library doing blocking/heavy work can impact other workloads.
- The common pool's lifecycle differs from a private pool; calling `commonPool.shutdown()` does not perform an ordinary shutdown stopping the common pool before JVM exit.
- Daemon threads mean the main program must not exit before mandatory results finish.

### 24.1. Should You Always Use commonPool?

**No.** If the application has separately managed workloads (CPU budget, isolation, SLA, observability, security, or cancel/shutdown policy), creating a private `ForkJoinPool` or another suitable Executor may be better.

Do not create a private pool for every short request without shutting it down: that is a resource leak. Nor should libraries silently dump millions of long CPU tasks into the shared pool if predictability is required.

### 24.2. commonPool Parallelism Is Not a Constant 7 or CPU-1

Systems vary in core count, container quotas, JVM version, and configuration. The JDK provides system properties `java.util.concurrent.ForkJoinPool.common.parallelism`, `...threadFactory`, `...exceptionHandler`; common pool configuration must be set early before the pool is created, and changes have JVM-wide effects.

It is best to **read and observe** `getCommonPoolParallelism()`, rather than relying on a hard-coded number across all machines.

## 25. Program I — CommonPoolDemo.java

```java
import java.util.concurrent.*;

public final class CommonPoolDemo {
    public static void main(String[] args) throws Exception {
        ForkJoinPool common = ForkJoinPool.commonPool();
        boolean same = common == ForkJoinPool.commonPool();

        boolean runningInside = common.submit(
                () -> ForkJoinTask.getPool() == common)
                .get(5, TimeUnit.SECONDS);

        System.out.println("commonSingleton=" + same);
        System.out.println("positiveParallelism=" +
                (common.getParallelism() >= 1));
        System.out.println("runsInsideCommon=" + runningInside);
        System.out.println("parallelismReported=" +
                (ForkJoinPool.getCommonPoolParallelism() >= 1));
    }
}
```

Run:

```bash
javac --release 17 -encoding UTF-8 CommonPoolDemo.java
java CommonPoolDemo
```

**Verified stdout:**

```text
commonSingleton=true
positiveParallelism=true
runsInsideCommon=true
parallelismReported=true
```

### 25.1. Why Not Print Exact Common Parallelism?

The number can vary by machine and JVM properties. The test checks appropriate properties instead of locking in host-dependent output.

### 25.2. Why Not Shut Down commonPool in the Example?

It is a shared pool. Application lifecycle management must recognize other libraries may be using it. The demo only submits a task and waits for completion; it does not alter the common pool's state.

## 26. Relationship to Parallel Streams and CompletableFuture

### 26.1. Java Parallel Streams

`IntStream.range(...).parallel()` or `collection.parallelStream()` can use the Fork/Join mechanism to split CPU pipelines. However:

- There is no guarantee each element runs on a specific worker.
- Do not use unsynchronized side effects inside `forEach`.
- Encounter order may differ from execution order.
- Source/spliterator, stateful operations, and workload determine efficiency.
- Using the common pool for parallel streams is typical; **do not treat wrapping in a private ForkJoinPool as an API guarantee that stream execution always runs in that pool across all environments**.

When deterministic CPU/concurrency partitioning is needed, benchmark and consider using `ForkJoinTask` directly or an API supporting explicit executors.

### 26.2. CompletableFuture

In Java 17:

- Async methods of `CompletableFuture` **without an Executor argument** default to `ForkJoinPool.commonPool()` if the common pool has parallelism of at least 2.
- If this level is not met, it falls back to creating a new thread per async task per Javadoc; subclasses may override `defaultExecutor`.
- Passing an explicit `Executor` is the clearest way to control pool, isolation, and lifecycle.

```java
CompletableFuture<Integer> result =
    CompletableFuture.supplyAsync(() -> 6 * 7, pool)
        .thenApplyAsync(x -> x + 1, pool);
```

This is an illustrative snippet; `pool` must be a live, managed Executor.

## 27. Program J — ExplicitExecutorDemo.java

```java
import java.util.concurrent.*;

public final class ExplicitExecutorDemo {
    public static void main(String[] args) throws Exception {
        ForkJoinPool pool = new ForkJoinPool(2);
        try {
            CompletableFuture<Integer> result =
                CompletableFuture.supplyAsync(() -> 6 * 7, pool)
                    .thenApplyAsync(x -> x + 1, pool);

            System.out.println("pipeline=" +
                    result.get(5, TimeUnit.SECONDS));
            System.out.println("usesCustomPool=" +
                    (pool.getParallelism() == 2));
        } finally {
            pool.shutdown();
            if (!pool.awaitTermination(5, TimeUnit.SECONDS))
                throw new IllegalStateException();
        }
    }
}
```

Run:

```bash
javac --release 17 -encoding UTF-8 ExplicitExecutorDemo.java
java ExplicitExecutorDemo
```

**Verified stdout:**

```text
pipeline=43
usesCustomPool=true
```

In the example, both async stages receive the `pool` executor argument, not relying on `CompletableFuture` defaults. This is a transparent approach when an app wants a workload to run on a specific pool.

### 27.1. Should FJP Be Used for Blocking CompletableFuture Stages?

If a stage makes a synchronous HTTP request and waits for seconds, using the shared CPU FJP can starve other CPU stages. For I/O, consider async APIs or a separate bounded executor with timeouts and backpressure.

## 28. Lifecycle of a Private Pool

A private pool must be managed explicitly:

```java
ForkJoinPool pool = new ForkJoinPool(4);
try {
    // Submit tasks, await critical results.
} finally {
    pool.shutdown();
    if (!pool.awaitTermination(5, TimeUnit.SECONDS)) {
        // Handle timeout/shutdown policy.
    }
}
```

This is an illustrative snippet; imports `ForkJoinPool`, `TimeUnit`, and `InterruptedException` handling for `awaitTermination` are required. Full demos above declare `throws Exception` on `main`.

### 28.1. shutdown() vs. shutdownNow()

- `shutdown()`: accepts no new submissions; already-submitted tasks still get a chance to run.
- `shutdownNow()`: attempts to stop/cancel tasks; does not guarantee all active CPU tasks are interrupted immediately.
- `awaitTermination(timeout,unit)`: waits for the pool to finish shutting down; returns false on timeout.
- After shutdown, submitting new tasks can raise `RejectedExecutionException`.

**Do not treat shutdownNow as a rollback** of side effects that have already occurred. Results are only recognized after critical tasks finish and data invariants are checked.

### 28.2. commonPool Has Its Own Lifecycle

Javadoc states that `shutdown` and `shutdownNow` do not affect the execution state of the common pool the way they do for a private pool. Because it is a shared service, do not "clean up" the common pool like a private pool.

### 28.3. Do Not Rely on Daemon Threads When Results Are Needed

Workers are daemon threads; if the main thread exits without awaiting critical tasks, the JVM can terminate before application work completes. Use `invoke`/`join`/`get`/appropriate completion handling.

## 29. Data Correctness and Memory Visibility

### 29.1. Fork/Join Does Not Automatically Make Shared Mutable State Thread-Safe

Wrong:

```java
// Multiple subtasks concurrently do:
sharedCounter++;
```

This is an anti-pattern; read-modify-write increments on int/long lack proper atomicity. Work-stealing does not synchronize for you.

Correct approaches:

- Return results up the `RecursiveTask<V>` tree and combine after joins.
- Use **non-overlapping** data regions like RecursiveActionDemo.
- Use `AtomicLong`/`LongAdder` when updating a shared counter is required, while checking contention/semantics.
- Use immutable input and avoid unnecessary side effects.

### 29.2. Await Completion Before Reading Results

`ForkJoinTask.join`, `invoke`, or Future completion mechanisms establish the necessary synchronization relationship for the caller to observe results computed by tasks, per the Java concurrency contract. Never read an array currently being mutated by workers before completion assuming caches will automatically synchronize at all times.

### 29.3. Avoid Lock + Join Deadlocks

For example, worker A holds a lock, forks task B, then joins B; task B needs the same lock to finish. If A holds the lock while waiting, deadlock can occur. Do not wrap a long `synchronized` block around `join` when subtasks might depend on the same lock.

### 29.4. Avoid Retaining References to the Entire Dataset Unnecessarily

Tasks may be lightweight, yet they are still objects holding references. An overly large task tree holding arrays, lists, closures, and metadata longer than expected creates memory/GC pressure. Limit task counts with a threshold and avoid keeping unneeded intermediate results.

## 30. Advanced Limitations of Work-Stealing

### 30.1. No Execution Order Guarantee

Forking tasks in order A, B, C does not mean executing A, then B, then C. A worker may pop newer tasks from its local queue or another worker may steal them. If business logic requires ordering, design explicit dependency graphs and synchronization.

### 30.2. Locality Preference Is Not a Cache Hit Guarantee

Local LIFO favors processing near related data, but cache behavior depends on CPU topology, memory bandwidth, data layout, JIT, and the scheduler. Do not promise an algorithm will run N× faster for N cores simply because of work-stealing.

### 30.3. Task Skew Affects Performance

If one branch performs 95% of the work while other branches are tiny, the pool may have idle workers even though one large branch has not been split further. Split large branches into enough subtasks or pick a suitable decomposition.

### 30.4. Oversubscription Also Has a Cost

Setting parallelism higher than core count does not automatically increase CPU-bound throughput. It can increase context switches, cache/memory contention, and scheduler overhead. Avoid configuring multiple pools all with very high parallelism without considering the total CPU budget.

### 30.5. Work-Stealing Does Not Replace System-Wide Load Balancing

The pool balances **tasks within one process/pool**, not jobs across hosts, containers, or regions. For distributed compute, queues, partitioning, retries, and fault tolerance are needed at a separate layer.

## 31. CPU-Bound vs. I/O-Bound: Choosing the Right Tool

| Workload | Is ForkJoinPool Suitable? | Notes |
| --- | --- | --- |
| Large array region sum/transform | Usually yes | Threshold + baseline |
| Tree/graph processing with independent branches | Possibly | Depth, dependent edges, visited-state concurrency |
| Pure mathematical recursive divide-and-conquer | Usually yes | Avoid tiny tasks |
| Tile-based image processing | Possibly | Memory bandwidth/cache |
| Merge sort depending on size | Possibly | Test against Arrays.parallelSort/standard library |
| Blocking HTTP API taking seconds | Usually not ideal | I/O executor or async |
| Blocking database queries | Usually not ideal | Bounded I/O pool, quotas |
| Long synchronous file/network reads | Usually not ideal | Async I/O / managedBlock only when justified |
| Sleeping / unbounded lock waits | Unsuitable | Can cause starvation/deadlock |
| Tiny tasks of a few additions | Usually no | Scheduling overhead |
| UI main-thread blocking | No | Keep UI responsive, complete on appropriate context |
| Parallel streams | Can use similar mechanism | Source/collector, side effects, shared pool |

**ForkJoinPool is not the default answer for every kind of multithreading.** If a workload is I/O-bound, the goal is to avoid tying up CPU workers while waiting on remote resources.

## 32. How to Properly Benchmark ForkJoinPool

To evaluate whether there is a benefit:

1. Write a **sequential version** and assert results.
2. Write a fork/join version with a threshold.
3. Use large enough data for meaningful measurement.
4. Warm up so JIT is active; avoid concluding from the first run.
5. Vary threshold, pool parallelism, element count, and work skew.
6. Measure across many iterations; prefer JMH for serious microbenchmarking.
7. Monitor GC/memory, CPU utilization, throughput/latency, and steal/queue metrics.
8. Avoid printing to the console inside every leaf task during benchmarks (console I/O and locking distort measurements).
9. Do not compare "warmed-up fork/join" against "cold-start sequential."
10. Verify correct results under each configuration.

### 32.1. Be Careful with "Counting Threads" and Metrics

`Thread.currentThread().getName()` is useful for debugging, yet worker names and participating worker counts are **not a fixed contract**. Do not assert names like `ForkJoinPool-1-worker-3` in unit tests.

### 32.2. Watch Out for Floating-Point Addition

`double` addition is not strictly associative due to rounding error:

```text
(a+b)+c may differ from a+(b+c)
```

Because fork/join changes how operations are grouped, a double result can differ slightly from sequential. If strict reproducibility is required, design the reduction/order and tolerance according to the domain; do not assume parallel double sums are always bit-identical.

## 33. Good Task Design and Practical Limits

### 33.1. Tasks Should Be Independent with Minimal Side Effects

Subtasks reading immutable input and returning results are easier to understand and test than subtasks touching global variables. If there is an output array, assign disjoint ranges; avoid unsynchronized shared mutable collections.

### 33.2. Ensure Complete Joins

A parent must join all subtasks whose results it depends on. If you forget to join one branch, main might see missing data/partial results even after the root task returns.

### 33.3. A Task Should Not Arbitrarily Re-Fork the Same Instance

`ForkJoinTask` has a lifecycle. Per Javadoc, forking an instance again before completion/reinitialization is misuse. Create a separate task object for each subproblem; do not share a single `RecursiveTask` object across multiple running branches.

### 33.4. Do Not Fork Externally and Expect Any Specific Private Pool

`task.fork()` when the caller is not inside a suitable ForkJoinPool can go into the **common pool**. To guarantee use of a private pool, submit the root via `pool.invoke(root)` or `pool.submit(root)` and fork subtasks **inside that computation**.

### 33.5. Avoid Contention During Combine

A good parallel computation can still be slow if every leaf updates the same synchronized collection, disk, logger, or atomic counter. Limit combining to the parent after join, or use appropriate per-task aggregation.

### 33.6. Task Creation and Stack Limits

Unbounded recursive splitting causes `StackOverflowError` or resource exhaustion. Base cases must be tested with N=0,1 and empty partitions. Avoid mid calculations that risk overflow on large ranges; the general form is `from + (to - from)/2` when indices are non-negative.

## 34. CountedCompleter: Know Where It Fits, Do Not Force It

`CountedCompleter<T>` is also a `ForkJoinTask` subtype; it uses a pending completions count to represent task dependency structures, which can suit certain parallel traversals or event-style graph computations without requiring each parent to `join` all children in the traditional manner.

There is no need to convert every `RecursiveTask` into `CountedCompleter`. For divide-and-conquer problems with clear result computation and combination, `RecursiveTask` is an easy-to-get-right starting point. Only consider `CountedCompleter` when the dependency/completion pattern calls for it and the team can thoroughly test the state machine.

## 35. Common Pool, Virtual Threads, and Modern Java

### 35.1. Java 17 Is the Baseline for the Examples

The APIs `ForkJoinPool`, `RecursiveTask`, `RecursiveAction`, and `ManagedBlocker` all exist and work in Java 17. `CompletableFuture` was introduced in Java 8, and Java 17 supports it along with explicit executors.

### 35.2. Virtual Threads Do Not Replace ForkJoinPool for All CPU Tasks

Virtual threads became a finalized feature in **Java 21**, not present in `--release 17`. They support a concurrency model for many I/O-waiting tasks in a different way; they do **not** make a CPU-bound computation automatically run across multiple cores if the algorithm remains sequential.

Fork/Join remains useful for CPU-bound divide and conquer. Virtual threads are not used in the Java 17 examples to preserve compatibility and avoid conflating two distinct problems.

### 35.3. Prefer Standard APIs When a Problem Already Has a Simple Solution

For summing or sorting small data, a for loop, `Arrays`, `Stream`, or standard library utilities can be simpler and fast enough. Only write a custom `ForkJoinTask` when you actually need control over decomposition, threshold, pool, and results.

## 36. Common Mistakes Table

| Mistake | Consequence | Correct Approach |
| --- | --- | --- |
| Thinking each task is a thread | Fabricated thread counts and overhead | Tasks are lightweight; workers are finite |
| One task per element | Queue/GC overhead | Appropriate threshold |
| Missing base case | Infinite splitting / stack error | Clear stopping threshold |
| Fork both branches, join immediately | Scheduling overhead | Fork one, compute one, join |
| Not joining child tasks | Returning result before completion | Join all dependencies |
| Using shared `sharedSum++` | Race, wrong result | Recursive reduction / appropriate atomic |
| Two actions modifying the same region | Data race | Non-overlapping partitions |
| Asserting `stealCount > 0` | Flaky CI | Assert result; metrics for tuning only |
| Asserting exact worker thread count | Flaky CI | Read parallelism and results |
| Long blocking I/O on commonPool | Starvation | I/O executor or controlled managedBlock |
| Assuming managedBlock always adds a thread | Wrong expectation | Only "may" compensate |
| Using `asyncMode=true` for every workload | Suboptimal, misunderstanding FIFO | Right for unjoined event-style tasks |
| Interpreting FIFO as completion order | Wrong under parallel scheduling | Manage dependencies/ordering |
| Calling fork outside pool expecting private pool | Task goes to common pool | Submit root to the right private pool |
| Re-forking the same uncompleted task | Lifecycle misuse | Separate task objects |
| Using isDone to mean success | Hides errors/cancellation | `isCompletedNormally`/`getException` |
| Assuming `cancel(true)` guarantees immediate interrupt | Side effects can still run | Cooperative cancellation |
| On exception, believing all siblings stopped | Side effects may have happened | Purity/rollback policy |
| Using pool metrics for correctness | Metrics are estimates | Validate output independently |
| Writing custom complex sort just for speed | Bug-prone/high cost | Prefer `Arrays.parallelSort` |
| Benchmarking with a single `nanoTime` | Unstable | Use JMH and baseline |
| Increasing workers indefinitely | Contention/GC/OS overhead | Tune to CPU & workload |
| Using a demo's threshold for all datasets | Does not reflect per-item work | Benchmark multiple thresholds |
| Treating `final array` as immutable data | Array contents remain mutable | Snapshot or ownership |
| Letting users pick unbounded recursion depth | CPU/memory DoS | Quotas, bounds, cancellation |

## 37. Test Matrix with Java 17

| Test | Expected Behavior | Do Not Assume |
| --- | --- | --- |
| Sum 1..100000 | 5,000,050,000, matches=true | All 4 workers ran |
| Threshold 1000 | 255 task objects from split tree | 255 tasks were stolen |
| RecursiveAction 8 chars | FORKJOIN, 4 leaves | Fixed thread names/order |
| Threshold 16 vs 2 | Same sum 136, leaves 1 vs 8 | More leaves always faster |
| Pool.invoke | Result 42 | Does not block caller |
| Pool.submit | Future result | Completed in submit order |
| Pool.execute | Task executes per executor semantics | Future returned |
| InForkJoinPool | true inside worker, false on main | Callable always runs on specific named worker |
| AsyncMode | false default, true when requested | Global FIFO completion |
| Metrics | Non-negative and sum correct | StealCount > 0 |
| ManagedBlocker | Latch released; future returns released | Always spawns a spare worker |
| join failed | Throws unchecked IllegalStateException | Always wrapped in ExecutionException |
| get failed | ExecutionException cause | join and get behave identically |
| Cancel unsubmitted | Task isCancelled, join throws | Interrupted a running task |
| commonPool | Shared singleton | Identical parallelism across JVMs |
| CompletableFuture explicit pool | Pipeline 43 | Depends on global default executor |
| Private shutdown | Rejects submissions after shutdown | Rolls back side effects |
| CPU-bound threshold | Potential speedup with enough work | Always ×cores speedup |
| External blocking | Can cause starvation | Work-stealing fixes I/O blocking |

### 37.1. Why Is the Example Stdout Deterministic?

The programs use small/fixed inputs and do not print raw thread names, timings, or exact steal counts. They use `invoke`/`get`/`join`/latches to await completion before checking. Therefore, printed outputs can be verified deterministically in QA environments.

Do not equate **verified stdout on one JDK** with performance and scheduling guarantees across all JVMs.

## 38. Practice Exercises

**Exercise 1.** A `ForkJoinPool(4)` has 1000 `ForkJoinTask`s—does it create 1000 threads? **No.** Tasks are processed by a finite number of workers.

**Exercise 2.** What is work-stealing? **An idle worker takes an available task from another worker's queue** to balance work.

**Exercise 3.** Does the local deque use LIFO or FIFO by default? **Typically local LIFO** for fork/join; other workers steal from the opposite end under the standard model.

**Exercise 4.** Why not assert `getStealCount()>0`? **The scheduler may execute every task without needing to steal**.

**Exercise 5.** Does `fork()` force a task to run on another thread? **No**. It schedules the task as eligible to run.

**Exercise 6.** A task needs a result—choose `RecursiveAction` or `RecursiveTask`? **`RecursiveTask<V>`**.

**Exercise 7.** A task modifies disjoint parts of an array and returns no result—what to choose? **`RecursiveAction`**, one disjoint region each.

**Exercise 8.** For a binary split problem, how should the left branch be forked and the right computed? **`left.fork(); right.compute(); left.join()`**.

**Exercise 9.** Why must a threshold be chosen? **To avoid overly tiny tasks creating scheduling overhead**.

**Exercise 10.** Summing 1..16 with threshold 16 and threshold 2—do they produce the same result? **Yes, 136**, only the leaf count differs.

**Exercise 11.** Can the parent skip joining the left task and return a result? **No**, data could be missing.

**Exercise 12.** Is `sharedSum++` across multiple leaves safe? **No**, that is a race condition.

**Exercise 13.** If two `RecursiveAction`s modify non-overlapping regions, is per-element locking needed? **Not necessarily**, though you must wait for all to finish before using the result.

**Exercise 14.** Inside a root task, should you use `pool.submit(subtask)` or `subtask.fork()`? **Usually `fork()`**, per the within-computation contract.

**Exercise 15.** How does `invoke` differ from `submit`? **`invoke` waits for the result immediately; `submit` returns a handle/Future**.

**Exercise 16.** Does `execute` return a Future? **No**, use `submit` if a handle is needed.

**Exercise 17.** How does `join` behave when a task throws `IllegalStateException`? **Throws the unchecked exception**, not `ExecutionException`.

**Exercise 18.** What about `Future.get` when a task throws `IllegalStateException`? **`ExecutionException`** wrapping the cause.

**Exercise 19.** Does `isDone` prove task success? **No**, cancelled/failed tasks are also done.

**Exercise 20.** Does `cancel(true)` guarantee interrupting a running computation? **No**, a cancellation policy/checkpoints are needed.

**Exercise 21.** At what scope does `asyncMode=true` use FIFO? **Local scheduling for unjoined forked tasks**, without guaranteeing global order.

**Exercise 22.** Should `asyncMode` be enabled for every `RecursiveTask`? **No**, choose based on workload.

**Exercise 23.** Is `commonPool()` a shared singleton pool? **Yes**, though parallelism depends on configuration.

**Exercise 24.** Should `commonPool` be shut down like a private pool? **No**; it has a different lifecycle.

**Exercise 25.** What can a library submitting blocking DB requests to `commonPool` cause? **Starvation/contention with other CPU tasks**.

**Exercise 26.** Does `ManagedBlocker` guarantee always increasing the worker count? **No**, it only allows the pool to potentially compensate.

**Exercise 27.** Does `getStealCount()==3` prove 3 workers ran? **No**. It is only an estimate of tasks completed by another worker.

**Exercise 28.** How do `getQueuedTaskCount` and `getQueuedSubmissionCount` differ? **Local queues vs. external submissions**.

**Exercise 29.** Does a `future.get` timeout automatically cancel the task? **No**, a cancellation/ownership policy is required.

**Exercise 30.** Two tasks have circular dependencies through a lock—can work-stealing fix it? **No**, it can deadlock.

**Exercise 31.** Why can parallel `double` summation differ at the bit level? **Addition order and floating-point rounding**.

**Exercise 32.** Why is parallelism exceeding CPU cores not always better? **Contention, context switches, memory bandwidth**.

**Exercise 33.** What does `CompletableFuture` without an executor use on Java 17? **Typically `commonPool` if parallelism is at least 2, otherwise falling back to a new thread per docs**.

**Exercise 34.** How do you make a `CompletableFuture` stage run in a private pool? **Pass an explicit `Executor`**.

**Exercise 35.** When should JMH be chosen? **When measuring performance/microbenchmarks seriously**, not using a single `System.nanoTime`.

**Exercise 36.** Should `ForkJoinPool` be chosen as a thread-per-request I/O server? **Usually no**; consider async or a bounded I/O executor.

**Exercise 37.** Do Java 21 virtual threads make a CPU-bound task automatically parallel? **No**; a splittable algorithm is still needed.

**Exercise 38.** How do you properly verify "work-stealing" in CI? **Assert results, absence of races, outcomes, and valid metrics; treat steals as telemetry rather than a golden value.**

## 39. Pre-Deployment Checklist

- [ ] Problem is CPU-bound and splittable into relatively independent branches.
- [ ] Correct sequential baseline exists.
- [ ] `RecursiveTask` when a result is needed, `RecursiveAction` when only mutating disjoint regions.
- [ ] Base case always terminates recursion.
- [ ] Threshold is benchmark-backed, not needlessly forking per element.
- [ ] Designed to fork one branch, compute the other, and join per dependencies.
- [ ] No overlapping ranges when mutations occur.
- [ ] No unsynchronized shared mutable accumulators.
- [ ] Never fork the same task instance multiple times before completion/reinitialization.
- [ ] Root task is submitted to the properly managed pool.
- [ ] Does not depend on thread names or worker scheduling order.
- [ ] Does not assert a specific `getStealCount` value.
- [ ] Distinguishes local queued tasks from external submissions.
- [ ] Distinguishes target parallelism from actual worker count.
- [ ] Does not use `asyncMode` as a general performance toggle.
- [ ] Only uses FIFO `asyncMode` for suitable event-style workloads.
- [ ] Does not use `commonPool` for long blocking I/O without impact assessment.
- [ ] `ManagedBlocker` only assists compensation, with no guarantee.
- [ ] Does not hold locks while joining tasks needing the same lock.
- [ ] Handles `join` and `get` exceptions with the proper exception types.
- [ ] Does not treat `isDone` as success.
- [ ] Cancellation has a protocol; does not assume `cancel(true)` guarantees interruption.
- [ ] Private pools are shut down/awaited without leaking.
- [ ] Does not shut down `commonPool` as if it were self-owned.
- [ ] Main/application boundaries await critical results before exiting.
- [ ] `CompletableFuture` uses an explicit executor when isolation is needed.
- [ ] Measures JIT warm-up, GC, core count, and benchmark metrics.
- [ ] For floating-point reductions, defines tolerance/reproducibility.
- [ ] Understands features remain valid on Java 17+; avoids deprecated APIs.

## 40. Official Java 17 Documentation

- [`ForkJoinPool` — Java SE 17](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/concurrent/ForkJoinPool.html): work-stealing, parallelism, asyncMode, commonPool, lifecycle, metrics.
- [`ForkJoinTask<V>` — Java SE 17](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/concurrent/ForkJoinTask.html): fork/join/invoke, dependencies, exception/cancellation, task state.
- [`RecursiveTask<V>` — Java SE 17](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/concurrent/RecursiveTask.html): divide-and-conquer task with result, base case, and granularity.
- [`RecursiveAction` — Java SE 17](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/concurrent/RecursiveAction.html): recursive task with no return result.
- [`ForkJoinPool.ManagedBlocker` — Java SE 17](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/concurrent/ForkJoinPool.ManagedBlocker.html): managed blocking and compensation.
- [`CountedCompleter<T>` — Java SE 17](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/concurrent/CountedCompleter.html): advanced graph-like completion patterns.
- [`ExecutorService` — Java SE 17](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/concurrent/ExecutorService.html): submit/execute/shutdown/termination.
- [`Future<V>` — Java SE 17](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/concurrent/Future.html): get, timeout, cancellation.
- [`CompletableFuture<T>` — Java SE 17](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/concurrent/CompletableFuture.html): default async executor and explicit executor.
- [`ConcurrentHashMap` — Java SE 17](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/concurrent/ConcurrentHashMap.html): concurrent sets in test telemetry.
- [`AtomicInteger` — Java SE 17](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/concurrent/atomic/AtomicInteger.html): safely counting task objects/leaves in demos.

**Conclusion:** `ForkJoinPool` handles divide-and-conquer problems using **a set of workers and many lightweight tasks**. Workers can **steal work** when idle, though execution order, steal counts, and participating thread counts are not values you can hardcode. To be correct and effective, use `fork/compute/join`, choose well-founded thresholds, limit shared state, avoid blocking, manage common/private pools properly, and measure actual performance. The ultimate goal is a correct computation result, controlled resource usage, and benchmark-proven speedup — not creating as many tasks as possible or driving up the steal count.