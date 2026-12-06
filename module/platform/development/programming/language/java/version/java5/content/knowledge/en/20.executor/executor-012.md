# Ownership and Responsibility for Closing ExecutorService

`ExecutorService` manages the acceptance and execution of asynchronous tasks. Creating a thread pool and calling `submit()` is only part of the operational responsibility; the application must also decide **who owns the executor, when to stop accepting new work, how to handle accepted tasks, and how to wait for resources to terminate**.

An executor not closed at the right time can keep worker threads alive after the application appears to have stopped; with the default thread factory, workers are non-daemon and can prevent the process from exiting. An executor can also hold onto resources longer than needed or continue executing work while dependent services have already been closed. Conversely, a component arbitrarily calling `shutdown()` on a shared executor can break other components that still need to submit tasks.

`ExecutorService`, `shutdown()`, `shutdownNow()`, and `awaitTermination()` have existed since Java 5. They remain foundational APIs in modern Java. Since Java 19, `ExecutorService` also implements `AutoCloseable` and provides `close()`, enabling try-with-resources for executors with clear ownership scope.

## 1. What Is Executor Ownership?

**The owner** is the component responsible for creating or taking lifecycle management ownership of the executor, deciding when to stop accepting tasks, and performing shutdown when the usage scope ends. A component that merely **borrows** an executor to submit tasks does not implicitly have the right to close it.

A useful design rule:

- A component creating an executor for a specific scope is usually responsible for closing it.
- A component receiving an executor externally via constructor or dependency injection only uses the executor per contract; it does not arbitrarily call shutdown unless ownership was transferred.
- An application-level or container-level component typically manages shared executors and closes them when the application stops.
- Every executor needs **one clear lifecycle owner**. Multiple components thinking they are the owner often leads to premature shutdown or unintended repeated closing.

### 1.1. Example of Ownership Boundaries

```text
ApplicationRuntime (owner)
  |
  | creates and closes
  v
ExecutorService (shared worker pool)
  |
  +----> OrderService (borrower: submit task)
  |
  +----> ReportService (borrower: submit task)
  |
  +----> NotificationService (borrower: submit task)

Application stops:
  stop accepting requests
       -> stop task producers
       -> shutdown executor once
       -> await / escalate if needed
       -> close dependent resources
```

`OrderService`, `ReportService`, and `NotificationService` share one executor but do not own it. If `OrderService` calls `shutdown()` after handling a request, the remaining services can receive `RejectedExecutionException` when continuing to submit.

### 1.2. Creating and Using an Executor Does Not Equal Ownership

The following snippets have two different contracts:

```java
// Thành phần tự tạo executor và tự chịu trách nhiệm đóng.
ExecutorService owned = Executors.newFixedThreadPool(4);

// Thành phần nhận executor từ nơi quản lý vòng đời.
final class ReportService {
    private final ExecutorService executor;

    ReportService(ExecutorService executor) {
        if (executor == null) {
            throw new NullPointerException("executor");
        }
        this.executor = executor;
    }

    Future<String> generate() {
        return executor.submit(new Callable<String>() {
            public String call() {
                return "report-ready";
            }
        });
    }
}
```

`ReportService` has no method to close the executor because it only borrows the resource. The owner at the composition root or application lifecycle decides when to shut down after producers have stopped submitting work.

## 2. Key Lifecycle States

The `ExecutorService` lifecycle can be viewed across three conceptual states:

| State | Meaning | New Tasks |
| --- | --- | --- |
| Active | Accepts tasks per executor policy | Can be accepted |
| Shut down | Stopped accepting new tasks; already-accepted tasks can continue | Rejected |
| Terminated | All tasks completed after shutdown and the executor has finished | Rejected |

Two inspection methods are not the same:

- `isShutdown()` returns `true` after `shutdown()` or `shutdownNow()` has been called, even if running tasks have not finished yet.
- `isTerminated()` returns `true` only once the executor has shut down **and** all tasks have completed.

Therefore, `isShutdown() == true` does not prove the thread pool has stopped completely.

## 3. Distinguishing shutdown, shutdownNow, and awaitTermination

These three methods have distinct roles; understanding them properly is central to lifecycle management.

| API | Behavior | Waits for Tasks to Finish? | Result |
| --- | --- | --- | --- |
| `shutdown()` | Stops accepting new tasks; continues executing already-accepted tasks | No | `void` |
| `shutdownNow()` | Attempts to stop running tasks via interrupt and stops processing waiting tasks | No | List of unstarted `Runnable`s |
| `awaitTermination(timeout, unit)` | Waits for the executor to terminate after shutdown | Yes, up to the specified time | `true` if terminated, `false` if time expired |

### 3.1. shutdown: Close Acceptance, Allow Draining

`shutdown()` is the right choice when the application needs a **graceful shutdown**:

```java
ExecutorService executor = Executors.newFixedThreadPool(4);

executor.submit(new Runnable() {
    public void run() {
        processOrder();
    }
});

executor.shutdown();
```

After `shutdown()`:

- New `submit`/`execute` calls are rejected with `RejectedExecutionException`.
- Previously accepted tasks are allowed to run to completion.
- Calling `shutdown()` returns without waiting for all tasks to finish.
- `awaitTermination()` can be called to wait for the executor to terminate.

`shutdown()` does not mean "cancel all tasks", nor does it mean "all tasks are done".

### 3.2. shutdownNow: Early Stop Request, Not Forced Termination

`shutdownNow()` is a stronger stop request:

- Stops accepting new tasks.
- Attempts to interrupt threads executing tasks.
- Drains and returns tasks that have not started executing.
- Does not wait for running threads to finish.

Interruption is a **cooperative request**. If a task ignores interrupts or is running code unresponsive to interrupts, the executor may remain un-terminated after `shutdownNow()`.

Example of a task responding properly to interrupts:

```java
Runnable worker = new Runnable() {
    public void run() {
        try {
            while (!Thread.currentThread().isInterrupted()) {
                doOneUnitOfWork();
            }
        } finally {
            releaseTaskResources();
        }
    }
};
```

If a task waits in a method that throws `InterruptedException`, handle it deliberately:

```java
Runnable worker = new Runnable() {
    public void run() {
        try {
            while (hasMoreWork()) {
                String item = queue.take();
                process(item);
            }
        } catch (InterruptedException ex) {
            Thread.currentThread().interrupt();
            // Rời tác vụ sau khi khôi phục trạng thái interrupt.
        } finally {
            releaseTaskResources();
        }
    }
};
```

Do not swallow `InterruptedException` and keep looping as if nothing happened. If the current layer cannot propagate the exception upward, typically restore the interrupt status with `Thread.currentThread().interrupt()` and exit or transition to an appropriate stop state.

### 3.3. awaitTermination: Waiting and Checking the Result

`awaitTermination()` is called after a shutdown request to wait for the executor to terminate:

```java
executor.shutdown();

boolean terminated = executor.awaitTermination(
        30,
        TimeUnit.SECONDS
);

if (!terminated) {
    System.out.println("Executor has not terminated yet");
}
```

The method returns `true` when the executor terminated within the wait time; returns `false` when the timeout expired. It can throw `InterruptedException` if the waiting thread is interrupted.

`awaitTermination()` does not call `shutdown()` itself and does not automatically cancel tasks on timeout. The caller must decide the next step.

## 4. Time-Bounded Graceful Shutdown Procedure

A commonly used procedure:

1. Stop accepting new requests or work at the application layer.
2. Stop producers that are submitting tasks to the executor.
3. Call `shutdown()` to reject new tasks while letting accepted tasks run to completion.
4. Call `awaitTermination()` with an appropriate deadline.
5. If the deadline expires, call `shutdownNow()` to request interruption and obtain the list of unstarted tasks.
6. Wait an additional bounded period for tasks to react to interruption.
7. Record cases where the executor still has not stopped; do not pretend shutdown completed.

Example helper usable from Java 5:

```java
import java.util.List;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.TimeUnit;

public final class ExecutorShutdown {
    private ExecutorShutdown() {
    }

    public static boolean shutdownAndAwaitTermination(
            ExecutorService executor,
            long timeout,
            TimeUnit unit) {
        executor.shutdown();
        try {
            if (executor.awaitTermination(timeout, unit)) {
                return true;
            }

            List<Runnable> neverStarted = executor.shutdownNow();
            if (!neverStarted.isEmpty()) {
                System.err.println(
                        "Tasks never started: " + neverStarted.size());
            }

            return executor.awaitTermination(timeout, unit);
        } catch (InterruptedException ex) {
            executor.shutdownNow();
            Thread.currentThread().interrupt();
            return false;
        }
    }
}
```

The boolean return indicates whether the executor terminated during the wait procedure. If it returns `false`, the caller must record an incomplete shutdown and decide the next operational policy. You should not proceed to close resources that still-running tasks need to use.

The `neverStarted` list contains `Runnable` instances that had not started at the time of `shutdownNow()`. If this work must be preserved, the application needs a durable storage mechanism or to return them to an owner-managed queue. Do not assume every element in the list has the exact implementation class the caller submitted; the executor may use wrappers like `FutureTask`.

### 4.1. Why Must There Be Two Wait Intervals?

The first wait interval lets tasks finish naturally. If they do not finish in time, `shutdownNow()` sends an interrupt signal so cooperative tasks stop. The second wait interval gives threads time to respond and release resources.

If you omit the second wait, the function could return immediately after sending interrupts; the caller would not know whether workers terminated or are still running. If you omit checking the boolean, the program could close databases/clients while tasks are still using them.

### 4.2. Timeouts Must Derive from the Operational Contract

No single timeout fits every application. Base it on:

- Maximum time a valid task needs to complete.
- Shutdown deadline of the application/container/orchestrator.
- Time needed to flush or commit data.
- Safe cancellability of tasks.
- Impact if an in-flight task is interrupted mid-way.

Too short a timeout aborts valid tasks; too long a timeout can prolong deployments or restarts. Choose according to SLA and work recovery capabilities.

## 5. Only the Owner Closes a Shared Executor

An example separating ownership:

```java
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;

final class EmailService {
    private final ExecutorService executor;

    EmailService(ExecutorService executor) {
        this.executor = executor; // Mượn, không sở hữu.
    }

    Future<?> sendAsync(final String address) {
        return executor.submit(new Runnable() {
            public void run() {
                sendEmail(address);
            }
        });
    }

    private void sendEmail(String address) {
        // Gửi email theo implementation của ứng dụng.
    }
}

final class ApplicationRuntime {
    private final ExecutorService executor =
            Executors.newFixedThreadPool(4);
    private final EmailService emailService =
            new EmailService(executor);

    EmailService emailService() {
        return emailService;
    }

    void stop() {
        boolean terminated = ExecutorShutdown.shutdownAndAwaitTermination(
                executor, 30, java.util.concurrent.TimeUnit.SECONDS);
        if (!terminated) {
            // Ghi nhận shutdown chưa hoàn tất; chưa đóng dependency
            // mà các task còn chạy có thể vẫn cần dùng.
        }
    }
}
```

`ApplicationRuntime` creates the executor and is its owner, so it is responsible for stopping it. `EmailService` only submits tasks; it does not close the executor in a method like `sendAsync()` or an arbitrary `close()` if the contract does not transfer ownership.

### 5.1. Executors Injected from a Container

In applications using dependency injection or lifecycle-managing frameworks:

- The container may create the executor and configure thread factory, pool size, queue, and metrics.
- Beans/services receiving the injected executor only use it.
- Lifecycle hooks or container shutdown manage stopping producers, shutting down, and awaiting the executor.
- Do not call `shutdown()` from a request handler or a bean that does not own the executor.

If an API needs to let callers pass a caller-managed executor, state that clearly in documentation and configuration naming/types. Avoid a constructor that accepts an executor while silently assuming shutdown authority unknown to the caller.

### 5.2. Avoid Creating an Executor per Request

A leak-prone pattern:

```java
void handleRequest() {
    ExecutorService executor = Executors.newFixedThreadPool(4);
    executor.submit(new Runnable() {
        public void run() {
            processRequest();
        }
    });
    // Không shutdown và không giữ owner để đóng.
}
```

Each request creates a new pool; if unclosed, threads and resources can outlive the request. Even if calling `shutdown()` right after `submit()`, creating a separate pool per request is rarely good load-management design. Normally, an executor is created at application scope or on a component with a clear lifecycle and reused.

## 6. New Tasks Are Rejected After Shutdown

After an executor begins shutting down, new `execute()` or `submit()` commands are not accepted:

```java
ExecutorService executor = Executors.newSingleThreadExecutor();
executor.shutdown();

try {
    executor.submit(new Runnable() {
        public void run() {
            process();
        }
    });
} catch (java.util.concurrent.RejectedExecutionException ex) {
    // Executor đã ngừng nhận tác vụ.
}
```

`RejectedExecutionException` is part of the contract to handle at submission boundaries. Do not catch and ignore the exception if callers need to know work was not accepted.

With `ThreadPoolExecutor`, rejection can also happen due to resource/queue-limit policies or rejection handlers. Therefore, not every `RejectedExecutionException` means "the application is shutting down"; record the exact status and rejection policy.

### 6.1. Stopping Producers Before Shutdown

If producers continue submitting while the owner calls shutdown, some tasks may be accepted before shutdown while others are rejected. This is a race at **the work-acceptance boundary**.

The shutdown procedure should block new requests first, wait for active handlers to finish or transition state, and only then shut down the executor. If the system allows rejecting incoming requests during the stop phase, return an explicit error or retry status to callers.

## 7. Shutdown and Future: Do Not Confuse a Stopped Executor with Collected Results

`shutdown()` lets accepted tasks finish, yet does not automatically call `Future.get()` to collect results or exceptions of individual tasks.

```java
ExecutorService executor = Executors.newFixedThreadPool(2);
Future<Integer> future = executor.submit(new Callable<Integer>() {
    public Integer call() {
        return 42;
    }
});

executor.shutdown();

try {
    Integer result = future.get();
    System.out.println(result);
} catch (java.util.concurrent.ExecutionException ex) {
    // Task đã chạy nhưng thất bại.
} catch (InterruptedException ex) {
    Thread.currentThread().interrupt();
}
```

`awaitTermination()` only reports that the executor has terminated; it does not rethrow exceptions from submitted tasks. If you need to know whether a task succeeded or failed, track its `Future` and call `get()` per application policy.

### 7.1. cancel Does Not Replace shutdown

- `Future.cancel(false)` requests cancellation if the task has not started; does not request interrupting a running task.
- `Future.cancel(true)` may request interrupting the thread running the task.
- `cancel()` targets a specific task; `shutdown()` affects acceptance and the entire executor's lifecycle.
- Tasks must cooperate with interruption if fast stopping and proper resource cleanup are required.

If a task is cancelled, `Future.get()` may throw `CancellationException`. If a task fails during execution, `get()` throws `ExecutionException`. These states must be distinguished when summarizing shutdown outcomes.

### 7.2. Tasks Submitted Yet Drained from Queue by shutdownNow

`shutdownNow()` returns unstarted tasks. If a task was submitted via `submit()`, the executor usually places a wrapper like `FutureTask` into the work queue. When the wrapper is drained and not executed, the corresponding `Future` may not automatically transition to cancelled.

If the application needs to wait on or report status for every future, it must maintain a future list and dedicated cancellation policy; do not assume calling `shutdownNow()` alone causes every `Future.get()` to finish. In particular, do not wait indefinitely on the future of a task removed from the queue yet never completed/cancelled.

## 8. try-with-resources with ExecutorService Starting in Java 19

Starting in Java 19, `ExecutorService` extends `AutoCloseable` and provides `close()`. Therefore try-with-resources can be used:

```java
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;

class ScopedExecutor {
    public static void main(String[] args) throws Exception {
        try (ExecutorService executor =
                     Executors.newFixedThreadPool(2)) {
            Future<Integer> result = executor.submit(() -> 6 * 7);
            System.out.println(result.get()); // 42
        }
        // close() đã thực hiện orderly shutdown và chờ executor kết thúc.
    }
}
```

`close()` performs an orderly shutdown and waits for submitted tasks to finish, after which the executor is terminated. If the thread calling `close()` is interrupted while waiting, the method continues waiting until completion and then restores the thread's interrupt status per the API contract.

This is a clean option for an executor **created and owned right within a short lexical scope**. Two points to remember:

- `close()` takes no timeout. If tasks never finish or do not cooperate with stopping mechanisms, leaving try-with-resources can wait a very long time.
- Do not use try-with-resources to close a shared executor owned by a container or another component; closing a borrowed resource breaks the owner's contract.

From JDK 5 to JDK 18, `ExecutorService` does not yet have `close()`/`AutoCloseable`; use `shutdown()` combined with `awaitTermination()` and an escalation policy as in Section 4.

## 9. ExecutorService and Specialized Executors

Ownership rules still apply across different factory methods and implementations:

| Executor | Common Usage | Lifecycle Responsibility |
| --- | --- | --- |
| `newSingleThreadExecutor()` | Serializing tasks on one worker | Owner shuts down after producers stop |
| `newFixedThreadPool(n)` | Bounding concurrent worker count | Owner shuts down; note default logically unbounded queue |
| `newCachedThreadPool()` | Reusing workers and scaling with load | Owner shuts down; monitor thread-creation spikes under load |
| `newScheduledThreadPool(n)` | Scheduling periodic or delayed tasks | Owner also manages scheduled-task policy upon shutdown |
| Self-configured `ThreadPoolExecutor` | Controlling workers, queue, and rejection policy | Owner manages configuration and shutdown |

Do not choose an executor solely by name. For example, `newFixedThreadPool(n)` limits active thread count yet uses a logically unbounded queue; it does not automatically create backpressure when producers outpace consumers. If waiting work volume needs bounds, consider `ThreadPoolExecutor` with a bounded queue and an appropriate rejection policy.

With `ScheduledThreadPoolExecutor`, pay attention to the shutdown policy for delayed tasks and periodic tasks. By default, already-scheduled delayed tasks may continue after shutdown, while periodic tasks do not continue after shutdown; these policies can be reconfigured. Thus, a delayed task can still affect termination time if the application keeps the default policy. Policy configuration must match operational requirements; do not assume every executor drains work in the exact same way.

## 10. Common Lifecycle Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Not calling shutdown on an application-created executor | Worker threads can hold resources and prevent process exit | Tie executor to a clear owner and lifecycle |
| Calling shutdown right after each request | Subsequent requests get rejected | Scope executor appropriately, close when owner stops |
| Borrowing component calling shutdown itself | Disrupts other shared components | Clearly separate owner and borrower |
| Thinking shutdown waits for all tasks | Closing resources while tasks still run | Call awaitTermination or use close on Java 19+ |
| Thinking shutdownNow kills threads immediately | Tasks unresponsive to interrupts keep running | Design cooperative cancellation and check wait results |
| Ignoring the list of unstarted tasks | Accepted work may be lost upon forced stop | Log, cancel, or requeue per durability contract |
| Swallowing InterruptedException | Loses stop signal and can prolong shutdown | Propagate exception or restore interrupt |
| Not handling RejectedExecutionException | Requests may appear accepted when actually rejected | Handle submit status and inform caller |
| Checking only isShutdown | Confuses shutdown started with terminated | Use awaitTermination/isTerminated |
| Relying on awaitTermination to know tasks succeeded | Fails to collect exceptions/results of individual Futures | Track Futures and call get when needed |
| Using try-with-resources for a shared executor | Closes another owner's resource | Only close executors owned by the current scope |
| Assuming every executor has the same drain policy | Scheduled tasks or queues may behave differently | Read the specific implementation's policy |

## 11. Comprehensive Example: Ordered Application Shutdown

An application has a request-receiving service, a shared executor, and a client that tasks must use. A safe shutdown sequence can be:

1. Switch application state to stopping to reject new requests.
2. Stop task sources (HTTP listeners, schedulers, message consumers, or producers).
3. Wait for in-flight request handlers to stop submitting new tasks.
4. Call `shutdown()` on the executor owned by the application runtime.
5. Wait for accepted tasks to finish using `awaitTermination()`.
6. If expired, call `shutdownNow()`, handle the list of unstarted tasks, and wait again.
7. Only after the executor has terminated should you close clients/databases/resources needed by tasks.

```text
Stop ingress
    |
    v
Stop producers
    |
    v
Wait for in-flight submissions
    |
    v
ExecutorService.shutdown()
    |
    v
awaitTermination(timeout)
    |
    +---- terminated ----> Close task dependencies
    |
    +---- timeout -------> shutdownNow()
                              |
                              v
                        await again
                              |
                   +----------+----------+
                   |                     |
               terminated          still running
                   |                     |
                   v                     v
             Close resources      Report incomplete stop;
                                  keep dependencies safe
```

No executor closing mechanism can guarantee safety if tasks hold resources indefinitely or ignore interruption. That is why tasks need I/O timeouts, time limits for external operations, and appropriate interrupt check points.

## 12. Practice Exercises

### Exercise 1 — Does shutdown Wait?

```java
ExecutorService executor = Executors.newFixedThreadPool(2);
executor.submit(new Runnable() {
    public void run() {
        performSlowWork();
    }
});
executor.shutdown();
System.out.println(executor.isShutdown());
System.out.println(executor.isTerminated());
```

**Question:** Can `isShutdown()` be `true` while `isTerminated()` is `false`?

**Answer:** Yes. `shutdown()` stops accepting new tasks but does not wait for running tasks. `isTerminated()` becomes `true` only once all tasks have finished and the executor has terminated.

### Exercise 2 — Who Has the Right to Shut Down?

`OrderService` and `EmailService` are both injected with the same `ExecutorService` from `ApplicationRuntime`. After sending an email, `EmailService` calls `executor.shutdown()`.

**Question:** What is wrong with this design?

**Answer:** `EmailService` merely borrows the shared executor; it does not own the lifecycle. Shutting down here prevents `OrderService` from submitting subsequent tasks. `ApplicationRuntime` must be the owner and shut it down when the application stops.

### Exercise 3 — Does shutdownNow Guarantee Tasks Stop?

A task runs an infinite loop without checking interrupts. The owner calls `shutdownNow()` and sees `isShutdown() == true`.

**Question:** Can you conclude the executor has terminated?

**Answer:** No. `shutdownNow()` only attempts to interrupt workers; a task ignoring interrupts can keep running. You must wait on `awaitTermination()`, design tasks to stop cooperatively, and check `isTerminated()`.

### Exercise 4 — Which Future Might Not Complete?

A task was submitted to the queue but has not started. The owner calls `shutdownNow()` and receives that task in the returned list.

**Question:** Should you assume the corresponding `Future.get()` will complete on its own?

**Answer:** No. An unstarted task may have been removed from the queue without its future having been completed/cancelled. If the caller needs status, the owner must manage futures and an explicit cancel/requeue policy.

### Exercise 5 — Choosing How to Close

A short program creates its own executor, submits a few tasks, and needs to wait for them to finish. A long-lived service receives a shared executor from a container.

**Answer:** The short program can use try-with-resources with `ExecutorService` from Java 19+, or `shutdown()`/`awaitTermination()` on older JDKs. The long-lived service merely borrows the executor; the container/application owner is responsible for closing it.

## Key Takeaways

- Every `ExecutorService` needs a clear **owner**. Components merely borrowing an executor must not arbitrarily shut down shared resources.
- `shutdown()` stops accepting new tasks while letting accepted tasks continue; it does not wait for tasks to finish.
- `shutdownNow()` requests interrupting workers and returns unstarted tasks; it does not forcibly kill threads.
- `awaitTermination()` waits for the executor to terminate after shutdown and returns a boolean on timeout; `isShutdown()` differs from `isTerminated()`.
- Shut down an application in order: stop ingress/producers, shut down, await, escalate if needed, and only then close dependencies used by tasks.
- Handle interruption, rejection, unstarted tasks, and Future state by contract; do not assume shutdown automatically collects results or exceptions.
- Since Java 19, `ExecutorService` supports `AutoCloseable`/try-with-resources for executors with local ownership. Do not close shared or container-managed executors.
