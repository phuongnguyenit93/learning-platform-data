# Avoiding Shared Data and Cyclic Dependencies in Java Fork/Join

## 1. Two Major Risks of Parallel Divide-and-Conquer Algorithms

When using `ForkJoinPool`, `RecursiveTask<V>`, `RecursiveAction`, and `ForkJoinTask.fork()/join()`, developers often focus on splitting tasks to run across multiple CPU cores. Yet a parallel program must be **correct** first before optimizing for speed. Two major categories of mistakes in this area are:

1. **Uncontrolled shared mutable data:** multiple tasks read/write shared variables, arrays, `ArrayList`, `HashMap`, or session state without clear ownership and synchronization rules. Consequences include *data races*, lost updates, non-deterministic results, observing intermediate states, or errors from concurrent structural modification.
2. **Result-waiting relationships forming a cycle:** task A `join()`s B, B `join()`s C, and C in turn needs A to complete. This is not a dependency tree that can finish from leaves up to the root. According to **Java SE 21 Javadoc for `ForkJoinTask`, `join` is only suitable when the dependency graph is a DAG (directed acyclic graph)**; cyclic dependencies can lead to a form of deadlock.

The two bugs can occur independently. A race-free program can still deadlock from circular waits; a fork/join tree with valid wait ordering can still produce wrong results if leaves all update a global variable.

**Main topic:** "Avoiding Shared Data and Cyclic Dependencies", under the "Fork/Join" group.

**Special Note:** Use only knowledge **that still applies on modern JDKs**; do not recommend outdated or legacy guidance as best practice. `ForkJoinTask`, `ForkJoinPool`, `RecursiveTask`, and `RecursiveAction` are standard APIs since Java 7 and remain current in Java 17/21. Practical code uses Java 21 to take advantage of `record`, `Map.of`, and `List.of`; do not claim those syntax features existed in Java 7.

After this lesson, you will know how to:

- Understand why `private final int[] numbers` only guarantees **the field reference cannot be reassigned**, not that array elements are immutable.
- Design a `RecursiveTask` that **returns a local result** and combines only via `join`, without a shared `static` accumulator.
- Design a `RecursiveAction` writing **to non-overlapping index regions** of a destination array, preventing multiple tasks from writing the same element.
- Ensure input data is a snapshot or is not concurrently mutated over the computation's lifetime.
- Understand A→B→C dependencies and detect cycles via DFS before creating tasks that wait on one another.
- Use directed `fork`, `compute`, `join`, and `invokeAll` with proper base cases; avoid self-join, child-join-parent, and lock-order cycles.
- Distinguish `join` from `get(timeout)`, cancellation, and failure propagation; timeouts do not fix dependency graphs.
- Use Fork/Join for CPU-bound work; avoid inadvertently starving the worker pool with blocking I/O or circular lock synchronization.
- Run a working Java 21 demo that **never actually induces a deadlock** just to demonstrate the bug.

## 2. Illustrating a Data Race: Two Workers Updating One Variable

Suppose each child task must count valid elements and write into a `static long total` variable:

~~~java
static long total;

// Multiple subtasks concurrently execute:
total += countOfThisChunk;
~~~

This is an **anti-pattern**, not application code you should use. `total += x` consists of multiple logical steps: reading old total, computing new sum, writing new total. Two workers can read the same old value and overwrite each other:

~~~text
Initially total = 0

Worker A                      Worker B
reads total -> 0              reads total -> 0
computes 0 + 5 = 5            computes 0 + 7 = 7
writes total = 5              writes total = 7

Final result: 7 or 5, instead of 12
~~~

Actual execution schedules may differ from the diagram; it merely illustrates a **lost update**. Marking the field `volatile` **does not make `+=` atomic**. `volatile` provides visibility/ordering properties, not atomicity for read-modify-write operations.

Using `AtomicLong.addAndGet` or `LongAdder.add` can fix lost updates in some scenarios, yet having every element update a shared counter concurrently can still cause contention and make algorithms harder to compose and test. For Fork/Join problems with a clear combine operation, it is usually better for **each task to return its own subtotal and let the parent merge**.

### 2.1. Shared Data Is Not Always Dangerous

Distinguish clearly:

- Multiple tasks **only reading** an unchanged snapshot throughout computation: generally safe if the object was properly published/initialized.
- Each task **writing its own region** of an output array, with no overlap, and caller reading only after root completes: can be safe.
- Multiple tasks **writing the same index** or mutating an unthread-safe collection structure: dangerous without clear synchronization.
- An external thread **mutating the snapshot** while leaves read: input becomes inconsistent, even if task fields are `final`.

Therefore, "avoid shared data" means **avoid sharing mutable state without discipline**, not "forbid tasks from referencing the same array."

## 3. Safe Pattern One: Each Task Returns Its Own Result

For summation:

~~~text
             Sum[0,8) -> Summary(sum=36,count=8)
                    /                    \
           Sum[0,4) -> 10             Sum[4,8) -> 26
             /        \                 /        \
           [0,2)    [2,4)            [4,6)     [6,8)
             3         7                11        15
~~~

At each leaf, `subtotal` is a **local** variable of the `compute()` invocation, not a shared `static` field. The parent creates two children with non-overlapping intervals:

~~~java
int middle = from + (to - from) / 2;
SumTask left = new SumTask(snapshot, from, middle);
SumTask right = new SumTask(snapshot, middle, to);

left.fork();
Summary rightResult = right.compute();
Summary leftResult = left.join();
return leftResult.merge(rightResult);
~~~

This is an **illustrative excerpt** of the class in the complete program in section 8. Key points:

1. `left.fork()` schedules the left child **without waiting** for its result.
2. The current thread computes the right child via `right.compute()`, making useful progress.
3. Then `left.join()` receives the left result when needed.
4. `Summary.merge(...)` combines both results using a meaningful operation.
5. The root task returns a new `Summary`; no global `total` variable has to be updated across workers.

This forms a *reduction tree*: the relationship is **parent waits on children**, with no child waiting on its parent. It forms an **acyclic DAG** provided each split strictly shrinks the range and each new task is a dedicated child.

### 3.1. Immutable Results

In Java 21, a record can be used:

~~~java
record Summary(long sum, long count) {
    Summary merge(Summary other) {
        return new Summary(Math.addExact(sum, other.sum),
                Math.addExact(count, other.count));
    }
}
~~~

This is the class used in the complete program. Its record fields are final and only hold two primitives, so `Summary` is an **immutable value object**; it exposes no internal mutable list or array. If a record holds a `List` or `int[]`, the record **does not automatically make the nested structure immutable**: defensive copying or immutable containers are needed when the contract requires it.

Joined results are read with proper task completion coordination, rather than another thread polling a mutable accumulator mid-flight. For very large numbers, choose `Math.addExact` to detect overflow; if unbounded range is needed, consider `BigInteger` or define a separate numeric policy.

### 3.2. Input Data Must Be Stable

In the example, `int[] snapshot = input.clone()` creates a copy before submitting tasks. After submitting the root task, `snapshot` is not modified until computation finishes. This matters because:

~~~java
private final int[] snapshot;
~~~

`final` only states that the task's `snapshot` reference cannot be reassigned. It **does not prevent** another thread from executing `snapshot[0] = 999` while leaves are reading, causing non-deterministic sums.

In real applications, pick one approach: immutable data; a defensive snapshot before submission; exclusive ownership/handoff; or appropriate synchronization/snapshot transactions. Do not mechanically clone huge datasets if memory cost is prohibitive — design proper ownership or immutable representations instead.

## 4. Safe Pattern Two: Writing Results to Non-Intersecting Regions

You do not always need to return an object per child. To double array elements, you can use `RecursiveAction`. However, each action must **own a disjoint output slice**.

~~~text
Read-only snapshot source:
 [1,2,3,4,5,6,7,8]

Separate destination array:
 [0,0,0,0,0,0,0,0]

Action[0,8)
   /                                 \
Action[0,4)                       Action[4,8)
 /       \                          /       \
[0,2)    [2,4)                  [4,6)     [6,8)
  |         |                       |         |
write 0,1 write 2,3              write 4,5 write 6,7

After root Action completes:
 [2,4,6,8,10,12,14,16]
~~~

Two actions hold **the same reference to the destination array**, yet never write the same index; no element experiences a lost update. This is **partitioned ownership**.

Example `compute()` body:

~~~java
@Override
protected void compute() {
    if (to - from <= THRESHOLD) {
        for (int i = from; i < to; i++) {
            destination[i] = Math.multiplyExact(source[i], 2);
        }
        return;
    }
    int middle = from + (to - from) / 2;
    invokeAll(new DoubleAction(source, destination, from, middle),
            new DoubleAction(source, destination, middle, to));
}
~~~

This is an **illustrative excerpt** from the complete class. The parent splits `[from,to)` into two **half-open** ranges:

- `[from,middle)` covers `from` through `middle-1`.
- `[middle,to)` covers `middle` through `to-1`.
- The two ranges do not intersect and their union equals the original interval.
- `invokeAll` coordinates so the parent completes only after children complete normally.
- `source` is read-only, while `destination` only receives writes at disjoint indices.
- Only after `pool.invoke(new DoubleAction(...))` returns normally does the caller consume the output.

### 4.1. Anti-Pattern: Overlapping Ranges

~~~java
invokeAll(
    new DoubleAction(source, destination, 0, 6),
    new DoubleAction(source, destination, 4, 8)
);
~~~

This is an **anti-pattern**: indices 4 and 5 belong to both child tasks. Even if both happen to write the "same" value in one scenario, it remains conflicting writes/a race you must never rely on. If the formula were `destination[i] += ...`, the result would clearly be corrupted.

To prevent bugs, use a single `mid` with half-open bounds, validating `0 <= from <= to <= length` at the public entry point. For 2D problems, ensure each task owns a non-overlapping rectangle/tile.

### 4.2. Separating source and destination to Limit Side Effects

The example uses `input.clone()` and creates `new int[snapshot.length]` for output. An action failing due to overflow may have written **part of the output**, yet it **leaves input untouched**. Publish the output to the rest of the system **only after root completes normally**. This is simple staging, without turning `RecursiveAction` into an automatic database transaction.

If mutating in place to save memory is necessary, do so only with no concurrent readers/writers and accept failure semantics; if all-or-nothing is required, implement explicit rollback/staging.

## 5. What Is a Cyclic Dependency in Fork/Join?

A task should normally only join **child tasks it created/scheduled**. If a task waits for another task that directly or indirectly waits back on it, waiting forms a loop:

~~~text
A  --join/wait-->  B
B  --join/wait-->  C
C  --join/wait-->  A

No task can complete to break the wait cycle.
~~~

That is a **cyclic dependency**. Per Java SE 21 `ForkJoinTask` Javadoc, `join()` and its variants are only appropriate when completion dependencies are **acyclic**, meaning the computation forms a **DAG**. Creating a wait cycle **can deadlock**: tasks wait on one another forever with no result despite the pool's work-stealing.

Two common forms:

- **Self-dependency:** A waits for A itself to finish; no independent computation can complete A.
- **Mutual/transitive dependency:** A waits for B, B waits for A; or A→B→C→A.

Note that not every task graph with bidirectional *data* edges deadlocks; the hazard is a **completion-wait dependency**. If two tasks only read available snapshots without cyclic waiting, that can be valid. Conversely, a true `join()` cycle among uncompleted tasks is wrong.

### 5.1. Conceptual Anti-Pattern — Do Not Run

~~~text
Task A.compute():
    fork B
    wait until B completes (B.join())

Task B.compute():
    wait until A completes (A.join())

A cannot finish because it is waiting for B.
B cannot finish because it is waiting for A.
~~~

This is **pseudocode solely for analysis**, intentionally **not** providing a Java program that hangs at runtime. Our test will **detect** cycles on a graph descriptor before submitting tasks, rather than triggering an actual deadlock.

### 5.2. Why Doesn't Adding More Workers Fix It?

Work-stealing lets an idle worker execute ready tasks, yet it cannot make A finish when A can only finish after B and B can only finish after A. Adding threads does not turn a cyclic dependency graph into a DAG.

`ForkJoinPool` has mechanisms to assist worker progress for certain forms of join/blocking, yet **it has no contract to analyze and break arbitrary `join` cycles created by an application**. Do not expect the pool to fix dependency design bugs.

### 5.3. Correct: Parent Waits on Child, Child Never Waits on Parent

~~~text
             ROOT
            /    \
         LEFT    RIGHT
        /   \    /   \
      L1    L2  R1   R2

ROOT depends on LEFT and RIGHT
LEFT depends on L1 and L2
RIGHT depends on R1 and R2

L1, L2, R1, R2 are base cases: they do not wait on ROOT.
~~~

A tree is a special DAG. In a general DAG, a child can be **logically shared** by two parents, yet requires clear ownership/execution/completion rather than forking the same `ForkJoinTask` instance multiple times while pending. Use immutable results and a purpose-built graph scheduler instead of misusing `fork()` on the same object.

### 5.4. "Creating Later and Joining First" Is Also Dangerous

Never call `join()` on a task that has never been forked/submitted/invoked with no thread set to run it, expecting `join` to make everything execute. `join()` is a **task-waiting mechanism**, not an API to register a root computation with a custom pool. From outside a pool, launch the root with `pool.invoke(root)` or `pool.submit(root)`.

In recursion, the common pattern is:

~~~java
left.fork();
Result rightResult = right.compute();
Result leftResult = left.join();
return combine(leftResult, rightResult);
~~~

This is **Java pseudocode** with application-defined `Result` and `combine`, not a standalone snippet. The wait relationship is explicitly parent waiting on left, creating no backward edge from left to parent.

## 6. Validating a DAG Before Scheduling Mutually Dependent Tasks

If business data describes a task graph where each node lists prerequisite tasks that must finish first, **check for cycles first** before creating corresponding joins.

Valid graph example:

~~~text
deploy -> build -> generate
       -> test  -> build

Convention: X -> Y means X requires Y to finish first.
There is no path from generate back to deploy.
~~~

Invalid graph example:

~~~text
A -> B
B -> C
C -> A   (cycle A -> B -> C -> A)
~~~

A DFS algorithm can use two sets:

- `visiting` (*currently on the active call stack*, gray).
- `completed` (*already traversed with no cycles in its subtree*, black).

When DFS visits a task:
1. If already `completed`, skip because it has been verified.
2. If the task does not exist in the graph, report **unknown dependency** rather than silently treating it as an empty task.
3. If the task is already in `visiting`, we have found a **back-edge forming a cycle**.
4. Otherwise, mark `visiting` and traverse each dependency.
5. When done, remove from `visiting` and add to `completed`.

Complexity is **O(V+E)** for V nodes and E dependency edges assuming O(1) average set/map operations. Recursive DFS uses O(V) stack space on deep chains; for huge graphs or untrusted inputs, consider **iterative DFS or topological sort (Kahn's algorithm)** to avoid `StackOverflowError` and cap node/edge counts.

### 6.1. Validation vs. Execution

The `Map<String,List<String>>` graph is merely a **dependency descriptor**. `requireAcyclic` in the upcoming example **does not execute ForkJoinTasks for the graph**. It is a safe *preflight* step. Once the graph is valid, you still need a scheduler tracking dependency counts and only dispatching tasks once prerequisites complete, avoiding submitting unready tasks that block back inside the pool.

For the array-splitting tasks here, the actual task graph is **naturally a tree**; the graph validator sits alongside it to illustrate the anti-cycle rule clearly in one standalone lesson.

### 6.2. Do Not Use Timeout as a Cycle Detector

`task.get(5, TimeUnit.SECONDS)` throws `TimeoutException` if unfinished by the deadline, **yet a valid computational task can also take longer than 5 seconds**. A timeout does not prove a cycle exists, nor does it **cancel/break** cyclic dependencies.

By contrast, detecting a cycle with graph DFS prior to scheduling is a clear structural check, independent of machine speed or thread timing. In dynamic systems, ensure the graph is not mutated concurrently between validation and scheduling, or apply validation/locking whenever an edge is added.

## 7. Design Patterns That Solve Both Risks Together

Combining both sets of principles:

| Problem | Safer Alternative | Why |
| --- | --- | --- |
| Every leaf updates `static long total` | `RecursiveTask<Summary>` returns its own subtotal | No shared accumulator |
| Leaves concurrently call `ArrayList.add` | Return separate lists and merge, or use a concurrent collection per contract | Avoids unsafe structural mutation |
| Actions write arbitrarily to a shared buffer | Split `[from,to)` into exclusive regions | No conflicting writes |
| Input mutated by another thread while workers read | Immutable snapshot / clear handoff | No reading shifting state |
| Task A `join()`s B and B `join()`s A | DAG: parent→children, children never join ancestors | No cycles |
| Root task `join()`s an unsubmitted task | `pool.invoke(root)` / `pool.submit(root)` | Ensures task is scheduled |
| Task holds reference to parent mutable state | Pass input/immutable context and return values | Clear dependencies and fewer races |
| Nested `synchronized` inside `compute` | Compute locally/merge, minimize locks | Reduces deadlocks and contention |
| Tasks perform long blocking network I/O | Separate executor / virtual threads by workload | Prevents exhausting ForkJoin workers |
| Shared `ForkJoinTask` instance forked twice | Dedicated instance per logical subtask, shared immutable result | Avoids invalid reuse of pending task |
| Zero threshold with no base case | Base case stops at small segment | Prevents infinite recursion |
| Child exceptions unhandled | `join/invoke/get` and error policy | Never mask failures |

These practices **do not replace** concurrency testing; they establish *invariants* that are much easier to verify.

## 8. Complete Java 21 Program and Actual Output

The program `SafeForkJoinExample` proves both sides:

**Part 1: avoiding uncontrolled shared mutable state.** `SumTask extends RecursiveTask<Summary>` only reads a snapshot and returns results; `DoubleAction extends RecursiveAction` writes disjoint slices into a separate destination array. There is no `static` sum variable and no two leaves write the same index. The caller reads output only after `pool.invoke(action)` returns normally.

**Part 2: avoiding cyclic joins.** `requireAcyclic` traverses a valid DAG and a cyclic graph. It detects the error **before scheduling tasks described by the graph**, so the test never hangs itself with an actual join cycle.

**Program plan:**

1. Create numbers 1..8; clone as a stable snapshot.
2. Use `ForkJoinPool(4)` to run root `SumTask`; obtain `Summary(sum=36,count=8)`.
3. Create a separate destination array and run `DoubleAction` to produce doubled values.
4. Confirm original input is unchanged.
5. Test empty arrays for both result-bearing task and action.
6. Validate DAG `deploy→build/test`, `test→build`, `build→generate`.
7. Validate graph `A→B→C→A`, catch `IllegalArgumentException`, print `cycle-rejected=true`.
8. `shutdown()` the owned pool and `awaitTermination` with a bound.
9. Do not print thread names or leaf order because work-stealing schedules are unguaranteed by the API.

Create `src/main/java/demo/SafeForkJoinExample.java`:

~~~java
package demo;

import java.util.Arrays;
import java.util.HashSet;
import java.util.List;
import java.util.Map;
import java.util.Set;
import java.util.concurrent.ForkJoinPool;
import java.util.concurrent.RecursiveAction;
import java.util.concurrent.RecursiveTask;
import java.util.concurrent.TimeUnit;

public final class SafeForkJoinExample {
    private static final int THRESHOLD = 2;

    private SafeForkJoinExample() {}

    record Summary(long sum, long count) {
        Summary merge(Summary other) {
            return new Summary(Math.addExact(sum, other.sum),
                    Math.addExact(count, other.count));
        }
    }

    private static final class SumTask extends RecursiveTask<Summary> {
        private static final long serialVersionUID = 1L;
        private final int[] snapshot;
        private final int from;
        private final int to;

        SumTask(int[] snapshot, int from, int to) {
            this.snapshot = snapshot;
            this.from = from;
            this.to = to;
        }

        @Override
        protected Summary compute() {
            if (to - from <= THRESHOLD) {
                long subtotal = 0;
                for (int i = from; i < to; i++) {
                    subtotal = Math.addExact(subtotal, snapshot[i]);
                }
                return new Summary(subtotal, to - from);
            }

            int middle = from + (to - from) / 2;
            SumTask left = new SumTask(snapshot, from, middle);
            SumTask right = new SumTask(snapshot, middle, to);
            left.fork();
            Summary rightSummary = right.compute();
            Summary leftSummary = left.join();
            return leftSummary.merge(rightSummary);
        }
    }

    private static final class DoubleAction extends RecursiveAction {
        private static final long serialVersionUID = 1L;
        private final int[] source;
        private final int[] destination;
        private final int from;
        private final int to;

        DoubleAction(int[] source, int[] destination, int from, int to) {
            this.source = source;
            this.destination = destination;
            this.from = from;
            this.to = to;
        }

        @Override
        protected void compute() {
            if (to - from <= THRESHOLD) {
                for (int i = from; i < to; i++) {
                    destination[i] = Math.multiplyExact(source[i], 2);
                }
                return;
            }

            int middle = from + (to - from) / 2;
            invokeAll(new DoubleAction(source, destination, from, middle),
                    new DoubleAction(source, destination, middle, to));
        }
    }

    static void requireAcyclic(Map<String, List<String>> graph) {
        Set<String> visiting = new HashSet<>();
        Set<String> completed = new HashSet<>();
        for (String task : graph.keySet()) {
            visit(task, graph, visiting, completed);
        }
    }

    private static void visit(String task,
                              Map<String, List<String>> graph,
                              Set<String> visiting,
                              Set<String> completed) {
        if (completed.contains(task)) {
            return;
        }
        if (!graph.containsKey(task)) {
            throw new IllegalArgumentException("Unknown dependency: " + task);
        }
        if (!visiting.add(task)) {
            throw new IllegalArgumentException("Cyclic dependency: " + task);
        }
        for (String dependency : graph.get(task)) {
            visit(dependency, graph, visiting, completed);
        }
        visiting.remove(task);
        completed.add(task);
    }

    public static void main(String[] args) throws InterruptedException {
        int[] input = {1, 2, 3, 4, 5, 6, 7, 8};
        int[] snapshot = input.clone();
        int[] destination = new int[snapshot.length];
        ForkJoinPool pool = new ForkJoinPool(4);
        try {
            Summary summary = pool.invoke(new SumTask(snapshot, 0, snapshot.length));
            System.out.println("snapshot=" + Arrays.toString(snapshot));
            System.out.println("summary=sum=" + summary.sum()
                    + ",count=" + summary.count());

            pool.invoke(new DoubleAction(snapshot, destination, 0, snapshot.length));
            System.out.println("transformed=" + Arrays.toString(destination));
            System.out.println("original-unchanged=" + Arrays.equals(input, snapshot));

            int[] empty = {};
            Summary emptySummary = pool.invoke(new SumTask(empty, 0, empty.length));
            System.out.println("empty-summary=sum=" + emptySummary.sum()
                    + ",count=" + emptySummary.count());
            pool.invoke(new DoubleAction(empty, new int[0], 0, empty.length));
            System.out.println("empty-output=[]");

            Map<String, List<String>> dag = Map.of(
                    "deploy", List.of("build", "test"),
                    "build", List.of("generate"),
                    "test", List.of("build"),
                    "generate", List.of());
            requireAcyclic(dag);
            System.out.println("dag-valid=true");

            Map<String, List<String>> cyclic = Map.of(
                    "A", List.of("B"),
                    "B", List.of("C"),
                    "C", List.of("A"));
            boolean cycleRejected = false;
            try {
                requireAcyclic(cyclic);
            } catch (IllegalArgumentException expected) {
                cycleRejected = true;
            }
            System.out.println("cycle-rejected=" + cycleRejected);
        } finally {
            pool.shutdown();
            if (!pool.awaitTermination(5, TimeUnit.SECONDS)) {
                throw new IllegalStateException("ForkJoinPool did not terminate");
            }
        }
        System.out.println("pool-terminated=" + pool.isTerminated());
    }
}
~~~

Compile and run with **JDK 21** from the directory containing `src`:

~~~sh
javac --release 21 -encoding UTF-8 -Xlint:all -d out src/main/java/demo/SafeForkJoinExample.java
java -cp out demo.SafeForkJoinExample
~~~

**Exact verified stdout with Java 21:**

~~~text
snapshot=[1, 2, 3, 4, 5, 6, 7, 8]
summary=sum=36,count=8
transformed=[2, 4, 6, 8, 10, 12, 14, 16]
original-unchanged=true
empty-summary=sum=0,count=0
empty-output=[]
dag-valid=true
cycle-rejected=true
pool-terminated=true
~~~

### 8.1. What Does Each Output Line Mean?

| Output | Meaning |
| --- | --- |
| `snapshot=[1,...,8]` | Snapshot was untouched by children |
| `summary=sum=36,count=8` | Sum and count merged via `Summary.merge`, with no shared mutable counter |
| `transformed=[2,4,...,16]` | `DoubleAction` wrote into destination across non-overlapping ranges |
| `original-unchanged=true` | Input array elements stayed intact after computation |
| `empty-summary=sum=0,count=0` | Empty slice took the right base case and returned identity values |
| `empty-output=[]` | Action on empty array caused no infinite recursion |
| `dag-valid=true` | DFS found no cycle in the valid task graph |
| `cycle-rejected=true` | DFS found back-edge of A→B→C→A and rejected prior to scheduling |
| `pool-terminated=true` | Custom pool shut down and terminated within test deadline |

The output does not depend on worker execution order, since there is no shared counter and the graph validator runs sequentially prior to graph scheduling. There are no sleeps and no actual cyclic joins created just to hang the program.

### 8.2. Why Is `Summary` Safer Than a Global Accumulator?

- Each leaf constructs a fresh `Summary` object.
- Each parent merges **its two children's private results**.
- There is no `static long total` field updated concurrently by workers.
- `join()` synchronizes child completion before the parent reads that result.
- All read data is an unmodified snapshot throughout computation.
- Correctness does not rely on who runs first or how many work-steals occur.

### 8.3. Why Can `DoubleAction` Still Share One Array?

Both child tasks reference the same `destination`, yet **write ownership is partitioned by index**. Provided every node splits strictly at `[from,middle)` and `[middle,to)`, no two leaves write the same element. Only after `pool.invoke(root)` completes normally does the caller consume the array.

Note: an action may fail after partial writes, so **publish destination only after root succeeds**. Java Fork/Join does not roll back arrays automatically.

### 8.4. Why Does `requireAcyclic` Not Use ForkJoinPool?

Graph validation must occur **before running tasks that could cyclically wait**, so a simple DFS runs on the graph descriptor. It is not a general DAG scheduler. For very large input graphs, recursive DFS risks `StackOverflowError`; real applications can use iterative topological sort, size limits, and block concurrent mutations during validation.

### 8.5. Is `serialVersionUID` Related to This Topic?

`ForkJoinTask` implements `Serializable`, so `javac -Xlint:all` can warn on subclasses missing `serialVersionUID`. The demo subclasses declare `private static final long serialVersionUID = 1L;` for clean compilation. This **does not make a running task suitable for serialization**, nor does it turn Fork/Join into a distributed scheduler.

### 8.6. Why `THRESHOLD=2`?

Threshold 2 merely makes the split tree easy to observe on 8 elements. In real applications, tasks too small cause allocation/scheduling overhead; tasks too large fail to exploit parallelism. Choose thresholds by benchmarking real workloads alongside core counts, GC, and CPU cache. There is no universal optimal threshold.

## 9. Beyond Data Races: Avoiding Deadlocks from synchronized and Blocking

Even when the task dependency graph is a DAG, a program can still deadlock due to **locks or external wait conditions**.

### 9.1. Inverted Lock Acquisition Order

~~~java
// Task A holds lockX and waits for lockY.
// Task B holds lockY and waits for lockX.
~~~

This is **cautionary pseudocode**, not runnable code. If two threads acquire a first lock and each needs the other's lock, they can deadlock even though the tasks' `fork/join` graph has no explicit cycle.

Alternative: avoiding shared mutable state reduces the need for `synchronized`; if multiple locks are mandatory, enforce a **consistent global lock order** across all code, keep critical sections brief, and never call `join()` while holding a lock a child might need.

### 9.2. Waiting on a Child While Holding a Lock the Child Needs

~~~text
Parent holds lock L
  Parent forks child
  Parent joins child while still holding L
Child tries to acquire L to finish
=> May fail to make progress.
~~~

This is an example of **cross-dependency between completion and lock ownership**. There is no good reason to hold a global lock across a child's `join()` when that child itself may need the lock. Prepare local data outside the lock, release the lock, then fork/join, or rewrite the algorithm to return results rather than mutating shared state.

### 9.3. Blocking I/O in ForkJoinPool

Java 21 Javadoc advises that ForkJoinTasks should avoid `synchronized` and blocking operations outside Fork/Join coordination mechanisms. If all workers are tied up by file/network/database I/O, other subtasks can be delayed or even fail to progress under cross-dependencies.

`ForkJoinPool.managedBlock(ForkJoinPool.ManagedBlocker)` can declare certain blocking points so the pool may consider compensating workers. Still, it does not make cyclic task joins valid and is not a universal fix for every I/O task. If workloads mainly wait on network/DB, consider a suitable executor; on Java 21 virtual threads help with many blocking tasks, though they do not replace Fork/Join for pure CPU-bound splitting.

### 9.4. Cyclic Waiting with `CompletableFuture` Is Also Unsafe

Any pattern where promise A's completion depends on B while B's completion depends on A likewise has no true starting point. Switching from `ForkJoinTask.join()` to `CompletableFuture.join()` **does not automatically break dependency cycles**. Dependency direction must be acyclic, or use another coordination model with progressing state transitions.

## 10. Issues Often Mistaken for Cycles

| Symptom | Definitely a Cycle? | How to Distinguish |
| --- | --- | --- |
| Job takes a long time | No | Could be huge tasks, GC, or CPU contention |
| `get(timeout)` expires | No | Timeout does not prove a cyclic dependency |
| One task `join()`s a child for a long time | No | Child could be blocking or short on workers |
| A waits on B, B waits on A | Completion cycle if both unfinished | Draw the task wait-for graph |
| A task waits on itself | Self-cycle if unfinished | Avoid self-join / self-wait |
| Two tasks share a lock | Not necessarily | Depends on lock acquisition/hold order |
| One task appears in two branches | Not necessarily, needs clear ownership | Never re-fork the same pending instance |
| Recursion lacks a base case | Not necessarily a dependency cycle; still infinite | Ensure input range shrinks |
| Workers blocked on I/O | Not necessarily | Inspect thread states and blocking tasks |
| Output changes across runs | Usually suggests race/undefined ownership | Check mutable state, input mutation, ordering |

**Diagnose by actual wait structure**, rather than adding threads or increasing timeouts as a universal "fix."

## 11. ForkJoinTask Contract and Error Handling

### 11.1. `fork()` and `join()`

`fork()` schedules a task without waiting for its result. `join()` awaits completion and retrieves the result. In a tree algorithm, the parent should fork the left child, compute the right child, join left, then combine.

If a child throws an unchecked exception in `compute()`, the parent's `join()`/`invoke()` can propagate that error upward. **Never treat an exception as a valid local result** and keep merging as if nothing happened.

### 11.2. `get(timeout)` and Cancellation

`ForkJoinTask` implements `Future`. `get(timeout, unit)` can throw `TimeoutException`, `InterruptedException`, `ExecutionException`, or `CancellationException` per outcome. A timeout on the caller **does not automatically stop running children**, and cancellation does not mean side effects were rolled back. On error, decide whether to accept partial output or discard everything.

### 11.3. Never Re-Fork a Pending Task

Javadoc states that reusing a task already `fork()`ed without completing/reinitializing is a **usage error**, even if not always caught immediately by the framework. Each logical subtask should have a fresh instance, or a DAG scheduler should deliberately share immutable promise/result objects without calling `fork()` twice on the same `ForkJoinTask`.

### 11.4. `isDone()` Is Not Enough to Confirm Success

`isDone()` can be true when a task succeeded, failed, or was cancelled. Use `join()`/`get()` or `isCompletedNormally()`/`isCompletedAbnormally()` and check causes. Never publish an output array based solely on an `isDone` flag that does not distinguish error paths.

### 11.5. Debugging Cyclic Dependencies

One way to track down issues:

1. List each task ID and the tasks it **must wait on to complete**.
2. Draw directed edges `A -> B` meaning A waits on B.
3. Search for a DFS back-edge or run topological sort to detect cycles.
4. Check non-ForkJoin waits as well: locks, semaphores, external queues, and callbacks.
5. For dynamic graphs, log task/parent/dependency IDs on edge addition and check for cycles before committing edges.
6. Add bounded diagnostic metrics/timeouts for observation, **without** treating timeouts as fixing a cycle.
7. When a cycle is found, fix the dependency design (break the cycle via a state machine/event/message, or decouple data exchange from completion dependencies).

In production, thread dumps, JFR, and JDK tooling show where threads are blocked, yet conclusions still rest on true wait relationships.

## 12. When You Need a Graph More Complex Than a Tree

Fork/Join fits naturally when recursion forms a tree:

~~~text
parent computes:
   child1 = new Task(leftRange)
   child2 = new Task(rightRange)
   child1.fork()
   rightResult = child2.compute()
   leftResult = child1.join()
   return combine(leftResult, rightResult)
~~~

If work has **overlapping** dependencies (one node needs multiple prerequisites and multiple nodes depend on the same result), design a DAG scheduler:

- Validate the DAG before execution, or validate on edge insertion.
- Each node executes only when **all prerequisites** have completed.
- Each logical node has explicit result/status and ownership.
- Execute each logical task only once; consumers share **immutable results** after completion.
- Add backpressure and bounded concurrency.
- When a node fails, update dependents per failure policy (fail-fast, skip, controlled retry).
- Avoid tying up workers waiting indefinitely at every node instead of scheduling ready nodes.

`CompletableFuture` can express many DAG completion workflows; `CountedCompleter` is a Fork/Join API designed for completed actions triggering follow-up actions, avoiding some direct join patterns. Neither is a license to create infinite cycles: you must still prove progress and termination rather than expecting an advanced API to magically fix a broken graph.

### 12.1. Kahn's Topological Sort as an Alternative to DFS

A graph with `task -> prerequisite` edges can be processed by counting dependencies and picking tasks with **zero prerequisites** first. Kahn's algorithm:

1. Determine the count of unsatisfied prerequisites for each task.
2. Enqueue tasks with zero prerequisites.
3. When a task completes, decrement the prerequisite count of its dependents.
4. Dependents reaching zero become eligible to run.
5. If nodes remain yet none are ready, the graph has a cycle or missing dependency.

This is a useful model for a production DAG scheduler. Index reverse edges (prerequisite -> dependents), and never consume raw Map inputs without checking node existence, duplicates, and concurrency. This is a design choice, **not an automatic execution algorithm inside `ForkJoinPool`**.

## 13. Performance: Correctness First, Then Parallelize

Avoiding shared mutable state often reduces **contention** as well. Still, allocating millions of result objects has cost. Balance:

- **Chunk/threshold:** for simple per-element work, use chunks large enough to reduce overhead.
- **Merge cost:** `Summary.merge` is tiny and cheap; returning `Map`s with millions of entries can make merging dominate.
- **Memory:** cloning snapshots and creating destinations raises memory usage; weigh against ownership rules.
- **Cache:** contiguous slice partitioning improves locality and reduces false sharing of nearby writes in some workloads.
- **Parallelism:** `new ForkJoinPool(4)` is a target parallelism, not a promise that all four threads stay busy.
- **Task lifetime:** avoid forking/joining vast numbers of nested tiny tasks when a sequential loop is cheaper.
- **Measurement:** benchmark identical inputs with JIT warm-up, zero hot-loop logging, a sequential baseline, and tools like JMH when needed.
- **Scalability:** if every leaf needs the same global lock, adding workers may yield zero throughput gain.

### 13.1. Task Splitting Threshold and Base Case

In the example, `THRESHOLD=2` tests eight elements. A production algorithm must ensure `to-from` shrinks at every recursive step and the base case handles all small slices, including empty ones. Without a base case, recursion can loop indefinitely / throw `StackOverflowError` even if the task graph looks tree-shaped. That is a **termination bug**, not necessarily a cyclic `join`.

### 13.2. Very Large Data and Overflow

The example uses `Math.addExact` and `Math.multiplyExact` to catch integer overflow explicitly instead of wrapping silently. If one leaf throws `ArithmeticException`, other leaves may have already processed. With output staging, do not publish the array when root fails. If sums can exceed `long`, design with `BigInteger` or appropriate arithmetic.

### 13.3. When Data Splits Unevenly

If elements vary widely in computation cost, splitting intervals by count can cause load imbalance. Consider work estimates or dynamic partitioning; always preserve **output ownership** and **acyclic dependencies**. Never trade that away by letting every task mutate a global mutable object.

## 14. Error Check and Fix Table

| Mistake | What Can Happen | Correct Approach |
| --- | --- | --- |
| `static long sum` updated by all tasks | Lost updates | Return subtotals via `RecursiveTask` |
| Adding `volatile` to `sum` thinking `+=` is atomic | Lost updates still happen | Per-task reduction or proper atomic |
| Multiple tasks calling `ArrayList.add` on one list | Race / structural corruption | Return local lists and merge |
| Multiple tasks writing the same array index | Conflicting writes | Partition disjoint intervals |
| Tasks reading an array mutated externally | Inconsistent results | Snapshot or handoff/lock |
| Assuming `final int[]` is immutable | Elements can still be mutated | Defensive copy and ownership |
| Child joins parent | Wait-cycle | Parent→children only |
| Task A joins B, B joins A | Potential deadlock | Validate DAG and restructure dependencies |
| A task joins itself | Self-wait | No self-join |
| Joining an unsubmitted/unforked task | Can wait forever | Launch root via pool |
| Re-forking the same pending task | Violates usage contract | New task instance / shared immutable result |
| Holding a lock while joining a child needing it | Lock/wait deadlock | Release lock before joining |
| All workers blocked on I/O | Starvation / low throughput | Suitable executor or managed blocking |
| Catching child exception and publishing partial output | Incomplete data | Fail closed, staging, error policy |
| Using `get(timeout)` to "break" a cycle | Cycle still exists | Fix the graph |
| Tasks too small | Scheduling overhead | Tune threshold with benchmarks |
| Missing base case | Infinite recursion | Guarantee shrinking size |
| Treating `isDone()` as success | Task may have failed/cancelled | Check normal completion |
| Stopping the common pool | Affects whole JVM or ineffective | Custom pool with clear ownership |
| Private pool not shut down | Lingering threads and resources | shutdown + awaitTermination |

## 15. Self-Check Questions and Answers

**Q1.** How can multiple `RecursiveTask`s updating a single `static long total` go wrong?  
**Answer:** `+=` is not atomic, so updates can be lost. Avoid shared accumulators; have each task return a subtotal and merge via `join`.

**Q2.** Is adding `volatile` to `total` enough?  
**Answer:** No. Visibility does not make read-modify-write atomic.

**Q3.** Do two tasks merely reading a shared array necessarily race?  
**Answer:** No, if the array was properly published and no thread modifies it while tasks read.

**Q4.** Does `final int[] snapshot` guarantee elements are immutable?  
**Answer:** No. `final` only prevents reassigning the field reference; array elements remain mutable.

**Q5.** Why is the `Summary` record helpful?  
**Answer:** Each task returns an immutable value without writing global state; the parent merges completed results.

**Q6.** Why can `DoubleAction` write to the same `destination` array safely?  
**Answer:** Each leaf writes only a **non-overlapping** index slice, and the caller reads only after root completes normally.

**Q7.** What if two actions both write index 5?  
**Answer:** Conflicting writes occur, causing lost updates, races, or unpredictable effects.

**Q8.** Why is a base case needed?  
**Answer:** To prevent infinite recursion and reduce overhead on sufficiently small segments.

**Q9.** What is wrong with `A.join(B)`, `B.join(C)`, `C.join(A)`?  
**Answer:** Completion dependencies form a cycle, which per `ForkJoinTask` Javadoc can deadlock. (This is wait-for notation, not real Java syntax.)

**Q10.** Does `new ForkJoinPool(32)` cure a cycle?  
**Answer:** No. The problem is a dependency relationship with no release point, not merely a shortage of workers.

**Q11.** Can a DAG share a node between two parents?  
**Answer:** Graph-wise yes, though the scheduler must ensure a logical node runs once or has clear semantics, without re-forking the same pending task instance.

**Q12.** What happens if a task `join()`s an unstarted task?  
**Answer:** It may wait indefinitely without progress. `join` waits; it does not submit a root task to a custom pool.

**Q13.** Does a `get(timeout)` expiration prove the graph has a cycle?  
**Answer:** No. A valid task can be slow; a timeout neither proves nor breaks a cycle.

**Q14.** What signal does DFS use to detect a cycle?  
**Answer:** While traversing from a node, encountering a node **currently in `visiting`/current recursion stack** → back-edge/cycle.

**Q15.** If a graph references a nonexistent dependency, should it be ignored?  
**Answer:** No. The demo throws `IllegalArgumentException`; production needs an explicit validation policy.

**Q16.** Why does the test not actually run two tasks joining each other?  
**Answer:** Because it risks deadlocking and hanging workers/pools. Validating the graph before scheduling is safer and deterministic.

**Q17.** Does `ForkJoinTask.join()` automatically roll back side effects if a child fails?  
**Answer:** No. If an action wrote partial output and failed, discard/stage/compensate per application policy.

**Q18.** Why avoid holding `synchronized(lock)` across `child.join()` if the child needs the lock?  
**Answer:** Parent holds lock and awaits child; child needs lock to finish → potential deadlock.

**Q19.** Is blocking I/O inside `compute()` good for work-stealing?  
**Answer:** Usually no; tying up the worker pool can stall progress. Use an appropriate executor or managed blocking when truly necessary.

**Q20.** Why does the demo print `pool-terminated=true` after `awaitTermination`?  
**Answer:** The demo-owned pool was shut down and finished its tasks; never assume `shutdown()` alone equals termination.

**Q21.** Does `ForkJoinTask.isDone() == true` mean the task succeeded?  
**Answer:** No. It is also true when cancelled or failed; use `join/get` or `isCompletedNormally()`.

**Q22.** Is `RecursiveTask` mandatory to avoid shared mutable state?  
**Answer:** No. `RecursiveAction` with disjoint ownership and output staging can also be safe. Choose based on the result/action contract.

## 16. Code Review Checklist

- [ ] Task graph is directed from parents to prerequisites/children with **no completion cycles**.
- [ ] No self-join, child-join-parent, or mutual joins without an independent completion path.
- [ ] If the graph is dynamic or user-supplied, validate DAG or guard added edges before scheduling.
- [ ] Never ignore unknown dependencies; never schedule unready nodes.
- [ ] Every pending subtask has a valid instance/scheduling contract.
- [ ] Input data is not mutated concurrently; snapshot or immutable ownership is enforced.
- [ ] No global mutable counter/list/map when local results + merge solve the problem.
- [ ] If `volatile` is used, it is not mistaken for atomic compound updates.
- [ ] Actions write outputs across non-intersecting intervals.
- [ ] Caller reads/publishes output only after root completes normally.
- [ ] Never hold locks a child might need across `join()`.
- [ ] Never use unbounded blocking I/O or `sleep` as synchronization between fork/join workers.
- [ ] Has proper base case, threshold, `[from,to)` bounds, and midpoint calculation.
- [ ] Empty-input results and overflow behavior are defined.
- [ ] Has failure/cancellation/timeout policies; does not assume automatic side-effect rollback.
- [ ] `join`/`get`/`invoke` are used in appropriate contexts with proper error handling.
- [ ] Never treat timeouts as cycle proof; use graph analysis.
- [ ] Never pick parallelism/threshold based on fixed speedup promises.
- [ ] For huge/untrusted graphs, cap node/edge counts and avoid recursive DFS stack overflow.
- [ ] Never shut down `ForkJoinPool.commonPool()` inside a library.
- [ ] Private pools use `shutdown`/`awaitTermination`, never reporting completed on timeout.
- [ ] Test empty/single/odd-size/race/overlap/cycle/error cases alongside a sequential baseline.
- [ ] Use Java Fork/Join APIs still supported on modern JDKs.

## 17. Official Java SE 21 Documentation

- [ForkJoinTask](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/concurrent/ForkJoinTask.html): limiting shared mutable state and blocking, `fork()`/`join()`, requiring completion dependencies to form a DAG; deadlock warning on cycles.
- [RecursiveTask](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/concurrent/RecursiveTask.html): result-bearing task, `compute()`, and fork-one, compute-one, join pattern.
- [RecursiveAction](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/concurrent/RecursiveAction.html): non-value-returning action, splitting work and processing data regions.
- [ForkJoinPool](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/concurrent/ForkJoinPool.html): work-stealing, pool lifecycle, `ManagedBlocker`.
- [Future](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/concurrent/Future.html): `get`, cancellation, and completion status.
- [HashSet](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/HashSet.html): sets used for `visiting`/`completed` in the DFS validator.
- [Map](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/Map.html): representing task→dependencies and `Map.of`.
- [Java Language Specification — Memory Model](https://docs.oracle.com/javase/specs/jls/se21/html/jls-17.html): happens-before, data races, `final`, and visibility.

**Conclusion:** In Fork/Join, to run fast while staying correct, **minimize shared mutable state**—use local results with immutable merges or partition exclusive write regions—while keeping `fork/join` relationships an **acyclic DAG with no wait cycles**. `fork()` creates parallelism opportunities and `join()` collects results and coordinates completion — it is not a tool to break cyclic dependencies. Standardizing ownership, validating DAGs, testing boundary cases, and understanding failure semantics keep algorithms both safe and easy to optimize on modern Java.