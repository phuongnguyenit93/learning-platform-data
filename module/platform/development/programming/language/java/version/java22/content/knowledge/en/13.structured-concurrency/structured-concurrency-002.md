# Parent-Child Relationships, Task Lifecycle, and Task Termination Within the Ownership Scope

When a request needs to fetch a learner's profile and learning progress, the two operations can run concurrently. However, the request still needs a single place responsible for collecting results, handling errors, and waiting for related work to finish. Structured concurrency organizes this responsibility into a task tree with a well-defined lifetime.

In this article, **the parent task owns the lifecycle of the subtask group**: the parent does not finish leaving its ownership scope while child threads managed by that scope are still running. Knowing this principle helps you distinguish between having a result, having requested cancellation, and having actually terminated.

## 1. Version Milestone and Scope of Application

In Java 22, Structured Concurrency is a preview feature under JEP 462; the documentation for that release describes how to group and manage related tasks. See [Structured Concurrency in Java 22](https://docs.oracle.com/en/java/javase/22/core/structured-concurrency.html).

At the reference milestone **JDK 27**, the feature is still in **preview**, listed as the Seventh Preview under JEP 533. Therefore, the API should not be treated as a stable contract across all Java versions. See [Significant Changes in JDK 27](https://docs.oracle.com/en/java/javase/27/migrate/significant-changes-jdk-27-release.html).

To focus on the knowledge from Java 22 that still applies today, this article emphasizes ownership relationships and termination principles. Concrete code snippets use the **JDK 27 API**, with `StructuredTaskScope.open()`, `fork()`, `join()`, and `close()`; they do not reuse the constructors and policy classes from older previews.

The practice commands in this article require JDK 27 with preview enabled at both compile time and runtime. Version-specific rules for enabling preview are explained in [Oracle's Preview Features guide](https://docs.oracle.com/en/java/javase/27/language/preview-language-vm-features.html).

## 2. What Are the Parent, Child, and Owner Roles?

Suppose the `loadDashboard` method handles a request to view a progress dashboard:

```text
loadDashboard
└── request scope
    ├── fetch learner profile
    └── fetch learning progress
```

- **Parent task** is the overall unit of work: constructing the progress dashboard data.
- **Subtask (child task)** is a unit of work split off using `scope.fork(...)`.
- **Scope** is the boundary that manages tasks forked into it.
- **Owner thread** is the thread that opens the scope; this thread coordinates forking, joining, and closing the scope.

This relationship describes responsibility for work. A thread created manually inside the method does not automatically become a subtask managed by the scope merely because it sits in the same block of code.

According to current guidance, a subtask can open its own scope to spawn further subtasks, forming a hierarchy. By default, a scope uses virtual threads for forked work. See [the scope and subtask model](https://docs.oracle.com/en/java/javase/27/core/structured-concurrency.html).

For example, fetching progress can be split into fetching completed lesson counts and assessment scores:

```mermaid
flowchart TD
    P["Parent task: build dashboard"] --> S["Scope S: owner is parent's thread"]
    S --> A["Child A: fetch profile"]
    S --> B["Child B: fetch progress"]
    B --> S2["Scope S2: owner is thread running B"]
    S2 --> C["Child of B: fetch lesson count"]
    S2 --> D["Child of B: fetch scores"]
```

The diagram shows ownership relationships, not a fixed thread scheduling order. A and B may finish in whatever order suits their work.

## 3. Lifecycle: Open, Fork, Join, Close

A single use of a scope should follow a clear shape:

```text
Open scope
    → Fork subtasks
    → Join according to the group's policy
    → Process results
    → Close: fulfill responsibility for child threads
Leave ownership scope
```

There are three milestones to keep separate:

| Milestone | Question Answered |
| --- | --- |
| Group result or error is available | Can the parent decide the business outcome yet? |
| Scope is cancelled | Have tasks that are no longer needed been requested to stop? |
| Scope close completes | Have all threads launched by the scope finished? |

`join()` may complete when tasks finish or when the policy causes the scope to be cancelled. `close()` waits for all subtask threads to finish; if the scope has not yet been cancelled, it requests cancellation before waiting. The `fork`, `join`, and `close` operations may only be called by the owner. See [the JDK 27 StructuredTaskScope contract](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/StructuredTaskScope.html).

When used with proper structure, the key temporal relationship is:

```text
Time when close completes
    ≥ completion time of each child thread launched by the scope
```

A “cancellation requested” notice is not enough to prove the ownership scope has finished. Child threads may still be handling interrupts, running `finally` blocks, or releasing resources.

### Result Policies Do Not Replace the Responsibility to Close the Scope

With a policy that requires all results, the parent waits for the group to succeed or detects a failure. With a policy that picks one successful result, the parent can obtain an answer while other tasks are still stopping. `Joiner` determines the result and when cancellation occurs; it does not eliminate closing the scope. These policies are described in [StructuredTaskScope.Joiner](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/StructuredTaskScope.Joiner.html).

In a data-reading request, choosing a policy should follow the requirement: a dashboard needs both profile and progress, whereas reading the same data from two redundant sources may need only one successful response.

## 4. Complete Example: One Parent, Two Children

Save the following content to `ScopeLifecycleDemo.java`. The example uses sleep durations to simulate two data-reading operations; it does not access external services.

```java
import java.util.concurrent.ExecutionException;
import java.util.concurrent.StructuredTaskScope;

public class ScopeLifecycleDemo {
    record Learner(long id, String name) {}
    record Progress(int completedLessons) {}
    record Dashboard(Learner learner, Progress progress) {}

    public static void main(String[] args) throws InterruptedException {
        boolean failProgress = args.length > 0 && args[0].equals("--fail");

        try {
            Dashboard dashboard = loadDashboard(42L, failProgress);
            System.out.println("Ket qua: " + dashboard);
        } catch (ExecutionException e) {
            System.out.println("Yeu cau that bai: " + e.getCause().getMessage());
        }
    }

    static Dashboard loadDashboard(long learnerId, boolean failProgress)
            throws InterruptedException, ExecutionException {
        try (var scope = StructuredTaskScope.open()) {
            var learner = scope.fork(() -> loadLearner(learnerId));
            var progress = scope.fork(() -> loadProgress(failProgress));

            scope.join();

            return new Dashboard(learner.get(), progress.get());
        }
    }

    static Learner loadLearner(long learnerId) throws InterruptedException {
        try {
            Thread.sleep(300);
            return new Learner(learnerId, "An");
        } finally {
            System.out.println("Tac vu ho so da roi than ham");
        }
    }

    static Progress loadProgress(boolean fail) throws InterruptedException {
        try {
            Thread.sleep(80);
            if (fail) {
                throw new IllegalStateException("Khong doc duoc tien do");
            }
            return new Progress(12);
        } finally {
            System.out.println("Tac vu tien do da roi than ham");
        }
    }
}
```

Compile and run with JDK 27:

```shell
javac --enable-preview --release 27 ScopeLifecycleDemo.java
java --enable-preview ScopeLifecycleDemo
java --enable-preview ScopeLifecycleDemo --fail
```

These commands are for practicing. The output lines below show expected outcomes, not a guaranteed execution schedule.

### When Both Tasks Succeed

`StructuredTaskScope.open()` uses the default policy: `join()` completes normally when every task succeeds; if any task fails, it throws `ExecutionException`. Once join succeeds, the owner retrieves both values to construct `Dashboard`.

Expected final output line:

```text
Ket qua: Dashboard[learner=Learner[id=42, name=An], progress=Progress[completedLessons=12]]
```

The two messages from `finally` appear before the final result line. Do not use the order between those two messages to infer fork order or to verify program correctness.

`Subtask.get()` retrieves a succeeded value after the owner has joined; it does not serve as a substitute for `join()` to wait arbitrarily on individual tasks. Calling it at the wrong time or when the outcome is not successful can throw `IllegalStateException`. See [the Subtask contract](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/StructuredTaskScope.Subtask.html).

### When the Progress Task Fails

With the `--fail` argument, the progress operation throws an error after the simulated wait. The default policy causes the scope to cancel incomplete work and `join()` reports the failure.

The flow of responsibility is:

```text
Progress child fails
    → Group has a failure outcome
    → Remaining work is requested to cancel
    → Exit try and execute close
    → Wait for child threads to finish
    → Exception propagates to catch in main
```

If the profile task is still in `Thread.sleep`, the interrupt causes it to exit with `InterruptedException` and run `finally`. If the profile task had already completed earlier, there is no running work left to stop. The 80 ms and 300 ms sleep intervals are illustrative; the OS and scheduler can still change the observed order.

Expected error output line:

```text
Yeu cau that bai: Khong doc duoc tien do
```

Even `return new Dashboard(...)` inside `try` does not allow the method to bypass closing the scope. With `try`-with-resources, resource closing occurs before transferring control out of the statement; if both the `try` body and resource closing throw, the closing error can become a suppressed exception. See [JLS §14.20.3](https://docs.oracle.com/javase/specs/jls/se27/html/jls-14.html#jls-14.20.3).

## 5. Cancellation Is Cooperative, Termination Must Be Awaited

Java uses interruption as a request for a thread to stop its current activity. Task code must respond to that request. `Thread.sleep` throws `InterruptedException`; long-running computation code can check `isInterrupted()`. When catching `InterruptedException`, typically propagate it or restore the interrupt status before switching to another handling path. See [Thread Interruption](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/Thread.html).

Example of a computational method that can serve as a subtask:

```java
static long sumInterruptibly(int[] values) throws InterruptedException {
    long total = 0;
    for (int i = 0; i < values.length; i++) {
        if ((i & 1023) == 0 && Thread.currentThread().isInterrupted()) {
            throw new InterruptedException("Da huy phep tinh");
        }
        total += values[i];
    }
    return total;
}
```

The method above assumes the array is non-`null`; each addition is short work. Checking every 1,024 elements is just a choice for this example, not a universal threshold for structured concurrency. For algorithms where each step takes a long time, place check points appropriate for the desired cancellation latency.

An anti-pattern to avoid is catching `InterruptedException` and continuing the loop as if nothing happened. When a task refuses to finish, closing the scope is also prolonged.

If the owner is interrupted during `join`, it can receive `InterruptedException`; upon exiting `try`, closing the scope still occurs. If the owner is interrupted again while `close` is waiting, `close` continues waiting for child threads to finish and then completes with the interrupt status set. It does not abandon child threads. This contract is specified at [StructuredTaskScope.close](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/StructuredTaskScope.html).

In request-handling code, design subtasks so that cleanup is short and appropriately bounded. Using an I/O operation that does not respond to interrupts without its own timeout mechanism can prolong termination even after the parent already knows the request has failed.

## 6. Timeout Is Not a Guarantee on Close Time

In the JDK 27 API, you can configure a timeout when opening a scope. The following replacement snippet uses the methods from the main example:

```java
try (var scope = StructuredTaskScope.open(
        config -> config.withTimeout(java.time.Duration.ofSeconds(2)))) {
    var learner = scope.fork(() -> loadLearner(42L));
    var progress = scope.fork(() -> loadProgress(false));
    scope.join();
    return new Dashboard(learner.get(), progress.get());
}
```

This snippet sits inside a method returning `Dashboard` and declaring `throws InterruptedException, ExecutionException` like `loadDashboard`. `withTimeout` creates a timeout configuration; elapsed time is measured from when the scope opens, including the fork phase. See [StructuredTaskScope.Configuration](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/StructuredTaskScope.Configuration.html).

Under the JDK 27 default policy, a timeout cancels the scope and `join()` reports `ExecutionException` whose cause is `CancelledByTimeoutException`. This indicates the configured wait time for results has expired. It does not mean every thread stopped precisely at the two-second mark.

You can think of the time before returning to the caller as comprising:

```text
Time waiting for results
    + time for tasks to respond to cancellation
    + time to complete cleanup
```

This is a way to break down latency, not an exact predictive formula. If a business requirement imposes a deadline, verify data-read timeouts, interrupt responsiveness, and resource-release time together. Structured concurrency provides the place that holds responsibility; it does not turn every underlying operation into one with a fixed stop time.

## 7. Nested Scopes: A Child Owns Its Own Work

Suppose fetching progress needs to call two additional independent sources. Child B can open scope S2 on B's own thread:

```java
static Progress loadDetailedProgress() throws InterruptedException,
        ExecutionException {
    try (var inner = StructuredTaskScope.open()) {
        var courseA = inner.fork(() -> {
            Thread.sleep(40);
            return 5;
        });
        var courseB = inner.fork(() -> {
            Thread.sleep(60);
            return 7;
        });

        inner.join();
        return new Progress(courseA.get() + courseB.get());
    }
}
```

Place this method in the example class, then replace the progress task with:

```java
var progress = scope.fork(ScopeLifecycleDemo::loadDetailedProgress);
```

In that structure, the parent's thread owns the outer scope; the thread running `loadDetailedProgress` owns the inner scope. Child B does not use the outer scope to fork new work: under the JDK 27 API, it is not the owner of the outer scope.

When B exits the method, it has already passed through closing the inner scope. Therefore, when the outer scope waits for B to finish, it indirectly waits for B's responsibility toward its underlying tasks to be completed as well.

If B is interrupted while waiting on `inner.join()`, the exception causes B to leave `try`; the inner scope is closed and cancels its still-running work. This mechanism chains stopping and cleanup responsibilities across layers. It still depends on each task responding to cancellation and each scope being closed cleanly in structure.

Do not place a scope in a shared registry so arbitrary threads can expand the work group. Keeping coordination rights with the owner and letting each branch open its own scope when splitting work makes the responsibility tree much easier to understand.

## 8. Result State Differs from Thread State

In JDK 27, the `Subtask` states are:

| State | Meaning Regarding Outcome |
| --- | --- |
| `SUCCESS` | The task completed successfully and its result can be obtained per contract |
| `FAILED` | The task failed and its exception can be inspected per contract |
| `UNAVAILABLE` | No result or exception is available |

`UNAVAILABLE` does not only mean “still running”. It can also appear when a task is forked after the scope was cancelled or when work completes after the scope was already cancelled. This enum does not have a separate `CANCELLED` state. See [JDK 27 Subtask.State](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/StructuredTaskScope.Subtask.State.html).

Consequently, do not infer “the thread is still alive” solely from `UNAVAILABLE`, or “all threads have stopped” solely from `scope.isCancelled()`. In this article's design, the point of leaving the ownership scope after closing the scope is what determines that responsibility for child threads has completed.

With the default policy, the straightforward path is to join successfully and then read results. If using a policy that picks one result, do not attempt to call `get()` on every remaining handle because not every branch will have a published successful value.

## 9. What Work Can Escape the Ownership Scope?

The following snippet illustrates an anti-pattern in work organization. It compiles when placed in a method declaring the appropriate exceptions, but it does not guarantee lifecycle management for the background work:

```java
try (var scope = StructuredTaskScope.open()) {
    scope.fork(() -> {
        java.util.concurrent.CompletableFuture.runAsync(() -> {
            System.out.println("Cong viec nen tach roi");
        });
        return "Da gui cong viec";
    });
    scope.join();
}
```

The task passed to `fork` merely submits work to `CompletableFuture` and returns. `runAsync` uses its own asynchronous execution mechanism, defaulting to the common pool; see [CompletableFuture.runAsync](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/concurrent/CompletableFuture.html).

The scope knows the thread that submitted the work; it does not automatically assume authority over work submitted to another executor. Even if the background work happens to finish earlier, that does not constitute a lifecycle guarantee.

For work belonging to the same request, a controllable organization is to have the callable perform that work directly, or open a nested scope when it needs to split further. If you genuinely need a background task with its own lifecycle, hand it off to a component with its own owner and shutdown mechanism in the application.

The termination principle within a scope also applies to managed local work; it does not automatically roll back external actions. If one branch already wrote data before another branch failed, cancelling the group does not make the write as if it never happened. In business design, transactions or compensation remain a separate responsibility to define.

## 10. Mistakes That Blur Ownership

| Pattern | Consequence to Recognize |
| --- | --- |
| Forking and returning before calling join | Missing the step to obtain the group outcome; upon closing, the API may throw `IllegalStateException` because the owner did not attempt to join |
| Letting a child call fork/join/close on the parent's scope | Violates the owner rule of the JDK 27 API |
| Using close as a way to skip join | Confuses obtaining the outcome with completing the lifecycle |
| Swallowing an interrupt and continuing long processing | Cancellation request fails to stop work in time |
| Concluding everything has stopped just because join threw an error | Other branches may still be cleaning up |
| Returning a running future to the caller and considering the request done | The work now has a lifecycle that another owner must manage |

Errors occurring before the join step still need to be propagated after closing the scope. Do not use the API's detection of structural violations as normal control flow. Let the shape of the method make clear: who opens the group, who receives the result, and who waits for termination.

## 11. Applying This When Designing a Real Request

For the learner dashboard, start by identifying the required results. If missing either the profile or the progress makes the request unusable, a policy requiring all to succeed fits the example. If one piece of data is optional supplemental information, explicitly define a fallback result instead of catching every group error and returning a dashboard in an ambiguous state.

Next, determine whether each branch responds to cancellation and where its resources are released. Keep reading, computation, and cleanup inside the work managed by the scope. When a branch needs to split further, that branch opens and closes its own scope.

When reading code, you should be able to point to three places: **where the scope opens, where the result is decided, and where waiting for child threads to finish happens**. With properly structured scopes, the caller receives a result or error after the method fulfills its responsibility for the task tree it owns.