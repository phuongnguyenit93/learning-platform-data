# Pending Count and Completion Signaling in Fork/Join with CountedCompleter (Java 8)

## 1. The Problem: A Task Finishes `compute()` Before the Aggregate Result Is Allowed to Complete

Suppose a Fork/Join task splits an array into multiple parts, each processed in parallel. The parent task may **finish its own portion of work** before its child tasks do. If the parent were marked complete as soon as `compute()` returned, a caller waiting on `invoke()` or `join()` on the root task could receive an early notification while other branches had not finished writing their results.

Java provides `java.util.concurrent.CountedCompleter<T>`, a subclass of `ForkJoinTask<T>`, using a **pending count** and **completion signals** to coordinate tasks connected by a *completer* relationship. It is particularly useful for splitting or traversing datasets without necessarily calling `join()` on every child branch as in `RecursiveTask`.

An easily misunderstood rule:

> **A pending count of 0 does not automatically mean the task has completed.** When `tryComplete()` is called while the count is **nonzero**, it only decrements the count; only when `tryComplete()` is called while the count is **already 0** does it invoke `onCompletion(...)` and propagate the signal upward to the completer.

For example, a root initialized with `pendingCount = 2` needs **three `tryComplete()` calls reaching the root** in a simple model where no callback alters the count:

```text
Initially: pending = 2, root not yet complete
Signal 1: tryComplete() sees 2 -> decrements to 1; not complete
Signal 2: tryComplete() sees 1 -> decrements to 0; not complete
Signal 3: tryComplete() sees 0 -> onCompletion(root/caller)
                               -> root completes
```

This is a **signal-counting mechanism**, not a child-task list automatically maintained by `ForkJoinPool`. The author of a `CountedCompleter` is responsible for setting the pending count and emitting the **exact number of signals**.

This lesson focuses on **"Pending count and completion signaling"** in the **Fork/Join** group of the **Java 8** module. We will cover `CountedCompleter`, `getPendingCount`/`setPendingCount`/`addToPendingCount`, the `tryComplete` and `propagateCompletion` models, the `onCompletion` callback, `complete`/`quietlyCompleteRoot`, `firstComplete`/`nextComplete` traversal, `onExceptionalCompletion` error handling, practical fork examples, and hang-prevention testing. All APIs exist in Java 8 and remain supported in modern Java. Six standalone Java programs were compiled at the Java 8 level and run to verify stdout.

## 2. Where Does `CountedCompleter` Fit in Fork/Join?

Within the `java.util.concurrent` ecosystem:

- `ForkJoinPool` manages workers executing tasks with *work stealing*.
- `ForkJoinTask<T>` is the unit of work supporting `fork()`, `join()`, `invoke()`, and completion states.
- `RecursiveTask<T>` typically computes a value and `join`s child tasks to aggregate.
- `RecursiveAction` performs work without returning a value, often paired with `invokeAll`.
- `CountedCompleter<T>` uses **completion dependencies**, pending signal counts, and a link to a **parent completer** to let completion propagate structurally without forcing each child task to be joined directly.

It is not a default replacement for every problem. `CountedCompleter` is flexible yet less intuitive than `RecursiveTask`, and off-by-one pending-count bugs can cause the root to **complete prematurely** or **never complete**. Choose it only when you genuinely need the coordination/signal-merging model it offers.

### Components of a `CountedCompleter`

A subclass typically contains:

```java
// Illustrative skeleton, not a standalone program.
final class Work extends CountedCompleter<Void> {
    Work(CountedCompleter<?> parent) {
        super(parent);
    }

    @Override public void compute() {
        // Register pending branches, fork, and process own work.
        tryComplete(); // or propagateCompletion(), depending on contract.
    }

    @Override public void onCompletion(CountedCompleter<?> caller) {
        // Optional: aggregate results once enough signals arrive.
    }
}
```

The constructor `super(parent)` creates the **completer** link, without automatically registering a child with the parent. If the parent must wait for a signal from a newly created task, the code must **update the pending count itself before publishing/forking the task**.

`CountedCompleter<Void>` fits when results live in an array, accumulator, or other state rather than a direct return value. By default, `getRawResult()` for such tasks returns `null`. If a `CountedCompleter<T>` must actually return a value `T` from `invoke()/join()`, design the result state and typically override `getRawResult()` appropriately.

## 3. Exact Meaning of Pending Count

Pending count is **an internal integer attached to each `CountedCompleter`**, initially `0` unless initialized otherwise. It is updated by methods such as `setPendingCount(int)` or incremented via `addToPendingCount(int)`.

Things to remember:

1. **The count does not know which tasks are pending.** It stores no identities of child tasks.
2. **The count does not auto-increment on `fork()`.** Code must explicitly register awaited signals.
3. **The count does not auto-decrement when a child returns from `compute()`.** A child must emit a signal via `tryComplete()`/`propagateCompletion()` or an equivalent completion path.
4. **The count is not the number of running workers**, nor a guaranteed progress indicator.
5. **`count=0` alone is not enough to mark done**: a proper completion call is still required.
6. **Decrementing via count-adjustment APIs does not substitute for signaling**: `setPendingCount(0)` alone does not complete the task.
7. The count must match the **actual signaling model**, not simply the length of a subtask list.

### Semantics of `tryComplete`: Inspect Count Before Acting

Per the API contract:

```text
tryComplete() on task X
    |
    +-- pending(X) != 0
    |      -> decrement pending(X) by 1
    |      -> stop at X
    |
    +-- pending(X) == 0
           -> invoke X.onCompletion(caller)
           -> if completer P exists: continue trying to complete P
           -> if no completer exists: mark root complete
```

In an actual call, `tryComplete()` can climb through **multiple completer levels** whenever ancestors have pending count `0`. Upon hitting a positive pending count at an ancestor, it decrements that count and stops. All count updates use the class's atomic/synchronization mechanisms, but **never emit extra signals on their own**.

### Do Not Equate Pending Count with Child Count

Several valid patterns exist:

- Parent forks `N` children and **emits a self-signal upon finishing its own work**: initialize pending to `N`, because there are `N` child signals plus one self-signal, totaling `N+1` calls reaching the parent.
- Parent **emits no self-signal** and receives exactly `N` child signals: initialize pending to `N−1` so the final signal at count `0` triggers completion.
- A task loops over branches, forking one branch per step and handling the remainder itself: it can call `addToPendingCount(1)` for each fork, then one `tryComplete` for its own direct work. This is a common pattern in Javadoc.

Never blindly follow "always set pending = child count," "always set N−1," or "always call tryComplete N times" without identifying the algorithm's exact signal flow.

## 4. How Does Parent/Child Completion Linking Work?

When creating a child with the constructor taking a completer:

```java
Child child = new Child(parent);
```

the child is linked to `parent` via `getCompleter()`. When the child calls `tryComplete()` with pending count `0`, it can run the child's own `onCompletion`, then proceed to handle the signal at the parent.

```text
Root (pending=2)
 |
 +--- Leaf A (pending=0) -> LeafA.tryComplete()
 |                              |
 |                              v
 |                           Root: 2 -> 1
 |
 +--- Leaf B (pending=0) -> LeafB.tryComplete()
 |                              |
 |                              v
 |                           Root: 1 -> 0
 |
 +--- Root finishes direct work -> Root.tryComplete()
                                |
                                v
                     Root already at 0 -> onCompletion()
                                        -> done
```

**The diagram illustrates only one signal order.** Under parallel execution, the root's self-signal and the two child signals may arrive in different orders. However, if all are registered properly and each branch signals exactly once, the final outcome is still one root completion after all obligations are met.

### Returning from `compute()` Does Not Automatically Mark a `CountedCompleter` Done

With `CountedCompleter`, never assume returning from `compute()` means the root is marked done. This class uses its own completion protocol; most implementations must call `tryComplete()` at the end of `compute`. Forgetting it can leave `ForkJoinPool.invoke(root)` waiting forever even after every `compute` method has returned.

In Javadoc, subclass `compute()` methods **typically call `tryComplete()` before returning**. Not because the compiler requires it, but because it is part of the design's liveness protocol.

## 5. Program 1 — Two Children, One Self-Signal, and Exactly One Root Completion

File **`PendingLifecycleDemo.java`** uses `CountedCompleter<Void>` inside a private `ForkJoinPool`. The root sets `pending=2`, forks two leaves, and emits a self-signal. Each leaf records completion and calls `tryComplete()`.

```java
import java.util.concurrent.*;
import java.util.concurrent.atomic.*;

public class PendingLifecycleDemo {
    static void check(boolean ok, String label) {
        if (!ok) throw new AssertionError(label);
    }

    static final class Root extends CountedCompleter<Void> {
        final AtomicInteger leavesDone = new AtomicInteger();
        final AtomicInteger completionCalls = new AtomicInteger();

        @Override public void compute() {
            setPendingCount(2);
            new Leaf(this).fork();
            new Leaf(this).fork();
            tryComplete();
        }

        @Override public void onCompletion(CountedCompleter<?> caller) {
            completionCalls.incrementAndGet();
        }
    }

    static final class Leaf extends CountedCompleter<Void> {
        final Root root;

        Leaf(Root root) {
            super(root);
            this.root = root;
        }

        @Override public void compute() {
            root.leavesDone.incrementAndGet();
            tryComplete();
        }
    }

    public static void main(String[] args) {
        ForkJoinPool pool = new ForkJoinPool(2);
        Root root = new Root();

        try {
            pool.invoke(root);

            check(root.isDone(), "root completion");
            check(root.leavesDone.get() == 2, "two leaves");
            check(root.completionCalls.get() == 1,
                  "root onCompletion exactly once");
            check(root.getPendingCount() == 0,
                  "remaining pending count");

            System.out.println("leavesDone=" + root.leavesDone.get());
            System.out.println("rootOnCompletionCalls="
                + root.completionCalls.get());
            System.out.println("rootPending=" + root.getPendingCount());
            System.out.println("rootDone=" + root.isDone());
            System.out.println("PASS");
        } finally {
            pool.shutdown();
        }
    }
}
```

Run on JDK 8:

```bash
javac -encoding UTF-8 PendingLifecycleDemo.java
java PendingLifecycleDemo
```

Or on a newer JDK, ensuring Java 8 APIs only:

```bash
javac --release 8 -encoding UTF-8 PendingLifecycleDemo.java
java PendingLifecycleDemo
```

**Verified stdout from running:**

```text
leavesDone=2
rootOnCompletionCalls=1
rootPending=0
rootDone=true
PASS
```

**Why does the result not depend on scheduling order?**

- Root increases pending **before forking** the two children.
- Each child emits exactly one completion signal after finishing its work.
- Root emits one self-signal after forking.
- There are **three signals total reaching root** for an initial pending of 2.
- One signal decrements `2→1`, another decrements `1→0`, and the last sees `0` and triggers `onCompletion`. The arrival order of the three signals may vary, but the count is exact.
- Root's `onCompletion` is called exactly once, and only after obligations are satisfied under this protocol.
- `AtomicInteger` ensures incrementing the completed-leaf counter is safe under parallel execution.

**Do not rely on `caller==this` in this callback.** If the root's self-signal arrives last, `caller` may be `root`; if a leaf signal arrives last, `caller` may be a child. Parallel execution order is not fixed, so this example does not print or assert `caller` identity.

## 6. Crucial Pattern: `addToPendingCount(1)` **Before** `fork()`

A work-splitting pattern used in Javadoc is **fork one half, keep processing the other half**:

```java
// Illustrative inside compute() of a CountedCompleter.
while (hi - lo > THRESHOLD) {
    int mid = (lo + hi) >>> 1;

    addToPendingCount(1);  // REGISTER first
    new Child(this, array, mid, hi).fork();

    hi = mid;              // current task takes the left half
}
processDirectly(lo, hi);
tryComplete();             // emit signal for direct work
```

**Why increment pending before forking?** A child can be executed very quickly by another worker. If the parent forks first and increments the count afterward, the child could already call `tryComplete()`, causing the parent to process the signal against the stale count. The root could be marked complete prematurely while new work was not even registered yet.

**Why add only 1 per fork?** Each new branch is one additional obligation. The parent still handles the left half in its own task, then emits a self-signal. If the parent forks `k` branches via this pattern, pending is incremented `k` times and `k` child signals plus `1` self-signal must reach the parent.

**Do not call `join()` on each child** when the algorithm relies on propagation from `CountedCompleter`. Root completion is driven by pending counts and `tryComplete` calls; joining children is unnecessary and can even reduce parallelism or wait improperly when children do not mark themselves completed.

### Why Does One "Branch" Unit Not Always Equal "One Thread"?

Many child tasks can run on the same worker; a single worker can also process many tasks. Pending count tracks **logical completion obligations**, not active worker counts. `ForkJoinPool.getParallelism()` and pending task counts are two separate concepts.

## 7. Program 2 — Summing `1..16` by Forking the Right Branch and Processing the Left Branch

File **`ForkedRangeSumDemo.java`** splits the number range into four chunks of size 4, processes them in parallel, and uses `tryComplete()` to complete the tree. The sum is accumulated in an `AtomicInteger`, because leaves run concurrently.

```java
import java.util.concurrent.*;
import java.util.concurrent.atomic.*;

public class ForkedRangeSumDemo {
    static void check(boolean ok, String label) {
        if (!ok) throw new AssertionError(label);
    }

    static final class SumRange extends CountedCompleter<Void> {
        final AtomicInteger total;
        final AtomicInteger leafChunks;
        final AtomicInteger rootCompletions;
        int lo, hi;

        SumRange(CountedCompleter<?> parent, AtomicInteger total,
                 AtomicInteger leafChunks, AtomicInteger rootCompletions,
                 int lo, int hi) {
            super(parent);
            this.total = total;
            this.leafChunks = leafChunks;
            this.rootCompletions = rootCompletions;
            this.lo = lo;
            this.hi = hi;
        }

        @Override public void compute() {
            while (hi - lo > 4) {
                int mid = (lo + hi) >>> 1;
                addToPendingCount(1);

                new SumRange(this, total, leafChunks, rootCompletions,
                             mid, hi).fork();
                hi = mid;
            }

            for (int i = lo; i < hi; i++) {
                total.addAndGet(i);
            }
            leafChunks.incrementAndGet();
            tryComplete();
        }

        @Override public void onCompletion(CountedCompleter<?> caller) {
            if (getCompleter() == null)
                rootCompletions.incrementAndGet();
        }
    }

    public static void main(String[] args) {
        AtomicInteger total = new AtomicInteger();
        AtomicInteger chunks = new AtomicInteger();
        AtomicInteger rootCompletions = new AtomicInteger();

        SumRange root = new SumRange(
            null, total, chunks, rootCompletions, 1, 17);
        ForkJoinPool pool = new ForkJoinPool(3);

        try {
            pool.invoke(root);
            check(total.get() == 136, "sum 1 through 16");
            check(chunks.get() == 4, "split into 4 chunks");
            check(rootCompletions.get() == 1,
                  "completion notification");
            check(root.isDone(), "root done");

            System.out.println("sum1to16=" + total.get());
            System.out.println("leafChunks=" + chunks.get());
            System.out.println("rootOnCompletionCalls="
                + rootCompletions.get());
            System.out.println("rootDone=" + root.isDone());
            System.out.println("PASS");
        } finally {
            pool.shutdown();
        }
    }
}
```

```bash
javac -encoding UTF-8 ForkedRangeSumDemo.java
java ForkedRangeSumDemo
```

**Verified stdout:**

```text
sum1to16=136
leafChunks=4
rootOnCompletionCalls=1
rootDone=true
PASS
```

**Interpretation:**

1. The range `[1,17)` contains exactly 16 numbers from 1 to 16; each split halves it down to length at most 4.
2. Every time the right branch is forked, the parent calls `addToPendingCount(1)` **beforehand**.
3. The parent continues processing the left branch without waiting on the right branch via `join`.
4. Each base chunk adds its numbers to `AtomicInteger`, increments the chunk count, and calls `tryComplete()`.
5. Signals travel through completer links; the root is marked complete only once the counting protocol is satisfied.
6. Root's `onCompletion` records one callback call without recomputing the sum, as the accumulator was updated atomically by the leaves.
7. Sum `136`, `4` chunks, and `1` callback are stable results regardless of worker execution order across chunks.

**Can a plain `int` replace `AtomicInteger` here?** Unsafe if multiple leaves update the same variable directly without synchronization, due to lost updates. For structured segmented sums, another option is storing results into separate slots/regions and combining them inside `onCompletion`, with controlled publication and data placement. This lesson uses `AtomicInteger` to keep the focus on pending count.

## 8. `onCompletion(caller)`: Callback When Enough Signals Arrive

`onCompletion(CountedCompleter<?> caller)` is an overridable method. It runs on the **normal completion** path when `tryComplete()` sees pending count `0`, or upon an unconditional `complete(T)`.

The `caller` parameter is **the task that invoked the completion step at that level**, which may be:

- `this`, if the task called `tryComplete` itself when pending was already `0`.
- A subtask, if a child's signal pushed the parent into completion.
- A lower-level caller during traversal; never infer a fixed ordering under parallel execution.

In trees holding child results, `caller` can help locate completed branches and combine results according to the designed protocol.

### The Callback Should Not Be Treated as a Separate Worker

`onCompletion` executes during task completion, potentially on the last child's thread or the thread executing the self-signal. Business logic must not depend on a specific thread, exact timing, or arrival order. Callbacks should be brief and concurrency-safe.

A notable detail: per Javadoc, if pending counts are used properly, `onCompletion` can read results from completed tasks without extra synchronization solely to ensure visibility of those tasks' results, thanks to the completion protocol. That **does not exempt** state mutated concurrently in the same place by multiple tasks, or callbacks introducing complex side effects, from thread-safety requirements.

### One Callback per `CountedCompleter`?

In a properly written tree, each task's normal completion should not be triggered repeatedly by stray signals. Undercounting or extra `tryComplete` calls can cause abnormal callback/propagation behavior or premature completion. **Do not treat `onCompletion` as a method any thread can invoke arbitrarily**; it must belong to a single well-defined protocol.

## 9. Return Values: `CountedCompleter<Void>` vs. `CountedCompleter<T>`

Many `CountedCompleter` algorithms operate via controlled side effects on arrays or accumulators, so classes often declare `CountedCompleter<Void>`. Then `invoke()`/`join()` on the root **returns no computed value**: they typically return `null`, and results are read from dedicated task state or the processed data structure.

If a `CountedCompleter<Integer>` or `CountedCompleter<Result>` must return a value, explicitly define how the result is supplied, usually overriding:

```java
// Illustrative snippet inside a CountedCompleter<Integer> class.
private int result;

@Override public Integer getRawResult() {
    return result;
}
```

`setRawResult(T)` by default does not store a useful value in `CountedCompleter`; do not call `complete(value)` expecting an un-overridden `getRawResult()` to yield `value`. Choose between return values and external accumulators based on the problem; do not mistakenly project `RecursiveTask<T>`'s contract onto `CountedCompleter`.

## 10. Pending Count Mutation APIs: Affecting the Count Without Emitting Signals

Methods:

| Method | Meaning |
| --- | --- |
| `getPendingCount()` | Reads current pending count |
| `setPendingCount(int count)` | Sets a new count |
| `addToPendingCount(int delta)` | Atomically adds `delta` to count |
| `compareAndSetPendingCount(int expected, int next)` | Atomically updates count via CAS if current equals `expected` |
| `decrementPendingCountUnlessZero()` | If count is nonzero, decrements atomically; returns the **previous value** |
| `tryComplete()` | **Completion signal**: decrements count if positive, or runs callback/propagates when count is already 0 |

A notable detail of `decrementPendingCountUnlessZero`: it returns the **value before decrementing**, not the value after. If the old count was `5`, it returns `5`, while the count after the call is `4`.

### `setPendingCount(0)` Is Not `complete()`

The line:

```java
task.setPendingCount(0);
```

only changes the number; it does not call `onCompletion` and does not mark the task done. Similarly, calling `addToPendingCount(-1)` adjusts the number without **spontaneous completion notification**. Do not replace `tryComplete` with arbitrary count decrements in standard protocols.

**Note:** `setPendingCount` under concurrent modifications must be coordinated very carefully; if multiple threads touch the count, proper design uses atomic increments/CAS with a clear registration order. Never call `getPendingCount()` and then `setPendingCount(old+1)` across threads, as that causes logical lost updates.

## 11. Program 3 — Set, Add, CAS, and Decrementing Without Marking Done

File **`PendingCounterApiDemo.java`** isolates the pending-count API in an un-forked task to observe exact return values and confirm that a final `tryComplete()` signal is still required.

```java
import java.util.concurrent.*;

public class PendingCounterApiDemo {
    static void check(boolean ok, String label) {
        if (!ok) throw new AssertionError(label);
    }

    static final class Probe extends CountedCompleter<Void> {
        @Override public void compute() {}
    }

    public static void main(String[] args) {
        Probe task = new Probe();
        task.setPendingCount(2);

        boolean compareSucceeded =
            task.compareAndSetPendingCount(2, 4);
        task.addToPendingCount(1);

        int oldCount = task.decrementPendingCountUnlessZero();
        int nowCount = task.getPendingCount();
        boolean stillIncomplete = !task.isDone();

        task.setPendingCount(0);
        boolean zeroAloneNotComplete = !task.isDone();
        task.tryComplete();

        check(compareSucceeded && oldCount == 5 && nowCount == 4,
              "atomic count adjustments");
        check(stillIncomplete && zeroAloneNotComplete,
              "count operations do not signal completion");
        check(task.isDone(), "tryComplete actually completes");

        System.out.println("casSucceeded=" + compareSucceeded);
        System.out.println("previousCount=" + oldCount);
        System.out.println("remainingAfterDecrement=" + nowCount);
        System.out.println("zeroAloneNotComplete="
            + zeroAloneNotComplete);
        System.out.println("doneAfterTryComplete=" + task.isDone());
        System.out.println("PASS");
    }
}
```

```bash
javac -encoding UTF-8 PendingCounterApiDemo.java
java PendingCounterApiDemo
```

**Verified stdout:**

```text
casSucceeded=true
previousCount=5
remainingAfterDecrement=4
zeroAloneNotComplete=true
doneAfterTryComplete=true
PASS
```

**Explanation:** initially `count=2`; CAS `2→4` succeeds; `add(1)` makes `5`; `decrementPendingCountUnlessZero` returns **`5`**, leaving the new count `4`. Only after setting count to `0` and calling `tryComplete` is the task marked done. This demos **count APIs decoupled from completion**, not a pattern for manually setting count to `0` to patch a real task waiting on children. In real systems, satisfy obligations properly instead of calling `setPendingCount(0)` to force-finish tasks with unfinished children.

## 12. Comparing `tryComplete`, `propagateCompletion`, `complete`, and `quietlyCompleteRoot`

All four APIs relate to completion, yet they are **not equivalent**.

| Method | When `pending > 0` | When `pending = 0` | Calls `onCompletion`? |
| --- | --- | --- | --- |
| `tryComplete()` | Decrements count by 1, stops | Runs callback then climbs to completer or completes root | **Yes**, on tasks normally completed along the path |
| `propagateCompletion()` | Decrements count by 1, stops | Climbs to completer or completes root, **skipping callbacks** | **No** |
| `complete(T rawResult)` | **Does not wait for count to reach 0** | Completes current task, may signal completer | **Yes** on the completed task; ancestors via `tryComplete` |
| `quietlyCompleteRoot()` | **Ignores root's count** | Marks root normally completed | **No** |

### `tryComplete()`

Most common when you want a callback to aggregate or publish results on normal completion.

### `propagateCompletion()`

Follows the same signal propagation path as `tryComplete` but **skips `onCompletion` on traversed tasks**. Useful when results are written directly to an array/accumulator and no per-level combining callback is needed. Do not switch from `tryComplete` to `propagateCompletion` if you need `onCompletion` to aggregate results, because the callback will not execute.

### `complete(T rawResult)`

This is **unconditional completion** on the target task regardless of remaining pending count. It calls `onCompletion` for that task, marks it completed, and triggers `tryComplete` on its completer if one exists. It does not decrement the task's own pending count.

Useful in algorithms where one sufficient result permits finishing early, not as the default "wait for all children" method. If a real result `T` is needed, design `getRawResult`/`setRawResult` appropriately.

### `quietlyCompleteRoot()`

Uses `getRoot().quietlyComplete()` to mark the root normally completed without waiting on pending count or calling `onCompletion`. Useful in *early termination* algorithms such as finding one matching answer. However, **it does not mean remaining tasks have stopped or been cancelled**. They may still be running and causing side effects; design stopping/result-filtering mechanisms accordingly.

**Rule:** when the goal is true *wait-all*, never use `complete` or `quietlyCompleteRoot` merely to break out of a root hanging due to miscounting. Fix the pending-count protocol.

## 13. Program 4 — Each Completion Method Has Distinct Behavior

File **`CompletionModesDemo.java`** uses manual tasks without submitting to a pool. The goal is testing the APIs independently of thread scheduling: pending starting at 2 requires three `tryComplete` calls; `propagate` skips callbacks; `complete` and `quietlyCompleteRoot` bypass pending counts.

```java
import java.util.concurrent.*;
import java.util.concurrent.atomic.*;

public class CompletionModesDemo {
    static void check(boolean ok, String label) {
        if (!ok) throw new AssertionError(label);
    }

    static final class Probe extends CountedCompleter<Void> {
        final AtomicInteger callbacks = new AtomicInteger();

        @Override public void compute() {}

        @Override public void onCompletion(
                CountedCompleter<?> caller) {
            callbacks.incrementAndGet();
        }
    }

    public static void main(String[] args) {
        Probe normal = new Probe();
        normal.setPendingCount(2);

        normal.tryComplete();
        boolean firstStillPending =
            !normal.isDone() && normal.getPendingCount() == 1;

        normal.tryComplete();
        boolean secondStillPending =
            !normal.isDone() && normal.getPendingCount() == 0;

        normal.tryComplete();

        Probe noCallback = new Probe();
        noCallback.setPendingCount(1);
        noCallback.propagateCompletion();
        boolean intermediate =
            !noCallback.isDone()
            && noCallback.getPendingCount() == 0;
        noCallback.propagateCompletion();

        Probe forced = new Probe();
        forced.setPendingCount(3);
        forced.complete(null);

        Probe earlyRoot = new Probe();
        earlyRoot.setPendingCount(5);
        CountedCompleter<Void> child =
            new CountedCompleter<Void>(earlyRoot) {
                @Override public void compute() {}
            };
        child.quietlyCompleteRoot();

        check(firstStillPending && secondStillPending,
              "pending model");
        check(normal.isDone() && normal.callbacks.get() == 1,
              "tryComplete callback");
        check(intermediate && noCallback.isDone()
              && noCallback.callbacks.get() == 0,
              "propagate skips callback");
        check(forced.isDone() && forced.getPendingCount() == 3
              && forced.callbacks.get() == 1,
              "complete bypasses pending count");
        check(earlyRoot.isDone()
              && earlyRoot.getPendingCount() == 5
              && earlyRoot.callbacks.get() == 0,
              "quietlyCompleteRoot bypasses pending count");

        System.out.println("firstTryStillPending="
            + firstStillPending);
        System.out.println("secondTryStillPending="
            + secondStillPending);
        System.out.println("tryCompleteCallbacks="
            + normal.callbacks.get());
        System.out.println("propagateIntermediate=" + intermediate);
        System.out.println("propagateCallbacks="
            + noCallback.callbacks.get());
        System.out.println("forceDoneWithPending="
            + forced.getPendingCount());
        System.out.println("quietRootDoneWithPending="
            + earlyRoot.getPendingCount());
        System.out.println("PASS");
    }
}
```

```bash
javac -encoding UTF-8 CompletionModesDemo.java
java CompletionModesDemo
```

**Verified stdout:**

```text
firstTryStillPending=true
secondTryStillPending=true
tryCompleteCallbacks=1
propagateIntermediate=true
propagateCallbacks=0
forceDoneWithPending=3
quietRootDoneWithPending=5
PASS
```

**Explanation of each output line:**

- `firstTryStillPending=true`: with pending 2, the first call only decrements to 1.
- `secondTryStillPending=true`: the second call decrements to 0, **yet root is not done**.
- `tryCompleteCallbacks=1`: the third call when pending is already 0 triggers the callback and completes the root.
- `propagateIntermediate=true`: first `propagate` decrements `1→0`, not done; next `propagate` at `count=0` marks root done **without callback**.
- `forceDoneWithPending=3`: `complete(null)` marks task done while **its pending count remains 3**. It does not mean three children finished.
- `quietRootDoneWithPending=5`: child calling `quietlyCompleteRoot` marks root done while pending remains 5; completion **does not stop remaining work**.

This is a demo of **API mechanics**, not a real wait-all algorithm. Do not use force-completion methods to "patch" missing counts in business logic.

## 14. Completion Traversal with `firstComplete` and `nextComplete`

If `onCompletion` does not suit your aggregation style, `CountedCompleter` offers:

- `firstComplete()`: if the current task's pending is 0, returns **the task itself** for processing; if nonzero, decrements count and returns `null`.
- `nextComplete()`: after processing a task, tries moving to its completer; if the ancestor's pending is positive, decrements count and returns `null`; if ancestor's pending is 0, returns the ancestor for further processing. Upon reaching a root with no completer, it marks the root completed and returns `null`.

Pattern:

```java
// Illustrative snippet inside a CountedCompleter method.
for (CountedCompleter<?> c = firstComplete();
     c != null;
     c = c.nextComplete()) {
    // Process c per custom algorithm.
}
```

**Difference from `tryComplete`:** this is a traversal letting application code handle each returned task manually, **without automatically calling `onCompletion`** on each node in the chain. Use it when custom reduction/traversal is needed. If handled improperly or undercounted, the root may fail to become done as intended.

An important detail: processing nodes in traversal does not necessarily mark each leaf completed like a normal `RecursiveTask`; the goal of the pattern is **completing the root** via traversal. Do not assume every leaf can be joined individually after using `CountedCompleter` this way.

## 15. Program 5 — Traversing `leafA`, `leafB`, then `root`

File **`TraversalDemo.java`** demonstrates `firstComplete`/`nextComplete` directly without a pool: two leaves with `root` as completer, `root` `pending=1`, and two leaf signals ascending to `root`.

```java
import java.util.*;
import java.util.concurrent.*;
import java.util.concurrent.atomic.*;

public class TraversalDemo {
    static void check(boolean ok, String label) {
        if (!ok) throw new AssertionError(label);
    }

    static final class Node extends CountedCompleter<Void> {
        final String name;
        final AtomicInteger callbackCalls;

        Node(CountedCompleter<?> parent, String name,
             AtomicInteger callbacks) {
            super(parent);
            this.name = name;
            this.callbackCalls = callbacks;
        }

        @Override public void compute() {}

        @Override public void onCompletion(
                CountedCompleter<?> caller) {
            callbackCalls.incrementAndGet();
        }
    }

    static void walk(Node leaf, List<String> visited) {
        for (CountedCompleter<?> cur = leaf.firstComplete();
             cur != null;
             cur = cur.nextComplete()) {
            visited.add(((Node) cur).name);
        }
    }

    public static void main(String[] args) {
        AtomicInteger callbacks = new AtomicInteger();

        Node root = new Node(null, "root", callbacks);
        root.setPendingCount(1);
        Node a = new Node(root, "leafA", callbacks);
        Node b = new Node(root, "leafB", callbacks);

        List<String> visited = new ArrayList<>();

        walk(a, visited);
        boolean rootStillIncomplete = !root.isDone();

        walk(b, visited);
        boolean rootDone = root.isDone();

        check(rootStillIncomplete && rootDone, "traversal");
        check("leafA,leafB,root".equals(
              String.join(",", visited)), "sequence");
        check(callbacks.get() == 0, "no callbacks");

        System.out.println("visited="
            + String.join(",", visited));
        System.out.println("rootIncompleteAfterFirst="
            + rootStillIncomplete);
        System.out.println("rootDoneAfterSecond=" + rootDone);
        System.out.println("onCompletionCalls=" + callbacks.get());
        System.out.println("PASS");
    }
}
```

```bash
javac -encoding UTF-8 TraversalDemo.java
java TraversalDemo
```

**Verified stdout:**

```text
visited=leafA,leafB,root
rootIncompleteAfterFirst=true
rootDoneAfterSecond=true
onCompletionCalls=0
PASS
```

**Interpretation:** the first traversal processes `leafA`; upon ascending to `root`, `root`'s pending drops `1→0`, then stops. The second traversal processes `leafB`, finds `root` already at `pending=0`, so traversal visits `root` and marks `root` complete. `onCompletion` is not called because this is custom traversal, unlike `tryComplete`.

The sequence `leafA,leafB,root` occurs **because the test sequentially calls `walk(a)` then `walk(b)`**, not as a `ForkJoinPool` scheduling guarantee. In parallel algorithms, leaf completion order can differ.

## 16. Completion on Exception: `onExceptionalCompletion`

Normal completion and exceptional completion are **two separate paths**:

- `onCompletion(caller)` runs callbacks for normal completion.
- `onExceptionalCompletion(Throwable ex, CountedCompleter<?> caller)` is used when a task completes exceptionally, e.g., `compute()` throws an exception.
- The boolean return value of `onExceptionalCompletion` controls whether the error **continues propagating up to the completer**.
- By default, this method returns **`true`**, allowing exception propagation up to an uncompleted ancestor.

A callback can override it:

```java
@Override
public boolean onExceptionalCompletion(
        Throwable ex, CountedCompleter<?> caller) {
    // Log or classify the error here.
    return true; // Continue propagating to completer.
}
```

**Do not return `false` by default to "swallow" errors.** If you block propagation without a dedicated recovery protocol, the root may remain waiting for a pending signal that never arrives, leaving callers of `invoke()`/`join()` hung. Return `false` only when the algorithm has a clear error-handling/recovery strategy that fulfills remaining obligations.

### A Child Exception Can Cause the Root to Terminate Abnormally

When a child's `compute` throws `IllegalStateException`, the child's `onExceptionalCompletion` callback can run, and if it returns `true`, the error propagates to the root. The root can end up with `isCompletedAbnormally()==true` and store the exception via `getException()`.

An easily confused point: when `ForkJoinTask.invoke` observes an exception from a task executed on another thread, **the outer exception message/stack trace may vary** depending on runtime rethrowing/wrapping; do not write tests matching literal wrapper messages across JDKs. Check error types, states, and causes per contract.

### `onCompletion` Is Not `finally`

If `compute` or a child fails, you cannot rely on `onCompletion` as a `finally` running in all cases. Normal and exceptional paths are distinct. Resources like streams, sockets, or locks acquired inside `compute` must still be cleaned up in the right place using `try/finally` or proper resource management. Do not defer unlocking to `onCompletion` if an exception can bypass that callback.

## 17. Program 6 — Child Exception Propagating to Root

File **`ExceptionalPropagationDemo.java`** has a root forking one leaf. The leaf intentionally throws `IllegalStateException`; the root overrides both normal and exceptional callbacks. The code prints **stable booleans/counters**, without relying on exception messages that can vary across threads.

```java
import java.util.concurrent.*;
import java.util.concurrent.atomic.*;

public class ExceptionalPropagationDemo {
    static void check(boolean ok, String label) {
        if (!ok) throw new AssertionError(label);
    }

    static final class Root extends CountedCompleter<Void> {
        final AtomicInteger rootExceptions = new AtomicInteger();
        final AtomicInteger rootSuccessCallbacks = new AtomicInteger();
        final AtomicInteger leafExceptions = new AtomicInteger();

        @Override public void compute() {
            setPendingCount(1);
            new FailingLeaf(this).fork();
            tryComplete();
        }

        @Override public void onCompletion(
                CountedCompleter<?> caller) {
            rootSuccessCallbacks.incrementAndGet();
        }

        @Override public boolean onExceptionalCompletion(
                Throwable ex, CountedCompleter<?> caller) {
            rootExceptions.incrementAndGet();
            return true;
        }

        final class FailingLeaf extends CountedCompleter<Void> {
            FailingLeaf(CountedCompleter<?> parent) {
                super(parent);
            }

            @Override public void compute() {
                throw new IllegalStateException("leaf-failed");
            }

            @Override public boolean onExceptionalCompletion(
                    Throwable ex, CountedCompleter<?> caller) {
                leafExceptions.incrementAndGet();
                return true;
            }
        }
    }

    public static void main(String[] args) {
        ForkJoinPool pool = new ForkJoinPool(2);
        Root root = new Root();
        boolean caughtRootFailure = false;

        try {
            try {
                pool.invoke(root);
                throw new AssertionError("root must fail");
            } catch (IllegalStateException ex) {
                caughtRootFailure = true;
            }

            check(caughtRootFailure, "failure observed");
            check(root.isCompletedAbnormally(),
                  "root exceptional");
            check(root.getException() != null,
                  "root exception stored");
            check(root.rootExceptions.get() == 1,
                  "root notification");
            check(root.leafExceptions.get() == 1,
                  "leaf notification");
            check(root.rootSuccessCallbacks.get() == 0,
                  "no normal completion");

            System.out.println("caughtRootFailure="
                + caughtRootFailure);
            System.out.println("rootExceptional="
                + root.isCompletedAbnormally());
            System.out.println("leafExceptionCallbacks="
                + root.leafExceptions.get());
            System.out.println("rootExceptionCallbacks="
                + root.rootExceptions.get());
            System.out.println("normalCompletionCallbacks="
                + root.rootSuccessCallbacks.get());
            System.out.println("PASS");
        } finally {
            pool.shutdown();
        }
    }
}
```

```bash
javac -encoding UTF-8 ExceptionalPropagationDemo.java
java ExceptionalPropagationDemo
```

**Stdout:**

```text
caughtRootFailure=true
rootExceptional=true
leafExceptionCallbacks=1
rootExceptionCallbacks=1
normalCompletionCallbacks=0
PASS
```

**Analysis:** root registered one child obligation and emitted a self-signal. Leaf never called `tryComplete` because `compute` threw an exception; instead, exceptional completion propagated from leaf to root through callbacks returning `true`. Root terminated abnormally without invoking normal `onCompletion`. Observed via `pool.invoke`, code catches the failure, and checks confirm root completed exceptionally.

Remember that **error propagation is not equivalent to a normal pending signal**. If customizing exceptional callbacks to stop an error, you must actively define how the root completes, retries, or cancels; never simply change `return true` to `return false`.

## 18. Liveness Bugs Caused by Incorrect Pending Counts

### 18.1 Forgetting `tryComplete`: Root Can Wait Forever

```java
// Intentionally broken pseudocode: do not run as it may hang.
class Broken extends CountedCompleter<Void> {
    @Override public void compute() {
        doWork();
        // missing tryComplete();
    }
}
```

If the root receives no other completion signal, `invoke()` may wait forever. Returning from `compute()` does not rescue this protocol.

### 18.2 Pending Too Large: Missing Signals

If root `pending=3` yet only 3 `tryComplete` calls reach the root, the count drops `3→2→1→0` and the root **remains not done**. One more call is needed while pending is already 0, or the initial count must be fixed to match actual signals.

### 18.3 Pending Too Small: Premature Completion

If root `pending=1` while there are actually 4 child signals and a self-signal, the root may be marked done before all children finish. The caller reads incomplete results while trailing tasks continue running and mutating state unexpectedly.

### 18.4 Forking Before Registering Pending

If a child runs extremely fast, it can signal the parent before the parent increments the count, causing completion/propagation on stale state. Always register pending **before** forking in patterns using `addToPendingCount`.

### 18.5 Extra or Duplicate Signals

If a child calls `tryComplete` twice, it can emit multiple signals to the completer or trigger invalid states. Every completion obligation needs a **fire-once** protocol; avoid calling `tryComplete` unconditionally in both `catch` and `finally` if the exceptional path already has separate handling.

### 18.6 Arbitrary Count Updates Inside Callbacks

If a task's `onCompletion` alters its own or its parent's pending count without a proven protocol, hard-to-trace races can occur. Prefer explicit count setup when registering children; callbacks should mainly combine results or confirm a phase finished.

### 18.7 Calling `join` Where Unneeded

If a `CountedCompleter` parent calls `join()` on children not marked done under their protocol, indefinite hangs or lost parallelism can occur. `CountedCompleter` is built so the root completes via propagation without forcing joins on every leaf. If the algorithm truly needs to join children for results, `RecursiveTask` may be clearer.

## 19. Does Root Completion Mean All Children Stopped?

**Only if your pending/signaling protocol guarantees it.** A root marked done by `tryComplete` under a proper wait-all protocol can represent completion of all work. By contrast, a root finished early by `complete(null)` or `quietlyCompleteRoot()` cannot guarantee remaining subtasks have stopped.

This impacts:

- Writing outputs to arrays/collections after `invoke()`.
- Closing files/sockets after the root is marked done.
- Executor shutdown and task lifecycles.
- Publishing result values, emitting events, and side effects.
- Retrying failed tasks or cancelling running branches.

If a problem has an **early exit**, such as finding one matching element, an `AtomicReference` can hold the answer, mark the root done upon discovery, and have remaining branches **check a stop flag** before continuing; that is a separate protocol. `quietlyCompleteRoot` does not cancel or interrupt workers by itself.

## 20. Boundary Between `CountedCompleter` and `synchronized`/Barriers

`CountedCompleter` is not a mutex or transaction engine. Pending count indicates when completion obligations are met **per protocol**; it does not stop two leaves from concurrently mutating an unguarded mutable variable.

To update results safely:

- If leaves write to **disjoint array slices**, each leaf handles its own region; the caller reads after root completes per protocol.
- If all leaves increment an accumulator, use `AtomicInteger`, `LongAdder`, or safe reduction techniques.
- If `onCompletion` combines child results, ensure children publish them via completion links and stop mutating afterward.
- If multiple database writes occur, knowing all tasks finished **does not** mean steps committed atomically or rolled back like a transaction.

Do not equate pending count with `CountDownLatch`: a latch is a wait-counting primitive, whereas `CountedCompleter` integrates **completer traversal, task graphs in `ForkJoinPool`, `onCompletion`, and exceptional propagation**. They address different goals.

## 21. Rules When Running Inside `ForkJoinPool`

1. **Do not create overly tiny tasks.** Fork/join has overhead; set a threshold giving leaves meaningful work.
2. **Register signal counts before forking.** Early-completion races can be very hard to reproduce even under stress tests.
3. **Avoid long blocking inside `compute`** unless truly necessary. `ForkJoinPool` is tuned for small tasks supporting work-stealing; waiting I/O lowers parallelism.
4. **Do not use pending count to measure thread counts.** Worker pools and completion protocols are two separate layers.
5. **Handle exceptions explicitly.** `onExceptionalCompletion` callbacks can propagate to the root, bypassing normal `onCompletion`.
6. **Avoid unsynchronized shared state.** The completion protocol does not make plain increments atomic.
7. **Have a lifecycle strategy for private pools.** Use `pool.shutdown()` in `finally` when creating a dedicated pool and finishing work.
8. **Never assume callback/leaf order.** If ordered output is required, sort or store results by dedicated indices.
9. **Test on modern JDKs with `--release 8` too.** This catches accidental use of Java 9+ APIs.
10. **Design sensible observability.** Track root done/exception status, actual processed leaf counts, and results/invariants; pending count alone is not a reliable progress metric.

### Should You Use the Common Pool or a Private Pool?

`ForkJoinTask.fork()` inside a worker running in a given pool typically submits tasks to that pool's queues. When the entry point is called via `ForkJoinPool.invoke(root)` on a dedicated pool, child tasks generally run in that same pool. This helps control parallelism and cleanup.

In large systems, using the common pool can cause contention with other work. Choose a private pool when workload isolation and shutdown policies are needed, or an appropriate executor for I/O work. Never create a new pool per data element.

## 22. Decision Table for Completion Methods

| Scenario | Typical API | Why |
| --- | --- | --- |
| Branch finished, notify waiting parent | `tryComplete()` | Runs callbacks/propagation once enough signals arrive |
| Branch finished, no per-level `onCompletion` needed | `propagateCompletion()` | Propagates count while skipping callbacks |
| Forking an additional branch | `addToPendingCount(1)` **before fork** | Registers new obligation |
| Setting count before parallel execution starts | `setPendingCount(count)` | Initializes protocol |
| Multiple parties adjusting count concurrently | `addToPendingCount`/CAS | Atomic adjustments |
| Inspecting current count value | `getPendingCount()` | Diagnostics/control, not a done flag |
| Early root result permitted by policy | `quietlyCompleteRoot()` | Marks root done without waiting for all |
| Force-completing a task with a raw result | `complete(value)` | Bypasses own pending; mind side effects |
| Customizing upward completer traversal | `firstComplete()/nextComplete()` | Manual completion traversal |
| Combining child results after enough signals | Override `onCompletion(caller)` | Normal completion aggregation |
| A child throws an exception | Override `onExceptionalCompletion` if needed | Records/controls exceptional propagation |
| Waiting for all children in a simple model | Consider `RecursiveTask`/`invokeAll` | Often much more intuitive |
| Atomicity across multiple services/DB records | Transactional datastore | `CountedCompleter` has no ACID |

## 23. Test Matrix to Catch Count Bugs

| Case | Expectation |
| --- | --- |
| Default pending | 0 |
| `setPendingCount(2)` then 1 `tryComplete` | `pending=1`; not yet done |
| Second `tryComplete` call | `pending=0`; still not done |
| Third `tryComplete` call | `onCompletion`; root done |
| `setPendingCount(0)` alone | Does not mark done |
| `addToPendingCount(1)` | Increments count only; does not fork a task |
| `compareAndSetPendingCount` matching expected | Atomically updates count |
| `decrementPendingCountUnlessZero` when `count=5` | Returns `5`, then `count=4` |
| Root forks 2 children + self-signal; `pending=2` | Root done after all 3 obligations |
| Fork right, process left; pending increment before fork | Correct sum, proper root completion |
| Replace `tryComplete` with `propagateCompletion` | Skips `onCompletion` |
| `complete(null)` with `pending=3` | Task done, pending still `3` |
| `quietlyCompleteRoot` with `pending=5` | Root done early, pending still `5` |
| `firstComplete/nextComplete` with two leaves | Custom traversal to root |
| Child `compute` throws `IllegalStateException` | Exceptional propagation to root |
| Override `onExceptionalCompletion` returning `false` | Must handle recovery protocol, avoiding root hang |
| Missing `tryComplete` on a leaf | May wait indefinitely |
| Forking child before registering pending | Premature-completion race |
| Duplicate completion signal from child | May complete prematurely/erroneously |
| Callback meant for normal completion only | Skipped on normal failure paths |
| Multiple leaves adding to plain `int` | Lost updates may occur |
| Using `AtomicInteger` for accumulator | Avoids races on additive increments |
| Root done after wait-all | Results stable per protocol |
| Root done via early exit | Remaining leaves may still be running |
| Using `ForkJoinPool.invoke(root)` | Caller waits for root completion/exception |
| Many very small tasks | Benchmark overhead and work-stealing |
| Modern JDK with `--release 8` | Catches accidental non-Java-8 APIs |

To prevent hanging tests, unit tests should use small, deterministic inputs and harness-level timeouts. When intentionally demonstrating missing-signal cases, **never call `invoke()` without a bound** in a demo program. Instead, perform non-blocking assertions on count/done state like `CompletionModesDemo`, or use test-framework timeouts.

## 24. Common Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Thinking returning from `compute()` marks done | Root may hang | Call `tryComplete` per protocol |
| Treating pending as running thread count | Misleading monitoring | Count completion obligations |
| Thinking `fork` auto-increments pending | Missing child registration | Register before fork |
| Setting `pending=N` with only `N` signals | Count hits 0 without marking done | Add self-signal or adjust count |
| Setting pending too small | Premature completion | Count all obligations accurately |
| Calling `tryComplete` twice from one leaf | Extra signal | One signal per obligation rule |
| Decrementing via `setPendingCount` instead of `tryComplete` | Completion does not propagate | Use proper completion API |
| Blindly replacing `tryComplete` with `propagateCompletion` | Loses `onCompletion` | Only when callbacks are unneeded |
| Using `complete(null)` to mask miscounting | Unfinished root/children report done | Fix the protocol |
| Using `quietlyCompleteRoot` as cancel-all | Other branches keep running | Build an explicit cancellation protocol |
| Calling `join` on every leaf in a `CountedCompleter` graph | Possible hangs / lost parallelism | Wait on root via propagation |
| Relying on `onCompletion` to clean resources on failure | Exceptional path differs | Clean up in `finally` |
| Blocking exception propagation without completing parent | Root may wait forever | Define clear recovery protocol |
| Leaving shared accumulator unsynchronized | Lost updates | Atomic/reduction |
| Updating parent count after `fork` | Race with fast child | Increment before fork |
| Using `getPendingCount==0` instead of `isDone` | Wrong completion state | Use `isDone`/`invoke`/`join` on root |
| Using pending count as an exact progress bar | Pending holds no task identity | Track progress separately |
| Printing leaf order as a fixed output | Scheduler varies | Deterministic output by index |
| Spawning too many tiny tasks | High overhead | Choose proper threshold |
| Leaving a dedicated pool un-shutdown | Resource leak | `finally` shutdown |
| Assuming `CountedCompleter` guarantees DB transactions | No rollback/durability | Datastore transactions |

## 25. Practice Exercises and Answers

### Exercise 1 — Three Signals

**Problem:** A root `CountedCompleter` has `pending=2`. Three `tryComplete()` calls reach the root, with no callbacks altering the count. After the second call, is the root done?

**Answer:** No. Call 1 decrements `2→1`, call 2 decrements `1→0`, and call 3 sees count `0`, runs `onCompletion`, and marks the root done.

### Exercise 2 — Two-Way Split

**Problem:** Root forks two children and handles part itself. Each side emits one signal. What should root's pending be in the self-signal pattern?

**Answer:** 2. There are 3 signals (2 children + root self), so `pending=2` lets the first two decrement and the last complete.

### Exercise 3 — No Self-Signal

**Problem:** Root receives exactly 2 signals from two children and emits no self-signal. Under the simple model, what should pending be so the second child triggers completion?

**Answer:** 1. The first signal takes `1→0`, and the second sees `0` to complete. Ensure no extra signals intrude and root relationships are configured properly.

### Exercise 4 — Forking First

**Problem:** Parent forks a child before calling `addToPendingCount(1)`. What is the risk?

**Answer:** The child may complete extremely fast before the parent registers the obligation, processing its signal against the stale count and completing the root early.

### Exercise 5 — Returning from `compute`

**Problem:** A `CountedCompleter` forks nothing; `compute` updates a field and returns without calling `tryComplete`. Will `root.invoke` definitely finish?

**Answer:** No. `CountedCompleter` needs its completion protocol; `tryComplete` is usually required to mark normal completion.

### Exercise 6 — `propagateCompletion`

**Problem:** All `tryComplete` calls are replaced with `propagateCompletion` in a tree needing combination inside `onCompletion`. What breaks?

**Answer:** `propagateCompletion` skips `onCompletion`, so the combining logic is bypassed. Use it only when callbacks are unnecessary.

### Exercise 7 — `complete(null)`

**Problem:** A task with `pending=4` calls `complete(null)`. Does that prove four children finished?

**Answer:** No. `complete` ignores the task's own pending count and marks it completed; children may still be running.

### Exercise 8 — `quietlyCompleteRoot`

**Problem:** One branch finds an early answer and calls `quietlyCompleteRoot`. Are other branches automatically cancelled?

**Answer:** No. They may keep running; a separate stop flag/cancellation policy is needed to curb excess work.

### Exercise 9 — CAS on Pending

**Problem:** Task `pending=2`; `compareAndSetPendingCount(2,4)` returns `true`, followed by `addToPendingCount(1)` and `decrementPendingCountUnlessZero()`. What are the return value of the decrement and the resulting count?

**Answer:** Decrement returns **`5`** (previous count); the new count is **`4`**. No completion signal was emitted because only count APIs were called.

### Exercise 10 — Custom Traversal

**Problem:** Should `onCompletion` be expected to run automatically on each node in a `firstComplete()/nextComplete()` loop?

**Answer:** No. That is a custom traversal mechanism; the application processes each returned node itself. `onCompletion` callbacks do not run automatically as in `tryComplete`.

### Exercise 11 — Child Exception

**Problem:** A child's `compute` throws `IllegalStateException`. Will the root's `onCompletion` definitely run?

**Answer:** No. Failures take the exceptional completion path and may reach `onExceptionalCompletion` on completers. Distinguish normal from exceptional callbacks.

### Exercise 12 — Stopping Error Propagation

**Problem:** An override of `onExceptionalCompletion` returns `false` so errors do not reach the root. What else must be done?

**Answer:** Design how the root continues or completes per protocol; never merely swallow the error and leave the count waiting for a signal that never comes.

### Exercise 13 — `Void` Result

**Problem:** A `CountedCompleter<Void>` sums into an `AtomicInteger`. Does `root.invoke()` directly return the sum?

**Answer:** No; `Void` returns `null`. Read the accumulator after the root completes per protocol, or design a `CountedCompleter<T>` with `getRawResult`.

### Exercise 14 — When Not to Use `CountedCompleter`

**Problem:** An application has a simple binary split where each branch returns an `int` and the parent joins two results. Must you choose `CountedCompleter`?

**Answer:** No. `RecursiveTask<Integer>` is usually much clearer. Choose `CountedCompleter` when custom completion traversal or protocols are genuinely needed.

## 26. Self-Check Questions

**1. Which class does `CountedCompleter` extend?**  
`ForkJoinTask<T>`.

**2. What is the default pending count?**  
0 unless initialized otherwise.

**3. Does forking a child automatically increment the completer's count?**  
No.

**4. What does a `tryComplete` call seeing `count=3` do?**  
Decrements to 2 and stops at that task.

**5. What does `tryComplete` seeing `count=0` do?**  
Calls `onCompletion` and proceeds to its completer or marks the root completed.

**6. Does `setPendingCount(0)` automatically mark the task done?**  
No.

**7. How does `propagateCompletion` differ from `tryComplete`?**  
It skips `onCompletion` along the propagation path.

**8. Does `complete(null)` wait for `pending count=0`?**  
No; it bypasses the task's own pending count.

**9. Does `quietlyCompleteRoot` cancel children?**  
No.

**10. What is the `caller` argument to `onCompletion` for?**  
Identifying the task triggering the callback, which may be `this` or a subtask.

**11. Does `decrementPendingCountUnlessZero` return the old or new count?**  
The old count.

**12. What are `firstComplete`/`nextComplete` used for?**  
Custom completion traversal.

**13. When a child fails, which callback is involved?**  
`onExceptionalCompletion`.

**14. Does `onExceptionalCompletion` propagate errors to the completer by default?**  
Yes, via returning `true`, if the parent is not already completed.

**15. What does `getRawResult` on `CountedCompleter<Void>` return by default?**  
`null`.

**16. Can pending count be used to measure worker counts?**  
No.

**17. Should pending be registered before or after forking?**  
Before forking.

**18. When does root completion genuinely prove all children finished?**  
When a wait-all protocol is properly designed and followed; not merely because a force-complete method was called.

## Official Java Documentation

- [Java SE 8 — `CountedCompleter`](https://docs.oracle.com/javase/8/docs/api/java/util/concurrent/CountedCompleter.html) — pending count, `tryComplete`, `propagateCompletion`, `complete`, `firstComplete`/`nextComplete`, `onCompletion`, `onExceptionalCompletion`.
- [Java SE 26 — `CountedCompleter`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/concurrent/CountedCompleter.html) — confirms these APIs remain current in modern Java.
- [Java SE 8 — `ForkJoinTask`](https://docs.oracle.com/javase/8/docs/api/java/util/concurrent/ForkJoinTask.html) — completion status, `fork`, `invoke`, `join`, exceptions.
- [Java SE 8 — `ForkJoinPool`](https://docs.oracle.com/javase/8/docs/api/java/util/concurrent/ForkJoinPool.html) — work-stealing scheduling and executor management.
- [Java SE 8 — `RecursiveTask`](https://docs.oracle.com/javase/8/docs/api/java/util/concurrent/RecursiveTask.html) — alternative when joining for return values is preferred.
- [Java SE 8 — `AtomicInteger`](https://docs.oracle.com/javase/8/docs/api/java/util/concurrent/atomic/AtomicInteger.html) — safe shared accumulator.
- [Java SE 8 — `CountDownLatch`](https://docs.oracle.com/javase/8/docs/api/java/util/concurrent/CountDownLatch.html) — helper for deterministic concurrency tests.
- [Java SE 8 — `CompletionStage`](https://docs.oracle.com/javase/8/docs/api/java/util/concurrent/CompletionStage.html) — contrasting completion model for async pipelines.

**Remember:** pending count is the **number of protocol completion obligations**, not a pool-tracked task counter. When `tryComplete()` sees a positive count, it decrements by one; only when a signal arrives with count already 0 does it invoke `onCompletion` and propagate to the completer. Always register pending **before forking**, signal accurately once work genuinely finishes, and never treat returning from `compute` as done. `propagateCompletion` skips callbacks; `complete` and `quietlyCompleteRoot` can finish early without awaiting all children; `onExceptionalCompletion` governs the error path. Choose `CountedCompleter` when this task-graph completion protocol is needed, and test correct results, root status, callback counts, and both missing-signal and extra-signal branches.