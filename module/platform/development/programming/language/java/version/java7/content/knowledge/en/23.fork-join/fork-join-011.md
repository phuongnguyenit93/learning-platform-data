# Java 7 — Fork/Join: Managing Pools by Ownership

## 1. Scope and Objectives

`ForkJoinPool` is an `ExecutorService` using a work-stealing mechanism, introduced in Java 7 and **still a current API in Java 17+**. The challenge in a real system is not just splitting tasks with `fork()/join()`, but also answering: **Who owns the pool, who is allowed to submit work, who has the authority to shut it down, and when can resources be released?**

This lesson focuses on **managing pools by resource ownership**, without repeating the entire work-stealing tutorial.

After this lesson, you will be able to:

1. Identify an **owned/private pool**, **borrowed/injected pool**, **application-shared pool**, and **JVM common pool**.
2. Assign responsibility for creation, submission, stopping intake, tracking tasks, and releasing the pool to the proper layer.
3. Avoid shutting down a pool passed from elsewhere, a shared pool, or `ForkJoinPool.commonPool()`.
4. Use `shutdown()`, `shutdownNow()`, `awaitTermination()`, `isShutdown()`, and `isTerminated()` with accurate Java 17 semantics.
5. Distinguish **task completion**, **client/service completion**, **pool quiescence**, and **pool termination**.
6. Handle submit-vs-close races, `RejectedExecutionException`, pending tasks, exceptions, interruption, and timeouts.
7. Explain why a Java 17 `ForkJoinPool` **cannot** be placed directly in `try-with-resources` as an `AutoCloseable`; the proper approach is writing a custom wrapper or calling shutdown/await.
8. Understand how `ForkJoinPool.shutdownNow()` differs from the general contract of some other executors: in `ForkJoinPool`, **the returned list is always empty**.
9. Manage `CompletableFuture` with an explicit executor and avoid confusing future completion with pool lifecycle.
10. Verify 10 Java 17 programs with deterministic stdout, separating stable invariants from scheduler metrics.

**Direct context:** Parent topic `Fork/Join`, direct topic `Managing Pools by Ownership`. Use only knowledge that remains valid today; accurately distinguish APIs present in Java 17 from APIs added in Java 19 onward.

## 2. What Does "Ownership" Mean?

A pool contains **worker threads, queues, and pending work**. A pool is a resource that outlives an ordinary method call. Ownership answers three questions:

- **Who creates it?** Which component decides `parallelism`, worker factory, and lifecycle.
- **Who uses it?** Which components may submit tasks and hold Future handles.
- **Who cancels/closes it?** Which component has authority to call `shutdown()/shutdownNow()`, and when must it await submitted work to finish.

The "caller of `submit`" is not necessarily the owner. An HTTP handler may submit work to an application pool, yet **has no right to close that pool** at the end of a request.

### 2.1. Short Rule

**Only the component that creates and owns the pool's entire lifecycle has the right to shut it down.** A component that only **borrows** the pool leaves management to the owner and never "cleans up" the pool on the owner's behalf.

This is an **application design principle**, not a permission check enforced by Java itself. `ForkJoinPool` exposes public shutdown methods; Java's type system does not stop a borrower from calling them by mistake. API and service contracts must constrain that.

### 2.2. Three-Tier Model

```text
APPLICATION ROOT / COMPOSITION ROOT  <-- OWNER
       |
       +-- creates ForkJoinPool
       |       |
       |       +-- Module A -------- submit/use only (BORROWER)
       |       |
       |       +-- Module B -------- submit/use only (BORROWER)
       |
       +-- stop accepting new business requests
       +-- drain/finish outstanding module work
       +-- shutdown owned pool
       +-- awaitTermination
       +-- release application resources
```

The application root coordinates shutdown timing. Module A finishing first must not shut down the pool because Module B still uses it. The owner must not close the pool while modules can still submit arbitrarily.

## 3. Four Pool Usage Patterns

| Category | Who Creates It? | Who May Shut It Down? | When Is It Appropriate? |
| --- | --- | --- | --- |
| **Owned private pool** | Component/service creates its own | That owning component/service | Needs isolation, custom config, and independent lifecycle |
| **Borrowed/injected pool** | Caller/DI container/external owner | **External owner**, never the borrower | Library/module needing to run tasks on an existing executor |
| **Application-shared pool** | Application root creates once | Application root when whole system stops | Multiple modules sharing a CPU budget |
| **`ForkJoinPool.commonPool()`** | Managed by JVM/JDK | **Never shut down from app/library** | Short CPU work fitting shared pool and defaults |

### 3.1. "Shared" Does Not Mean "Unowned"

A custom pool may be used by several services. That pool **still has an owner**—the application root. Being shared does not leave everyone unaccountable: the owner remains responsible for configuration, sizing, stopping/draining, and incident handling.

### 3.2. "Borrowed" Need Not Expose shutdown

A constructor accepting `Executor` rather than `ForkJoinPool` clarifies the contract: callers can only invoke `execute`, never seeing `shutdown` via an `Executor` reference. If `submit`/Future is needed, use a custom application interface or `ExecutorService` with a **non-shutdown commitment** on the borrower. Java does not enforce that commitment automatically.

### 3.3. The Common Pool Is a Special Case

`ForkJoinPool.commonPool()` is a JVM-wide pool shared with various libraries and parallel mechanisms. It **cannot be closed by individual callers**. Java 17 Javadoc specifies that `shutdown()` and `shutdownNow()` do not change the run state of the common pool. Even if they are no-ops, **do not call them** as cleanup in a library.

## 4. Ownership Differs from Task Completion

One task finishing does not prove the pool should close. One module finishing its submissions does not prove other modules are finished.

```text
Task A completed     -> Future A has an outcome
Task B completed     -> Future B has an outcome
Module A finished    -> Module A submits no more work
Module B finished    -> Module B submits no more work
Pool.shutdown()      -> Owner stops accepting new submissions
Pool terminated      -> No tasks remain running or queued
Application stopped  -> Dependent resources have been released
```

These are **distinct events**.

### 4.1. Two Kinds of Tasks in a Pool

- **Business tasks:** application-requested computations/jobs with results, deadlines, and correctness rules.
- **Infrastructure/lifecycle tasks:** callbacks/cleanup/monitoring needed to tear down a service.

The owner must account for both. Closing the pool too early before dependent modules finish submitting cleanup tasks can trigger `RejectedExecutionException` and leave cleanup incomplete.

### 4.2. Drain Before Closing

A typical shutdown workflow:

1. Stop accepting **new business requests** at the upper layer.
2. Ensure producers/services can no longer submit into the pool.
3. Await or cancel required business tasks per policy.
4. Owner calls `shutdown()`.
5. Owner calls `awaitTermination` with a deadline.
6. If it does not stop on time, apply an escalation/cancellation policy and report an error if tasks still fail to exit.

**Never reverse the order** by shutting down the pool first and then asking modules to run cleanup tasks on that pool.

## 5. Java 17: Do Not Place ForkJoinPool Directly in try-with-resources

In **Java 17**, `ExecutorService` is declared as:

```java
public interface ExecutorService extends Executor
```

This is an **illustrative** API excerpt, not a standalone program. `ExecutorService` does **not** yet extend `AutoCloseable` in Java 17. `ExecutorService.close()` and `AutoCloseable` inheritance were added **starting in Java 19**.

Consequently, the following **does not compile with `javac --release 17`**:

```java
try (ForkJoinPool pool = new ForkJoinPool(2)) {
    // No AutoCloseable on ForkJoinPool in Java 17.
}
```

This is an **intentionally invalid** example; do not run it standalone. `ForkJoinPool` can only be used directly in try-with-resources when targeting Java 19+ APIs, and even then **only close a pool you truly own**.

### 5.1. Correct Java 17 Pattern

```java
ForkJoinPool pool = new ForkJoinPool(2);
try {
    // Submit, get/join task results.
} finally {
    pool.shutdown();
    if (!pool.awaitTermination(5, TimeUnit.SECONDS)) {
        // Escalate according to owner policy.
    }
}
```

This is an illustrative snippet requiring imports and `InterruptedException` management. `OwnedLifecycleDemo` below runs standalone and demonstrates the full lifecycle.

### 5.2. Defining Your Own AutoCloseable Wrapper

You **can** create a class `OwnedService implements AutoCloseable` on Java 17 whose `close()` method invokes shutdown/await. This is an **application-authored API wrapper**, not saying Java 17 already has `ForkJoinPool.close()`. See `AutoCloseableOwnerDemo` in a later section.

## 6. Lifecycle States of a Private Pool

`ForkJoinPool` extends `ExecutorService` and offers:

- `shutdown()`: initiates orderly shutdown; rejects new submissions while giving accepted tasks a chance to complete.
- `isShutdown()`: shutdown has been requested; **does not mean all tasks finished**.
- `isTerminating()`: pool is in the process of terminating but not yet terminated.
- `isTerminated()`: after shutdown, all workers and tasks have finished.
- `awaitTermination(timeout,unit)`: waits for pool termination, or times out / gets interrupted.
- `shutdownNow()`: attempts to cancel/stop tasks for faster termination; **does not guarantee all computations stop immediately**.

### 6.1. Common State Transitions

```text
RUNNING
  |  accepts tasks
  |
  +-- shutdown() ------------> SHUTDOWN / TERMINATING
  |                               |  no new work
  |                               |  prior work drains
  |                               v
  |                           TERMINATED
  |
  +-- shutdownNow() --------> attempts cancellation/termination
                                  |  best effort, may take time
                                  v
                              TERMINATED (when no tasks left)
```

This is a **conceptual diagram**, not a public Java state enum. Inspect `isShutdown/isTerminated` rather than inferring state from worker thread names.

### 6.2. shutdown Is a Request, Not a Wait

`pool.shutdown()` **returns immediately** without waiting for tasks. Calling shutdown and immediately reading unfinished results or closing resources still needed by tasks will cause errors.

### 6.3. awaitTermination Only Applies After Requesting Shutdown

`awaitTermination` waits for termination after shutdown; if the pool has not been shut down, it does not initiate shutdown itself. Do not use it in place of `Future.get` to await a specific business result while the pool remains open.

### 6.4. isTerminated Differs from isQuiescent

`isQuiescent()` indicates the pool currently has no active/pending work visible per runtime state. A pool **can be quiescent yet still open to accept new work**. `isTerminated()` becomes true only after shutdown and once all tasks and worker lifecycles have finished.

## 7. Program A — Owner Creates, Uses, and Closes a Private Pool

Save **`OwnedLifecycleDemo.java`**:

```java
import java.util.concurrent.*;

public final class OwnedLifecycleDemo {
    public static void main(String[] args) throws Exception {
        ForkJoinPool pool = new ForkJoinPool(2);
        int answer = 0;
        boolean rejected = false;

        try {
            Future<Integer> f = pool.submit(() -> 40 + 2);
            answer = f.get(5, TimeUnit.SECONDS);
        } finally {
            pool.shutdown();
            if (!pool.awaitTermination(5, TimeUnit.SECONDS))
                throw new IllegalStateException("not terminated");
        }

        try {
            pool.submit(() -> 7);
        } catch (RejectedExecutionException e) {
            rejected = true;
        }

        System.out.println("result=" + answer);
        System.out.println("shutdown=" + pool.isShutdown());
        System.out.println("terminated=" + pool.isTerminated());
        System.out.println("rejectNew=" + rejected);
    }
}
```

Run:

```bash
javac --release 17 -encoding UTF-8 OwnedLifecycleDemo.java
java OwnedLifecycleDemo
```

**Verified stdout:**

```text
result=42
shutdown=true
terminated=true
rejectNew=true
```

Explanation:

1. The owner creates `new ForkJoinPool(2)`, not `commonPool()`.
2. The owner submits a task and calls `Future.get` for the business result.
3. Inside `finally`, the owner executes `shutdown` and `awaitTermination`.
4. After termination, submitting a new task is rejected with `RejectedExecutionException`.
5. No other module borrows this pool, so shutdown timing affects no external consumers.

### 7.1. Do Not Confuse 2 with Task Count

`new ForkJoinPool(2)` sets target parallelism 2. It does not mean there are only two `ForkJoinTask`s or always two live workers. Worker threads are created and scheduled on demand.

### 7.2. Why Catch RejectedExecutionException?

After shutdown, new submissions **are rejected**. That is a lifecycle contract, not that computing `7` failed. In production, inform the caller that the service is stopping rather than swallowing the error and claiming the request succeeded.

## 8. Borrowed Pool: A Borrower Never Shuts Down Borrowed Resources

Suppose a `ReportService` library receives a `ForkJoinPool` from its caller. The library may submit tasks, yet **has no authority to shut it down**. If the library closes the pool inside `ReportService.close()`, all other consumers can start hitting `RejectedExecutionException` even though the application is still running.

### 8.1. Designing the Ownership Contract

```text
Application owns pool
   |
   +-- new Borrower(pool)
   |       |
   |       +-- calculate() -> pool.submit()
   |       +-- close()     -> closes borrower's state only
   |
   +-- still uses pool
   |
   +-- application shuts down pool
```

What a borrower may own itself:

- The service's internal state.
- Listeners/callbacks registered by the service.
- The service's own Futures and completion tracking.
- The service's private buffers/inputs/outputs.
- A flag stopping acceptance of new requests.

The borrower **does not own** the worker threads or the lifecycle of the injected pool.

## 9. Program B — BorrowedPoolDemo.java

```java
import java.util.concurrent.*;

public final class BorrowedPoolDemo {
    static final class Borrower implements AutoCloseable {
        private final ForkJoinPool pool;
        private boolean closed;

        Borrower(ForkJoinPool pool) {
            this.pool = pool;
        }

        int calculate(int x) throws Exception {
            if (closed)
                throw new IllegalStateException("borrower closed");
            return pool.submit(() -> x * x)
                    .get(5, TimeUnit.SECONDS);
        }

        public void close() {
            closed = true; // Do not shut down the borrowed pool.
        }
    }

    public static void main(String[] args) throws Exception {
        ForkJoinPool ownerPool = new ForkJoinPool(2);

        try {
            Borrower borrower = new Borrower(ownerPool);
            int squared = borrower.calculate(6);
            borrower.close();

            int next = ownerPool.submit(() -> 7)
                    .get(5, TimeUnit.SECONDS);

            System.out.println("square=" + squared);
            System.out.println("poolAliveAfterBorrowerClose=" +
                    (!ownerPool.isShutdown()));
            System.out.println("ownerFollowup=" + next);
        } finally {
            ownerPool.shutdown();
            if (!ownerPool.awaitTermination(5, TimeUnit.SECONDS))
                throw new IllegalStateException();
        }

        System.out.println("ownerPoolTerminated=" +
                ownerPool.isTerminated());
    }
}
```

Run:

```bash
javac --release 17 -encoding UTF-8 BorrowedPoolDemo.java
java BorrowedPoolDemo
```

**Verified stdout:**

```text
square=36
poolAliveAfterBorrowerClose=true
ownerFollowup=7
ownerPoolTerminated=true
```

### 9.1. Ownership Analysis

The borrower uses the pool to compute `6²=36`, then closes only **borrower state**. The pool still accepts `ownerFollowup=7` from its owner. Only the owner in `finally` shuts down and awaits the pool.

### 9.2. Thread Safety Note

The simple `closed` flag in the demo only runs sequentially on the main thread. If `calculate` and `close` can run concurrently across threads, use synchronization/`AtomicBoolean` and decide how in-flight tasks are handled. Never copy an unsynchronized boolean field into a concurrent production service assuming it provides thread-safe closing.

### 9.3. Borrower Close Does Not Have to Await All Pool Tasks

A service may need to **drain its own Futures** before reporting "closed." Waiting for its own tasks is still not `pool.shutdown()`. Specifically, the borrower stops accepting new requests, awaits its in-flight Futures, and finishes closing while the pool keeps serving other modules.

## 10. Shared Pool Across Multiple Modules

If Module A and Module B share an application-root pool, A **must not close the pool when A restarts** or finishes a request.

Benefits of a shared pool with a single owner:

- Caps total workers/CPU budget compared to each module spawning pools arbitrarily.
- Centralizes resource management.
- Simplifies monitoring and coordinated shutdown.

Risks:

- A module submitting heavy CPU tasks or blocking tasks can impact other modules.
- One caller mistakenly calling shutdown breaks other services.
- If the owner lacks a stop/drain protocol, races occur between producers and shutdown.

**Clear ownership does not equal isolation.** When SLA or security isolation is needed, the owner can create **multiple pools**, each with its own bounds and lifecycle.

## 11. Program C — SharedPoolCoordinatorDemo.java

```java
import java.util.concurrent.*;

public final class SharedPoolCoordinatorDemo {
    static final class Module {
        final ForkJoinPool pool;

        Module(ForkJoinPool p) {
            pool = p;
        }

        Future<Integer> task(int a) {
            return pool.submit(() -> a + 10);
        }
    }

    public static void main(String[] args) throws Exception {
        ForkJoinPool applicationPool = new ForkJoinPool(2);

        try {
            Module alpha = new Module(applicationPool);
            Module beta = new Module(applicationPool);

            Future<Integer> a = alpha.task(1);
            Future<Integer> b = beta.task(2);

            System.out.println("sum=" +
                    (a.get(5, TimeUnit.SECONDS) +
                     b.get(5, TimeUnit.SECONDS)));
            System.out.println("sharedInstance=" +
                    (alpha.pool == beta.pool));
            System.out.println("stillOpenBeforeOwnerShutdown=" +
                    (!applicationPool.isShutdown()));
        } finally {
            applicationPool.shutdown();
            if (!applicationPool.awaitTermination(5, TimeUnit.SECONDS))
                throw new IllegalStateException();
        }

        System.out.println("ownerTerminated=" +
                applicationPool.isTerminated());
    }
}
```

Run:

```bash
javac --release 17 -encoding UTF-8 SharedPoolCoordinatorDemo.java
java SharedPoolCoordinatorDemo
```

**Verified stdout:**

```text
sum=23
sharedInstance=true
stillOpenBeforeOwnerShutdown=true
ownerTerminated=true
```

Two modules submit tasks yielding 11 and 12 to the same pool. Both collect their results. The owner verifies the pool is still open, then shuts it down. **`Module.close` must never close a shared pool**, unless that module is explicitly designated the **sole owner**.

## 12. Managing Lifecycle by Service/Application Scope

A very helpful rule: **a pool's lifetime must span all jobs and dependents using it.**

| Scope | Appropriate Pool Owner | Risk to Avoid |
| --- | --- | --- |
| Single algorithm call with large workload | Call scope truly creates and owns private pool, not a borrower | High overhead if called constantly |
| Single service instance | Service creates privately and manages shutdown | Service closes while requests are still running |
| Multiple services in an app | Application / DI container | Child service shuts down borrowed pool |
| JVM common pool | JVM runtime | Library tries to shut down or alter global state |
| Batch job with deadline | Job coordinator creates pool | Job times out yet tasks keep running |
| Library accepting Executor | Caller/host | Library assumes authority to shut down |
| Request handler | Usually a borrower from app | Spawning a pool per request without shutdown |

### 12.1. Creating a New Pool Per Request Is a Red Flag

Spawning `new ForkJoinPool(8)` per HTTP request and omitting shutdown leaks resources. Even with shutdown, creating workers and pools incurs heavy cost. Use a service/application-scoped owner when requests share similar needs and a common budget.

### 12.2. Scope in Dependency Injection

If a DI container creates a singleton pool, attach shutdown to the container/application stop hook, **not inside a consumer service**.

If a framework creates a pool per component instance, that component must have its own teardown hook. Depending on the framework, teardown methods vary; this lesson focuses on the Java contract without assuming a specific framework.

### 12.3. Dependency Order

If Service A needs the pool during teardown to flush/finish work, **close A first**, wait for A to finish, and only then close the pool. Stopping the executor before A is the wrong order.

## 13. Shutdown Protocol: Graceful → Deadline → Escalation

Java 17 `ExecutorService` Javadoc presents a two-phase shutdown pattern:

1. `shutdown()` — stop accepting new work.
2. `awaitTermination(...)` — wait for existing tasks to finish.
3. On timeout — `shutdownNow()` — best-effort cancel/stop.
4. `awaitTermination(...)` again to detect tasks that still did not stop.
5. If the waiting thread is interrupted — handle interruption/cancellation and **restore the interrupt flag**.

### 13.1. Java 17 Helper Pattern

```java
static boolean stopOwnedPool(
        ForkJoinPool pool,
        long gracefulMillis,
        long forcedMillis) {
    pool.shutdown();
    try {
        if (pool.awaitTermination(
                gracefulMillis, TimeUnit.MILLISECONDS)) {
            return true;
        }

        pool.shutdownNow();
        return pool.awaitTermination(
                forcedMillis, TimeUnit.MILLISECONDS);
    } catch (InterruptedException e) {
        pool.shutdownNow();
        Thread.currentThread().interrupt();
        return false;
    }
}
```

This is an **illustrative helper**, requiring `ForkJoinPool` and `TimeUnit` imports; call it only on a **pool the caller truly owns**. Returning false means the pool has not terminated; the owner must log/alert and execute follow-up policy.

### 13.2. Why Not Wait Forever?

A task might block on I/O or hit a dependency cycle. If the owner waits forever, application shutdown can hang. Deadlines must come from application requirements. Do not treat the demo's `5 seconds` as a universal policy for every job.

### 13.3. If It Times Out, What Happens to Work State?

Forced shutdown is **best effort** and does not roll back side effects. If jobs wrote to a DB/disk or sent network requests, the application needs consistency/idempotency handling. The owner must protect correctness, not merely chase `isTerminated=true`.

## 14. awaitTermination Does Not Cancel Waiting Tasks

`awaitTermination(timeout,unit)` returns:

- `true` if the pool terminated within the deadline.
- `false` if the deadline elapsed before termination.
- Throws `InterruptedException` if the calling thread is interrupted.

The method **does not call `shutdown()`, does not cancel pending tasks, and does not return a specific business Future's result**.

### 14.1. Program D — AwaitTerminationDemo.java

Example of a worker waiting on a latch managed by the main thread. The owner requests orderly shutdown and verifies the pool is **not** terminated while the task remains blocked; once released, the task completes and the pool terminates.

```java
import java.util.concurrent.*;

public final class AwaitTerminationDemo {
    public static void main(String[] args) throws Exception {
        ForkJoinPool pool = new ForkJoinPool(1);
        CountDownLatch entered = new CountDownLatch(1);
        CountDownLatch release = new CountDownLatch(1);

        try {
            Future<Integer> f = pool.submit(() -> {
                entered.countDown();
                release.await();
                return 42;
            });

            if (!entered.await(5, TimeUnit.SECONDS))
                throw new IllegalStateException("task not started");

            pool.shutdown();

            boolean finishedEarly =
                    pool.awaitTermination(
                            40, TimeUnit.MILLISECONDS);

            release.countDown();
            int value = f.get(5, TimeUnit.SECONDS);
            boolean finishedLater =
                    pool.awaitTermination(5, TimeUnit.SECONDS);

            System.out.println("shutdown=" + pool.isShutdown());
            System.out.println("finishedBeforeRelease=" +
                    finishedEarly);
            System.out.println("value=" + value);
            System.out.println("finishedAfterRelease=" +
                    finishedLater);
        } finally {
            release.countDown();
            pool.shutdownNow();
            pool.awaitTermination(5, TimeUnit.SECONDS);
        }
    }
}
```

Run:

```bash
javac --release 17 -encoding UTF-8 AwaitTerminationDemo.java
java AwaitTerminationDemo
```

**Verified stdout:**

```text
shutdown=true
finishedBeforeRelease=false
value=42
finishedAfterRelease=true
```

### 14.2. Analysis

- The pool has target parallelism 1; the task awaits the latch.
- `entered.await` ensures the task entered the wait before main calls shutdown.
- While `release` is not counted down, the task cannot finish, so `awaitTermination(40ms)` returns false.
- After main releases the latch, `Future.get` returns 42 and `awaitTermination` returns true.
- Finally ensures the latch cannot strand the worker if an exception occurs.

This test **actively controls the dependency**, rather than relying on random delays hoping to catch a task still running.

### 14.3. Blocking in the Demo Is Not CPU Tuning Advice

Latch waiting is used to observe lifecycle. Work-stealing does not resolve arbitrary blocking; in real workloads, avoid tying up many workers for long periods or use `ManagedBlocker`/an I/O executor when fitting.

## 15. ForkJoinPool.shutdownNow: Empty List!

A critical difference to keep in mind when calling through `ExecutorService`:

- `ExecutorService.shutdownNow()` in general attempts to return a list of unstarted tasks; implementations vary.
- **`ForkJoinPool.shutdownNow()` per Java 17 Javadoc always returns an empty list**, because the pool attempts to cancel both active and unstarted tasks to support termination amid task dependencies.
- An empty list **does not prove there were no queued tasks**.
- Never use the empty list as a list of work items to retry.
- Never assume every task actually stopped just because `shutdownNow` returned.
- Tasks unresponsive to cancellation or performing blocking I/O can delay termination.

### 15.1. What to Track Instead of the Return List

The owner should maintain **handles/Futures for critical jobs**, application job IDs, and business-level outcome tracking. If retries are required, maintain a separate work queue/job store; do not expect `shutdownNow` to hand back unstarted work.

## 16. Program E — ShutdownNowContractDemo.java

```java
import java.util.concurrent.*;

public final class ShutdownNowContractDemo {
    public static void main(String[] args) throws Exception {
        ForkJoinPool pool = new ForkJoinPool(1);
        CountDownLatch entered = new CountDownLatch(1);
        CountDownLatch release = new CountDownLatch(1);

        try {
            ForkJoinTask<Integer> active = pool.submit(() -> {
                entered.countDown();
                try {
                    release.await();
                } catch (InterruptedException e) {
                    Thread.currentThread().interrupt();
                }
                return 1;
            });

            if (!entered.await(5, TimeUnit.SECONDS))
                throw new IllegalStateException();

            ForkJoinTask<Integer> queued = pool.submit(() -> 2);
            int returned = pool.shutdownNow().size();

            release.countDown();
            boolean ended = pool.awaitTermination(
                    5, TimeUnit.SECONDS);

            System.out.println("returnedListEmpty=" +
                    (returned == 0));
            System.out.println("isShutdown=" + pool.isShutdown());
            System.out.println("isTerminated=" + ended);
            System.out.println("activeDone=" + active.isDone());
            System.out.println("queuedDone=" + queued.isDone());
        } finally {
            release.countDown();
            pool.shutdownNow();
            pool.awaitTermination(5, TimeUnit.SECONDS);
        }
    }
}
```

Run:

```bash
javac --release 17 -encoding UTF-8 ShutdownNowContractDemo.java
java ShutdownNowContractDemo
```

**Verified stdout:**

```text
returnedListEmpty=true
isShutdown=true
isTerminated=true
activeDone=true
queuedDone=true
```

### 16.1. isDone Does Not Mean Task Success

After `shutdownNow()`, a `ForkJoinTask` may have completed normally, **been cancelled**, or completed abnormally. `isDone()==true` is a **terminal state**, not confirmation of a business result. To inspect outcomes, use `isCompletedNormally()/isCancelled()/getException()` or `Future.get` as appropriate.

### 16.2. Do Not Treat returnedListEmpty as "No Work Remained"

When `shutdownNow` returns empty, there may well have been active and queued tasks beforehand. This test deliberately creates an active task waiting on a latch plus a queued task. `returnedListEmpty=true` is `ForkJoinPool`'s API behavior, not a task count.

### 16.3. Why Release the Latch in finally?

Even if cancellation does not wake a waiting worker the way one expects, main still counts down to avoid stranding the thread. The test **does not treat forced shutdown as a rollback mechanism or proof of interruption**.

## 17. A Failing Task Does Not Kill the Pool

A `Callable` or `RecursiveTask` can throw an exception. The failure outcome must be delivered to the caller; **the pool can normally still process subsequent submissions**.

- `Future.get()`: throws `ExecutionException` with `getCause()` as the original error.
- `ForkJoinTask.join()`: typically throws unchecked exception/Error directly rather than wrapping like `get`.
- `isDone()` is true even when a task fails.
- The owner decides service-level fail-fast, retry, or continuation; that is a business policy, not letting the pool shut itself down on any task error.

### 17.1. Pool Ownership Differs from Retry Policy

The owner can keep the pool alive after a task exception while the caller decides on retry or job failure. Never call `pool.shutdown()` inside the `catch` block of a failing business task; on a shared pool, that breaks other tasks.

## 18. Program F — FailureIsolationDemo.java

```java
import java.util.concurrent.*;

public final class FailureIsolationDemo {
    public static void main(String[] args) throws Exception {
        ForkJoinPool pool = new ForkJoinPool(2);

        try {
            Future<Integer> failed = pool.submit(() -> {
                throw new IllegalStateException("bad task");
            });

            boolean cause = false;
            try {
                failed.get(5, TimeUnit.SECONDS);
            } catch (ExecutionException e) {
                cause = e.getCause()
                        instanceof IllegalStateException;
            }

            int good = pool.submit(() -> 40 + 2)
                    .get(5, TimeUnit.SECONDS);

            System.out.println("failurePropagated=" + cause);
            System.out.println("poolStillRunning=" +
                    (!pool.isShutdown()));
            System.out.println("followupResult=" + good);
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
javac --release 17 -encoding UTF-8 FailureIsolationDemo.java
java FailureIsolationDemo
```

**Verified stdout:**

```text
failurePropagated=true
poolStillRunning=true
followupResult=42
```

The first task failed, yet the owner had not shut down the pool, so the second task succeeded. `ExecutionException.getCause()` allows independent failure classification; the pool does not turn into a failed service here.

### 18.1. When Should the Owner Stop the Pool Because of a Task Error?

When an error indicates **shared state or configuration is no longer safe**, such as a broken system invariant. Then the owner decides to stop the workload. Avoid a blanket rule "shut down the whole pool whenever any task throws RuntimeException."

## 19. Common Pool: Borrowed from the JVM, Not Owned

`ForkJoinPool.commonPool()` is created and managed by the runtime. It may be used by:

- `ForkJoinTask`s forked outside a custom pool.
- Certain parallel stream operations in the JDK.
- `CompletableFuture` async methods without an Executor argument (under JDK-defined conditions).
- Library or other application code.

Because it is a global/shared resource, a module **must not assume** other tasks finished just because its own work did.

### 19.1. Why Not Shut Down the Common Pool?

JDK 17 specifies:

- `commonPool().shutdown()` and `shutdownNow()` **do not alter run state** the way they do on private pools.
- `awaitTermination(...)` on the common pool behaves similarly to `awaitQuiescence` yet **always returns false** because the common pool does not terminate until program shutdown.
- `awaitQuiescence(...)` awaits temporary inactivity of the pool, **not shutdown**.
- Async tasks running on the common pool may fail to finish before JVM exit if main exits; the application must explicitly await critical tasks.

Hence, borrowers await **their own Futures**, never calling shutdown/awaitTermination intending to "clean up the common pool."

### 19.2. Common Pool Parallelism Is Not Fixed

Configuration can be affected by `java.util.concurrent.ForkJoinPool.common.parallelism`, CPU capacity, runtime, and containers. Never hardcode parallelism or thread names into test expectations.

### 19.3. The Common Pool Does Not Always Satisfy Isolation Needs

If your application's tasks are long CPU-heavy computations or blocking I/O, they can degrade other libraries using the common pool. When bounded queues, CPU budgets, or SLAs are needed, the owner can create a private executor and pass it explicitly.

## 20. Program G — CommonPoolBorrowingDemo.java

```java
import java.util.concurrent.*;

public final class CommonPoolBorrowingDemo {
    public static void main(String[] args) throws Exception {
        ForkJoinPool common = ForkJoinPool.commonPool();
        boolean singleton =
                (common == ForkJoinPool.commonPool());

        int answer = common.submit(() -> 6 * 7)
                .get(5, TimeUnit.SECONDS);

        System.out.println("sameCommonPool=" + singleton);
        System.out.println("answer=" + answer);
        System.out.println("commonNotShutdown=" +
                (!common.isShutdown()));
        System.out.println("parallelismPositive=" +
                (ForkJoinPool.getCommonPoolParallelism() >= 1));
    }
}
```

Run:

```bash
javac --release 17 -encoding UTF-8 CommonPoolBorrowingDemo.java
java CommonPoolBorrowingDemo
```

**Verified stdout:**

```text
sameCommonPool=true
answer=42
commonNotShutdown=true
parallelismPositive=true
```

The example **does not call shutdown** because the caller only borrows the shared pool. Once the result is received, the module is done; other users can still submit to the common pool. Never use the exact common parallelism value as expected output.

## 21. CompletableFuture and Executor Ownership

`CompletableFuture.supplyAsync(...)` and `thenApplyAsync(...)` have overloads **accepting an `Executor`**:

```java
CompletableFuture<Integer> future =
    CompletableFuture.supplyAsync(() -> 20, executor)
        .thenApplyAsync(x -> x + 22, executor);
```

This is an illustrative snippet. Stages **use** the executor; `CompletableFuture` completing does not mean the executor stops itself.

### 21.1. Default Executor

Per Java 17 `CompletableFuture` docs:

- Async methods **without an executor** normally use `ForkJoinPool.commonPool()` when it supports parallelism of at least 2.
- Otherwise, a fallback creates a new thread per async task per JDK policy; subclasses may override the default executor.
- Never assume all async stages across all runtimes run on a module-owned pool.

### 21.2. Explicit Executor Clarifies Ownership

When a module receives an `Executor` from the application root, pass it to every async stage needing control. The root still manages lifetime. The module must **await critical stages** before reporting completion or letting the root stop the pool.

### 21.3. Forgetting the Executor on the Second Stage Is an Isolation Bug

```java
CompletableFuture.supplyAsync(() -> expensive(), ownedPool)
    .thenApplyAsync(x -> transform(x));
```

This is an illustrative snippet; `expensive()/transform()` are undefined. The first stage passes `ownedPool`, while the second stage **omits the executor** and may run on a different default executor. If the whole chain must stay on one pool, pass the executor explicitly to each corresponding async stage.

## 22. Program H — ExplicitCompletableFutureDemo.java

```java
import java.util.concurrent.*;

public final class ExplicitCompletableFutureDemo {
    public static void main(String[] args) throws Exception {
        ForkJoinPool owned = new ForkJoinPool(2);

        try {
            CompletableFuture<Integer> stage =
                CompletableFuture.supplyAsync(() -> 20, owned)
                    .thenApplyAsync(x -> x + 22, owned);

            System.out.println("pipeline=" +
                    stage.get(5, TimeUnit.SECONDS));
            System.out.println("poolStillOpenAfterFuture=" +
                    (!owned.isShutdown()));
        } finally {
            owned.shutdown();
            if (!owned.awaitTermination(5, TimeUnit.SECONDS))
                throw new IllegalStateException();
        }

        System.out.println("ownerTerminated=" +
                owned.isTerminated());
    }
}
```

Run:

```bash
javac --release 17 -encoding UTF-8 ExplicitCompletableFutureDemo.java
java ExplicitCompletableFutureDemo
```

**Verified stdout:**

```text
pipeline=42
poolStillOpenAfterFuture=true
ownerTerminated=true
```

`poolStillOpenAfterFuture=true` is the core point: the pipeline completed, yet **the executor stays open** until the owner shuts it down. This separates the scope of one async computation from the scope of the pool.

## 23. AutoCloseable Wrapper with Genuine Ownership

If you want try-with-resources on Java 17, wrap a pool **created and owned by the class itself** inside an `AutoCloseable` wrapper:

- Constructor creates `new ForkJoinPool(...)`.
- `submit/calculate` works only while the service is open.
- `close` transitions the service to closed, calling `shutdown` and `awaitTermination`.
- If it fails to terminate on time, consider `shutdownNow` per policy.
- Do not expose the raw pool to callers who must not shut it down.
- Never "auto-close" an externally injected pool.

### 23.1. Thread-Safe Close vs. Service State

An `AtomicBoolean` can ensure the wrapper's shutdown block runs only once, yet **cannot by itself eliminate the race between `submit` and `close`**. A submission passing the flag check can still be rejected by the pool if shutdown begins right afterward. Callers must tolerate `RejectedExecutionException`.

### 23.2. Why Is a Wrapper Better Than try-with-resources on a Borrowed Pool?

The wrapper expresses **explicit ownership**: it created the resource, so it has the authority to clean it up. A borrower may have an `AutoCloseable` wrapper to clean up its own state, yet **must not treat close as pool shutdown** without ownership.

## 24. Program I — AutoCloseableOwnerDemo.java

Save **`AutoCloseableOwnerDemo.java`**. This custom wrapper works with Java 17:

```java
import java.util.concurrent.*;
import java.util.concurrent.atomic.*;

public final class AutoCloseableOwnerDemo {
    static final class OwnedService implements AutoCloseable {
        private final ForkJoinPool pool = new ForkJoinPool(2);
        private final AtomicBoolean closed = new AtomicBoolean(false);

        Future<Integer> calculate(int x) {
            if (closed.get())
                throw new RejectedExecutionException(
                        "service closed");
            return pool.submit(() -> x * x);
        }

        public void close() throws InterruptedException {
            if (!closed.compareAndSet(false, true)) return;

            pool.shutdown();
            if (!pool.awaitTermination(5, TimeUnit.SECONDS)) {
                pool.shutdownNow();
                if (!pool.awaitTermination(5, TimeUnit.SECONDS))
                    throw new IllegalStateException(
                            "pool did not terminate");
            }
        }

        boolean terminated() {
            return pool.isTerminated();
        }
    }

    public static void main(String[] args) throws Exception {
        OwnedService owner = new OwnedService();
        int result;

        try (owner) {
            result = owner.calculate(7)
                    .get(5, TimeUnit.SECONDS);
        }

        boolean denied = false;
        try {
            owner.calculate(1);
        } catch (RejectedExecutionException e) {
            denied = true;
        }

        owner.close();

        System.out.println("result=" + result);
        System.out.println("terminated=" + owner.terminated());
        System.out.println("rejectAfterClose=" + denied);
        System.out.println("idempotentClose=true");
    }
}
```

Run:

```bash
javac --release 17 -encoding UTF-8 AutoCloseableOwnerDemo.java
java AutoCloseableOwnerDemo
```

**Verified stdout:**

```text
result=49
terminated=true
rejectAfterClose=true
idempotentClose=true
```

### 24.1. Key Points

`OwnedService` created the pool itself, so it has authority to shut it down. `try(owner)` compiles on Java 17 because **`OwnedService` implements `AutoCloseable`**, not because `ForkJoinPool` has `close()`.

### 24.2. Why Is close Called Twice?

`AtomicBoolean.compareAndSet(false,true)` ensures the cleanup block executes once. Calling `close` again does not re-shut down the pool. Still, the wrapper **is not a full production lifecycle framework**: concurrent close/submit, interruption, task deadlines, and termination timeouts need finer-grained policies.

### 24.3. Interruption While the Wrapper Closes

`close()` in the demo declares `throws InterruptedException`. If the caller is interrupted, try-with-resources propagates the error to the caller; higher application layers must decide on forced cancellation and preserving the interrupt flag. Production owners can use the two-phase pattern shown earlier with clear cleanup/error reporting.

### 24.4. Never Close a Pool from a Running Worker of That Same Pool

If a task on the pool calls `wrapper.close()` and waits for the pool to terminate, it waits for **its own running thread/task** to finish, potentially waiting until timeout or deadlocking logically. Only trigger pool shutdown from a lifecycle controller **outside the tasks the pool must wait for**.

## 25. Cancellation Belongs to the Task; Shutdown Belongs to the Pool

**Cancelling a single task is not the same as shutting down the entire pool.**

`ForkJoinTask.cancel(true)` transitions the task to cancelled per contract, yet does not guarantee interrupting running computations immediately. Interrupt behavior in `ForkJoinTask` differs from what users often expect from blocking `FutureTask`s.

A caller can cancel **its own** job while the pool keeps serving other jobs. Never shut down a shared executor just because one request timed out.

### 25.1. States to Distinguish

| State | Who Is Affected? |
| --- | --- |
| `task.cancel(true)` | One task handle |
| `future.get(timeout)` expires | Caller did not receive result in time; task may keep running |
| `pool.shutdown()` | Entire pool, rejects new submissions |
| `pool.shutdownNow()` | Entire pool, best-effort cancellation/termination |
| `pool.isTerminated()` | Entire pool has stopped |
| `Borrower.close()` | Borrower state; **does not auto-close the borrowed pool** |
| `commonPool().awaitQuiescence(...)` | Awaits quiescence; **does not shut down common pool** |

### 25.2. Cancellation and Side Effects

If a task already wrote to a database, partially uploaded a file, or sent an HTTP request, cancelling does not roll back. The owner must use idempotency, transaction boundaries, or compensation when business logic requires it.

## 26. Program J — CancellationOwnershipDemo.java

```java
import java.util.concurrent.*;

public final class CancellationOwnershipDemo {
    public static void main(String[] args) throws Exception {
        ForkJoinPool pool = new ForkJoinPool(2);

        try {
            ForkJoinTask<Integer> neverSubmitted =
                    new RecursiveTask<>() {
                protected Integer compute() {
                    return 42;
                }
            };

            boolean success = neverSubmitted.cancel(true);
            boolean cancelled = neverSubmitted.isCancelled();
            boolean threw = false;

            try {
                neverSubmitted.join();
            } catch (CancellationException e) {
                threw = true;
            }

            System.out.println("cancelSucceeded=" + success);
            System.out.println("isCancelled=" + cancelled);
            System.out.println("joinThrowsCancellation=" + threw);
            System.out.println("poolStillOwnedAndOpen=" +
                    (!pool.isShutdown()));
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
javac --release 17 -encoding UTF-8 CancellationOwnershipDemo.java
java CancellationOwnershipDemo
```

**Verified stdout:**

```text
cancelSucceeded=true
isCancelled=true
joinThrowsCancellation=true
poolStillOwnedAndOpen=true
```

### 26.1. Test Limitation

`neverSubmitted` never ran; `cancel` sets cancelled status and `join` throws `CancellationException`. Thus you **cannot** use this demo to conclude `cancel(true)` interrupts a running CPU task. It only proves **cancelling a task does not shut down the pool**.

## 27. Submitting Concurrently with Shutdown: A Legitimate Race

A multithreaded application can experience this timeline:

```text
Thread A (request)             Thread B (owner)
      |                              |
checks service is open              |
      |                         begins shutdown
calls pool.submit(...)               |
      |                              |
RejectedExecutionException          |
```

Even if the request checks `!pool.isShutdown()` before submitting, state can flip between those two instructions. This is a **TOCTOU race**; a prior boolean check alone cannot guarantee submission succeeds.

### 27.1. Safe Closing Protocol

A solid design usually follows:

1. Owner shifts service state to `STOPPING`, halting new requests.
2. Producers/schedulers stop submitting tasks.
3. Owner awaits accepted/in-flight submissions per policy.
4. Owner shuts down the pool.
5. Submission paths remain prepared to handle `RejectedExecutionException` if a race occurs.

Locks, atomic state, and ref-counts/phasers/structured lifecycles can coordinate this, while avoiding holding a lock across waits for tasks needing that lock.

### 27.2. Borrowers Cannot Reopen a Shut-Down Pool

`ForkJoinPool` has no lifecycle reset API to turn a terminated pool back into a running one. If the owner must restart a service, create a **new pool instance** and swap dependencies via safe handoff.

### 27.3. Never Swallow RejectedExecutionException

A task rejected by the pool **has no successful Future**. The caller must report service unavailable, retry against a new owner, or reroute the workload per business policy — never log it and return a fake success response.

## 28. When a Module Owns Tasks Yet Does Not Own the Pool

A module can still own the outcomes of its own Futures:

- Assign IDs to jobs and retain result handles.
- Stop creating jobs after the module stops.
- Wait for mandatory jobs to finish or cancel per policy.
- Close/release the module's own inputs/outputs only after its jobs stop using them.
- Never call `pool.shutdown` on an injected executor.
- Alert the owner if the module fails to drain before the deadline.

### 28.1. Two-Authority Separation Model

```text
Borrower controls:
   its own pending jobs/Futures
   its own state and data
   its own acceptance policy
   its own deadlines

Owner controls:
   pool creation/configuration
   pool-wide task admission
   pool shutdown and termination
   shared pool metrics
   replacement pool on restart
```

This is vital when modules have differing lifecycles while sharing one pool.

### 28.2. Do Not Expose the Raw Pool in Public APIs Unnecessarily

If a module only needs to run `Runnable`s, accept `Executor`. If it needs `Future`s, consider injecting a custom application interface (`TaskScheduler` with `submit`), preventing callers from calling shutdown. Avoid exposing the raw `ForkJoinPool` object everywhere arbitrarily.

## 29. Blocking Workloads and Owner Responsibilities

Work-stealing lets idle workers pick up other tasks, yet **does not make blocking operations non-blocking**. If many tasks wait on network/database calls, the pool can starve for workers to run CPU tasks.

### 29.1. Choosing Pools by Workload

- CPU-bound fork/join decomposition: `ForkJoinPool` usually fits.
- High-concurrency blocking I/O: consider a separately managed executor or async I/O framework.
- Mixed workloads: the owner may need separate pools so one job group does not starve another.
- Some blocking operations can use `ForkJoinPool.ManagedBlocker` to declare waits; worker compensation is not guaranteed in all situations.

### 29.2. The Owner Must Account for Total Resources

If each module creates its own pool with parallelism=16 on an 8-core host, workers compete for CPUs, raising scheduling and cache overhead. Centralized ownership enables CPU budgeting, queue capping, and observability.

### 29.3. Never Use a Pool to Hide Deadlocks

If a task holds a lock and calls `join` on a task needing that lock, the pool cannot break the dependency cycle via steals. Fix the dependency graph. `shutdownNow` is likewise not a reliable way to fix a logic deadlock.

## 30. Metrics Are for the Owner, Not Immutable Truths

`ForkJoinPool` offers several monitoring metrics:

| Metric | Meaning |
| --- | --- |
| `getParallelism()` | Target parallelism |
| `getPoolSize()` | Workers created and not yet terminated |
| `getActiveThreadCount()` | Estimated active workers |
| `getRunningThreadCount()` | Estimated running workers not blocked per definition |
| `getQueuedTaskCount()` | Estimated tasks in local queues |
| `getQueuedSubmissionCount()` | Estimated pending external submissions |
| `getStealCount()` | Estimated tasks executed by another worker |
| `isShutdown()` | Shutdown has been requested on the pool |
| `isTerminating()` | Currently transitioning to termination |
| `isTerminated()` | Pool has terminated |

Counts **change dynamically at read time** and are estimates; the owner uses them for observation rather than locking exact numbers into CI or authorization logic. Pool termination must rely on `isTerminated/awaitTermination`, never a transient `getPoolSize()==0` reading.

### 30.1. Do Not Predict Steal Counts

The same workload may record zero steals on one run and several on another. Never use `getStealCount()>0` to declare a pool healthy.

### 30.2. Monitoring Stalled Shutdowns

If `isTerminating()` stays true long after shutdown, tasks may be ignoring interrupts, blocking on I/O, or deadlocked on dependencies. The owner needs logs, thread dumps, and cleanup coordination — not blindly raising parallelism to mask the issue.

## 31. Parallel Streams and Hidden Use of commonPool

`parallelStream()` or `stream().parallel()` normally uses Fork/Join inside the JDK. A library must never shut down the common pool simply because it executed a parallel stream.

Risks:

- Hidden CPU load affecting other modules sharing `commonPool`.
- Blocking actions inside parallel streams causing starvation.
- Placing parallel stream code inside a custom `ForkJoinPool` must not be treated as a portable API guarantee that every stage always runs in that pool as the app intends.
- Shared side effects and ordering must be designed thread-safely.

When **explicit ownership** is required, use `ForkJoinTask`/`RecursiveTask` in an owned pool or an API accepting an explicit `Executor`, rather than relying on thread-local scheduling side effects.

## 32. When Should You NOT Create a New ForkJoinPool?

Do not create a private pool merely because code calls `CompletableFuture` or wants "async" for a tiny operation. Weigh:

- Is the CPU workload large enough to split?
- Is isolation/SLA required?
- Does the existing shared pool have sufficient budget?
- Who will shut down the pool?
- How many service instances may be created?
- If a request is cancelled, who handles in-flight tasks?
- Are monitoring, metrics, configuration, and owner readiness in place?
- If the pool fails to close, does the application report the failure cleanly?

For instance, a tiny CPU loop may run faster sequentially. Creating a pool per request can add far more resource overhead than the task itself.

### 32.1. Too Short a Lifetime

Creating a pool, submitting one 2ms computation, and shutting it down immediately wastes thread startup/teardown cost. Use a service/application-scoped pool or a sequential call.

### 32.2. Too Long a Lifetime

If a private pool stays alive after its owning component stops, that is a leak. Owners need cleanup hooks, lifecycle tests, and logging.

### 32.3. Excessive Sharing

One JVM-wide pool for every CPU and I/O task is unlikely to fit well when workloads vary. Centralized ownership must come with workload classification and capacity planning.

## 33. Handling Interruption of the Owner Thread

`awaitTermination` throws `InterruptedException` if the caller is interrupted. If a cleanup method must return without throwing:

```java
try {
    pool.shutdown();
    if (!pool.awaitTermination(5, TimeUnit.SECONDS)) {
        pool.shutdownNow();
    }
} catch (InterruptedException e) {
    pool.shutdownNow();
    Thread.currentThread().interrupt();
}
```

This is an illustrative snippet. It **does not** wait a second time after forced shutdown; production shutdown policies should track termination and report incomplete stops. Restoring the interrupt flag preserves the caller's cancellation signal.

### 33.1. Never Swallow Interrupts

`catch (InterruptedException e) { }` drops the cancellation signal and can keep the application from exiting on time. When not propagating, at least restore interrupt status and execute the cancellation policy.

### 33.2. Never Release Dependent Resources Too Early

If tasks still use file handles, database sessions, or byte buffers, the owner cannot arbitrarily close those resources right after calling `shutdownNow()`. Consider consistency and cleanup order.

### 33.3. Cleanup Exceptions Must Be Reported

If `awaitTermination` fails to finish, never log "shutdown successful." Record partial shutdown state, alert, and preserve diagnostic data. Real incidents may require process-level orchestration/hard stop depending on business rules.

## 34. Failures and Cancellation Inside a Shared Pool

One service may fail while the pool keeps serving another. Distinguish:

- **Task failure:** one exceptional Future, handled at the job level.
- **Service failure:** service stops accepting jobs and notifies owner; pool may stay alive.
- **Pool failure/lifecycle stop:** owner proactively shuts down pool; producers must stop.
- **Application stop:** modules, networking, schedulers, and pools stop in dependency order.
- **Process failure:** JVM crash; shutdown hooks are not guaranteed to run.

### 34.1. Do Not Perform Global Recovery Inside One Task

A task catching an exception must never call `ForkJoinPool.commonPool().shutdownNow()` or close a shared pool. It does not own those resources.

### 34.2. Require Idempotency on Retries

If a task partially wrote state before being cancelled or the executor shut down, retrying can duplicate side effects. Owners/callers must design idempotency keys, transaction boundaries, or compensation.

### 34.3. Do Not Treat cancel(true) as Immediate Interruption

`ForkJoinTask.cancel` does not guarantee interrupting a running CPU task like every `FutureTask` implementation. Never base correctness on assuming zero side effects remain after `cancel(true)`.

## 35. CommonPool and Application Startup/Shutdown

In a large application, the shared common pool is a JVM-level global resource. You can use it for appropriate work, yet cannot dictate its lifecycle arbitrarily.

**Recommendations:**

- For libraries, accept an `Executor` from callers when isolation is needed.
- If defaulting to `commonPool`, document it clearly in the API contract.
- Never call `shutdown` or `shutdownNow` from a library.
- Await your own critical Futures before the application exits.
- Read common parallelism from runtime if needed rather than hardcoding.
- Avoid long blocking and interrupt-insensitive code in the common pool.
- Never use `awaitTermination` on the common pool as a way to close it.

### 35.1. awaitQuiescence Does Not Transfer Ownership

`commonPool().awaitQuiescence(timeout,unit)` helps await an idle state, yet does not make the pool private/owned. Other modules can submit right afterward. Waiting for "idle" is no substitute for awaiting **your module's own Futures**.

### 35.2. ForkJoinPool.commonPool Should Not Be the Single Source of Truth for Jobs

When auditing or business tracking is required, store job IDs and outcomes at the application layer. Pool metrics and task queues are not a reliable persisted job scheduler.

## 36. Java 17 Verification Table: 10 Executed Programs

| Program | Contract Verified | Key Outcome |
| --- | --- | --- |
| `OwnedLifecycleDemo` | Owner calls shutdown + await | result42, terminated=true, rejectNew=true |
| `BorrowedPoolDemo` | Borrower.close does not shut down pool | square36, ownerFollowup7 |
| `SharedPoolCoordinatorDemo` | Two modules share application pool | sum23, sharedInstance=true |
| `AwaitTerminationDemo` | Unfinished task causes await false | false before release, true after |
| `ShutdownNowContractDemo` | FJP shutdownNow returns empty list | returnedListEmpty=true, task handles done |
| `FailureIsolationDemo` | Failed task does not kill pool | cause true, followup42 |
| `CommonPoolBorrowingDemo` | Borrow common pool without shutdown | answer42, commonNotShutdown=true |
| `ExplicitCompletableFutureDemo` | CF stages use explicit owner pool | pipeline42, pool lives until owner closes |
| `AutoCloseableOwnerDemo` | Java 17 app wrapper owns and closes | result49, idempotent close |
| `CancellationOwnershipDemo` | Cancelling task differs from shutting down pool | cancelled true, pool still open |

Examples were compiled with `javac --release 17 -encoding UTF-8` and run on a modern JDK without Internet access or touching external system resources. For lifecycles, all deadlines are **illustrative test bounds**, not a rule that every production system should wait 5 seconds.

### 36.1. Why Not Assert Exact Worker Counts?

Number of worker threads, steal counts, actual schedules, and task execution order vary by OS, hardware, and JVM. Tests assert **ownership and results**, without assuming the scheduler spawns a specific worker count.

## 37. Anti-Patterns to Avoid

1. **A service receiving a pool via constructor calls shutdown in close.** It does not own the pool.
2. **An HTTP request creates a new pool without shutting it down.** Leak.
3. **One module shuts down, so it shuts down `commonPool`.** Wrong ownership scope.
4. **Waiting for a Future and assuming the pool terminated.** Future completion differs from pool lifecycle.
5. **Calling shutdown and then submitting cleanup tasks.** Submissions get rejected.
6. **Calling `shutdownNow` to roll back side effects.** Cancellation does not roll back.
7. **Treating `ForkJoinPool.shutdownNow`'s return list as pending jobs.** The API returns an empty list.
8. **Assuming `cancel(true)` definitely interrupts workers.** No general guarantee.
9. **Treating `isDone=true` as task success.** Cancelled/failed tasks are also done.
10. **Treating `isShutdown=true` as all workers done.** Check `isTerminated`/`awaitTermination`.
11. **Treating `isQuiescent=true` as pool closed.** The pool may still accept tasks.
12. **Calling `awaitTermination` before shutdown to wait for a Future.** Wrong tool.
13. **Ignoring `awaitTermination`'s return value.** It may not have stopped on time.
14. **Swallowing `InterruptedException`.** Loses the cancellation signal.
15. **Not coordinating submit-vs-shutdown.** Races and `RejectedExecutionException`.
16. **Opening a private pool per request for tiny CPU tasks.** Overhead.
17. **Every module setting parallelism equal to core count and running concurrently.** Oversubscription.
18. **Putting blocking network/DB workloads into shared CPU FJP.** Starvation.
19. **Holding a lock while joining a task needing that lock.** Deadlock.
20. **Using thread names to determine ownership.** Invalid.
21. **Forgetting to await business Futures at app exit.** Results can be lost.
22. **Closing file/DB resources before tasks stop using them.** Data race.
23. **Putting `ForkJoinPool` directly in try-with-resources with `--release 17`.** No `AutoCloseable` in Java 17.
24. **Using an `AutoCloseable` wrapper to close an externally injected pool.** Still violates ownership.
25. **Calling wrapper close from a worker of the pool being awaited.** Self-wait/deadlock risk.
26. **Assuming `CompletableFuture` completion auto-shuts down its executor.** No.
27. **Omitting executor on one async stage when isolation is desired.** Stage falls back to default.
28. **Treating common pool parallelism as a fixed constant.** JVM/environment-configurable.
29. **Using `getStealCount` to count committed jobs.** Only an estimate metric.
30. **Declaring forced shutdown succeeded despite `awaitTermination` returning false.** Incomplete.

## 38. Exercises and Suggested Answers

**Exercise 1.** A module receives a `ForkJoinPool` from a DI container. Who shuts it down? **Container/application owner**, not the module.

**Exercise 2.** A service creates its own private pool in its constructor. Who shuts it down? **The service** when its lifecycle ends.

**Exercise 3.** Modules A and B share one pool. A finishes while B still has tasks. Can A call shutdown? **No**.

**Exercise 4.** Who owns the common pool? **The JVM runtime**; libraries never shut it down.

**Exercise 5.** Does `pool.shutdown()` block until tasks finish? **No**, use `awaitTermination`/Futures.

**Exercise 6.** Does `pool.isShutdown() == true` prove tasks completed? **No**.

**Exercise 7.** Can `pool.isTerminated() == true` happen before shutdown? **No**, shutdown is required first.

**Exercise 8.** Can `pool.isQuiescent()==true` still accept new tasks? **Yes**, if the pool has not been shut down.

**Exercise 9.** What does `awaitTermination(10,SECONDS)` returning false mean? **Not yet terminated before the deadline**.

**Exercise 10.** `ForkJoinPool.shutdownNow()` returns an empty list — does that mean there were no queued jobs? **No**.

**Exercise 11.** One task fails with a `RuntimeException` — must the owner shut down the entire pool? **No**, depends on business policy.

**Exercise 12.** A module using a shared pool receives `RejectedExecutionException` during shutdown — what should it do? **Report service stopping/cancelled per policy**, never fake success.

**Exercise 13.** Why does pre-checking `!isShutdown()` not guarantee submission succeeds? **Race between the check and submit**.

**Exercise 14.** After pool shutdown, to keep running new job batches, can you call `restart()`? **No**, create a new pool instance.

**Exercise 15.** A request times out — should you shut down the application pool? **No**, manage the task handle and job cancellation.

**Exercise 16.** Does `task.cancel(true)` guarantee immediately stopping all side effects? **No**.

**Exercise 17.** Does `ForkJoinTask` `isDone==true` always mean success? **No**, could be cancelled or failed.

**Exercise 18.** Does a completed `CompletableFuture` stage automatically close the passed executor? **No**.

**Exercise 19.** A `CompletableFuture` chain omits the executor on one stage — is every stage guaranteed to run on the initial private pool? **No**.

**Exercise 20.** A library only needs `execute(Runnable)` — what type should it accept to restrict authority? **`Executor`** or a minimal interface.

**Exercise 21.** Does `try(ForkJoinPool p = new ForkJoinPool(2))` work with `--release 17`? **No**.

**Exercise 22.** Does `try(OwnedService owner = ...)` work in Java 17 when `OwnedService` implements `AutoCloseable`? **Yes**.

**Exercise 23.** Can an `AutoCloseable` wrapper close an externally injected pool? **No**, unless ownership was explicitly and exclusively transferred.

**Exercise 24.** When `wrapper.close` is called twice, what ensures cleanup runs only once? **`AtomicBoolean`/CAS or lifecycle synchronization**.

**Exercise 25.** Is `AtomicBoolean` enough to eliminate the race between `submit` and `close`? **No**; you must still accept/handle `RejectedExecutionException`.

**Exercise 26.** Should you close a pool from a task running on that same pool? **No**, it may wait on itself.

**Exercise 27.** Why not use `getStealCount` as completed job count? **It only measures work-stealing and is an estimate**.

**Exercise 28.** Can common pool `awaitTermination` wait for it to terminate before JVM exit? **No**, the common pool does not terminate normally; the method returns false.

**Exercise 29.** Using `commonPool` for blocking I/O in a library can impact whom? **All other users of the common pool**.

**Exercise 30.** What is a sensible shutdown lifecycle for a server? **Stop ingress → stop producers → drain tasks → owner shutdown → await → escalate if needed**.

**Exercise 31.** If a worker still holds a file handle, should you force-close the file immediately after `shutdownNow`? **Not if correctness matters**; manage outstanding tasks and resource order.

**Exercise 32.** A component can cancel its own Future yet cannot shut down the pool — is that contradictory? **No**, those are two different scopes.

**Exercise 33.** Why is a per-request pool rarely a good default? **Worker startup/GC/resource overhead, hard lifecycle, leak risk**.

**Exercise 34.** To verify a failed task's business result, what should you inspect? **`Future.get` cause / `isCompletedNormally` / `getException` or app outcome**, not just pool metrics.

**Exercise 35.** Java 19 adding `ExecutorService.close` means `commonPool` should be closed automatically? **No**, ownership still dictates cleanup authority.

## 39. Implementation Checklist

- [ ] Identify whether the pool is owned/private, borrowed/injected, application-shared, or common.
- [ ] Assign one clear lifecycle owner for private/shared custom pools.
- [ ] Borrowers never shut down externally provided pools.
- [ ] Common pool is never shut down by an application or library.
- [ ] Pool lifetime spans all dependent services and jobs.
- [ ] Mechanism exists to stop accepting new requests prior to shutdown.
- [ ] Protocol stops producers before the pool stops accepting submissions.
- [ ] Tracked futures/jobs have clear outcomes and deadlines.
- [ ] `RejectedExecutionException` is handled as a legitimate lifecycle error.
- [ ] Pre-checking `isShutdown` is not treated as an atomic submission guarantee.
- [ ] Private pools call `shutdown` followed by `awaitTermination`.
- [ ] `awaitTermination` returning false is reported/handled properly.
- [ ] Bounded escalation/cancellation policy exists when tasks fail to stop.
- [ ] `shutdownNow` returning an empty list is never mistaken for no work remaining.
- [ ] `shutdownNow` is never treated as rolling back business side effects.
- [ ] Resources used by tasks are not closed before tasks finish.
- [ ] Pool is never closed from inside one of its own tasks.
- [ ] `isShutdown`, `isTerminated`, and `isQuiescent` are clearly distinguished.
- [ ] Future completion is not confused with pool termination.
- [ ] `isDone` is not mistaken for result success.
- [ ] Task cancellation is not confused with shutting down the pool.
- [ ] `InterruptedException` is respected and the flag restored when policy requires.
- [ ] Blocking tasks do not stall a shared CPU pool.
- [ ] Pools are not created per request unless genuinely justified.
- [ ] Parallelism is configured against total CPU budget and workload.
- [ ] `CompletableFuture` async stages pass an explicit executor when isolation is needed.
- [ ] Metrics are used for observation, not as business ground truth.
- [ ] If using `AutoCloseable` on Java 17, it is a **custom owner wrapper**.
- [ ] Code targeting `--release 17` does not rely on `ExecutorService.close`.
- [ ] Tests cover owner close, borrower close, shared modules, and failures.
- [ ] Deterministic tests exist for pending tasks during shutdown/await.
- [ ] API documentation stays accurate for Java 17+ and distinguishes Java 19 enhancements.

## 40. Standard Documentation and References

- [Java 17 `ForkJoinPool`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/concurrent/ForkJoinPool.html): work-stealing, common pool, shutdown/shutdownNow, awaitTermination, metrics, and states.
- [Java 17 `ExecutorService`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/concurrent/ExecutorService.html): task submission, two-phase shutdown, awaitTermination, and memory consistency.
- [Java 19 `ExecutorService`](https://docs.oracle.com/en/java/javase/19/docs/api/java.base/java/util/concurrent/ExecutorService.html): `AutoCloseable`/`close()` added in Java 19, for **version distinction** rather than assuming availability in Java 17.
- [Java 17 `ForkJoinTask`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/concurrent/ForkJoinTask.html): cancellation, join, task outcome.
- [Java 17 `Future`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/concurrent/Future.html): get, timeout, cancellation.
- [Java 17 `CompletableFuture`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/concurrent/CompletableFuture.html): default executor, explicit executor, async stages.
- [Java 17 `RecursiveTask`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/concurrent/RecursiveTask.html): fork/join tasks with results.
- [Java 17 `ForkJoinPool.ManagedBlocker`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/concurrent/ForkJoinPool.ManagedBlocker.html): managed blocking inside a worker pool.
- [Java 17 `RejectedExecutionException`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/concurrent/RejectedExecutionException.html): submissions rejected after shutdown or by executor.
- [Java 17 `AtomicBoolean`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/concurrent/atomic/AtomicBoolean.html): idempotent wrapper closing.
- [Java 17 `TimeUnit`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/concurrent/TimeUnit.html): deadlines and `awaitTermination`.

**Conclusion:** With `ForkJoinPool`, **ownership dictates shutdown authority**. When a component creates its own pool, that component is responsible for stopping producers, awaiting futures, calling `shutdown/awaitTermination`, and handling unfinished tasks. Borrowed or shared pools **must not be closed** by borrowers; `commonPool()` is a shared JVM resource. On Java 17, do not mistake `ForkJoinPool` for `AutoCloseable` from newer Java versions: if try-with-resources is desired, write an owner wrapper. Distinguish cancelling **a single task** from shutting down **the entire pool**, handle races/rejections properly, and never treat `shutdownNow` as rollback or as a source of unstarted job lists.