# shutdown, shutdownNow, and awaitTermination

`ExecutorService` manages the acceptance and execution of tasks on worker threads. When the application no longer needs an executor, **its lifecycle must be closed intentionally**: stop accepting new work, give already-submitted work a chance to complete, and if necessary request stopping currently running work. Three commonly used methods are `shutdown()`, `shutdownNow()`, and `awaitTermination(...)`.

- `shutdown()` initiates an **orderly shutdown**: accepts no new tasks, but continues processing already-submitted tasks.
- `shutdownNow()` requests an **immediate best-effort stop**: attempts to interrupt running tasks and returns tasks that have not started.
- `awaitTermination(timeout, unit)` waits for the executor to terminate within the specified deadline; this method itself **does not initiate shutdown**.

This lesson belongs to the **Executor** chapter of the `JAVA_VERSION_JAVA5` module. The APIs above are foundational to Java Concurrency since Java 5 and are still used in modern Java. The lesson focuses on coordinating these three methods, handling interrupts, avoiding worker thread leaks, and choosing how to close an executor by JDK version.

## 1. Why Must Executor Lifecycle Be Managed?

An executor typically owns a group of worker threads and may hold a queue of waiting tasks. If an application creates an executor without closing it when no longer used, workers can remain alive, hold resources, and make it hard for the application to exit.

Example:

```java
ExecutorService executor = Executors.newFixedThreadPool(4);
executor.submit(() -> performWork());
```

After submitting the task, the executor remains capable of accepting work and managing workers. Completing a `Future` does not mean the executor closes automatically. The component that created and owns the executor must define **when to stop accepting tasks** and **how to wait for workers to terminate**.

Situations requiring closing an executor:

- The application or service begins shutting down.
- A component reaches the end of its lifecycle and no longer needs its dedicated pool.
- A batch job has finished submitting all work.
- A temporary executor was created to process one stage of work.

If an executor is injected externally or shared among multiple components, a consuming component **should not arbitrarily call shutdown**. Lifecycle belongs to the component that owns the executor; if one consumer closes a shared executor, other consumers may hit `RejectedExecutionException`.

## 2. Lifecycle States to Visualize

The lifecycle can be conceptually modeled as follows:

```text
                         shutdown()
        RUNNING ----------------------------> SHUTDOWN
          |                                      |
          | shutdownNow()                       | Tất cả task đã nhận
          v                                      | hoàn tất, queue rỗng
      STOP REQUESTED                             v
          |                                  TERMINATED
          | Các task đang chạy thực sự
          | kết thúc sau interrupt/yêu cầu dừng
          +------------------------------------>
```

This is a conceptual diagram, not the full internal state names of every `ExecutorService` implementation.

Two commonly used queries:

| API | Meaning |
| --- | --- |
| `isShutdown()` | Returns `true` after `shutdown()` or `shutdownNow()` has been called |
| `isTerminated()` | Returns `true` once the executor has shut down and all tasks have completed |

`isShutdown()` does not mean workers have stopped. Immediately after calling `shutdown()`, the executor is usually already in the shutdown state yet still running submitted tasks. Only when `isTerminated()` returns `true` can you conclude that the executor has terminated.

## 3. `shutdown()`: Stop Accepting New Tasks, Complete Submitted Tasks

`shutdown()` initiates an orderly shutdown:

1. The executor rejects new tasks submitted after shutdown time.
2. Tasks accepted earlier still get a chance to execute.
3. The executor terminates once accepted tasks finish and no running tasks remain.

```java
ExecutorService executor = Executors.newFixedThreadPool(2);

executor.submit(() -> System.out.println("Task A"));
executor.submit(() -> System.out.println("Task B"));

executor.shutdown();

System.out.println(executor.isShutdown()); // true
// Hai task đã gửi vẫn được xử lý.
```

`shutdown()` **does not wait** for tasks to finish. It only initiates the closing process. If waiting is needed, also call `awaitTermination(...)`.

After shutdown, new `execute(...)` or `submit(...)` calls are usually rejected with `RejectedExecutionException`. Therefore, order your steps: submit all work first, then shut down.

Calling `shutdown()` multiple times is safe under the API contract; subsequent calls do not restart the executor and do not make it accept new tasks.

## 4. `shutdownNow()`: Best-Effort Stop Request

`shutdownNow()` attempts to stop ongoing activity:

- Stops accepting new tasks.
- Attempts to interrupt worker threads executing tasks.
- Stops processing tasks waiting in the queue.
- Returns the list of tasks that have not started executing.

```java
ExecutorService executor = Executors.newFixedThreadPool(2);

executor.submit(() -> {
    while (!Thread.currentThread().isInterrupted()) {
        doOneUnitOfWork();
    }
});

List<Runnable> neverStarted = executor.shutdownNow();
System.out.println("Task chưa chạy: " + neverStarted.size());
```

The name `shutdownNow` easily gives the impression that every task stops instantaneously, but that is **not a guarantee**. The executor usually sends an interrupt to workers; tasks must cooperate with interruption. A task that ignores interrupts, is stuck in an uninterruptible operation, or waits on external resources may continue running.

The return value is the `Runnable` instances that have not started. For tasks submitted via `submit`, elements in the list may be internal wrappers such as `FutureTask`, not necessarily the exact original object the application passed in.

**Key point:** `shutdownNow()` does not wait for workers to actually terminate. To wait, `awaitTermination(...)` is still needed.

## 5. `awaitTermination(...)`: Bounded Wait for Executor Termination

Signature:

```java
boolean awaitTermination(long timeout, TimeUnit unit)
    throws InterruptedException;
```

The method waits at most the given deadline for the executor to terminate:

- Returns `true` if the executor terminated before time expired.
- Returns `false` if time expired before the executor terminated.
- Throws `InterruptedException` if the waiting thread is interrupted.

```java
executor.shutdown();

boolean terminated =
    executor.awaitTermination(30, TimeUnit.SECONDS);

if (terminated) {
    System.out.println("Executor đã kết thúc");
} else {
    System.out.println("Executor vẫn còn task");
}
```

`awaitTermination(...)` does not call `shutdown()` itself. If the executor is still accepting tasks, it may keep running and have no reason to terminate. The usual pattern is **call shutdown first, then wait**.

Use a finite timeout when stopping a service so the application can transition to a fallback policy if tasks do not finish on time. Waiting indefinitely can hang the shutdown process if a task never terminates.

## 6. Pattern: Graceful Shutdown First, Then Forced Shutdown

A pattern commonly used in applications is:

1. Call `shutdown()` to let accepted tasks finish.
2. Wait for a duration.
3. If not terminated, call `shutdownNow()` to request stopping.
4. Wait another duration to confirm status.

```java
import java.util.concurrent.ExecutorService;
import java.util.concurrent.TimeUnit;

public final class ExecutorShutdown {
    private ExecutorShutdown() {
    }

    public static void shutdownAndAwaitTermination(
            ExecutorService executor) {
        executor.shutdown();
        try {
            if (!executor.awaitTermination(30, TimeUnit.SECONDS)) {
                executor.shutdownNow();
                if (!executor.awaitTermination(30, TimeUnit.SECONDS)) {
                    System.err.println("Executor chưa kết thúc sau yêu cầu dừng");
                }
            }
        } catch (InterruptedException e) {
            executor.shutdownNow();
            Thread.currentThread().interrupt();
        }
    }
}
```

This is a two-phase coordination pattern:

- **Graceful phase:** allows accepted tasks to complete naturally within 30 seconds.
- **Forced phase:** if the deadline passes, sends an interrupt request and waits up to another 30 seconds.

If the second wait still returns `false`, the executor still has unfinished tasks. Do not report that the pool has stopped; record the status, investigate blocking tasks, and apply an appropriate operational policy.

The example above uses illustrative timeouts. In a real service, deadlines should derive from the application's shutdown budget, the deployment platform's termination window, and limits for each work type.

## 7. Handling Interrupts Properly

`awaitTermination(...)` can throw `InterruptedException`. When this exception is thrown, the waiting thread's interrupt status has already been cleared. If the method cannot propagate the exception to the caller, usually **restore the interrupt flag**:

```java
try {
    if (!executor.awaitTermination(20, TimeUnit.SECONDS)) {
        executor.shutdownNow();
    }
} catch (InterruptedException e) {
    executor.shutdownNow();
    Thread.currentThread().interrupt();
}
```

There are two valid options depending on the method's contract:

- Declare `throws InterruptedException` and let the caller decide.
- Catch the exception, perform needed cleanup, and then call `Thread.currentThread().interrupt()` so the signal is not lost.

Do not catch `InterruptedException` and ignore it. An interrupt is a cooperative signal indicating the thread should stop waiting or begin terminating.

### Tasks Must Also Cooperate with Interrupts

`shutdownNow()` cannot force an arbitrary task to stop immediately. Long-running tasks should check for interrupts or use blocking APIs that support interruption:

```java
Runnable worker = () -> {
    try {
        while (!Thread.currentThread().isInterrupted()) {
            doOneUnitOfWork();
        }
    } catch (RuntimeException e) {
        reportFailure(e);
        throw e;
    } finally {
        releaseResources();
    }
};
```

If a task calls `Thread.sleep`, `BlockingQueue.take`, or another interruptible operation, it may receive `InterruptedException`. When the task cannot propagate the exception further, it can restore the interrupt flag and exit:

```java
Runnable pollingWorker = () -> {
    try {
        while (true) {
            String message = queue.take();
            process(message);
        }
    } catch (InterruptedException e) {
        Thread.currentThread().interrupt();
        // Thoát vòng lặp và để finally thực hiện cleanup.
    } finally {
        closeResources();
    }
};
```

Do not use `Thread.stop()` to force-stop workers. This API is deprecated because it can stop a thread at an arbitrary moment, corrupting data invariants.

## 8. Unstarted Tasks and Corresponding `Future`s

`shutdownNow()` returns the list of unstarted `Runnable` instances. An important detail is that **an unstarted task does not necessarily have its `Future` in a completed or cancelled state**.

For example, a task submitted via `submit(Callable)` is typically wrapped in a `FutureTask`. If the task sits in the queue and is drained by `shutdownNow()`, the `Future` held by the caller may remain incomplete. Calling `get()` then could wait forever without additional handling.

If the application needs to guarantee every `Future` reaches a terminal state, track submitted futures and cancel incomplete ones when shutdown policy requires:

```java
List<Future<?>> futures = new ArrayList<>();

for (Callable<Result> task : tasks) {
    futures.add(executor.submit(task));
}

// Khi cần dừng:
List<Runnable> neverStarted = executor.shutdownNow();

for (Future<?> future : futures) {
    if (!future.isDone()) {
        future.cancel(false);
    }
}
```

The snippet above illustrates finalizing the state of pending futures. `cancel(false)` does not interrupt running tasks; if policy requires interruption, `cancel(true)` can be used. Consider the race between completing tasks and cancellation, as well as side effects of already-started tasks.

Do not assume the list returned by `shutdownNow()` is sufficient to determine all unfinished work. Applications should keep a registry or task-tracking mechanism if accurate business status reporting is required.

## 9. Distinguishing Executor Shutdown from Cancelling One Task

Closing an executor and cancelling a `Future` have two different scopes:

| Operation | Scope | Meaning |
| --- | --- | --- |
| `executor.shutdown()` | Entire executor | Stops accepting new tasks; continues accepted tasks |
| `executor.shutdownNow()` | Entire executor | Requests stopping workers and returns unstarted tasks |
| `future.cancel(false)` | One task represented by Future | Requests task cancellation; does not request interrupting running thread |
| `future.cancel(true)` | One task represented by Future | Requests task cancellation and may interrupt running thread |
| `executor.awaitTermination(...)` | Entire executor | Waits for executor termination |
| `future.get()` | One task | Waits for task result |

If only one specific task is no longer needed, you can cancel that task's `Future` without closing a shared executor. Only when an entire component ends and the executor is owned by that component should you shut down the executor.

## 10. `ExecutorService.close()` in Modern Java

Starting in **Java 19**, `ExecutorService` implements `AutoCloseable`, so try-with-resources can be used:

```java
try (ExecutorService executor = Executors.newFixedThreadPool(2)) {
    Future<Integer> future = executor.submit(() -> 20 + 22);
    System.out.println(future.get()); // 42
}
```

Upon leaving the `try` block, `close()` initiates an orderly shutdown and **waits for submitted tasks to complete**. If the closing thread is interrupted while waiting, the close mechanism requests a stronger stop, continues waiting, and restores the thread's interrupt status according to the API contract.

Try-with-resources helps avoid forgetting to close an executor on normal or exception paths. However:

- Only usable on JDK 19 and above; projects supporting older JDKs must use `shutdown()` and `awaitTermination(...)`.
- `close()` can wait a long time if tasks do not finish. Tasks must have time bounds, support interruption, or have ways to release resources.
- If a custom timeout policy and warning when the executor has not stopped are needed, closing explicitly with `shutdown/awaitTermination/shutdownNow` gives finer control.
- Do not close a shared executor not owned by the current component.

`close()` does not alter the contracts of `Runnable`, `Callable`, or `Future`; it is a more convenient way to manage executor lifecycles in modern JDKs.

## 11. Choosing Timeouts and Stop Policies by Work Type

Do not use an arbitrary timeout for every executor. Base it on the type of work:

| Task Type | Typically Suitable Policy |
| --- | --- |
| Short, CPU-bound tasks | Graceful shutdown with sufficient timeout; tasks should check interrupts at work boundaries |
| I/O with timeouts | Configure timeouts in I/O APIs; on shutdown, interrupt and wait for cleanup |
| Workers reading `BlockingQueue` | Interrupt or explicit termination signal to exit `take()` |
| Transactional tasks needing completion | Allow a graceful phase long enough to complete or roll back per contract |
| Tasks that may hang on external services | Timeouts on client/network and bounded forced shutdown |
| Long-lived periodic tasks | Cancel schedules, stop accepting new work, and release resources per scheduler policy |

`awaitTermination` only measures how long to wait for the executor to terminate; it does not impose a timeout on individual tasks. If a task makes an HTTP call with no timeout, the executor may fail to terminate even after `shutdownNow()`. Timeouts must be placed on the potentially long-waiting operation itself.

## 12. Common Mistakes

| Mistake | Why It Is Wrong | Fix |
| --- | --- | --- |
| Calling only `shutdown()` and assuming workers have stopped | `shutdown()` does not wait for tasks to finish | Call `awaitTermination(...)` when confirmation is needed |
| Calling `awaitTermination()` without shutting down | Executor may still accept tasks and remain alive | Call `shutdown()` first |
| Using `shutdownNow()` as an immediate force-kill command | Interruption is a cooperative mechanism | Design tasks that support interruption and timeouts |
| Not checking the result of `awaitTermination` | Executor may still not be terminated on timeout | Handle the `false` branch, usually requesting `shutdownNow()` |
| Swallowing `InterruptedException` | Loses the current thread's stop signal | Propagate or restore interrupt |
| Not managing waiting tasks after `shutdownNow()` | Corresponding `Future` may remain incomplete | Track and cancel futures according to policy |
| Each component shutting down a shared pool | Breaks task submission for other components | Clearly identify the executor's owner |
| Waiting indefinitely when stopping a service | Hung tasks can prevent the application from exiting | Use timeouts and a forced shutdown policy |
| Assuming `shutdownNow()` freed all resources | Tasks may ignore interrupts or wait on I/O | Put timeouts on I/O, clean up, and monitor workers |
| Using deprecated forced thread-stopping APIs | Can leave shared state inconsistent | Use cooperative cancellation and interrupts |

## 13. Practice Exercises

### Exercise 1: Predicting State

```java
ExecutorService executor = Executors.newSingleThreadExecutor();
executor.submit(() -> performWork());
executor.shutdown();

System.out.println(executor.isShutdown());
System.out.println(executor.isTerminated());
```

**Question:** Can you assert that both lines print `true` immediately after `shutdown()`?

**Answer:** No. `isShutdown()` is `true` after shutdown begins. `isTerminated()` is `true` only once tasks have completed and the executor has terminated; right after shutdown, the task may still be running.

### Exercise 2: Choosing Methods

A service needs to stop accepting new tasks, yet give currently processing tasks 20 seconds to complete. Which API should it start with?

**Answer:** `shutdown()`, followed by `awaitTermination(20, TimeUnit.SECONDS)`. If it returns `false`, apply the next policy, typically `shutdownNow()` and another bounded wait.

### Exercise 3: Why Didn't the Task Stop?

A worker runs an infinite loop without checking interrupts. The application calls `shutdownNow()`, yet `awaitTermination` still returns `false`.

**Answer:** `shutdownNow()` only attempts to interrupt workers; tasks must cooperate. Add checks for `Thread.currentThread().isInterrupted()`, use appropriate interruptible operations, and ensure cleanup.

### Exercise 4: Who Has Permission to Shut Down?

An executor is created at the application layer and injected into three services. One service finishes handling a request and calls `shutdown()`.

**Answer:** Wrong ownership. Services merely using a shared executor must not close it. The layer that creates and manages the executor's lifecycle is responsible for shutting it down when the whole application or owning scope ends.

### Exercise 5: `Future` of an Unstarted Task

A task submitted via `submit()` is sitting in the queue. `shutdownNow()` returns that task in the unstarted list. Can you assume `Future.get()` will throw `CancellationException`?

**Answer:** No. A task removed from the queue has not necessarily transitioned its `Future` to the cancelled state. If every future needs to terminate, the application must track and cancel pending futures according to its policy.

## 14. Rules for Applying in Modern Java

1. Call `shutdown()` when you want to **stop accepting new tasks while finishing already-submitted tasks**.
2. Use `awaitTermination(timeout, unit)` for a bounded wait and check the `true/false` result; this method does not shut down by itself.
3. Use `shutdownNow()` as a best-effort stop request; tasks must support interruption and release resources.
4. When interrupted while waiting, perform necessary cleanup and then propagate or restore the interrupt flag.
5. Track tasks and `Future`s if you need to guarantee unstarted work also reaches an explicit terminal state.
6. Only the component owning an executor decides when to close it; consumers of a shared pool must not arbitrarily shut it down.
7. On JDK 19+, `ExecutorService` can be used in try-with-resources; on older JDKs, use explicit shutdown and await termination.
8. Set timeouts on I/O operations or resources that can hang; `awaitTermination`'s timeout does not automatically stop a stuck task.

Properly managing executors is part of concurrency design, not just cleanup. Coordinating **graceful shutdown**, **bounded forced shutdown**, and **termination confirmation** helps applications stop accepting new work, handle existing tasks under a clear policy, and avoid leaving worker threads alive past their intended lifecycle.
