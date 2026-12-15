# `RecursiveTask` for Results and `RecursiveAction` for Actions in Java Fork/Join

## 1. Scenario: Same Divide-and-Conquer Approach, Two Different Output Models

When processing a very large array, we can split it into small ranges, process them independently, and then combine the results. This is the *divide and conquer* approach suited to the Java Fork/Join framework. However, there are two distinct kinds of needs:

- **Compute and return a result:** sum, maximum value, statistics, count of elements matching a condition, result tree, etc. In this case, we typically extend `RecursiveTask<V>`, implement `protected V compute()`, and **return a value of type V**.
- **Perform an action without a return value:** transform array elements at independent positions, populate data into non-overlapping regions, perform work with controlled side effects, etc. In this case, we typically extend `RecursiveAction`, implement `protected void compute()`, and complete **without returning an application value**.

Both are subclasses of `ForkJoinTask` scheduled via `ForkJoinPool` and can use `fork()`, `join()`, and `invokeAll(...)` to coordinate subtasks. The decisive difference is the **type and meaning of the result**: `RecursiveTask<Long>` yields a `Long`, whereas `RecursiveAction` is a `ForkJoinTask<Void>`, so the result of `join()`/`invoke()` is `null` upon normal completion. This does not mean the action has no effect; the effect typically lies in the **output state that the task modified**.

**Direct topic:** "`RecursiveTask` for Results and `RecursiveAction` for Actions", under the "Fork/Join" group.

**Scope and Special Note:** Both classes are APIs dating back to Java 7 and **are still supported on Java 17, Java 21, and modern JDKs**. Does this lesson use Java NIO? **No**: they belong to `java.util.concurrent` and are intended primarily for splittable computational problems. All main programming examples are tested with **JDK 21**. Deprecated APIs, legacy implementations, or internal classes are not recommended.

You will learn:

1. Choosing `RecursiveTask<V>` when a result is needed, and `RecursiveAction` when an action is needed.
2. Writing the proper `compute()` signature, base case, `THRESHOLD`, and `[from, to)` range splitting.
3. Using `fork()`, `join()`, `invokeAll(...)`, `ForkJoinPool.invoke(...)`, and `ForkJoinPool.submit(...)` with accurate semantics.
4. Understanding work-stealing and why it does not mean "spawning a new thread for each task."
5. Avoiding over-splitting, joining in the wrong order, blocking I/O, and races when writing to shared data.
6. Handling `Void` results, exceptions, cancellation, pool lifecycle, and performance measurement mistakes.
7. Running a Java 21 program demonstrating both task types with verifiable stdout.

## 2. The Fork/Join Picture

Suppose we have eight numbers:

~~~text
[1, 2, 3, 4, 5, 6, 7, 8]
             |
          divide
             |
       +-----+------+
       |            |
   [1,2,3,4]     [5,6,7,8]
       |            |
     /   \\        /   \\
   [1,2][3,4]  [5,6][7,8]
     |    |      |    |
    3     7     11   15
     \\   /        \\   /
      10           26
        \\         /
             36
~~~

This is a diagram of **`RecursiveTask<Long>` computing a sum**: each leaf computes the sum of a segment; each parent node combines two `Long`s into a new `Long`. The final result is `36`.

We can split the array the same way, yet choose **`RecursiveAction`** to double elements *in place*:

~~~text
Input array (copy): [1, 2, 3, 4, 5, 6, 7, 8]
                     /                      \\
             [0,4)                            [4,8)
             /   \\                            /    \\
          [0,2) [2,4)                      [4,6) [6,8)
           |      |                          |      |
     edit 0..1  2..3                      4..5   6..7
           \\      /                          \\      /
         no return value                  no return value
                     \\                       /
                  array after: [2,4,6,8,10,12,14,16]
~~~

In the second form, each task **modifies only the indices within the range it owns**; the parent waits for them to finish and returns `void`. Because the ranges **do not overlap**, children never contend to write the same element. Without partitioning ownership of data regions, merely switching `RecursiveTask` to `RecursiveAction` **will not fix race conditions**.

## 3. Java Definitions and Signatures

Both classes live in `java.util.concurrent`:

~~~java
public abstract class RecursiveTask<V> extends ForkJoinTask<V> {
    protected abstract V compute();
}

public abstract class RecursiveAction extends ForkJoinTask<Void> {
    protected abstract void compute();
}
~~~

These are **abbreviated conceptual signatures**; they are not full JDK source code, since the JDK also implements `getRawResult`, `setRawResult`, `exec`, and other members.

### 3.1. `RecursiveTask<V>`

Example task returning `Long`:

~~~java
final class SumTask extends RecursiveTask<Long> {
    private static final long serialVersionUID = 1L;
    private final long[] numbers;
    // ... from/to range and constructor ...

    @Override
    protected Long compute() {
        // Base case: compute sum and return Long.
        // Recursive case: fork subtask and join to get result.
        return 0L;
    }
}
~~~

This is a **non-standalone illustration**: fields and summation logic are explained later. `Long` is a **wrapper type** because generic `V` cannot accept the primitive type `long`. In Java source, `protected Long compute()` returns a `Long` object (auto-boxing if returning a `long` expression), and `join()` receives `Long` which can be unboxed when needed.

A task can return other types such as `Integer`, `BigInteger`, `Map`, a statistics record, or a tree structure. However, the problem must define an operation to **combine branch results** (e.g., summing, taking max, merging count maps), not merely "running in parallel."

### 3.2. `RecursiveAction`

Example task modifying data:

~~~java
final class DoubleAction extends RecursiveAction {
    private static final long serialVersionUID = 1L;
    private final long[] numbers;
    // ... from/to and constructor ...

    @Override
    protected void compute() {
        // Base case: modify numbers[i] elements in the owned range.
        // Recursive case: invokeAll on two child actions.
    }
}
~~~

This is a **non-standalone illustration**; the complete program in a later section has runnable code.

**Note—there is no `RecursiveAction<Boolean>`:** `RecursiveAction` **has no generic parameter V** and is always `ForkJoinTask<Void>`. If you want to report a boolean result, use `RecursiveTask<Boolean>` or an appropriate result object rather than setting a mutable field and treating it as a return value from an action.

### 3.3. Quick Comparison Table

| Aspect | `RecursiveTask<V>` | `RecursiveAction` |
| --- | --- | --- |
| Superclass | `ForkJoinTask<V>` | `ForkJoinTask<Void>` |
| Method to override | `protected V compute()` | `protected void compute()` |
| Return value of `join()` | `V` | `null` (type `Void`) |
| Return value of `pool.invoke(...)` | `V` | `null` |
| Intended behavior | Compute/combine and return a value | Execute work, typically modifying disjoint data regions |
| When splitting | Combine `left.join()` + `right.compute()` | `invokeAll(left, right)` with no return value |
| Safety requirements | Safe input/output data and valid combination | Non-overlapping side effects or proper synchronization |
| How completion is known | `join()`/`invoke()`/`get()` | Same methods; just **no meaningful result value** |
| Exceptions | Task failure propagates to join/invoke or Future.get | Same; `void` does not mean "cannot fail" |
| Examples | Sum, count, min/max, histogram | In-place transform, image tiling, populating array segments |

A `RecursiveTask` **can still produce side effects**, and a `RecursiveAction` **can still write results into an object**. The distinction here is based on *the result contract the task promises its caller*, not a strict purity rule for every program.

## 4. How Does Fork/Join Work?

### 4.1. Work-Stealing Does Not Create One Thread Per Task

`ForkJoinPool` maintains worker threads. When a task splits into subtasks, the subtasks are typically placed in the pool's deque/queue. Idle workers can **steal tasks** from another worker's queue to balance load. The core idea is utilizing multiple CPU cores for **CPU-bound, independent, splittable** work.

~~~text
Worker 1: Sum[0,8) -> fork Sum[0,4), compute Sum[4,8)
                  |
Worker 2: steal Sum[0,4) -> continue splitting and processing
                  |
Worker 3/4: may help execute stealable tasks
                  |
Tasks join children's results and combine into total
~~~

The diagram does not predict exactly which worker runs a task. **Actual worker count, scheduling order, and whether work-stealing occurs depend on runtime and workload**. Running a pool with parallelism 4 does not mean four tasks are running concurrently at every instant, nor does it guarantee faster execution than sequential.

### 4.2. `fork()`

Inside `compute()`:

~~~java
left.fork();
~~~

This **schedules a task** so it can execute asynchronously on the pool; it **does not wait** for the task to finish and does not return the task's computed value. Its return value is the `ForkJoinTask` object itself for optional chaining.

### 4.3. `join()`

~~~java
long leftSum = left.join();
~~~

`join()` waits for the task to finish and retrieves the `V` result. It has fork/join semantics and may help the worker execute other tasks while waiting. If the computation throws an unchecked exception, `join()` can rethrow it. Do not assume `join()` always succeeds.

### 4.4. `invokeAll(...)`

~~~java
invokeAll(
        new DoubleAction(values, from, mid),
        new DoubleAction(values, mid, to));
~~~

This is an illustrative snippet inside `RecursiveAction.compute()`. `invokeAll` **forks and awaits** the subtasks per contract; upon normal return, they have all completed. For actions, there is no list of return values to combine, making this very clear. If an error occurs in a child, propagation/cancellation of other subtasks per contract must be understood; do not treat this as transaction rollback.

### 4.5. The Fork-One-Branch, Compute-One-Branch Rule

With `RecursiveTask`, this pattern is usually more efficient than forking both and waiting early:

~~~java
left.fork();
long rightSum = right.compute();
long leftSum = left.join();
return Math.addExact(leftSum, rightSum);
~~~

Here:

1. `left.fork()` pushes the left branch to the pool, giving another worker a chance to process it.
2. The current thread **directly computes the right branch** instead of waiting immediately.
3. `left.join()` obtains the left branch result when needed.
4. `Math.addExact(...)` combines the results and detects `long` overflow in the example.

Do not mechanically write `left.fork(); left.join(); right.compute()`, because waiting immediately on the left branch limits concurrency. A good pattern is usually **fork one branch → compute the remaining branch → join the forked branch**. With multiple subtasks, join innermost-first or in a manner aligned with execution order.

### 4.6. `invoke(...)` and `submit(...)` Differ

From a thread outside a Fork/Join computation:

~~~java
long total = pool.invoke(new SumTask(values, 0, values.length));
~~~

`pool.invoke(task)` executes the task and **waits to return the result** to the caller. If the task fails with an unchecked exception, it is thrown to the caller. This is the simplest way to run a problem with one root task.

~~~java
ForkJoinTask<Void> submitted = pool.submit(
        new DoubleAction(values, 0, values.length));
// Can do other independent work while the task is running.
Void result = submitted.join();
~~~

`pool.submit(...)` returns a task/future for the caller to await later; `result == null` for a `RecursiveAction` completing normally. Because `ForkJoinTask` implements `Future<V>`, you can also use `get()`/`get(timeout,unit)` with `Future`'s checked-exception conventions.

### 4.7. Do Not Call `compute()` on the Root Task Externally If Pool Orchestration Is Intended

~~~java
// Not the way to launch a root task on a custom pool:
new SumTask(values, 0, values.length).compute();
~~~

This is an **anti-pattern of usage intent**. It simply calls the method like an ordinary Java call. If code inside `compute()` forks children, pool selection can behave differently from expectations outside a worker context (potentially using the common pool). For clear ownership and parallelism, call `pool.invoke(rootTask)` or `pool.submit(rootTask)`.

## 5. Base Case and Splitting Threshold `THRESHOLD`

If every task keeps splitting without a stopping point, recursion can become infinite, allocate endless objects, or overflow the stack. The **base case** is the condition choosing sequential processing instead of further splitting, usually based on segment size.

~~~java
if (to - from <= THRESHOLD) {
    long sum = 0;
    for (int i = from; i < to; i++) {
        sum = Math.addExact(sum, values[i]);
    }
    return sum;
}
~~~

This is a **snippet from the summation sample**; it assumes `values` and the boundaries have been validated. The interval `[from, to)` is **start inclusive, end exclusive**:

- `from=0, to=3` includes indices 0, 1, 2.
- `from=3, to=8` includes 3, 4, 5, 6, 7.
- Two subranges `[from, mid)` and `[mid, to)` do not overlap and omit no element.
- When `from==to`, the segment is empty; the sum is 0, and an action does nothing.
- When the segment has length 1, the base case must ensure it does not split into equal-sized ranges causing an infinite loop.

Computing the midpoint safely:

~~~java
int middle = from + (to - from) / 2;
~~~

With valid boundaries and `from <= to`, this expression avoids overflow from direct addition `(from + to) / 2`. On real Java arrays, indices must lie within `[0, values.length]`.

### 5.1. Large or Small Threshold?

**There is no single optimal `THRESHOLD` across all workloads.** When too small, subtask count and scheduling/join cost can exceed parallel speedup. When too large, fewer leaves exist than workers, underutilizing CPUs and risking load imbalance.

In the runnable example, `THRESHOLD=2` only helps **observe recursion on an 8-element array**; it is not a production setting. With large datasets, benchmark the threshold on real workloads and hardware:

- Simple per-element work (adding numbers) usually needs large chunks.
- CPU-expensive per-element work can split smaller.
- Unbalanced data should consider cost-based splitting rather than element count alone.
- Cache size, allocation, contention, and parallelism all affect throughput.
- From `ForkJoinTask` documentation, tasks that are too small or too large can both be inefficient; numbers are only rough guidelines, not an API invariant.

### 5.2. Why Use `Math.addExact` / `Math.multiplyExact`?

Even though `long` is wider than `int`, it can still overflow if sums grow too large. `Math.addExact` and `Math.multiplyExact` make the policy explicit: **throw `ArithmeticException` on overflow** rather than silently wrapping around. This keeps the lesson from teaching wrong arithmetic results on overflow.

However, in `RecursiveAction`, if overflow occurs in one leaf after several other leaves have already modified the array, the action **does not automatically roll back prior modifications**. If business rules require all-or-nothing, design immutable results or separate staging buffers/transactions. The sample array 1..8 multiplied by 2 never overflows, so its output is deterministic.

## 6. Complete Java 21 Program: One RecursiveTask, One RecursiveAction

The program below demonstrates both models on the **same dataset**:

1. Create `numbers` containing 1 through 8; keep it untouched so the sum task only reads.
2. `SumTask extends RecursiveTask<Long>` sums `numbers` and returns 36.
3. Create a copy `changed = numbers.clone()` so the action does not mutate the original input.
4. `DoubleAction extends RecursiveAction` splits into non-overlapping segments and **doubles elements in place** in `changed`.
5. `ForkJoinTask<Void> action = pool.submit(...)` and `action.join()` returns `null`; after joining, the array holds the transformed values.
6. `SumTask` recomputes the sum of the new array as 72.
7. Test both types with an empty array; the base case works without infinite splitting.
8. Close the private `ForkJoinPool` via `shutdown`/`awaitTermination` and verify termination.

Create `src/main/java/demo/TaskVsActionExample.java`:

~~~java
package demo;

import java.util.Arrays;
import java.util.concurrent.ForkJoinPool;
import java.util.concurrent.ForkJoinTask;
import java.util.concurrent.RecursiveAction;
import java.util.concurrent.RecursiveTask;
import java.util.concurrent.TimeUnit;

public final class TaskVsActionExample {
    private static final int THRESHOLD = 2;

    private TaskVsActionExample() {}

    private static final class SumTask extends RecursiveTask<Long> {
        private static final long serialVersionUID = 1L;

        private final long[] values;
        private final int from;
        private final int to;

        SumTask(long[] values, int from, int to) {
            this.values = values;
            this.from = from;
            this.to = to;
        }

        @Override
        protected Long compute() {
            if (to - from <= THRESHOLD) {
                long sum = 0;
                for (int i = from; i < to; i++) {
                    sum = Math.addExact(sum, values[i]);
                }
                return sum;
            }

            int middle = from + (to - from) / 2;
            SumTask left = new SumTask(values, from, middle);
            SumTask right = new SumTask(values, middle, to);
            left.fork();
            long rightSum = right.compute();
            long leftSum = left.join();
            return Math.addExact(leftSum, rightSum);
        }
    }

    private static final class DoubleAction extends RecursiveAction {
        private static final long serialVersionUID = 1L;

        private final long[] values;
        private final int from;
        private final int to;

        DoubleAction(long[] values, int from, int to) {
            this.values = values;
            this.from = from;
            this.to = to;
        }

        @Override
        protected void compute() {
            if (to - from <= THRESHOLD) {
                for (int i = from; i < to; i++) {
                    values[i] = Math.multiplyExact(values[i], 2L);
                }
                return;
            }

            int middle = from + (to - from) / 2;
            invokeAll(
                    new DoubleAction(values, from, middle),
                    new DoubleAction(values, middle, to));
        }
    }

    public static void main(String[] args) throws InterruptedException {
        long[] numbers = {1, 2, 3, 4, 5, 6, 7, 8};
        long[] changed = numbers.clone();

        ForkJoinPool pool = new ForkJoinPool(4);
        try {
            long originalSum = pool.invoke(
                    new SumTask(numbers, 0, numbers.length));
            System.out.println("original-sum=" + originalSum);
            System.out.println("original=" + Arrays.toString(numbers));

            ForkJoinTask<Void> action = pool.submit(
                    new DoubleAction(changed, 0, changed.length));
            Void actionResult = action.join();
            System.out.println("action-result=" + actionResult);
            System.out.println("changed=" + Arrays.toString(changed));

            long changedSum = pool.invoke(
                    new SumTask(changed, 0, changed.length));
            System.out.println("changed-sum=" + changedSum);

            long[] empty = {};
            System.out.println("empty-sum=" + pool.invoke(
                    new SumTask(empty, 0, empty.length)));
            pool.invoke(new DoubleAction(empty, 0, empty.length));
            System.out.println("empty-action=" + Arrays.toString(empty));
        } finally {
            pool.shutdown();
            if (!pool.awaitTermination(5, TimeUnit.SECONDS)) {
                throw new IllegalStateException("Pool did not terminate");
            }
        }
        System.out.println("pool-terminated=" + pool.isTerminated());
    }
}
~~~

Run from the directory containing `src/` with **JDK 21**:

~~~sh
javac --release 21 -encoding UTF-8 -Xlint:all -d out src/main/java/demo/TaskVsActionExample.java
java -cp out demo.TaskVsActionExample
~~~

**Exact verified stdout:**

~~~text
original-sum=36
original=[1, 2, 3, 4, 5, 6, 7, 8]
action-result=null
changed=[2, 4, 6, 8, 10, 12, 14, 16]
changed-sum=72
empty-sum=0
empty-action=[]
pool-terminated=true
~~~

### 6.1. Line-by-Line Explanation

| Line | Explanation |
| --- | --- |
| `original-sum=36` | `SumTask.compute()` returns the sum of numbers 1..8 |
| `original=[1,...,8]` | `RecursiveTask` only reads; the input array is unmodified |
| `action-result=null` | `DoubleAction` is a `ForkJoinTask<Void>`, so `join()` returns `null` on success |
| `changed=[2,4,...,16]` | Intentional side effect of `RecursiveAction` appears on the copy |
| `changed-sum=72` | New `SumTask` sums the doubled copy |
| `empty-sum=0` | Empty range hits the base case; additive sum has identity 0 |
| `empty-action=[]` | Action on an empty range does nothing and causes no error |
| `pool-terminated=true` | Private pool shut down and terminated after all root tasks completed |

The output does not print thread names, timestamps, or leaf order because those are **unguaranteed** scheduling details. The output is deterministic because the problem is pure arithmetic with disjoint array region ownership.

### 6.2. Why Does `SumTask` Use `Long`?

`RecursiveTask<V>` is a generic class; Java generic type arguments cannot use primitive `long`, so `RecursiveTask<Long>` must be used. Inside `compute()`, `long` variables can be used for computation and Java boxes the value upon return. `join()` returns `Long`, which can be unboxed into `long` for addition.

If values far exceed the 64-bit range, choose `BigInteger` and its addition method, keeping object allocation/combine cost in mind. Do not use `int` just because the example is small; pick the numeric type according to domain requirements.

### 6.3. Why Does `DoubleAction` Use `invokeAll`?

The action only needs **both children to complete**; it does not need to retrieve return values to add. `invokeAll(leftAction, rightAction)` expresses the dependency clearly: the parent completes only after the children (when there are no errors). Children have non-overlapping ranges `[from, middle)` and `[middle, to)`, so per-element write synchronization is unnecessary.

### 6.4. Why Is Reading the Array After `join()` Safe?

`action.join()` waits for the action to complete normally, during which `invokeAll` has awaited the child actions. For valid tasks, writes to the array performed by children **are coordinated through completion/join**, so the caller reads `changed` after joining. Do not read `changed` from another thread **while the action is still mutating it** without proper synchronization.

### 6.5. Why Use `serialVersionUID`?

`ForkJoinTask` implements `Serializable`, so with `javac -Xlint:all` enabled, subclasses can emit warnings for missing `serialVersionUID`. The example declares `private static final long serialVersionUID = 1L;` so **compilation has zero warnings**. This is not advice to serialize a running task across machines or persist execution state — Fork/Join is not itself a distributed computation mechanism.

### 6.6. Why Shut Down the Pool in finally?

`ForkJoinPool pool = new ForkJoinPool(4)` creates a **private** pool for the program. After tasks complete, `pool.shutdown()` rejects new submissions while letting accepted tasks finish. `awaitTermination(5, TimeUnit.SECONDS)` checks whether it stopped before the test deadline.

If the program throws an error earlier, `finally` still performs cleanup. `awaitTermination` can throw `InterruptedException`, so `main` declares `throws InterruptedException`. In production, timeouts require appropriate alerting/cancellation/coordination rather than treating timeout as termination. **Never shut down `ForkJoinPool.commonPool()`**; it is a JVM-shared pool and `shutdown()` does not alter the common pool's run state.

## 7. When to Use `RecursiveTask` vs. `RecursiveAction`?

### 7.1. Choose `RecursiveTask<V>` When the Result Is Central to the Contract

Examples:

- Summing `long`s in an array, returning `Long`.
- Finding min/max: `RecursiveTask<OptionalLong>` or a result with an explicit empty state.
- Counting matching items: `RecursiveTask<Long>`.
- Computing multiple statistics: `RecursiveTask<Stats>`, where `Stats` is a record holding count/sum/min/max with a merge function.
- Traversing a tree and returning a result set (if memory/merge cost is planned).
- Counting token occurrences across segments, then merging result maps.

For such results, avoid a mutable global accumulator updated by every task whenever possible. Let each subtask return its **own result**, then merge in the parent. Reducing mutable shared state makes code much easier to verify.

### 7.2. Choose `RecursiveAction` When the Action Is the Actual Outcome

Examples:

- Transforming pixels across non-overlapping image bands.
- Normalizing/writing data into an array segmented by index.
- Filling a table/matrix with clearly partitioned ownership.
- Transforming a dataset in place without needing an aggregate return value.
- Writing independent parts into a safely partitioned buffer.

Choosing an action requires **strict side-effect rules**. "No return value" does not prove race-freedom. If tasks concurrently call `list.add(...)` on a single `ArrayList`, they can still race and corrupt state. Use disjoint result regions and combine afterward, or use appropriate concurrent structures/synchronization.

### 7.3. Do Not Choose Based Solely on an Internal Helper's Return Type

An algorithm may produce side effects *and* need a result. In that case, consider:

- Returning a result object `RecursiveTask<Result>` containing both data and metadata.
- Explicitly separating a compute/result phase from an apply/action phase.
- If an in-place action is used, establishing a clear commit/rollback policy when a child fails.
- Avoiding designing a `RecursiveAction` that forces side effects into `static` variables to "retrieve results."

**Rule of thumb:** Your type choice should clarify the contract: what does the caller need after `join()` succeeds?

## 8. `join()`, `get()`, and Error Handling

### 8.1. `ForkJoinTask.join()`

Both `RecursiveTask` and `RecursiveAction` extend `ForkJoinTask`, so both have `join()`:

~~~java
long result = sumTask.join(); // Long if SumTask extends RecursiveTask<Long>.
Void nothing = action.join(); // null if the action completed normally.
~~~

This is an illustrative snippet assuming `sumTask` and `action` have been validly scheduled/executed. `join` waits for task completion and can **throw an unchecked exception** if the task fails, without forcing the caller to catch `ExecutionException` like `Future.get()`.

### 8.2. `get()` Following `Future` Conventions

`ForkJoinTask<V>` implements `Future<V>`. When you want a timeout or an interruptible wait:

~~~java
try {
    Long total = sumTask.get(5, TimeUnit.SECONDS);
    System.out.println(total);
} catch (TimeoutException ex) {
    // No result before deadline; the task may still be running.
} catch (InterruptedException ex) {
    Thread.currentThread().interrupt();
} catch (ExecutionException ex) {
    // getCause() holds the error thrown by the task.
}
~~~

This is an **illustrative snippet** (requiring full imports and exception handling). `get()`/`get(timeout,unit)` use checked exceptions; `join()` uses ForkJoinTask's unchecked/propagated exception style. Do not confuse `ForkJoinTask.join()` with `Thread.join()`: they share a name but have different contracts.

### 8.3. What Happens If One Branch Fails?

Suppose `SumTask` calls `Math.addExact` and the sum exceeds `long` limits: a leaf or combine step can throw `ArithmeticException`. If you use `pool.invoke(root)`, the unchecked error propagates to the caller. With `DoubleAction`, a `Math.multiplyExact` call can fail while several regions have already been modified.

**There is no automatic transaction** across subtasks:

- A failed sum task yields no valid sum to use.
- An in-place action may have already modified part of the array before failing.
- `invokeAll`/`join` do not roll back writes or restore objects to prior states.
- Cancellation is a task-state request, not a guarantee that all computing tasks stop immediately and undo side effects.
- If all-or-nothing semantics are required, transform onto a copy/staging buffer, verify after successful join, and only then publish the result.

### 8.4. `isDone()` Does Not Prove Task Success

Methods include `isDone()`, `isCompletedNormally()`, `isCompletedAbnormally()`, `isCancelled()`, and `getException()`. `isDone()` can be true when a task succeeded, failed, or was cancelled. `getException()` is useful once you know a task completed abnormally, though it does not replace primary handling via `join()`/`invoke()`/`get()`.

### 8.5. Checked Exceptions Inside `compute()`

`compute()` does not declare `throws IOException` or arbitrary checked exceptions. Tasks are mainly for computation; if you must perform I/O with checked exceptions, define how errors are wrapped/reported. Even then, do not treat wrapping every `IOException` in a `RuntimeException` as justification to turn blocking I/O into a performance-appropriate Fork/Join task. For I/O-heavy workloads, choose a more suitable executor; modern Java also offers virtual threads for many blocking I/O scenarios (Java 21+), depending on architecture.

## 9. Common Scheduling Mistakes

### 9.1. Forking Both and Immediately Joining One

~~~java
left.fork();
right.fork();
long leftSum = left.join();
long rightSum = right.join();
~~~

This is **valid for correctness**, yet often incurs extra overhead when the current thread could compute one branch directly. Consider:

~~~java
left.fork();
long rightSum = right.compute();
long leftSum = left.join();
~~~

The second pattern usually leverages work-stealing well for binary-split algorithms; it is not a theorem that it is fastest for every workload, so still measure.

### 9.2. Joining Before Creating Parallelism Opportunity

~~~java
left.fork();
long a = left.join();
long b = right.compute();
~~~

This is a **performance anti-pattern**: it may wait for the left branch before starting the right branch, reducing useful concurrency. Typically compute the right branch while the left branch runs or sits in the queue.

### 9.3. Missing Base Case

~~~java
@Override
protected Long compute() {
    int mid = from + (to - from) / 2;
    return new SumTask(values, from, mid).invoke()
         + new SumTask(values, mid, to).invoke();
}
~~~

This is an **anti-pattern**; for 0/1-element segments, one branch can repeat the same size, causing non-terminating recursion. Additionally, calling `invoke()` sequentially like this reduces task-splitting benefits. You must have `if (to-from <= threshold)` and combine child ranges properly.

### 9.4. Two Actions Writing the Same Index

~~~java
invokeAll(
        new DoubleAction(values, 0, 6),
        new DoubleAction(values, 4, 8));
~~~

This is an **anti-pattern**: indices 4 and 5 belong to both children and may be doubled **twice** or experience a race. You must use two non-overlapping segments such as `[0,4)` and `[4,8)`.

### 9.5. Global Accumulator Variable Across Multiple Tasks

~~~java
static long total;
// Multiple concurrent tasks:
total += value;
~~~

This is an **anti-pattern**. `+=` involves read, compute, and write; multiple workers can lose updates. Rather than using locks or atomics per element, it is usually better for `RecursiveTask<Long>` to return local sums and combine on join. If shared aggregation is truly needed, use a suitable concurrent design and measure contention.

### 9.6. Blocking I/O Inside compute

A `ForkJoinPool` is optimized for many splittable computational tasks. If every `compute()` performs long synchronous HTTP/database reads, workers get tied up and the pool can run short of threads for waiting tasks. `ForkJoinPool.ManagedBlocker` supports certain declared blocking patterns, though it does not turn all blocking I/O into an optimal solution; for typical I/O, consider a dedicated executor or Java 21+ virtual threads.

### 9.7. Treating commonPool as a Closeable Private Pool

~~~java
ForkJoinPool pool = ForkJoinPool.commonPool();
pool.shutdown(); // For the common pool, shutdown does not affect run state.
~~~

This is a **cautionary snippet**, not a way to stop shared work. The common pool is shared by the JVM and components, so do not adjust or shut it down as if it belonged to a single service. To control lifecycle and parallelism, create `new ForkJoinPool(parallelism)` and clean it up properly.

### 9.8. Splitting Too Small Just to "Run Many Tasks"

With a few elements and a very cheap addition, Fork/Join overhead can exceed a `for` loop. Do not configure `parallelism=4` and automatically claim "four times faster." Benchmark with larger inputs, JIT warm-up, real workloads, and measure memory/GC/CPU; for serious benchmarking, use a tool like JMH and interpret results under hardware conditions.

## 10. Independence, Thread Safety, and Visibility

### 10.1. Read-Only Array in RecursiveTask

In the example, `numbers` is not modified while `SumTask` runs. Each leaf only reads `[from,to)` and computes a local sum. The parent collects each child's private result via join. This avoids races because there is no shared mutable accumulator.

If an external thread modifies `numbers` **while** `SumTask` reads it, results can be inconsistent. `final long[] values` only makes the reference final, **not the array contents immutable**. To guarantee a snapshot, clone the input, use an immutable representation, or synchronize as required.

### 10.2. Written Array in RecursiveAction

`DoubleAction` shares the reference `changed`, yet **not the same indices**. Assuming all intervals partition properly, leaves do not contend to write the same element. The parent awaits `invokeAll`, the root is `join`ed by the caller, and only then does the caller read the completed array.

If another thread reads `changed` while the action is running, it may observe a **partially** doubled array, because the task does not provide an atomic transaction/snapshot. Do not publish a mutating array to other consumers without coordination.

### 10.3. Mutable Attachments and Task Fields

`final` fields `from,to,values` prevent a task's range from being reassigned during execution. Yet the object holding `values` remains mutable. If tasks share references to a mutable `List` or `Map`, examine writes, keys, thread safety, and result publication.

A helpful model is having **each task own only an index range**, while aggregate results are returned via `RecursiveTask<Result>`. Minimize synchronized global locks inside hot loops.

### 10.4. Do Not Create Circular Join Dependencies

`ForkJoinTask` fits acyclic dependencies. If task A waits for B and B waits for A, forward progress can stall. A standard fork/join tree is a DAG: parent spawns children, children finish, parent joins; never let a child join its parent.

## 11. `ForkJoinPool` Lifecycle and Pool Selection

A program can use:

~~~java
ForkJoinPool pool = new ForkJoinPool(4);
try {
    long total = pool.invoke(new SumTask(values, 0, values.length));
    // Use total after invoke finishes.
} finally {
    pool.shutdown();
    pool.awaitTermination(5, TimeUnit.SECONDS);
}
~~~

This is an **illustrative snippet**, requiring `values`, imports, and `InterruptedException`/timeout handling. When creating a private pool, you are responsible for stopping it. If the application uses a shared pool owned by a framework, do not shut it down from a helper.

### 11.1. Parallelism Is Not a Fixed Number of Simultaneously Running Tasks

`new ForkJoinPool(4)` sets the **target parallelism level** for the pool, not a guarantee that exactly four threads are always running. Scheduling overhead, CPU throttling, resource contention, or blocking can cause the runnable worker count to differ. `Runtime.getRuntime().availableProcessors()` is often a starting point for CPU-bound workloads; still benchmark.

### 11.2. `ForkJoinPool.commonPool()`

`commonPool()` is convenient in many applications when lifecycle ownership isn't needed, though it is shared. A massive, long-blocking, or task-flooding job can impact other JVM code using the common pool. Do not alter global parallelism properties inside a library merely to tune one algorithm.

### 11.3. `shutdown()`, `shutdownNow()`, `awaitTermination()`

- `shutdown()`: orderly shutdown; already-submitted tasks continue to completion, while new submissions are rejected.
- `shutdownNow()`: attempts to cancel/stop tasks for faster termination, without rolling back side effects; per contract `ForkJoinPool` returns an empty list even when tasks are cancelled.
- `awaitTermination(timeout,unit)`: waits up to a deadline, **returning false if not yet terminated**; cannot be replaced by `isShutdown()`.
- `close()` on `ForkJoinPool` is supported in modern JDKs (Java 19+), though code here uses explicit shutdown so it applies smoothly on Java 17 as well.
- For `commonPool`, `shutdown()` and `shutdownNow()` do not alter run state per Javadoc; there is no ownership to stop it like a private pool.

### 11.4. Handling Interruption During Cleanup

If the thread awaiting `awaitTermination` is interrupted, propagate or restore the interrupt depending on layer. The example uses `main throws InterruptedException` to focus on core concepts; production services typically perform bounded cleanup and report actual status. Never silently catch interruption and wait indefinitely.

## 12. When to Use Parallel Streams, Structured Concurrency, or Virtual Threads?

Fork/Join remains useful, yet **it is not the only choice** for concurrency on modern JDKs.

| Tool | Focus | When Suitable |
| --- | --- | --- |
| `RecursiveTask<V>` | Divide-and-conquer, returns result | Parallel computation with custom reducer/merge |
| `RecursiveAction` | Divide-and-conquer, action | Independent in-place operations by data region |
| `ForkJoinPool` | Work-stealing executor | Many splittable CPU-bound tasks |
| `Arrays.parallelSort` | Built-in parallel array sorting API | No need to hand-roll recursive sort when the API fits |
| `Stream.parallel()` | Pipeline-expressed data parallelism | Suitable data/operations; watch side effects and ordering |
| Standard `ExecutorService` | Independent tasks, lifecycle | Workloads not needing fork/join recursion |
| Virtual threads (Java 21+) | Many blocking tasks, especially I/O | Not a direct replacement for CPU-bound work-stealing |
| `CompletableFuture` | Coordinating asynchronous results | Dependency chains or services; pick executor explicitly |
| Structured concurrency | Scoped subtask lifetime management | Availability/API depends on JDK version; do not treat preview APIs as default |

For doubling a small array, a simple loop is usually clearer and fast enough. For a large array with heavy CPU computation, RecursiveTask/Action can be worthwhile if you control overhead, memory, and performance. When a standard API solves the problem directly, prefer the standard library instead of building a complex scheduler.

## 13. Essential Test Cases Before Production Use

To prove algorithm correctness rather than just "getting a fast result":

1. **Empty array:** SumTask returns 0, DoubleAction does nothing.
2. **Single element:** no infinite recursive splitting.
3. **Two elements:** base case matching threshold.
4. **Odd size:** `middle` and `[from,to)` neither skip nor double-process indices.
5. **Negative numbers:** SumTask computes the right sum, DoubleAction doubles accurately unless overflowing.
6. **Zero values:** do not trigger faulty splitting.
7. **Large values:** define overflow policy; `Math.addExact`/`multiplyExact` throw `ArithmeticException` when needed.
8. **Same input, multiple runs:** sum must stay identical; output array must match after awaiting completion.
9. **No unintended mutation:** SumTask does not modify input; DoubleAction only modifies the allowed copy/output.
10. **Non-overlapping:** two child actions have disjoint intervals.
11. **Varying thresholds:** 1, 2, several thousand; correctness is independent of valid thresholds.
12. **Varying parallelism:** pool of 1, 2, 4, CPU cores; correctness does not change.
13. **Exception path:** if an action fails after partial modifications, recognize there is no automatic rollback.
14. **Cancellation/timeout:** prevent callers from mistakenly assuming a running task has completely stopped.
15. **Pool cleanup:** shutdown and awaitTermination/close per JDK version without leaking threads.
16. **Benchmark:** compare against sequential baseline, large enough input, JIT warm-up, measure allocation and GC; never log inside the hot loop.
17. **External concurrent mutation:** deliberately test and design snapshot/ownership to prevent races.
18. **Single task vs. many tasks:** measure overhead when tasks are too tiny vs. too coarsely split.

### 13.1. Unit-Testing Sum Without Relying on Thread Scheduling

In tests, compare `pool.invoke(new SumTask(...))` against a sequential loop on the same input. Do not assert worker names, task order, or steal counts; they are outside the result contract. For `DoubleAction`, await join and compare the array against a sequentially doubled version.

### 13.2. What Does Testing Failure in One Child Mean?

If `DoubleAction` throws an exception in a leaf via `Math.multiplyExact`, other leaves may have already written changes. Therefore, tests should not assert "array untouched after failure" unless the application has a separate staging/atomic publish layer. This is why **task completion** must be distinguished from **transaction semantics**.

## 14. Self-Check Questions with Answers

**Q1.** Which class should be used when a splittable task must return a total sum?  
**Answer:** `RecursiveTask<Long>`, overriding `protected Long compute()` and combining child results.

**Q2.** Why does `RecursiveAction` not take a generic result type?  
**Answer:** Because it extends `ForkJoinTask<Void>` and `compute()` returns `void`; effects are applied directly to permitted state.

**Q3.** Does `new DoubleAction(...).join()` automatically launch an unsubmitted task?  
**Answer:** Do not use it to start tasks. Call `pool.invoke(action)`, `pool.submit(action)`, or fork in the proper context. `join` waits on an already scheduled/executing task.

**Q4.** What does `RecursiveAction.join()` return upon normal completion?  
**Answer:** `null` (of type `Void`), not a success boolean or count of modified elements.

**Q5.** Does `fork()` always create a new OS thread?  
**Answer:** No. It places the task into the pool's work-stealing scheduler using available worker threads.

**Q6.** Why is the pattern `left.fork(); right.compute(); left.join()` often good?  
**Answer:** It gives another worker a chance to run the left branch while the current worker computes the right branch, waiting only when the left result is needed.

**Q7.** Should both children be forked and the first joined before doing anything else?  
**Answer:** Correct in result for many cases, yet may incur unnecessary overhead/waiting; benchmark and choose the right pattern.

**Q8.** Does `invokeAll(left,right)` automatically combine return values of `RecursiveTask`s?  
**Answer:** No. It schedules and waits; the caller must still retrieve task results if combining is needed.

**Q9.** Does the JDK recommend a fixed standard `THRESHOLD` value for all problems?  
**Answer:** No. It depends on compute cost, input size, workload, and CPU; it must be measured.

**Q10.** Why do `[from,mid)` and `[mid,to)` make `DoubleAction` safer?  
**Answer:** The two intervals are disjoint, so each index is written by exactly one leaf, avoiding cell contention.

**Q11.** Does `final long[] values` make array elements immutable?  
**Answer:** No. `final` protects the field reference, not the mutability of array elements.

**Q12.** Why does `SumTask` use `Math.addExact`?  
**Answer:** To detect `long` overflow instead of silently wrapping; depending on business needs, `BigInteger` can be used.

**Q13.** If `DoubleAction` fails after some leaves modify the array, does Fork/Join roll back automatically?  
**Answer:** No. Actions with side effects do not form transactions; staging or a recovery policy is needed.

**Q14.** Why avoid long blocking network I/O inside `compute()`?  
**Answer:** `ForkJoinPool` is mainly suited for CPU-bound subtasks; blocking ties up workers and slows progress unless managed blocking is properly designed.

**Q15.** How does `ForkJoinTask.get(timeout)` differ from `join()`?  
**Answer:** `get(timeout)` offers a timed wait and checked Future exceptions; `join()` has no timeout parameter and propagates unchecked failures per ForkJoinTask semantics.

**Q16.** Does calling `ForkJoinPool.commonPool().shutdown()` stop the common pool?  
**Answer:** No, per Java SE 21 contract; the common pool is shared and shutdown calls do not affect its execution state.

**Q17.** Why are both `changed-sum=72` and `action-result=null` right in the demo?  
**Answer:** The action doubles each element in the array without returning a value; a subsequent sum task computes 72.

**Q18.** Does an array with millions of elements always run faster when split into millions of tasks?  
**Answer:** No. Task creation/scheduling/join and GC overhead can be massive. Use sufficiently large chunks, benchmark, and reduce task count.

**Q19.** Is `RecursiveTask` required to be completely free of side effects?  
**Answer:** Not enforced by the type system, though pure computation returning results is easier to verify and avoids races.

**Q20.** Can a `RecursiveAction` with no return value still fail?  
**Answer:** Yes. Exceptions and cancellation still propagate via `join()`/`invoke()`/`get()`; do not ignore errors just because the result type is `Void`.

## 15. Code Review Checklist

- [ ] Task needs a value → choose `RecursiveTask<V>`; needs a controlled action → choose `RecursiveAction`.
- [ ] Properly override `protected V compute()` or `protected void compute()`.
- [ ] Every recursive branch has a base case and threshold.
- [ ] Split intervals accurately as `[from,to)`, without dropping or double-counting indices.
- [ ] Compute midpoint with `from + (to-from)/2` to avoid arithmetic overflow.
- [ ] Do not over-split into tiny tasks causing overhead; benchmark real thresholds.
- [ ] Use `fork()`/`compute()`/`join()` in a sensible order.
- [ ] Do not call `join` on an unstarted task as a launch mechanism.
- [ ] If using `invokeAll` with actions, ensure all children finish before parent returns.
- [ ] With `RecursiveTask`, merge results properly and handle the empty case.
- [ ] With `RecursiveAction`, each child writes only its owned region; avoid data races.
- [ ] Avoid global mutable accumulators when results can be returned.
- [ ] Do not interpret `Void` as "error-free" or "rolled back side effects."
- [ ] Understand how `get` differs from `join` regarding timeouts/interruption/exceptions.
- [ ] Handle `long` overflow per business requirements rather than ignoring it.
- [ ] Input data is not mutated concurrently during read-only tasks unless synchronized/snapshotted.
- [ ] Avoid blocking I/O inside `compute()`; consider another executor when appropriate.
- [ ] Use a custom `ForkJoinPool` when independent parallelism/lifecycle management is needed.
- [ ] Never shut down the common pool; shut down and awaitTermination on pools you own.
- [ ] Test empty, odd-length, single-element, overflow, and exception cases.
- [ ] Verify speed with JMH or proper measurement against a sequential baseline.
- [ ] Use only Fork/Join APIs still supported on modern Java, avoiding legacy guidance.

## 16. Official Java SE 21 Documentation

- [RecursiveTask<V>](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/concurrent/RecursiveTask.html): generic result-bearing task, `compute()` signature, fork-one-branch and join example.
- [RecursiveAction](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/concurrent/RecursiveAction.html): action without a return value, `Void` result, in-place parallel operations.
- [ForkJoinTask<V>](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/concurrent/ForkJoinTask.html): `fork`, `join`, `invoke`, `invokeAll`, scheduling, and exception/cancellation.
- [ForkJoinPool](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/concurrent/ForkJoinPool.html): work-stealing, `invoke`, `submit`, pool lifecycle, common pool, and `ManagedBlocker`.
- [Future](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/concurrent/Future.html): `get`, `get(timeout)`, and cancellation.
- [Math](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/lang/Math.html): `addExact`, `multiplyExact`, and overflow semantics.
- [Arrays](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/Arrays.html): `toString`, `parallelSort`, and built-in array operations.

**Conclusion:** `RecursiveTask<V>` returns a **computed result value** aggregated from subtasks, while `RecursiveAction` completes an **action** and has a `Void` result (`join() == null` on success). Both share the same Fork/Join work-stealing machinery, yet require proper data partitioning, base cases, sensible thresholds, awaiting child completion, and explicit handling of errors and side effects. Concurrency correctness does not automatically equal higher speed; choose the API according to the output contract and measure performance on the real problem.