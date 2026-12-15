# `CountedCompleter` and Task-Relationship Completion Mechanisms in Java

`CountedCompleter<T>` belongs to `java.util.concurrent` and is an abstract class extending `ForkJoinTask<T>`. Unlike the usual `RecursiveTask` or `RecursiveAction` model, where a parent task may call `join()` to **wait on each child task**, `CountedCompleter` lets you organize completion through a **completer relationship and a pending count**. When a child task finishes, it can signal along the completer chain; the parent triggers its completion action only when the counting protocol permits.

This is useful when you have **multiple branches of work**, want to run branches independently, and want to process results once the required branches finish, without forcing a Fork/Join pool worker to block on `join()` for every child task.

~~~java
class Example extends CountedCompleter<Void> {
    Example(CountedCompleter<?> parent) {
        super(parent);
    }

    @Override
    public void compute() {
        // Perform work.
        tryComplete(); // Signal completion along the completer tree.
    }
}
~~~

This is a **class illustration**, not a complete program; it requires importing `java.util.concurrent.CountedCompleter`. `compute()` must be implemented by subclasses; in most designs, it calls `tryComplete()` according to the chosen completion protocol.

**Key point:** `CountedCompleter` does not manage a list of child tasks for you. **`pending count` is merely an atomic counter**, not a library-tracked child task count. What pending count to set, who calls `tryComplete()`, who forks which branch, and when the root counts as done must all be designed consistently.

This API has existed since **Java 8** and is **still supported in modern Java**. This lesson explains current guarantees, counting formulas, `onCompletion`, `propagateCompletion`, passing results up to the root, exceptional completion, trigger patterns, and runnable Java examples for **JDK 17+**. This is a dedicated topic under **Fork/Join**; `CompletableFuture` and `CountDownLatch` are mentioned for contrasting goals, not as replacements for `CountedCompleter`.

## 1. Why Need a Different Completion Model Than Ordinary `ForkJoinTask`?

A divide-and-conquer problem might look like:

~~~text
                  ROOT
                /      \
             LEFT      RIGHT
            /    \     /    \
           A      B   C      D
~~~

In `RecursiveTask<T>`, the common approach is for a parent to fork one branch, compute the other, and call `join()` to get the forked branch's result. This approach is **correct**, and Fork/Join work-stealing supports `join`. However, there are problems where child waiting or highly uneven branch durations make a **completion-driven continuation** model more convenient.

With `CountedCompleter`, each child can hold a `completer` reference pointing to its parent. When a child signals completion, the parent's pending count is processed; the **last branch making the count eligible** executes the parent's `onCompletion(...)` and then continues upward.

What this means:

- A worker finishing a leaf can **signal** instead of holding a stack frame waiting on siblings via `join()`.
- A parent can **combine** results inside `onCompletion(...)` once the required children have reported done.
- The root transitions to normal completion only after the completion protocol actually **propagates to the root**.
- There is no automatic fixed **execution order** or **completion order** among children.
- There is no automatic **cancellation of child work** or business-state validation; the task author must design those.

Official documentation notes that `CountedCompleter` is typically **less intuitive** than other `ForkJoinTask` forms. Use it only when you specifically need a completion tree, custom triggers, or measured performance gains, not because it seems "more powerful" for every problem.

## 2. Components of `CountedCompleter`

| API / Component | Purpose | Important Notes |
| --- | --- | --- |
| `CountedCompleter<T>` | Task with a completion relationship to another completer | Extends `ForkJoinTask<T>` |
| `compute()` | Work body defined by subclass | Usually calls `tryComplete()` or `propagateCompletion()` after work |
| `getCompleter()` | Gets parent/completer linked in constructor | Does not mean the parent is currently running |
| `getRoot()` | Gets the root of the completer chain | Can call `quietlyCompleteRoot()` when policy permits |
| `getPendingCount()` | Reads current pending count | It is a **signal counter**, not a list of children |
| `setPendingCount(n)` | Sets the pending count | Must be set at the right time, before forking tasks that may report done |
| `addToPendingCount(delta)` | Atomically adjusts pending count | Used when branches increase incrementally during decomposition |
| `compareAndSetPendingCount(old,new)` | CAS on pending count | Useful for custom state machines |
| `decrementPendingCountUnlessZero()` | Decrements if nonzero, returning the previous value | Does not invoke `onCompletion` itself |
| `tryComplete()` | Signals completion and climbs up when eligible | May run `onCompletion` at multiple nodes along the chain |
| `propagateCompletion()` | Like `tryComplete` for count/climbing | **Does not run `onCompletion`** along the chain |
| `onCompletion(caller)` | Callback when a node meets completion condition | May be executed by whichever thread completes the last branch |
| `onExceptionalCompletion(ex,caller)` | Handles and decides whether to propagate error to completer | Returns `true` by default |
| `firstComplete()`/`nextComplete()` | Custom traversal of completion-ready nodes | Must follow its own protocol; do not mix casually with `tryComplete` |
| `getRawResult()` | Supplies the result of a `CountedCompleter` of type `T` | Defaults to `null` unless overridden |
| `complete(T)` | Forces the task complete regardless of pending count | Not a normal counting signal |
| `quietlyCompleteRoot()` | Marks root normally completed without calling root's `onCompletion` | Suitable when an answer is found early |
| `helpComplete(maxTasks)` | Attempts to help with pending tasks on the completion path | Not `join()` or a guarantee of unbounded progress |

**Do not confuse `pending count` with `ForkJoinPool.getQueuedTaskCount()`**: one is a task's completion-protocol state, the other is an estimate of the pool's work queues. They do not share semantics.

## 3. Constructors: How Are Completer and Pending Count Attached?

`CountedCompleter` provides constructors taking a parent/completer and an initial pending count:

~~~java
class Part extends CountedCompleter<Void> {
    Part(CountedCompleter<?> parent) {
        super(parent); // Default pending is 0.
    }

    Part(CountedCompleter<?> parent, int pending) {
        super(parent, pending);
    }

    @Override
    public void compute() {
        tryComplete();
    }
}
~~~

This is an **illustrative** class, not a main program. A root can be created with `super(null)` or the no-arg constructor; children take their creating parent as completer.

~~~text
ROOT  getCompleter() -> null
LEFT  getCompleter() -> ROOT
RIGHT getCompleter() -> ROOT
LEAF  getCompleter() -> LEFT
~~~

This completer relationship is a **completion-receiver link**, not necessarily an object owning all child data. If you need child results when the parent's callback runs, you must **explicitly store references** like `left`/`right` or an appropriate result-storage structure.

### 3.1. A Parent May Never Run `compute()`

A `CountedCompleter` can serve purely as a **trigger node**: it is never forked or executed directly, but is created to receive two completion signals from two other tasks. When the signals meet the condition, its `onCompletion` callback runs and the root is marked done.

With such triggers, the initial pending count can look "off by one." The reason becomes clear once `tryComplete` is understood precisely.

## 4. The `tryComplete()` Rule: **Count Down to Zero, Then One More Signal Triggers**

Official specification of `tryComplete()`:

1. If `pending count != 0`: **decrement by one**; **do not** call `onCompletion` for this node this time.
2. If `pending count == 0` when that step runs: invoke `onCompletion(caller)`, then **continue notifying the node's completer**.
3. When the chain reaches the root with no further completer, the root is marked normally completed so `invoke()/join()` can return.

Pseudo-flow:

~~~text
tryComplete(task):
    node = task
    caller = task
    loop:
        if node.pending != 0:
            atomically decrement node.pending
            return
        node.onCompletion(caller)
        caller = node
        if node.completer == null:
            complete root status
            return
        node = node.completer
~~~

This is a **conceptual model**, not internal Java source code. It explains the API semantics at the contract level.

### 4.1. Signal Counting Formula

If a node will receive **K `tryComplete` calls under the protocol**, and you want the **K-th** call to complete the node, the initial pending value is usually **K − 1**:

~~~text
initial pending = 2

Signal 1 -> pending 2 becomes 1
Signal 2 -> pending 1 becomes 0
Signal 3 -> sees 0 -> onCompletion
~~~

This is the right way to view a node receiving three signals.

However, **K does not necessarily equal the child count**. If the parent itself calls `tryComplete()` after forking children, the parent's own signal participates too. Thus the pattern "two children + one self-signal from parent" has **three signals**; the right initial pending is **2**.

### 4.2. Pattern: Two Forked Children and Parent Self-Calling `tryComplete`

~~~java
@Override
public void compute() {
    if (hi - lo >= 2) {
        int mid = (lo + hi) >>> 1;

        setPendingCount(2); // Two children + parent = three signals.
        new Task(this, lo, mid).fork();
        new Task(this, mid, hi).fork();
    } else {
        // Process leaf.
    }
    tryComplete(); // Signal from this node itself (or leaf).
}
~~~

This is an **illustrative pattern**; `Task` and fields are defined in the full example below. You must **set pending before forking**, because a child may run and signal completion immediately.

The signal arrival order could be parent first, child A first, or child B first; correctness does not depend on which arrives first, provided **there are exactly three signals** and each child signals only after its branch's work finishes.

### 4.3. Pattern: One Forked Child, One Directly Computed Child

Javadoc provides a common optimization:

~~~java
@Override
public void compute() {
    if (hi - lo >= 2) {
        int mid = (lo + hi) >>> 1;
        setPendingCount(1);
        new Task(this, mid, hi).fork();
        new Task(this, lo, mid).compute();
        // Do NOT call tryComplete() again in this internal branch.
    } else {
        processLeaf();
        tryComplete();
    }
}
~~~

This is **illustrative code**; `processLeaf` and fields are not separately defined in the snippet. The two children signal twice, so `pending = 1`; the parent does not send a third self-signal. This strategy avoids excessive task creation/forking and avoids blocking via `join` in the parent. Do not copy the pending value from this pattern into a pattern where the parent also calls `tryComplete`.

**Review rule:** before writing code, trace **every completion source**; then count how many decrements are needed and which call actually triggers the callback. Do not treat `pending` as a counter automatically incremented by `fork()` — it **does not auto-increment**.

## 5. How Does Completion Ascend the Tree?

Consider a two-child tree:

~~~text
               ROOT (pending=2)
               /             \
        LEFT (0)           RIGHT (0)
~~~

Pattern where the parent forks both `LEFT` and `RIGHT`, then calls `tryComplete()` itself:

- `ROOT` calls `tryComplete`: one signal, pending may go `2 → 1`.
- `LEFT` finishes and calls `tryComplete`: `LEFT`'s `onCompletion` runs, then ascends to `ROOT`. `ROOT` sees pending go `1 → 0`.
- `RIGHT` finishes and calls `tryComplete`: `RIGHT`'s `onCompletion` runs, then ascends to `ROOT`. `ROOT` sees `0`, runs `ROOT.onCompletion(RIGHT)`, and marks `ROOT` done.

Under another schedule, `LEFT`/`RIGHT` may finish before `ROOT` signals itself. Then `ROOT` can be **its own `caller`** on the final signal. What matters is **completing properly after receiving enough signals**, without assuming "the thread running `RIGHT` always invokes `ROOT`'s callback."

### 5.1. `onCompletion(caller)` Is Not a Fixed-Thread Callback

`onCompletion(CountedCompleter<?> caller)` receives a reference to the node causing the final completion. It may be `this` or a child, depending on design and timing.

~~~java
@Override
public void onCompletion(CountedCompleter<?> caller) {
    // Do not assume caller is always RIGHT.
    // Typically read results from completed children.
}
~~~

In a tree storing `left`/`right`, the parent can use those child fields to combine results rather than inferring all data solely from `caller`. According to Javadoc, when pending counts are used properly, reading completed tasks' fields inside `onCompletion` is designed not to require extra `synchronized` just to protect **the completed result links of that pattern**. That does not mean arbitrary external mutable objects become thread-safe.

### 5.2. `onCompletion` Serves Normal Completion Only

`onCompletion` is a hook for the **normal completion path**, not a `finally` block catching every failure. If `compute()` or a child throws an exception, check the separate exceptional-completion mechanism. Never put "always release resource" business logic exclusively in `onCompletion` if the resource must also be cleaned up when a task fails.

## 6. Why Is an Internal `CountedCompleter` Not Necessarily `isDone()`?

This is a major difference from ordinary `RecursiveTask`. Oracle Javadoc explains that a `CountedCompleter` **that has another completer** is usually treated as an internal helper; that helper's `ForkJoinTask.isDone()` status **does not necessarily match** whether it has signaled completion in the tree.

When an internal `CountedCompleter` calls `tryComplete()`, completion can **propagate to its completer** without marking that internal node's own `ForkJoinTask` status as done in the way you might expect. A child's `ForkJoinTask` state changes only through certain explicit operations, and you should not call `join()` on internal helpers as the standard way to wait on a `CountedCompleter` tree.

**Proper design:** typically call `ForkJoinPool.invoke(root)` or `root.join()` on the **root** to wait until the whole tree has signaled completion. Avoid `for (child : children) child.join()` loops on child `CountedCompleter`s, since children do not share `RecursiveTask`'s `isDone` semantics. The model's core dependency lies in the **completer chain**, not joining each helper.

### 6.1. Root Is the Result Boundary

The root usually has `getCompleter() == null`. When signals reach the root in an eligible state, the root task is marked completed, and `invoke()/join()` on the root can return.

If the root has no result `T`, declare `CountedCompleter<Void>` and `invoke()` receives `null` on success. If the root must return a value, override `getRawResult()`; examples appear later.

## 7. `propagateCompletion()`: When `onCompletion` Is Not Needed

`propagateCompletion()` follows the **same** count-decrement/completer-climbing rule as **`tryComplete()`**, except it **does not invoke `onCompletion(...)`** along the chain.

| API Choice | Processes Pending / Climbs Completer? | Runs `onCompletion`? | Suitable Scenario |
| --- | --- | --- | --- |
| `tryComplete()` | Yes | Yes, when a node is eligible | Need to combine results or run completion hooks |
| `propagateCompletion()` | Yes | **No** | Only need to signal completion up the tree; no per-node callbacks |
| `complete(value)` | Does not wait on that task's pending count | Calls the task's `onCompletion`, marks it done, signals parent | Intentional forced completion, not a routine replacement for `tryComplete` |
| `quietlyCompleteRoot()` | Skips normal pending-count action | **Does not** call root's `onCompletion` | Completing the root early per custom policy |

### 7.1. When Is `propagateCompletion` a Valid Optimization?

If every leaf merely performs idempotent side effects or event counting, and **no node needs `onCompletion`** to combine results, `propagateCompletion()` can be used at the end of a branch.

~~~java
@Override
public void compute() {
    processAssignedChunk();
    propagateCompletion();
}
~~~

This snippet is illustrative, with `processAssignedChunk` application-defined. However, **do not use `propagateCompletion` in a tree that must perform a reduction inside `onCompletion`**, as you would skip the very combination logic required.

### 7.2. Do Not Confuse with `complete(T)`

`complete(T)` is completely different: it **forces the task to complete regardless of pending count**, runs hooks, and notifies its completer. It is a powerful tool for early-result triggers, yet error-prone if used to "unstick a hanging join" in an algorithm that actually needs to wait for all children.

Unless you have proven the invariant "sufficient data already exists to finish immediately," do not call `complete(value)` to work around a broken pending count.

## 8. Combining Results in `onCompletion`: Child References Must Be Stored

`CountedCompleter` **does not automatically collect** a list of children. To sum results from two children, the parent must hold references:

~~~java
class SumTask extends CountedCompleter<Integer> {
    final int[] data;
    final int lo, hi;
    SumTask left, right;
    int result;

    // See full version for constructor/compute/getRawResult.
    
    @Override
    public void onCompletion(CountedCompleter<?> caller) {
        if (left != null) {
            result = left.result + right.result;
        }
    }

    @Override
    public Integer getRawResult() {
        return result;
    }
}
~~~

This is an **illustrative excerpt** that does not compile standalone because constructor and `compute` are omitted. Leaves compute `result` over their data slice; internal nodes wait until both children have results, then `onCompletion` adds them. The `left != null` check is used because leaves have no children to combine.

**If the merge is non-commutative**, such as ordered string concatenation or calculations requiring left before right, maintain **explicit left/right links**, never assuming whichever child finishes first is "left."

### 8.1. `getRawResult()` Is Required When the Root Needs a Value

`CountedCompleter` often uses `CountedCompleter<Void>` and needs no result. For a `CountedCompleter<Integer>` where `invoke()` should return `36`, override:

~~~java
@Override
public Integer getRawResult() {
    return result;
}
~~~

Oracle documentation notes that `getRawResult()` defaults to `null` in `CountedCompleter`; `setRawResult(T)` by default plays no role in this common pattern. Do not merely change the generic parameter to `<Integer>` and expect the ForkJoin runtime to aggregate results automatically.

## 9. `firstComplete()` and `nextComplete()`: Custom Completion Path Traversal

When `onCompletion` is inconvenient, `CountedCompleter` provides:

- **`firstComplete()`**: if the node's pending count is zero, returns the node itself; if nonzero, decrements pending and returns `null`.
- **`nextComplete()`**: from a ready node, tries advancing to its completer; if the completer's pending count is nonzero, decrements it and stops; if zero, returns the completer; upon reaching the root, marks the root complete and returns `null`.

Usage pattern:

~~~java
for (CountedCompleter<?> node = firstComplete();
     node != null;
     node = node.nextComplete()) {
    // Run custom completion logic on each node
    // newly eligible along the traversal path.
}
~~~

This is an **illustrative pattern inside a `CountedCompleter` subclass**. Documentation includes map/reduce examples traversing child links via this mechanism to combine results up the tree.

### 9.1. Do Not Run Two Completion Mechanisms for the Same Signal

If a leaf already calls `firstComplete()/nextComplete()` under its own protocol, generally **do not call `tryComplete()` again for the same completion event**. Doing so sends duplicate signals, causing parent nodes to complete prematurely or corrupting pending counts.

Choose **one clear completion protocol** per branch. Combine two styles only after proving exact count states along every path.

## 10. Exceptional Completion: Child Errors Can Ascend to the Completer

Any `compute()` throwing an exception can cause that task's `CountedCompleter` to complete exceptionally. The API supports:

~~~java
@Override
public boolean onExceptionalCompletion(
        Throwable ex, CountedCompleter<?> caller) {
    // Record the exception in an appropriate scope.
    return true; // Allow propagation up to completer.
}
~~~

The above is an **illustrative override** in a subclass; Javadoc states it **returns `true` by default**, allowing error propagation up the completer chain if the parent has not yet completed.

Key points:

- **`onCompletion` and `onExceptionalCompletion` are two separate paths.**
- When a child fails, the parent/root may complete exceptionally **without waiting for all siblings to finish**.
- Root `invoke()/join()` may throw the exception; the task must not be treated as successfully completed.
- Previously forked siblings may **keep running**, because exceptional completion is not a guarantee that all underlying work stops.
- Returning `false` from `onExceptionalCompletion` **stops propagation through that hook**, but does not mean "business recovery is handled automatically"; recovery requires designing state, result data, and completion protocols explicitly.

### 10.1. Cleaning Up Resources on Both Success and Failure

If an application opens closeable resources, do not close them only in `onCompletion`, as the failure path skips that callback. Use `try/finally` where resource ownership lives, or a root-level monitor/lifecycle handling both normal and exceptional outcomes.

~~~java
@Override
public void compute() {
    Resource r = openResource();
    try {
        process(r);
        tryComplete();
    } finally {
        r.close();
    }
}
~~~

This is **illustrative pseudocode** with application-defined `Resource`/`openResource`/`process`. If `process` throws, `tryComplete` does not run and exceptional completion is handled by the ForkJoin framework. `finally` still closes the resource.

### 10.2. Side Effects and Idempotency

If leaves call external APIs with side effects, the completion tree does not automatically provide exactly-once execution, retries, or transactions. When the root fails, do not blindly re-run all leaves if there is a risk of double-charging payments or duplicate orders. Separate retryable computation logic, apply idempotency policies to side effects, and monitor errors.

## 11. Triggering Completion from Two Tasks Without Running `root.compute()`

`CountedCompleter` can also act as a **trigger** receiving multiple completion events. For example, two independent tasks `header` and `body`, where a packet should be sent only once both finish:

~~~text
HeaderBuilder ----\
                   >-- Coordinator.onCompletion -> send
BodyBuilder -------/
~~~

A `Coordinator` that is **never executed** and only receives two signals can use:

~~~java
class Coordinator extends CountedCompleter<Void> {
    Coordinator() {
        super(null, 1);
    }

    @Override
    public void compute() {
        // Never called: serves only as completion trigger.
    }

    @Override
    public void onCompletion(CountedCompleter<?> caller) {
        // Perform work needed after both signals.
    }
}
~~~

This is illustrative code; it requires two children constructed with `super(coordinator)` each calling `tryComplete()` when finished. Why is pending **1**, not 2?

~~~text
Coordinator.pending = 1
Header finishes -> Coordinator.tryComplete -> 1 becomes 0
Body finishes   -> Coordinator.tryComplete -> sees 0 -> onCompletion
~~~

Because **`Coordinator` sends no self-signal**, there are **exactly two** completion events. This is an official example showing that pending count **does not automatically equal "number of children."**

**Do not misuse:** if the trigger requires data from both header and body, the callback must have a safe way to read both values. If a child fails, the normal callback may not run and the error may propagate to the coordinator per the exceptional-completion contract. A trigger performing important side effects still needs retries, timeouts, and idempotency.

## 12. `complete(T)`, `quietlyCompleteRoot()`, and Short-Circuiting

Not every algorithm needs to wait for all children. For instance, in parallel search: once one branch finds the desired value, we may want to **signal that the root has an answer** so the caller does not wait for every remaining branch to finish normally.

The API supports two approaches:

1. `complete(T value)`: forces a `CountedCompleter` to complete, calling `setRawResult(value)` (no-op by default), `onCompletion`, and then notifying its completer. Understand the consequences of not waiting for pending count.
2. `quietlyCompleteRoot()`: marks the root completed **without calling the root's `onCompletion`**. Documentation pairs this with a shared `AtomicReference` holding the result so whichever branch finds it can mark the root done.

~~~java
if (result.compareAndSet(null, found)) {
    quietlyCompleteRoot();
}
~~~

This is **illustrative code inside a search task** where `result` is an `AtomicReference<T>`; it is not a full program. Other branches must check `result.get()!=null` themselves to stop early per policy, otherwise they may continue running.

**Important:** completing the root early is not cancellation/interruption of running leaves; it must not be used in algorithms requiring all side effects or full data aggregation, because the root may return before that work has completed.

## 13. `helpComplete(maxTasks)` and Load Balancing

`helpComplete(int maxTasks)` attempts to process up to a given number of unhandled tasks whose `CountedCompleter` lies on their completer path. If `maxTasks <= 0`, no tasks are processed.

This is a cooperative helper when you have a completion tree with pending tasks, not a promise that:

- All tasks will finish immediately.
- It will wait until the root is done.
- It fixes an incorrect pending count.
- It creates unlimited extra workers.
- It replaces `ForkJoinPool.invoke(root)`.

In most introductory lessons, only `fork` and `invoke(root)` are needed; consider `helpComplete` only when the task tree is thoroughly understood and specific progress control is required.

## 14. Complete Java Program: Three Completion Relationship Patterns

The following example demonstrates **all three mechanisms** in one program:

- **`ForEachAction`**: a task tree updating an `AtomicInteger`, where each internal node forks two children and **calls `tryComplete` itself**, hence using `setPendingCount(2)`. Counts `onCompletion` invocations to verify every node completes.
- **`SumTask`**: a summation tree where each child writes its result to its own field, the parent combines them in `onCompletion`, and the root overrides `getRawResult` so `invoke(root)` returns the result.
- **`Coordinator` + `Part`**: the root acts as a trigger, **never runs `compute`**, and waits for **two** children to signal completion; pending = **1**.

The program uses no `Thread.sleep`, prints no thread names, and prints only after guaranteed completion points. Therefore worker scheduling order does not alter expected stdout.

Save as **`CountedCompleterGuideDemo.java`**:

~~~java
import java.util.concurrent.CountedCompleter;
import java.util.concurrent.ForkJoinPool;
import java.util.concurrent.atomic.AtomicInteger;

public final class CountedCompleterGuideDemo {

    private CountedCompleterGuideDemo() {
    }

    static final class ForEachAction
            extends CountedCompleter<Void> {
        final int[] data;
        final int lo, hi;
        final AtomicInteger sum;
        final AtomicInteger processed;
        final AtomicInteger completedNodes;

        ForEachAction(
                CountedCompleter<?> parent,
                int[] data,
                int lo,
                int hi,
                AtomicInteger sum,
                AtomicInteger processed,
                AtomicInteger completedNodes) {

            super(parent);
            this.data = data;
            this.lo = lo;
            this.hi = hi;
            this.sum = sum;
            this.processed = processed;
            this.completedNodes = completedNodes;
        }

        @Override
        public void compute() {
            if (hi - lo > 2) {
                int mid = (lo + hi) >>> 1;

                // Two children + self tryComplete = 3 signals.
                setPendingCount(2);

                new ForEachAction(
                        this, data, lo, mid,
                        sum, processed, completedNodes)
                        .fork();

                new ForEachAction(
                        this, data, mid, hi,
                        sum, processed, completedNodes)
                        .fork();

            } else {
                for (int i = lo; i < hi; i++) {
                    sum.addAndGet(data[i]);
                    processed.incrementAndGet();
                }
            }
            tryComplete();
        }

        @Override
        public void onCompletion(CountedCompleter<?> caller) {
            completedNodes.incrementAndGet();
        }
    }

    static final class SumTask
            extends CountedCompleter<Integer> {
        final int[] data;
        final int lo, hi;
        SumTask left, right;
        int result;

        SumTask(
                CountedCompleter<?> parent,
                int[] data,
                int lo,
                int hi) {

            super(parent);
            this.data = data;
            this.lo = lo;
            this.hi = hi;
        }

        @Override
        public void compute() {
            if (hi - lo > 2) {
                int mid = (lo + hi) >>> 1;

                left = new SumTask(this, data, lo, mid);
                right = new SumTask(this, data, mid, hi);

                // Two children + self signal = three signals.
                setPendingCount(2);
                left.fork();
                right.fork();
            } else {
                int local = 0;
                for (int i = lo; i < hi; i++) {
                    local += data[i];
                }
                result = local;
            }
            tryComplete();
        }

        @Override
        public void onCompletion(CountedCompleter<?> caller) {
            // Only internal nodes have left/right.
            // Completion reached -> both children have results.
            if (left != null) {
                result = left.result + right.result;
            }
        }

        @Override
        public Integer getRawResult() {
            return result;
        }
    }

    static final class Coordinator
            extends CountedCompleter<Void> {
        final AtomicInteger finishedParts =
                new AtomicInteger();
        final AtomicInteger completionCalls =
                new AtomicInteger();

        Coordinator() {
            // Only TWO children signal completion; coordinator
            // does NOT call tryComplete() itself.
            super(null, 1);
        }

        @Override
        public void compute() {
            // Completion trigger only; not executed.
        }

        @Override
        public void onCompletion(CountedCompleter<?> caller) {
            if (finishedParts.get() != 2) {
                throw new AssertionError(
                    "Coordinator completed too early");
            }
            completionCalls.incrementAndGet();
        }
    }

    static final class Part
            extends CountedCompleter<Void> {
        final Coordinator coordinator;

        Part(Coordinator coordinator) {
            super(coordinator);
            this.coordinator = coordinator;
        }

        @Override
        public void compute() {
            coordinator.finishedParts.incrementAndGet();
            tryComplete();
        }
    }

    public static void main(String[] args) {
        int[] data = {1, 2, 3, 4, 5, 6, 7, 8};

        ForkJoinPool pool = new ForkJoinPool(4);
        try {
            AtomicInteger sum = new AtomicInteger();
            AtomicInteger processed = new AtomicInteger();
            AtomicInteger nodeCompletions =
                    new AtomicInteger();

            ForEachAction foreach = new ForEachAction(
                null, data, 0, data.length,
                sum, processed, nodeCompletions);

            // invoke waits for ROOT completion, does not join leaves.
            Void noValue = pool.invoke(foreach);

            System.out.println("forEachResultNull="
                    + (noValue == null));
            System.out.println("forEachSum=" + sum.get());
            System.out.println("elementsProcessed="
                    + processed.get());

            // 8 elements, 2 elements per leaf:
            // 4 leaves + 3 internal nodes = 7.
            System.out.println("onCompletionCalls="
                    + nodeCompletions.get());
            System.out.println("rootPending="
                    + foreach.getPendingCount());

            SumTask root =
                    new SumTask(null, data, 0, data.length);

            int reduced = pool.invoke(root);
            System.out.println("reducedSum=" + reduced);
            System.out.println("rawResult="
                    + root.getRawResult());
            System.out.println("rootDone="
                    + root.isDone());

            Coordinator coordinator = new Coordinator();

            // Coordinator is not submitted/invoked directly.
            // Only the two Parts run in the ForkJoinPool.
            pool.execute(new Part(coordinator));
            pool.execute(new Part(coordinator));

            // Root completes via child -> completer chain.
            coordinator.join();

            System.out.println("parts="
                    + coordinator.finishedParts.get());
            System.out.println("triggerCalls="
                    + coordinator.completionCalls.get());
            System.out.println("coordinatorDone="
                    + coordinator.isDone());

        } finally {
            pool.shutdown();
        }
    }
}
~~~

### Compile and Run

~~~bash
javac -encoding UTF-8 CountedCompleterGuideDemo.java
java CountedCompleterGuideDemo
~~~

**Expected output** (does not print task order, prints only after completion):

~~~text
forEachResultNull=true
forEachSum=36
elementsProcessed=8
onCompletionCalls=7
rootPending=0
reducedSum=36
rawResult=36
rootDone=true
parts=2
triggerCalls=1
coordinatorDone=true
~~~

### 14.1. Why Does `ForEachAction` Complete Properly?

`data` has eight elements, and the leaf threshold is at most two elements. The tree has four leaves and three internal nodes, totaling **seven `CountedCompleter` nodes**.

- Each leaf adds its two element values to `AtomicInteger` and increments `processed` twice.
- Each leaf has default pending `0`, so calling `tryComplete()` runs its own `onCompletion` and sends one signal to its parent.
- Each internal node sets `pending = 2`, forks two children, and calls `tryComplete` itself. The two children finishing provide the other two signals; upon **three** signals, the parent runs `onCompletion` and signals upward.
- Each node gets exactly one `onCompletion` callback per protocol; `nodeCompletions` reaches `7`.
- Root `pool.invoke(foreach)` waits for the completion tree to notify the root; since it is `CountedCompleter<Void>`, `invoke` returns `null`.
- After root completion, `sum=1+2+3+4+5+6+7+8=36` and `processed=8`.
- The root's `getPendingCount()` is `0` because the final signal runs the callback when the count is already zero.

**Caution:** do not assert callback ordering across branches; incrementing the callback counter is protected by `AtomicInteger`.

### 14.2. Why Does `SumTask` Return the Right `Integer`?

`SumTask` stores `left` and `right` in the parent before forking. Each leaf computes `result` for its 1–2 element slice. When both branches finish, `onCompletion` on the internal node reads `left.result + right.result` and assigns it to the parent's `result`.

The sum travels up to the root. `getRawResult()` is overridden to return the computed `result` field, so `pool.invoke(root)` returns `Integer 36`. This is not a `RecursiveTask<Integer>` joining each child: **results are combined through completion callbacks**.

Under the Oracle contract, `onCompletion` is designed to read results from completed children; you do not need to add `synchronized` around each child's result field in this design merely to pass results upward, provided pending/protocol are right. However, if you mutate `child.result` outside the protocol or share data with writers not participating in the completion tree, proper synchronization is required.

### 14.3. Why Does `Coordinator` Need Only `pending = 1`?

`Coordinator` never runs `compute()` and never calls `tryComplete()` itself. Only **two** `Part` objects report completed. The first signal decrements pending `1 → 0`; the second signal sees `0` and invokes `onCompletion`. Because `Part.compute()` increments `finishedParts` **before** signaling, the callback sees `2` at completion time.

`coordinator.join()` waits for the root status to be marked done by the completer chain; the root does not need to be submitted to the pool. `completionCalls==1` because only one signal wins the moment `coordinator`'s pending count is zero.

This is why pending must be calculated from the **number of completion calls**, not by applying a blanket rule "two children always means pending two" across every pattern.

### 14.4. Why Is There No `join` Deadlock?

In `ForEachAction`/`SumTask`, parents only **fork children and signal their own work**, never blocking a worker to join children. Children execute on the pool and signal up the tree themselves. The root is awaited by `main` via `pool.invoke`. In the trigger, `main` uses `coordinator.join`; the two `Part`s are pool tasks that can freely proceed.

If you carelessly put `child.join()` inside internal `CountedCompleter`s, besides risking worker blocking, **the `isDone` of internal helpers may not carry `RecursiveTask` semantics**. That is a design pitfall specific to `CountedCompleter`.

## 15. Distinguishing `CountedCompleter`, `RecursiveTask`, `CompletableFuture`, and `CountDownLatch`

| Construct | Primary Purpose | Coordination Mechanism |
| --- | --- | --- |
| `RecursiveAction` | Divide-and-conquer returning no value | `ForkJoinTask`-style `compute/fork/join` |
| `RecursiveTask<T>` | Divide-and-conquer returning value `T` | `fork/join`, parent combines results |
| `CountedCompleter<T>` | Splitting/combining work via **completion tree** or trigger with pending count | Children call `tryComplete`, `onCompletion` callback, root completes per protocol |
| `CompletableFuture<T>` | Async pipelines and high-level completion-stage coordination | `thenApply`, `thenCompose`, `allOf`, exception handlers |
| `CountDownLatch` | One-shot synchronization waiting for signal count to reach 0 | `countDown()/await()`, no task tree or result-combining callback |
| `Phaser` | Multi-phase synchronization coordination | Phase-based `register/arrive/awaitAdvance` |

**Non-equivalence:** `CountDownLatch(2)` genuinely takes two `countDown` calls to reach zero and release `await`. `CountedCompleter(pending=2)` under `tryComplete` rules needs a **third signal to run `onCompletion`** unless the node uses another mechanism. The two primitives use different counting semantics.

Using `CompletableFuture.allOf` is easier to understand when an application only has a few independent async calls, needs to wait for both, and handles errors. `CountedCompleter` fits better when you need **custom decomposition algorithms**, completion traversal, or direct triggers inside the Fork/Join system. Do not write a complex `CountedCompleter` just to replace a simple `allOf`.

## 16. Common Mistakes When Using `CountedCompleter`

### Mistake 1 — Setting `pendingCount` Equal to Child Count Without Counting Parent's Signal

If a parent has two children **and** calls `tryComplete` itself, that is three signals total, so initial pending is **2**. If there are only two children and the parent **does not signal itself**, pending is **1**. Getting this wrong causes the root to complete too early or never complete.

### Mistake 2 — Forgetting to Call `tryComplete` in a Leaf

If a leaf finishes computing without signaling completion, the parent may wait on pending forever. Do not fix it with `sleep` or fake timeouts; fix the **completion-signaling protocol**.

### Mistake 3 — Forking Before Calling `setPendingCount`

A child can run and signal completion before the parent is configured, causing erroneous completion. **Always set pending before forking**, following the official pattern.

### Mistake 4 — Calling `tryComplete` Twice for the Same Completion Event

An extra signal can make the parent finish early while child data is not ready. Document who emits each completion, and do not call it in both a branch and `finally` without accounting for call counts.

### Mistake 5 — Calling `tryComplete` After an Optimized Internal Branch That Directly Computes a Child

In the optimized `pending=1` pattern with two signaling children, the parent does **not** emit a self-signal. Adding a parent `tryComplete` sends three signals with `pending=1`: an off-by-one bug.

### Mistake 6 — Using `propagateCompletion` When `onCompletion` Is Needed to Reduce

`propagateCompletion` skips the combining hook. If `SumTask` uses it instead of `tryComplete` without other combination logic, the root may never get the right sum.

### Mistake 7 — Expecting `getRawResult` to Collect Child Values Automatically

`CountedCompleter<Integer>` does not compute `T` by itself. Store results, override `getRawResult()`, and combine inside the callback or a custom protocol.

### Mistake 8 — Joining Every Internal Child Like `RecursiveTask`

Per Javadoc, `isDone` on a helper with a completer may not reflect a completion event that already propagated up to the parent. Wait on the root rather than arbitrarily joining helpers.

### Mistake 9 — Using `CountedCompleter` Like a Regular `CountDownLatch(2)`

`CountDownLatch` triggers when count **drops to zero**; `tryComplete` **decrements nonzero counts and only invokes `onCompletion` when it is already zero when checked**. Understand the $K-1$ formula.

### Mistake 10 — Assuming `onCompletion` Runs on the Parent's Thread

The callback can run on whichever thread delivers the last signal. Do not use `ThreadLocal` or thread identity to infer callback ownership. Pass business context through fields/data with proper publication rules.

### Mistake 11 — Assuming `onCompletion` Always Runs Even When a Child Fails

`compute` errors follow the exceptional-completion path; `onExceptionalCompletion` governs propagation. Clean up resources via `finally` or proper lifecycle management.

### Mistake 12 — Thinking Exceptional Root Automatically Interrupts Siblings

A sibling may keep running after the root fails. If early stopping is needed, design a cancellation flag/cooperative check, or cancel I/O at the source. Do not assume `ForkJoinTask.cancel` is a transactional rollback.

### Mistake 13 — Splitting Every Element into an Overly Tiny Task

Creating a task per element for a trivial addition makes fork/steal/allocation overhead exceed the computation. Use an appropriate threshold/leaf chunk and measure with JMH or real application benchmarks.

### Mistake 14 — Putting Long Blocking I/O Inside `onCompletion`

The thread processing completion can tie up a worker serving other tasks. For blocking I/O, consider offloading the stage to an appropriate executor rather than stalling the completion path with slow callbacks.

### Mistake 15 — Failing to Store Child Links While Expecting to Reduce

`CountedCompleter` keeps no pending child list. To combine results, the parent must store `left`/`right` or an appropriately synchronized result structure.

### Mistake 16 — Combining Non-Associative Data Without Controlling Order

Two branches can finish in arbitrary order. If the combination depends on order, preserve left/right positions and mathematical order; never reduce by "whichever task finished first."

### Mistake 17 — Reading `pendingCount` as "Number of Live Tasks"

It is only the protocol's completion-signal counter. `getPendingCount()==0` is insufficient to prove the root is marked done or all external side effects finished. Use `root.join/invoke` to wait for the root per contract.

### Mistake 18 — Calling `complete(value)` to Fix a Hanging Tree

`complete(value)` bypasses that task's pending count and may skip required child work. Fix the missing signal's root cause instead of forcing fake success.

### Mistake 19 — Treating `quietlyCompleteRoot` as Cancel-All

It only marks the root done without stopping running siblings. Use it only when the algorithm truly allows early return and manages remaining work.

### Mistake 20 — Sharing External Mutable State Without Synchronization

`CountedCompleter` protects its pending count and completion path; it does not make an `ArrayList`, `HashMap`, or `int++` thread-safe. Use immutable data, `AtomicInteger`, concurrent collections, or proper ownership protocols.

### Mistake 21 — Forgetting to Close an Application-Created `ForkJoinPool`

`ForkJoinPool pool = new ForkJoinPool(n)` needs proper lifecycle and `shutdown`. Never arbitrarily shut down `ForkJoinPool.commonPool()`, which is shared across the entire JVM.

### Mistake 22 — Guessing `pendingCount` Until "It Compiles Without Errors"

The right pending count is part of **proving the algorithm**, not a trial-and-error config number. Count all completion-emitting paths for every task when writing, reviewing, and testing.

## 17. Testing Correctness and Contention

A reliable `CountedCompleter` test should:

1. **Verify root completion:** check `root.isDone()` after `pool.invoke(root)` and check normal vs. exceptional status.
2. **Verify work completeness:** use atomic counters or collected outputs, not merely the absence of exceptions.
3. **Verify `onCompletion` counts:** on deterministic tree shapes, assert each node receives its callback once.
4. **Verify final pending:** in simple patterns, root pending is 0, though never rely solely on this to determine `done`.
5. **Test empty/single-element ranges:** empty `[lo,hi)` and size 1 must work cleanly without infinite splitting.
6. **Test asymmetric trees:** non-power-of-two counts, varying thresholds, and long/short task durations.
7. **Test exceptions:** have a leaf throw an error; the root must not appear successful and the error must be observable.
8. **Test external timeouts:** in tests, `get(timeout,unit)` on the root can catch missing signals, followed by executor cleanup; do not assume timeout stopped all tasks.
9. **Check for data races:** do all result fields/side effects follow the completion protocol?
10. **Check executor lifecycle:** pool is shut down and does not spawn unbounded work.
11. **Avoid `Thread.sleep` to measure completion:** use `CountDownLatch`/`Future.get`/`join` and deterministic state.
12. **Do not claim it is faster than `RecursiveTask` without benchmarking:** performance depends on leaf threshold, core count, callback cost, and branch distribution.

### 17.1. Testing Single-Element and Empty Arrays

In the demo's `ForEachAction`, an empty range `[0,0)` enters the leaf, processes zero elements, calls `tryComplete`, and completes normally. In `SumTask`, an empty leaf yields `0`, matching the additive identity. Although the main demo uses eight elements to form a seven-node tree, handling empty ranges properly is essential for general correctness.

### 17.2. Testing Odd Element Counts

With `hi-lo=7`, midpoint splitting still creates two disjoint halves covering all of `[lo,hi)`. Tests should assert every element is processed once and reduced to the right total. Never hardcode "every split makes four leaves" across all `n`.

### 17.3. Not Every `join` Hang Is Caused by Pool Thread Starvation

The root can hang because a completion signal never arrives, pending count was set wrong, or a branch skipped `tryComplete` on success. Adding workers may mask scheduling bugs yet **cannot fix a broken protocol**. To debug, draw the tree, count signals at each node, and log task ID/parent/children/pending transitions with proper observability tools.

## 18. Performance and Splitting Threshold Selection

### 18.1. Balancing Work Cost Against Overhead

Splitting too finely adds object creation, fork/steal, and callback overhead. Splitting too coarsely limits parallelism and lengthens the slowest task. A good threshold depends on:

- Element count, per-element processing cost, and memory/cache locality.
- Duration skew across leaves.
- Core count, `ForkJoinPool` worker count, and JDK/hardware.
- Workload type: CPU-bound vs. blocking I/O.
- Cost of `onCompletion` when combining results.
- Inter-branch communication and result synchronization.

The main example splits leaves down to at most two elements **for pedagogical clarity**, not as an optimal production threshold. For integer summation, larger thresholds typically avoid unnecessary tasks. Measure on real workloads with JMH when appropriate; never cite "X times faster" without measurements.

### 18.2. Fork/Join and Blocking Operations

`ForkJoinPool` is designed for splittable tasks, typically favoring CPU-bound work. Long blocking I/O tasks can hold workers and reduce throughput; `ForkJoinPool.ManagedBlocker` helps in some intentional blocking cases, yet does not replace timeouts and resource policies.

In modern Java 21+ applications, virtual threads are an option for many blocking workloads; this **does not obsolete `CountedCompleter`** for custom CPU-bound completion trees, nor turn blocking I/O leaves nonblocking. When a custom tree is unnecessary, higher-level APIs like `CompletableFuture` or structured concurrency (depending on JDK version and API status) may be simpler; do not introduce preview APIs into Java 8 examples.

### 18.3. Measure the Right Things

Benchmarks should separate:

- **Task creation/fork overhead** vs. work per leaf.
- **Total throughput** as worker count increases.
- **p95/p99 latency** when leaf task durations are unevenly distributed.
- **CPU and GC allocations** when creating many nodes.
- **Correctness**: processed item count, total result, single callback invocation, and exception propagation.

An implementation that accidentally skips children may look "faster" by doing less work. **Correctness is a precondition for benchmarking**, not an optional metric.

## 19. `CountedCompleter` Design Checklist

- [ ] Does the problem truly need a complex completion tree/trigger rather than `RecursiveTask`/`CompletableFuture`?
- [ ] Are the root and `getCompleter` tree links clearly defined?
- [ ] Have **all `tryComplete`/`propagateCompletion` call sources** into each node been counted?
- [ ] If using the two-children + parent-self-signal pattern, is `pending` exactly `2` with exactly three signals?
- [ ] If using the two-children without parent-self-signal pattern, is `pending` exactly `1`?
- [ ] Is `pending` configured **before forking** any child that could finish early?
- [ ] Does each leaf process its exact range and signal completion exactly once?
- [ ] Is calling the same completion signal in both the main branch and `finally` avoided?
- [ ] Is `tryComplete` used when `onCompletion` is needed and `propagateCompletion` when no hook is needed?
- [ ] Are `left`/`right` or child links stored if the parent must reduce?
- [ ] Is `getRawResult` overridden when a result-bearing root must return `T`?
- [ ] Is joining internal helpers with completers like `RecursiveTask` avoided?
- [ ] Are `compute`/`onCompletion` errors handled via exceptional completion with proper resource cleanup?
- [ ] If short-circuiting the root, are remaining sibling work and side effects controlled?
- [ ] Is the `onCompletion` callback short and free of unnecessary blocking?
- [ ] Is unsynchronized shared mutable state avoided in leaves?
- [ ] Are empty inputs, single elements, odd sizes, many branches, and exceptions tested?
- [ ] Is `pool.invoke(root)` or `root.join()` used as the proper completion boundary?
- [ ] Is the `ForkJoinPool` managed properly while avoiding arbitrary `commonPool` shutdowns?
- [ ] Are thresholds, worker counts, and work-stealing measured against the workload before claiming speedups?

**Conclusion:** `CountedCompleter` organizes completion via **completer relationships and pending counts**, letting parents proceed once required signals arrive without forcing `join` on every child. `tryComplete()` decrements nonzero pending and **runs `onCompletion()` only upon seeing zero**; `propagateCompletion()` skips hooks; `onCompletion()` combines results; `getRawResult()` provides root values; and `onExceptionalCompletion()` manages error propagation. Proper usage starts by **drawing the tree and counting completion signals**, then optimizing fork/compute and benchmarking.

## Official Documentation

- [Oracle Java SE 26 — `CountedCompleter`: pending contract, `tryComplete`, `propagateCompletion`, `onCompletion`, `complete`, `firstComplete`/`nextComplete`, and sample patterns](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/concurrent/CountedCompleter.html)
- [Oracle Java SE 26 — `ForkJoinTask`: `compute`/`exec`, `invoke`, `join`, exceptional completion](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/concurrent/ForkJoinTask.html)
- [Oracle Java SE 26 — `ForkJoinPool`: work-stealing, `invoke`, `execute`, `shutdown`, and `ManagedBlocker`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/concurrent/ForkJoinPool.html)
- [Oracle Java SE 26 — `RecursiveTask`: result-bearing divide-and-conquer](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/concurrent/RecursiveTask.html)
- [Oracle Java SE 26 — `CompletableFuture`: completion-stage composition](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/concurrent/CompletableFuture.html)
