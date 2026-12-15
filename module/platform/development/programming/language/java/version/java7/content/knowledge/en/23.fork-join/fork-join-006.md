# Java 7 — Fork/Join: Coordinating Fork, Local Compute, and Join

## 1. The Problem to Solve

When a CPU task can be divided into relatively independent parts, Java provides the **Fork/Join** framework in `java.util.concurrent` to utilize multiple CPU cores. The core operation typically has three steps:

1. **`fork()`:** push a subtask onto a queue so the pool can execute it on another worker.
2. **Local processing via `compute()`:** the currently running worker continues executing one branch directly rather than waiting right away.
3. **`join()`:** obtain the forked branch's result, waiting/assisting execution until completion if needed, then combine the results.

The order **fork one branch → compute the other branch directly on the current worker → join the first branch** is a vital pattern. It avoids the overhead of queuing both branches when the current worker can process one directly, and avoids waiting prematurely before local work is done.

This lesson focuses on **properly coordinating these three steps**, not merely listing syntax for each method. You will learn how to:

- Split a data domain into **non-overlapping** subranges, using a stopping condition to process small parts sequentially.
- Understand the practical meaning of `fork`, `compute`, `join`, `invoke`, and `invokeAll`.
- Analyze execution order: **fork order is not worker execution order, and join does not mean creating a new thread**.
- Use `RecursiveTask<V>` to return results, and `RecursiveAction` for data-region updates without return values.
- Set a task-size threshold (*threshold/granularity*) to reduce overhead.
- Avoid serialization from joining too early, over-forking, overlapping writes, blocking I/O in the pool, and cyclic-wait deadlocks.
- Test **deterministic** outcomes without assuming thread names or work-stealing schedules.

The core APIs date from Java 7 and **remain supported in Java 17+**. Examples compile with `javac --release 17`; deprecated approaches are not used.

## 2. What Does the Fork/Join Framework Include?

| Class/Method | Role |
| --- | --- |
| `ForkJoinPool` | Pool with worker threads and a **work-stealing** mechanism |
| `ForkJoinTask<V>` | Base class for lightweight tasks supporting fork/join |
| `RecursiveTask<V>` | Recursive task returning a value of type V |
| `RecursiveAction` | Recursive task with no business return value |
| `compute()` | Method where the current task performs its work |
| `fork()` | Schedules this task to run asynchronously |
| `join()` | Gets the result of a completed task; waits/assists if not yet done |
| `invoke()` | Starts and awaits the result of this task |
| `ForkJoinPool.invoke(task)` | Common entry point to submit a root task to the pool and receive its result |
| `invokeAll(taskA,taskB)` | Launches tasks and waits for all to finish |
| `ForkJoinPool.commonPool()` | JVM-wide shared pool |
| `getSurplusQueuedTaskCount()` | Estimate of tasks in the worker's queue relative to other workers, for advanced heuristics |
| `ForkJoinPool.ManagedBlocker` | Interface helping the pool recognize special blocking cases |
| `shutdown()/awaitTermination()` | Lifecycle management for a **privately created** pool |

### 2.1. Task vs. Worker Thread

A `ForkJoinTask` **is not a Thread**. A pool can manage vast numbers of subtasks with only an appropriate number of worker threads. When `left.fork()` runs, the program **does not spawn a new OS thread for `left`**; it arranges for the current worker or another worker to execute `left.compute()` at an appropriate time.

### 2.2. What Does Work-Stealing Mean?

Each `ForkJoinPool` worker manages tasks, taking work from its own queue or **stealing unstarted work from another worker** when idle. For example:

```text
CPU worker W1: processing task [0, 16)
       |
       +-- fork task [0, 8) ----> W1's queue
       |
       +-- compute [8,16) directly on W1
                              |
             worker W2 may steal task [0,8)
                              |
                    W2 executes left branch
                              |
       W1 finishes right -----+---- join left -> combine
```

This is a **diagram of one scheduling possibility**, not a promise that W2 will definitely take the left branch. The pool may run the forked task on W1 itself, on another worker, or execute other tasks while a join is waiting. That is why you should never hard-assert thread names or log order.

## 3. The Most Important Pattern: Fork One Branch, Compute the Other, Join

Suppose an array of numbers needs to be summed:

- Each task handles the range **[from, to)**, i.e., `from` through `to - 1`.
- If the range is small, use a `for` loop to sum **locally**.
- If the range is large, split at `mid = from + (to - from) / 2`.
- The left branch is `[from, mid)`, and the right branch is `[mid, to)`.

Pattern:

```java
LeftTask left = new LeftTask(...);
RightTask right = new RightTask(...);

left.fork();                    // (1) Can be processed concurrently.
Result rightValue = right.compute();  // (2) Current worker handles directly.
Result leftValue = left.join();        // (3) Retrieve left branch result.
return combine(leftValue, rightValue);
```

**This is Java pseudocode for illustration**, not a standalone example: `LeftTask`, `RightTask`, `Result`, `combine`, and `...` must be replaced by concrete types/structures. Compilable code appears in sections 7 and 9.

### 3.1. Why Fork Before Compute?

`left.fork()` gives one branch a chance to become available work for an idle worker while the current worker runs `right.compute()`. If another worker picks it up, parallelism occurs. If not, the pool can still run that task afterward. The key is **having a useful overlap window for both branches to make progress** before needing both results.

### 3.2. Why Compute Locally?

Calling `right.compute()` **directly** is an ordinary Java method call; it does not push another task onto the pool. This:

- Immediately uses the CPU of the currently running worker.
- Avoids an extra fork/queue/scheduling step for the right branch.
- Reduces the number of `ForkJoinTask`s placed into work queues.
- Lets the remaining task be stolen by another worker if one is idle.
- Keeps logic simple: exactly one branch actively runs locally.

Do not mistake `right.compute()` for "running on its own thread": it runs on **the current thread**, unless subtasks spawned inside `right` are forked further.

### 3.3. Why Join Last?

After `right.compute()` returns, the parent task still needs the left result. `left.join()` returns the left value once complete, or waits/assists execution if unfinished. Joining at the **point where the result is actually needed** preserves a wider window for parallel execution than joining right after forking.

### 3.4. A Parent Must Combine Both Results

If `combine` is addition:

```java
long leftValue = left.join();
return Math.addExact(leftValue, rightValue);
```

It must combine **each data region exactly once** without double counting. For non-commutative operations like string concatenation, operand order matters: even if left finishes after right, the final result must still combine in the **desired logical order**, not callback/log order.

## 4. Comparing Orders to Spot Mistakes

### 4.1. Commonly Recommended Pattern

```java
left.fork();
long rightValue = right.compute();
long leftValue = left.join();
return leftValue + rightValue;
```

This is a snippet inside `RecursiveTask<Long>.compute()` where `left/right` are subtasks of the same type. Advantage: one branch can be stolen while the other runs immediately.

### 4.2. Pattern That Reduces Parallelism: Joining Too Early

```java
left.fork();
long leftValue = left.join();
long rightValue = right.compute();
return leftValue + rightValue;
```

This can still yield the **correct result**, yet the running thread demands that `left` finish **before starting `right`**. That often loses the chance for `left` and `right` to progress concurrently across cores. It does not mean the pool will always use only one thread; strictly speaking, it **fails to exploit parallelism between the two branches the way the first pattern does**.

### 4.3. Fork Both Then Join Both

```java
left.fork();
right.fork();
long rightValue = right.join();
long leftValue = left.join();
return leftValue + rightValue;
```

This pattern works and is mentioned in Javadoc. Still, for uniform binary recursion, it adds an extra fork/queue operation compared to computing `right` immediately. When forking both, `ForkJoinTask` Javadoc recommends **joining in reverse order**, e.g., `a.fork(); b.fork(); b.join(); a.join();`, which is often more efficient than joining `a` before `b` due to queue/work-stealing behavior.

**Do not** conclude "forking two tasks is always wrong." Complex task graphs, multi-branch splits, or `invokeAll` may fit better. Yet for standard binary splitting, *fork one / compute one / join* is the clear, low-overhead baseline.

### 4.4. Neither Forking Nor Joining

```java
long leftValue = left.compute();
long rightValue = right.compute();
return leftValue + rightValue;
```

This is **sequential execution of both branches** on the current thread. That makes sense when the range is small, yet doing it at every recursion level prevents the framework from giving other workers anything to steal.

### 4.5. Forking Without Joining When the Result Is Needed

```java
left.fork();
long rightValue = right.compute();
return rightValue; // WRONG: drops left's result and may leave the task unfinished.
```

This is an **anti-pattern**. In divide and conquer, the parent needs `left`'s result before combining; omitting `join` both produces the wrong sum and leaves subtask lifetimes uncontrolled.

## 5. Relationships Among compute(), fork(), join(), invoke()

### 5.1. compute() Runs Immediately on the Calling Thread

`compute()` is the method defined by the subclass. When a worker calls `right.compute()`, `right` runs **synchronously on the current call stack**, without queuing itself. It can continue forking deeper subtasks.

### 5.2. fork() Schedules Without Retrieving the Result

`fork()` returns **the task itself**, convenient for fluent usage:

```java
ForkJoinTask<Long> pending = left.fork();
```

It does not mean `left.compute()` has finished. A task must not be arbitrarily re-`fork()`ed while active: Java docs warn this is a usage error unless it follows the completion and reinitialization contract (advanced task reuse is usually unnecessary for typical applications).

### 5.3. join() Retrieves Results and Handles Abnormal Completion

`join()` returns the result when the task completes. If the task throws an unchecked exception or error, `join()` propagates the failure via an unchecked exception/error per contract.

Differences from `Future.get()`:

| Aspect | `ForkJoinTask.join()` | `Future.get()` |
| --- | --- | --- |
| Returns result on completion | Yes | Yes |
| Can block/wait | Yes | Yes |
| When task throws exception | Throws corresponding unchecked RuntimeException/Error | Wraps cause in `ExecutionException` |
| Caller interrupted while waiting | Does not throw `InterruptedException` to abort immediately in basic overload | `get()` can throw `InterruptedException` |
| Timeout overload available | `join()` has no timeout overload | `get(timeout, unit)` exists |
| Designed for inside Fork/Join recursion | Very natural | Less natural |

**Do not call `join()` an operation that "never blocks."** It needs the result so it can wait, though inside a ForkJoinPool worker the runtime may assist work-stealing progress instead of purely passive waiting.

### 5.4. invoke() Suits Entry Points or Subtasks That Must Finish Immediately

`ForkJoinPool.invoke(root)` submits the root task to the pool and awaits the result. You can write:

```java
ForkJoinPool pool = new ForkJoinPool(4);
long sum = pool.invoke(new SumTask(...));
```

This is an illustrative snippet; `SumTask` and its arguments are defined in the complete example.

`ForkJoinTask.invoke()` on a task starts it on the current thread if appropriate, waits for completion, and returns the result. In binary splitting, calling `right.compute()` directly is usually clearer because you explicitly intend local execution.

### 5.5. invokeAll() When You Want the API to Manage Multiple Subtasks

```java
invokeAll(left, right);
long a = left.join();
long b = right.join();
return a + b;
```

This is a snippet inside a `RecursiveTask<Long>` subclass. `invokeAll` **has already waited** for the tasks to finish before returning (or completing abnormally); subsequent `join` calls retrieve the values. It is handy for multi-way branching, though not necessarily lower-overhead than fork-one/compute-one/join.

**If focusing on optimizing binary splits:** use fork left, compute right, join left. **If expressing a multi-way task graph cleanly:** `invokeAll` can fit; benchmark both.

## 6. Stopping Condition: Why Does "Local Processing" Have Two Meanings?

In Fork/Join, **local processing** appears at two levels:

1. **At an internal split node:** the parent worker directly calls `right.compute()` rather than forking `right`.
2. **At a leaf node:** once the range is small enough, the task runs a **sequential `for` loop** and returns the result without splitting further.

The two meanings are related yet distinct.

### 6.1. Exact Stopping Condition

Suppose `THRESHOLD = 4`:

```java
if (to - from <= THRESHOLD) {
    long sum = 0;
    for (int i = from; i < to; i++) {
        sum = Math.addExact(sum, numbers[i]);
    }
    return sum;
}
```

This is a snippet inside `RecursiveTask<Long>.compute()` with `numbers`, `from`, `to`, and `THRESHOLD` declared.

- For ranges of 0–4 elements: compute sequentially.
- For ranges over 4 elements: split in half.
- If `from == to`: empty range sum is 0.
- The threshold must be sensible and **positive**; threshold 0 can cause non-progressing splits on 1-element ranges if the code lacks a proper stopping condition.
- Not every dataset uses threshold 4; it is merely a small threshold to make the demo structure easy to observe.

### 6.2. Why Is a Threshold Needed?

Splitting all the way down to individual elements can make task count and queue/fork/join overhead greater than the actual arithmetic cost. Conversely, if threshold is too large, only a few heavy tasks exist and other workers lack work.

Optimal tuning depends on:

- Total element count and data distribution.
- Computation cost per element.
- Pool core count / parallelism.
- Evenness of splits vs. heavily skewed branches.
- Task allocation cost, data references, cache locality, and memory bandwidth.
- Whether tasks involve I/O/synchronization or are pure CPU-bound.
- Work-stealing and queue contention.

There is no single threshold formula fitting every workload. Measure candidate thresholds with JMH or solid benchmarks and test under production load.

## 7. Complete Java 17+ Program: RecursiveTask Computing a Sum

The example **`ForkComputeJoinDemo.java`** solves array summation with `RecursiveTask<Long>`, using the exact order **fork left → compute right → join left**.

To demonstrate deterministic task structure rather than relying on scheduling, the demo uses two `LongAdder`s:

- `forked` counts how many times code calls `left.fork()`.
- `leaves` counts small regions summed sequentially.

With 16 numbers and `THRESHOLD = 4`, the binary-split tree has **4 leaves** and **3 internal nodes**, so fork calls equal **3**, regardless of which worker executes each leaf.

**File: `ForkComputeJoinDemo.java`**

```java
import java.util.concurrent.ForkJoinPool;
import java.util.concurrent.RecursiveTask;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.LongAdder;
import java.util.stream.LongStream;

public class ForkComputeJoinDemo {
    private static final int THRESHOLD = 4;

    private static final class SumTask extends RecursiveTask<Long> {
        private final long[] numbers;
        private final int from;
        private final int to;
        private final LongAdder forked;
        private final LongAdder leaves;

        SumTask(long[] numbers, int from, int to,
                LongAdder forked, LongAdder leaves) {
            this.numbers = numbers;
            this.from = from;
            this.to = to;
            this.forked = forked;
            this.leaves = leaves;
        }

        @Override
        protected Long compute() {
            if (to - from <= THRESHOLD) {
                leaves.increment();
                long result = 0L;
                for (int i = from; i < to; i++) {
                    result = Math.addExact(result, numbers[i]);
                }
                return result;
            }
            int mid = from + (to - from) / 2;
            SumTask left = new SumTask(numbers, from, mid, forked, leaves);
            SumTask right = new SumTask(numbers, mid, to, forked, leaves);

            forked.increment();
            left.fork();
            long rightResult = right.compute();
            long leftResult = left.join();
            return Math.addExact(leftResult, rightResult);
        }
    }

    public static void main(String[] args) throws Exception {
        long[] data = LongStream.rangeClosed(1, 16).toArray();
        LongAdder forked = new LongAdder();
        LongAdder leaves = new LongAdder();
        ForkJoinPool pool = new ForkJoinPool(4);
        try {
            long result = pool.invoke(
                    new SumTask(data, 0, data.length, forked, leaves));
            long sequential = LongStream.of(data).sum();
            System.out.println("parallel sum = " + result);
            System.out.println("sequential sum = " + sequential);
            System.out.println("matching = " + (result == sequential));
            System.out.println("fork calls = " + forked.sum());
            System.out.println("leaf computations = " + leaves.sum());
            System.out.println("pool parallelism = " + pool.getParallelism());
        } finally {
            pool.shutdown();
            if (!pool.awaitTermination(5, TimeUnit.SECONDS)) {
                pool.shutdownNow();
            }
        }
    }
}
```

Compile and run:

```bash
javac --release 17 ForkComputeJoinDemo.java
java ForkComputeJoinDemo
```

**Verified stdout on Windows/JDK 24, Java 17-compatible code:**

```text
parallel sum = 136
sequential sum = 136
matching = true
fork calls = 3
leaf computations = 4
pool parallelism = 4
```

**Why is the output deterministic?**

1. `LongStream.rangeClosed(1,16)` creates 16 numbers from 1 to 16; the exact sum is 136.
2. `pool.invoke(...)` waits for the root task to finish, so before printing, all computation branches have joined up the tree.
3. Split tree: `[0,16)` into `[0,8)` and `[8,16)`, then into four length-4 segments — exactly 4 leaves.
4. Each internal node calls `left.fork()` once, giving exactly 3 calls.
5. `LongAdder` allows multiple tasks to increment counters safely; `sum()` is only read **after the root completes**.
6. `pool.getParallelism()` is the target parallelism configured with constructor argument 4; it does **not** prove 4 threads ran concurrently at all times.
7. `Math.addExact` makes addition throw `ArithmeticException` if `long` overflows, preventing silent overflow errors inside tasks. This dataset is small so it does not overflow.

**Do not** print thread names or rely on steal count to verify results. Those values are not deterministic across schedules.

### 7.1. Explaining the Split Tree

```text
Sum [0,16) -> 136
├── left [0,8)  -> 36     <- fork() at root
│   ├── [0,4)  -> 10      <- fork()
│   └── [4,8)  -> 26      <- local compute() at this level
└── right [8,16) -> 100   <- local compute() at root
    ├── [8,12)  -> 42     <- fork()
    └── [12,16) -> 58     <- local compute()
```

Sum of the four leaves: `10 + 26 + 42 + 58 = 136`. Each parent joins the forked branch and adds the two results. Any suitable worker may execute a given leaf; data structure does not depend on execution schedule.

### 7.2. Why Not Put Counters in a Shared Plain long Variable?

If multiple tasks execute `long forkedCount++`, that is a **data race**, and increments can be lost. `LongAdder` allows safe concurrent increments. It is used here to illustrate branch counts, not as a required component of every Fork/Join algorithm.

### 7.3. Why Split by [from,to)?

**Half-open** intervals prevent overlaps: left `[from,mid)`, right `[mid,to)`. With `mid = from + (to-from)/2`, we avoid direct `from + to` addition that could overflow for large indices (even though this example is small). Every element appears exactly once in the tree.

## 8. Explaining Scheduling: fork Does Not Promise Parallelism

With `left.fork(); right.compute(); left.join();`, there are at least these valid execution timelines:

**Case A: another worker steals successfully**

```text
W1: left.fork() ---- right.compute() -------- left.join() -> result
                          |
W2:         left.compute() -------- complete
```

Both branches overlap in time, increasing parallelism.

**Case B: nobody steals left**

```text
W1: left.fork() ---- right.compute() ---- left.join()
                                            |
                                      W1/pool processes left
                                            |
                                         combine
```

There is no guarantee a forked task will run on another worker. This model provides **an opportunity for parallelism**, not mandatory parallel execution.

**Case C: workload imbalance**

The right branch might be much shorter than the left. W1 finishes right early and reaches join while left is still running on W2, or W1 assists other work. When data has heavily skewed branches, a fixed 50/50 index split/threshold may not balance **compute time**; check the actual complexity of each element/branch.

### 8.1. Printing Worker Names to "Prove" Results Misses the Point

For instance:

```java
System.out.println(Thread.currentThread().getName());
```

this snippet may run on any worker. Log lines can interleave unpredictably; console printing also alters timing and performance. For observation, use metrics and low-overhead tracing, while **asserting outputs based on data**, not thread-name order.

## 9. Second Java 17+ Program: RecursiveAction Processing Disjoint Regions

If a task does not need to return a value but needs to update data **in non-overlapping regions**, `RecursiveAction` can fit. It returns `Void` at the `ForkJoinTask` level; `join()` here mainly guarantees **completion**.

Example: doubling each element of an `int[]`. Subtasks share the array reference yet **only write to the index slice they own**. The parent joins every child before returning, so main reading the array after `pool.invoke(...)` is safe with respect to work lifecycle.

**File: `DisjointArrayActionDemo.java`**

```java
import java.util.Arrays;
import java.util.concurrent.ForkJoinPool;
import java.util.concurrent.RecursiveAction;
import java.util.concurrent.TimeUnit;

public class DisjointArrayActionDemo {
    private static final class DoubleRange extends RecursiveAction {
        private final int[] values;
        private final int from;
        private final int to;

        DoubleRange(int[] values, int from, int to) {
            this.values = values;
            this.from = from;
            this.to = to;
        }

        @Override
        protected void compute() {
            if (to - from <= 2) {
                for (int i = from; i < to; i++) {
                    values[i] = Math.multiplyExact(values[i], 2);
                }
                return;
            }
            int mid = from + (to - from) / 2;
            DoubleRange left = new DoubleRange(values, from, mid);
            DoubleRange right = new DoubleRange(values, mid, to);
            left.fork();
            right.compute();
            left.join();
        }
    }

    public static void main(String[] args) throws Exception {
        int[] numbers = {1, 2, 3, 4, 5, 6, 7, 8};
        ForkJoinPool pool = new ForkJoinPool(2);
        try {
            pool.invoke(new DoubleRange(numbers, 0, numbers.length));
            System.out.println("doubled = " + Arrays.toString(numbers));
            System.out.println("length = " + numbers.length);
        } finally {
            pool.shutdown();
            if (!pool.awaitTermination(5, TimeUnit.SECONDS)) {
                pool.shutdownNow();
            }
        }
    }
}
```

Run:

```bash
javac --release 17 DisjointArrayActionDemo.java
java DisjointArrayActionDemo
```

**Verified stdout on Windows/JDK 24, Java 17-compatible code:**

```text
doubled = [2, 4, 6, 8, 10, 12, 14, 16]
length = 8
```

In this example, `join()` on `RecursiveAction` is not used to obtain a number or returned array, but to ensure the left task finishes before the parent task completes. Only after `pool.invoke(root)` returns normally does main print the values. No two tasks update the **same index** because `[from,mid)` and `[mid,to)` do not overlap.

### 9.1. Splitting an Array by Range Is a Simple Data Ownership Pattern

Array elements are shared memory, yet each leaf modifies only the region owned by that task. No per-multiplication lock is needed provided no other thread reads/writes the same indices during computation and all tasks are joined before main reads. If branches overlap, fix the partitioning or use proper synchronization.

### 9.2. Why Not Use RecursiveTask to Return a New Array?

You can, yet if the goal is mutating each element directly inside an app-owned array, `RecursiveAction` avoids allocating a large result object at every branch. If pure functional computation is required or input must not be mutated, use `RecursiveTask` returning a new result/buffer with a clear immutability contract. Choice depends on the goal.

## 10. Differences Between RecursiveTask and RecursiveAction

| Aspect | `RecursiveTask<V>` | `RecursiveAction` |
| --- | --- | --- |
| Method to override | `protected V compute()` | `protected void compute()` |
| Return value of `join()` | Value of type V | `null` upon normal completion |
| Typical use cases | Sum, max, statistics, independent results | Updating disjoint regions, in-place transforms |
| Combining results | Parent adds/merges two branches | Parent awaits children, or manages external output |
| Needs recursion limit | Yes | Yes |
| Can fork one, compute one, join | Yes | Yes |
| Can use `invokeAll` | Yes | Yes |

Do not use `RecursiveAction` and skip joining if the parent must ensure child side effects have finished. Also, do not assume `RecursiveTask` automatically "combines two results"; you must write `combine` inside `compute()`.

## 11. When to Use invokeAll Instead of the fork/compute/join Pattern?

`invokeAll(left,right)` directly expresses "both tasks must finish." It reads cleanly in algorithms like sort/transform when all children must be awaited. Example in `RecursiveAction.compute()`:

```java
invokeAll(
        new DoubleRange(values, from, mid),
        new DoubleRange(values, mid, to));
```

This snippet uses the `DoubleRange` class from the complete example and valid `values/from/mid/to` variables. The method forks and joins using the library's implementation, though it cannot promise higher speed than a hand-written pattern across every workload.

### 11.1. invokeAll with RecursiveTask Still Requires join to Fetch Values

```java
RecursiveTask<Long> left = new SumTask(...);
RecursiveTask<Long> right = new SumTask(...);
invokeAll(left, right);
long result = left.join() + right.join();
```

This is **pseudocode**; `SumTask` and its constructor are defined elsewhere, and `...` represents actual parameters to supply. `invokeAll` awaits both, then `join` retrieves the values. If a child fails, `invokeAll` may throw an exception; remaining children may be cancelled, though exact state must be checked per Javadoc.

### 11.2. Reverse-Order Joining When Forking Multiple Tasks

If you manually fork multiple subtasks, `ForkJoinTask` Javadoc states joins should generally proceed **from the most recently forked task back to the earliest forked task** (innermost-first or reverse fork order):

```java
a.fork();
b.fork();
b.join();
a.join();
```

This can leverage locality/queue behavior better than `a.join(); b.join();`. Do not apply this rule to business logic if output must be ordered differently; **waiting order** and **result-combining order** are two separate concerns.

## 12. Splitting Thresholds and Real-World Costs

An algorithm halving an array of size `N` down to leaves of at most `T` elements typically produces around **N/T** leaf tasks (ignoring rounding), and roughly `leaves - 1` internal nodes for a full binary tree. However, **speedup does not scale proportionally with leaf count**:

- Task creation, queue operations, scheduling, and stealing all carry cost.
- ForkJoin worker count is finite.
- Memory/CPU caches and false sharing can hurt throughput.
- Branches can distribute work unevenly.
- The combine step can become a bottleneck.
- I/O or lock operations can prevent workers from processing other tasks.
- JVM JIT, warm-up, CPU throttling, and GC affect benchmarks.

### 12.1. Threshold Too Small

If each leaf just adds one number, allocating tasks and coordinating them can cost more than the addition itself. Over-forking/joining fills queues and increases GC pressure. Base the threshold on processing cost, not on "more tasks means faster."

### 12.2. Threshold Too Large

If only 1–2 giant leaves exist on a many-core machine, other workers sit idle with nothing to steal. Choose a threshold giving enough concurrent tasks on large workloads while avoiding too many tiny tasks.

### 12.3. Tuning Threshold with Benchmarks

Testing levels like 512, 2,048, 8,192, and 32,768 is **only a candidate measurement sweep**, not universally recommended values. Keep dataset, parallelism, and computation logic constant; measure throughput, p95 latency, allocations, GC, and accuracy. Run warm-up and multiple iterations with JMH or a reliable benchmark tool.

### 12.4. Split by Cost, Not Just Element Count

If a few elements carry unusually heavy work, a 50/50 count split can be heavily skewed in time. Consider partitioning based on estimated work, adaptive chunking, or work queues; just avoid making branching code so complex that its overhead outweighs the benefit.

## 13. Work-Stealing Cannot Cure Every Bottleneck

`ForkJoinPool` can distribute subtasks when workers are idle, yet it cannot:

- Automatically run a non-splittable sequential loop across multiple cores.
- Eliminate lock contention on shared data.
- Guarantee every fork runs on a different worker.
- Exceed the machine's memory bandwidth.
- Turn blocking I/O into nonblocking I/O without redesign.
- Rescue a task dependency algorithm **containing a wait cycle**.
- Reduce the cost of creating millions of tasks when the threshold is too low.
- Make a non-associative or non-deterministic combine operation deterministic.

### 13.1. A Task on the Main Thread Differs from One Inside a Pool

If outside a pool you call `new SumTask(...).fork()` directly, `ForkJoinTask` Javadoc states it uses the **common pool** when not already executing inside a `ForkJoinPool`. This may **differ from your intent to use a custom pool**. For an explicit entry point, use `pool.invoke(root)` or `pool.submit(root)` and obtain results from the handle.

### 13.2. Avoid Arbitrarily Mixing Pools Inside Recursion

Forking a child from a worker in a custom pool normally submits to the **current pool**. If inside one pool's `compute` you submit subtasks to another pool and wait cyclically, you create complex dependencies and deadlock/starvation risks. Keep one root computation and one pool owner unless there is a compelling reason to separate them.

## 14. Join and Dependency Relationships

### 14.1. DAGs, Never Cycles

Fork/Join fits **DAG (directed acyclic graph)** task graphs. Every parent awaits its children, yet children **must never await their parent**. Faulty example:

```text
Task A forks Task B, then joins B
Task B waits for Task A to finish
           A --> B --> A
```

A wait cycle cannot be satisfied and risks deadlock. `ForkJoinTask` Javadoc requires join dependencies to be acyclic.

### 14.2. Join Does Not Prevent Data Races

Even if the parent awaits `join` before combining, two children can still mutate a shared variable **while running concurrently**:

```java
sharedCounter++; // Wrong if two tasks run concurrently and sharedCounter is unsynchronized.
```

This is an anti-pattern. If each task returns a local `long` and the parent combines after joining, no shared counter is needed. If updating shared statistics is mandatory, use `LongAdder`/atomics/locks with proper semantics and measure contention.

### 14.3. Memory Visibility Relationships

`ForkJoinTask` Javadoc specifies visibility guarantees when a task is forked and after its result is joined/completed. In clean divide-and-conquer code:

- The parent creates children with immutable parameters/ranges before `fork()`.
- Children compute on **private data or non-overlapping regions**.
- The parent does not read a running child's results/side effects before `join`.
- After a successful `join`, the parent uses the completed child's value.
- The root completes before main reads results from `pool.invoke(root)`.

Never write a plain boolean variable in one thread and spin-wait for it in another without synchronization. Rely on `join`/`invoke` results and concurrency primitives with clear contracts.

### 14.4. Do Not Depend on Intermediate Result Ordering

Child logs or completion order can differ between runs. Final results must be combined by deterministic rules, such as sum, max, or range-ordered merging.

## 15. Combine Operations: Associativity, Commutativity, and Correctness

For numeric sums, mathematical addition is associative and commutative. On a computer, however, consider:

- `int/long` can overflow; use `Math.addExact` if detection is required instead of wraparound.
- `double` has floating-point rounding error; changing addition grouping can change the final result.
- `String` concatenation is not commutative: "left + right" differs from "right + left."
- Some operations are not associative, e.g., subtraction: `(a-b)-c` differs from `a-(b-c)`.
- If combining has side effects (file writes, DB updates), completion order and retries become critical.

**Rule:** a Fork/Join algorithm needs splitting and combining that preserve problem semantics. Never reorder data merely because one task finished earlier. When data requires ordering, combine by **position/sequence**, not worker schedule.

### 15.1. Is Double Summation Deterministic?

A fixed split tree combining results according to a fixed tree shape can preserve a specific evaluation order in code despite varying worker schedules. Still, the result can **differ from left-to-right sequential addition**, because floating-point addition is not associative. Do not treat every decimal discrepancy as a race bug; evaluate precision and acceptable error tolerance.

### 15.2. Should Parallel Streams Replace Manual Fork/Join?

For straightforward map/filter/reduce tasks, Java parallel streams can be shorter with less code, typically using `ForkJoinPool.commonPool()` in standard implementations. When you need fine-grained control over task splitting, thresholds, data region ownership, and combining, a custom `RecursiveTask`/`RecursiveAction` remains valuable. Avoid assuming a parallel stream is always faster than a sequential stream, especially on small datasets or blocking tasks.

## 16. Blocking I/O and Thread Pools: What to Avoid

`ForkJoinPool` is optimized for splittable computational tasks, mostly **CPU-bound without long blocks**. Java SE 17 documentation recommends avoiding blocking I/O and prolonged synchronized waits inside `ForkJoinTask.compute()`.

### 16.1. Anti-Pattern: Reading Network/DB/Files Inside a Leaf

```java
@Override
protected Long compute() {
    // Do not call blocking HTTP/DB/Files.readAllBytes across thousands of leaves
    // without dedicated thread/pool design and concurrency limits.
    return fetchFromRemoteService();
}
```

This is **anti-pattern illustrative code**; `fetchFromRemoteService()` is not defined in a complete example. If many workers block on external I/O, they have no CPU time for other forked subtasks, risking starvation and poor throughput. Work stealing **does not guarantee** the pool fully compensates when threads block on ordinary I/O or synchronization.

### 16.2. ManagedBlocker Is an Advanced Tool

`ForkJoinPool.ManagedBlocker` and `ForkJoinPool.managedBlock(...)` allow the pool to **recognize a potentially blocking operation** and optionally supply spare workers to maintain parallelism. It does not make external I/O nonblocking and does not justify flooding the pool with unbounded blocking operations.

Use `ManagedBlocker` when you genuinely must integrate with `ForkJoinPool` and understand `isReleasable()`, `block()`, and exception/cancellation contracts. For many applications, a cleaner design is **offloading I/O to a dedicated executor** or using proper async APIs, submitting only CPU work to `ForkJoinPool`.

### 16.3. Do Not Call join on a Hung External Task Graph

`join` fits best when dependencies form a clear, terminating divide-and-conquer structure. If a task awaits an external event whose completion requires a blocked worker, starvation/deadlock can occur. Never use `join` as an ad-hoc signaling wait among unrelated tasks.

## 17. Private Pool vs. commonPool(): Ownership and Lifecycle

### 17.1. Private Pool

```java
ForkJoinPool pool = new ForkJoinPool(4);
try {
    long result = pool.invoke(new SumTask(...));
    // Use result.
} finally {
    pool.shutdown();
    pool.awaitTermination(5, TimeUnit.SECONDS);
}
```

This is an illustrative snippet requiring `SumTask`, a constructor, and `InterruptedException` handling. Application-created pools need explicit lifecycle management so thread resources do not linger needlessly. When tasks remain running at shutdown, define a graceful vs. forced policy, timeouts, and error reporting.

### 17.2. Java 17 Has No try-with-resources for ForkJoinPool

In **Java 17**, `ForkJoinPool` does not implement `AutoCloseable`. The pattern:

```java
try (ForkJoinPool pool = new ForkJoinPool(4)) {
    // ...
}
```

**does not compile with `javac --release 17`.** In newer JDKs, `ExecutorService` gained `AutoCloseable`, but this lesson targets Java 17 as its baseline: use `try/finally` and `shutdown()/awaitTermination()`.

### 17.3. Shared Pool

`ForkJoinPool.commonPool()` is a JVM-shared pool used by many APIs/applications. It suits short CPU tasks yet **is not exclusively owned by any single module**. Per Java SE 17, calling `shutdown()`/`shutdownNow()` on the common pool has no effect on terminating it like a private pool.

Do not dump millions of blocking tasks into the common pool assuming they only affect your module. If isolation is needed, create a private pool — still choosing parallelism and throttling carefully.

### 17.4. Parallelism Is Not a Fixed Simultaneous Worker Count

`new ForkJoinPool(4)` configures target parallelism 4. The pool manages worker lifecycles dynamically; there is no guarantee exactly four threads are running at every moment. Raising parallelism indefinitely does not add physical CPU cores and can worsen contention and memory overhead.

## 18. Handling Exceptions, Cancellation, and Interruption

### 18.1. Exceptions in Child Tasks

If a leaf `compute()` throws a `RuntimeException` or `Error`, that task's `join()` can throw the corresponding error. In examples using `Math.addExact`, if data overflows `long`, `ArithmeticException` can propagate up to `pool.invoke(root)`.

**Do not swallow exceptions and replace them with 0**, as the resulting sum could be silently wrong. Report errors or apply a clearly documented data-skipping policy.

### 18.2. ForkJoinTask.join vs. Future.get

- `join()` does not throw `InterruptedException` while the thread waits, and has no timeout overload.
- `Future.get()` can throw `InterruptedException` and `ExecutionException`.
- `Future.get(timeout, unit)` enforces a wait deadline.
- `ForkJoinTask.isDone()` is true for success, failure, and cancellation alike; use `isCompletedNormally()`/`isCompletedAbnormally()` to distinguish.
- `cancel(true)` on a `ForkJoinTask` does not guarantee interrupting a computing worker; per `ForkJoinTask` Javadoc, the `mayInterruptIfRunning` parameter has no effect in the default implementation.

### 18.3. Cancellation Is Not a Rollback of Side Effects

If a `RecursiveAction` has already doubled half an array and another branch is cancelled or fails, the array **may be partially modified**. `ForkJoinTask` provides no transaction rollback. If whole-array atomicity is required, compute into a separate array/buffer and publish only on root success, or implement a recovery mechanism.

### 18.4. invokeAll When One Task Fails

If `invokeAll(left,right)` completes abnormally, it can throw an exception and remaining tasks may be cancelled; post-failure states must be checked rather than assuming both finished normally. Use `isCompletedNormally()`/`getException()` for diagnostics.

## 19. Correctness for Shared Data

### 19.1. Concurrent Reads on Immutable Data Are Generally Safe

Multiple `SumTask`s concurrently reading regions of an **unmodified `long[]` during computation** can run safely in parallel, provided the array was properly published/passed before forking. Never mutate the array from the main thread while the pool is reading it.

### 19.2. Writing to Non-Overlapping Regions

In the `RecursiveAction` demo, each leaf writes strictly within `[from,to)`; other leaves never touch those elements. The parent joins children before completing. This pattern fits image tiles, array transforms, and certain sorting algorithms.

### 19.3. Overlapping Writes Require Synchronization

If two tasks both modify `values[5]`, there is a race. Pick a different partition or use proper atomics/locks. Avoid coarse-grained locks around every element, which can negate parallelism benefits.

### 19.4. Avoid Shared Intermediate Result Variables When Unnecessary

Wrong:

```java
sharedSum += partialSum; // Race if executed by multiple tasks concurrently.
```

Better: each child **returns a partial result**, and the parent `join`s and combines. This is simpler, lowers contention, eases testing, and avoids lost updates.

## 20. Performance Strategies and Monitoring

To optimize Fork/Join, measure:

- Wall-clock time of the full root computation.
- CPU utilization and physical core count.
- Task/fork counts; leaf counts and leaf sizes.
- `ForkJoinPool.getStealCount()` — estimated steals, **not** a count of tasks guaranteed to have run in parallel.
- `getQueuedTaskCount()`, `getQueuedSubmissionCount()` — estimates for observation, not correctness assertions.
- Allocation rate and GC pressure.
- Memory bandwidth and cache misses if profiling.
- Distribution of leaf execution times.
- Combine time and contention.

### 20.1. Do Not Benchmark on a Single Run of a Few Elements

The 16-number example explains mechanics; it does not prove Fork/Join beats a `for` loop. Summing 16 numbers should usually be sequential. Apply parallelism only when per-task work is large enough to offset overhead.

### 20.2. JMH and Realistic Benchmarks

When benchmarking:

1. Build a large enough dataset matching real workload distribution.
2. Warm up the JVM/JIT.
3. Compare sequential loop, Fork/Join, and alternatives like streams.
4. Vary thresholds and parallelism.
5. Verify all variants produce identical results.
6. Run multiple iterations and record variance/tail behavior.
7. Never print to the console inside timed loops.
8. Check CPU throttling, memory pressure, and GC.

Never wrap one tiny run in `System.nanoTime()` and claim "fork/join is always faster."

### 20.3. The getSurplusQueuedTaskCount Heuristic

`ForkJoinTask.getSurplusQueuedTaskCount()` returns an **estimate** of tasks sitting in the local queue relative to stealable capacity across workers. Some advanced algorithms use it to stop forking once the local queue grows too deep. This is a **workload-dependent optimization**, not a replacement for the base-case threshold or correctness checks.

Do not turn this heuristic into a rigid rule like "always fork when count < 3" in all scenarios; queue depth fluctuates with scheduling.

## 21. Design Checklist

- [ ] Can the problem split into independent parts whose results combine accurately?
- [ ] Are `[from,to)` bounds and `mid` defined cleanly without overlaps?
- [ ] Is there a stopping condition to process leaves sequentially?
- [ ] Is threshold large enough to avoid creating millions of tiny tasks?
- [ ] At internal nodes, is the **fork one branch → compute the other → join** pattern used where fitting?
- [ ] Is joining immediately after `fork()` avoided while local work remains?
- [ ] Are both results combined after joining?
- [ ] Is `fork` distinguished as scheduling rather than spawning a new thread?
- [ ] Is it clear `compute()` executes directly on the current thread?
- [ ] Are thread names and fork order avoided as execution-order assumptions?
- [ ] When forking multiple tasks, is reverse-order joining or `invokeAll` considered?
- [ ] Are join dependencies guaranteed to form an acyclic DAG?
- [ ] Is shared input prevented from uncoordinated concurrent mutation?
- [ ] Do `RecursiveAction` leaves write to strictly disjoint array regions?
- [ ] Do intermediate results use local variables/returns instead of unsynchronized shared mutation?
- [ ] For large integers, are overflow and `Math.addExact` considered?
- [ ] For floating-point, are grouping-order differences accounted for?
- [ ] Are long blocking I/O / DB calls kept out of the CPU pool unless explicitly managed?
- [ ] Are `ManagedBlocker` or a dedicated I/O executor considered when truly needed?
- [ ] Is re-forking a currently running task avoided?
- [ ] Is calling `new Task().fork()` outside a pool avoided when expecting a custom pool?
- [ ] Does the owner of a self-created pool shut it down and await termination?
- [ ] On a Java 17 baseline, is try-with-resources avoided on `ForkJoinPool`?
- [ ] Is shutting down the system-shared `commonPool` avoided?
- [ ] Are child errors propagated to the caller rather than swallowed?
- [ ] Is it understood that cancellation does not roll back `RecursiveAction` side effects?
- [ ] Do tests assert final values rather than scheduling or thread names?
- [ ] Do benchmarks compare identical inputs/outputs with warm-up and substantial workloads?

## 22. Common Misconceptions

**1. "`fork()` creates a new Thread."** False. It schedules a `ForkJoinTask` in the pool.

**2. "Forking a branch guarantees it runs on another worker."** False. Work-stealing permits it, yet does not guarantee a steal happens.

**3. "`compute()` always runs in parallel."** False when called directly; it runs on the calling thread, and only forked subtasks have the chance to execute concurrently.

**4. "`left.fork(); left.join(); right.compute()` is just as optimal as computing before joining."** Usually offers less overlap between the two branches.

**5. "You must fork both branches at every node."** No. Fork-one/compute-one/join usually saves overhead.

**6. "Forking both and joining in any order performs identically."** Not necessarily; Javadoc suggests joining in reverse fork order is often better.

**7. "`join()` only returns status, not a value."** With `RecursiveTask`, it returns `V`; with `RecursiveAction`, there is no business return value.

**8. "No need to join once forked."** False whenever the parent needs the child's result or completion.

**9. "`join()` never waits."** False. It waits if needed, though `ForkJoinPool` has mechanisms to assist progress.

**10. "`join()` throws `InterruptedException` just like `get()`."** False. The two APIs have different interruption/exception semantics.

**11. "A leaf doing one addition is great because smaller tasks mean more parallelism."** False; overhead typically outweighs work.

**12. "Threshold 4 is optimal for every array."** False; that is just a demo setting.

**13. "Two branches can update a shared plain `long` without locking."** False; lost updates and data races occur.

**14. "Two `RecursiveAction`s updating the same index are safe because we `join` afterward."** False; joining later does not erase a race that happened before join.

**15. "`ForkJoinTask` count equals `Thread` count."** False; many tasks can run on few workers.

**16. "`ForkJoinPool` parallelism 4 proves 4 threads work simultaneously."** False; it configures the target parallelism level.

**17. "Print thread names to assert program correctness."** False; scheduling is non-deterministic.

**18. "No need to worry about overflow when summing."** False if the problem requires exact integers.

**19. "Floating-point reductions always match sequential bit-for-bit."** Not guaranteed if evaluation order changes.

**20. "`ForkJoinPool` automatically optimizes blocking I/O."** Not guaranteed for unmanaged blocking.

**21. "`ManagedBlocker` turns I/O into async."** False; it merely helps the pool manage parallelism when notified a task may block.

**22. "A task graph can join in a cycle because the pool resolves it."** False; cyclic dependencies can deadlock.

**23. "Calling `commonPool.shutdown()` stops all JVM tasks."** On Java 17, shutting down the common pool has no effect like shutting down a private pool.

**24. "`ForkJoinPool` implements `AutoCloseable` in Java 17."** False; use `shutdown` in `finally`.

**25. "Cancel undoes every array element a `RecursiveAction` already modified."** False; there is no automatic transaction.

**26. "Results in the demo come from multiple threads, so fork count varies per run."** No; deterministic tree splitting and thread-safe counters make call counts deterministic.

**27. "Parallel streams are always better than `RecursiveTask` or a `for` loop."** False; it depends on workload and implementation.

**28. "You can re-fork the same running task instance to save allocations."** False under task usage rules.

## 23. Self-Check Questions

**1.** What kind of problems is Fork/Join meant for? — CPU workloads splittable into independent subproblems with a combine rule.

**2.** What does `fork()` do? — Schedules a task for pool execution without directly returning its result.

**3.** Where does a directly called `compute()` run? — On the current thread.

**4.** What does `join()` do? — Waits for / assists task completion, then returns the result or propagates failures.

**5.** Recommended three-step order for binary splits? — `left.fork(); right.compute(); left.join();`.

**6.** Why compute before joining? — Uses the current worker's CPU, gives the forked child a chance to run concurrently, and avoids premature waiting.

**7.** Can both branches be forked? — Yes, though it adds overhead; consider `invokeAll` or reverse-order joining.

**8.** What type does `RecursiveTask<V>` return? — `V` via `compute()`/`join()`.

**9.** Does `RecursiveAction` return a business result? — No; it is for executing actions.

**10.** Can `ForkJoinPool.invoke(root)` block? — Yes, it awaits root completion and returns the result.

**11.** Does `fork()` guarantee a new thread? — No.

**12.** What is work-stealing? — An idle worker takes unstarted tasks from another worker's queue.

**13.** Why have a `THRESHOLD`? — To avoid splitting into tasks so tiny that scheduling cost exceeds compute cost.

**14.** With 16 elements and threshold 4, how many leaves exist? — 4.

**15.** With the fork-one-branch pattern, how many `fork` calls occur in a 4-leaf tree? — 3.

**16.** Why must a parent join its child before combining? — To obtain the result and satisfy completion visibility.

**17.** Does `join` guarantee no data race between two leaves? — No; you must partition regions independently or synchronize.

**18.** Can a read-only `long[]` input be shared across multiple tasks? — Yes, provided the data is not mutated concurrently.

**19.** When are two `RecursiveAction`s on an array safe? — When writing non-overlapping regions and joined before results are read.

**20.** How does `join()` differ from `Future.get()` on task failure? — `join` propagates unchecked errors, whereas `get` typically wraps in `ExecutionException`.

**21.** Does `join()` throw `InterruptedException` while waiting? — No.

**22.** What is `Future.get(timeout)` used for? — Waiting for completion with a time bound.

**23.** Which operations can behave differently when combine order changes? — Subtraction, ordered concatenation, and floating-point reductions.

**24.** Why avoid long blocking DB/file I/O inside a ForkJoin worker? — It can tie up workers and cause starvation.

**25.** What does `ManagedBlocker` help with? — Allows the pool to recognize and compensate workers on declared blocking; does not turn I/O async.

**26.** When calling `fork()` outside a `ForkJoinPool`, what is used by default? — The common pool when the task is not running inside a private pool.

**27.** How must a private pool be cleaned up in Java 17? — Call `shutdown` and `awaitTermination` in `finally` per policy.

**28.** Should a module shut down `commonPool()`? — No; it is shared and shutdown has no private-pool termination effect on Java 17.

**29.** Why not use thread names to assert output? — Scheduling and work-stealing are non-deterministic.

**30.** How should performance be measured? — Benchmark the same workload, verify correctness, vary threshold/parallelism, and measure overhead, CPU, and GC.

## 24. Official Java SE 17 Documentation

- [Java SE 17 — ForkJoinTask](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/concurrent/ForkJoinTask.html): `fork`, `join`, `invoke`, `invokeAll`, exception semantics, join ordering, work-stealing hints, and DAG requirement.
- [Java SE 17 — RecursiveTask](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/concurrent/RecursiveTask.html): result-bearing recursive pattern, fork-one/compute/join, threshold emphasis.
- [Java SE 17 — RecursiveAction](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/concurrent/RecursiveAction.html): non-returning recursive pattern, array-range processing.
- [Java SE 17 — ForkJoinPool](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/concurrent/ForkJoinPool.html): work-stealing, commonPool, parallelism, pool lifecycle, and ManagedBlocker.
- [Java SE 17 — ForkJoinPool.ManagedBlocker](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/concurrent/ForkJoinPool.ManagedBlocker.html): managed blocking contract.
- [Java SE 17 — LongAdder](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/concurrent/atomic/LongAdder.html): concurrently updated statistics counters.
- [Java SE 17 — Future](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/concurrent/Future.html): differences between get/join, timeout/cancellation.

**Remember:** In a binary-split Fork/Join tree, the pattern **`left.fork(); long right = rightTask.compute(); long leftResult = left.join(); combine(leftResult,right)`** keeps the current worker doing useful work while giving the forked branch a chance to be stolen by another worker. Use a **threshold** to keep leaves large enough, **join** before using results/side effects, partition data ranges without overlap, and avoid shared mutable state and long blocking I/O. Forking **does not spawn a separate thread**, and `join()` does not guarantee "no waiting"; actual speed depends on workload, scheduling, parallelism, and task cost.