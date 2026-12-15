# Controlling Task Lifecycles to Avoid Work Outliving a Request Scope

## Objectives

A single request can launch multiple subtasks: reading a profile, fetching an order list, calling HTTP services, or querying data. When the request finishes, times out, or is cancelled, child tasks usually need to terminate as well. If they keep running when nobody uses their results anymore, the application wastes resources, holds connections open, and can perform unintended data mutations.

In Java 21, task lifecycles can be managed using `ExecutorService`, `Future`, timeouts, cancellation, and interruption. Virtual threads make creating tasks lighter, but they do not automatically tie task lifecycles to request lifecycles. This lesson focuses on establishing task ownership, waiting for results within time bounds, cancelling remaining work when a request ends, and closing executors in the right place.

## 1. The Problem When Tasks Outlive a Request

Suppose an endpoint must fetch data from three sources. The request dispatches three tasks concurrently, yet only returns a response once all three results are ready. If one task fails or the request hits its deadline, the remaining two tasks may still continue running.

This creates several risks:

- **Resource waste:** tasks still consume threads, memory, sockets, or database connections even though the response no longer needs their results.
- **Unintended side effects:** a task writes data or sends commands to another system after the request has already been cancelled.
- **Work accumulation:** requests keep arriving while old tasks fail to finish, increasing queues and pending operations.
- **Harder tracing:** logs for a completed request still show background tasks failing or acting afterward.

The design principle is to clearly establish **which request owns which task**, what conditions cause tasks to be cancelled, and who is responsible for waiting for tasks to finish. Submitting a task to an executor only starts the work; it does not automatically establish a lifecycle relationship with the request that created it.

## 2. Distinguishing Executor, Task, and Request Lifecycles

These three lifecycles are related, yet distinct:

| Component | Lifecycle | Common APIs |
|---|---|---|
| Request | From receiving the request until returning a response, timing out, or being cancelled | Deadlines, framework cancellation signals, error handling |
| Task | From submission until completing, failing, or being requested to cancel | `Future`, `cancel()`, `get()`, interruption |
| Executor | From creation until stopping new task acceptance and terminating running tasks | `shutdown()`, `shutdownNow()`, `awaitTermination()`, `close()` |

An executor can be owned by a single request or shared across the entire application. Ownership dictates where closing the executor is permitted:

- An executor created exclusively for one request can be closed when the request scope ends.
- An executor shared across multiple requests must be managed by an application-level component; an individual request must never unilaterally `shutdown()` or `close()` a shared executor.

In particular, `Executors.newVirtualThreadPerTaskExecutor()` creates one virtual thread per submitted task. This executor neither limits task counts automatically nor cancels tasks when the calling request terminates.

## 3. Creating Tasks and Keeping the `Future` for Management

When submitting a `Callable` or `Runnable` to an `ExecutorService`, keep the returned `Future` if you need to wait, inspect status, or cancel the task later.

```java
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;

class KeepFutureExample {
    public static void main(String[] args) throws Exception {
        try (ExecutorService executor =
                     Executors.newVirtualThreadPerTaskExecutor()) {

            Future<String> profile = executor.submit(() -> loadProfile("user-101"));

            // Other work can happen while the task runs.
            String result = profile.get();
            System.out.println(result);
        }
    }

    private static String loadProfile(String userId) {
        return "Profile of " + userId;
    }
}
```

`Future` represents the result of a task that may complete in the future. It supports:

- `get()` to wait for the result.
- `get(timeout, unit)` to wait within a bounded duration.
- `cancel(true)` to request task cancellation and permit interrupting the running thread.
- `isDone()` to check whether the `Future` completed, failed, or was cancelled.
- `isCancelled()` to check whether the `Future` was cancelled.

Do not discard the `Future` reference if the request still needs the ability to cancel the task on timeout or failure in another task.

## 4. Bounding Wait Time and Cancelling Tasks on Timeout

`Future.get(timeout, unit)` throws `TimeoutException` if no result is available within the specified duration. This timeout itself **does not automatically cancel the task**. If the request no longer needs the result, code must explicitly call `cancel(true)`.

```java
import java.util.concurrent.ExecutionException;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.TimeoutException;

class CancelOnTimeoutExample {
    public static void main(String[] args) throws Exception {
        try (var executor = Executors.newVirtualThreadPerTaskExecutor()) {
            Future<String> task = executor.submit(() -> loadRemoteData());

            try {
                String result = task.get(800, TimeUnit.MILLISECONDS);
                System.out.println(result);
            } catch (TimeoutException e) {
                task.cancel(true);
                System.out.println("Request timed out; task cancellation requested");
            } catch (ExecutionException e) {
                task.cancel(true);
                throw new IllegalStateException("Failed to retrieve data", e.getCause());
            }
        }
    }

    private static String loadRemoteData() throws InterruptedException {
        Thread.sleep(5_000); // Simulates an interruptible waiting operation.
        return "remote data";
    }
}
```

`cancel(true)` requests cancelling the task and, if the task has started, requests interrupting the executing thread. The `true` argument is not a command forcing the JVM to immediately stop all running code. The task must react to interrupts or use blocking APIs capable of responding to cancellation.

If a task is running a library or I/O operation that ignores interrupts, it may continue operating after the `Future` is marked cancelled. Thus, a `get()` timeout does not guarantee underlying resources have been released immediately.

Similarly, `Future.isDone()` returns `true` when the `Future` has completed, failed, **or been cancelled**. After `cancel(true)`, this result indicates the `Future` is in a terminal state from the caller's perspective; it does not prove all cleanup statements inside the task have finished running. If you need confirmation that the executor and tasks have actually stopped, wait for the executor lifecycle to terminate or use an explicit task completion signal.

## 5. Sharing a Single Deadline Across Multiple Request Tasks

If a request calls multiple services, do not grant the full timeout separately to each `Future.get()`. For instance, three tasks each allowed to wait up to two seconds independently could cause the request to wait nearly six seconds.

Instead, establish one shared deadline when request handling begins and compute the remaining time before each wait. Use `System.nanoTime()` to measure duration, as it is suited for elapsed-time calculations and unaffected by system clock adjustments.

```java
import java.util.concurrent.ExecutionException;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.TimeoutException;

class RequestDeadline {
    static <T> T getBeforeDeadline(Future<T> task, long deadlineNanos)
            throws InterruptedException, ExecutionException, TimeoutException {
        long remaining = deadlineNanos - System.nanoTime();
        if (remaining <= 0) {
            throw new TimeoutException("Request deadline expired");
        }
        return task.get(remaining, TimeUnit.NANOSECONDS);
    }
}
```

When a request has a 1,500 ms deadline, all child tasks share that time budget. If the first task takes 1,000 ms, the next task has only around 500 ms left. Wait time is thereby accounted for across the whole request rather than summing per-task timeouts.

The deadline should be propagated consistently to downstream call layers. A `Future.get()` timeout does not automatically configure connect timeouts or request timeouts on HTTP clients, JDBC drivers, or external SDKs.

## 6. Cancelling Remaining Tasks When One Fails or Request Is Cancelled

When a request spawns multiple parallel tasks, retain all `Future` objects so incomplete tasks can be cancelled if one task fails, the deadline expires, or the request-handling thread is interrupted.

```java
import java.time.Duration;
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.ExecutionException;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.TimeoutException;

class RequestFanOut {
    record User(String name) {
    }

    record Orders(int count) {
    }

    record Dashboard(User user, Orders orders) {
    }

    static Dashboard loadDashboard(String userId)
            throws InterruptedException, ExecutionException, TimeoutException {
        try (ExecutorService executor = Executors.newVirtualThreadPerTaskExecutor()) {
            List<Future<?>> tasks = new ArrayList<>();
            long deadline = System.nanoTime() + Duration.ofSeconds(2).toNanos();

            try {
                Future<User> userTask = executor.submit(() -> loadUser(userId));
                tasks.add(userTask);

                Future<Orders> ordersTask = executor.submit(() -> loadOrders(userId));
                tasks.add(ordersTask);

                User user = getBeforeDeadline(userTask, deadline);
                Orders orders = getBeforeDeadline(ordersTask, deadline);
                return new Dashboard(user, orders);
            } catch (TimeoutException | ExecutionException e) {
                cancelAll(tasks);
                throw e;
            } catch (InterruptedException e) {
                cancelAll(tasks);
                Thread.currentThread().interrupt();
                throw e;
            }
        }
    }

    private static <T> T getBeforeDeadline(Future<T> task, long deadline)
            throws InterruptedException, ExecutionException, TimeoutException {
        long remaining = deadline - System.nanoTime();
        if (remaining <= 0) {
            throw new TimeoutException("Request deadline expired");
        }
        return task.get(remaining, TimeUnit.NANOSECONDS);
    }

    private static void cancelAll(List<Future<?>> tasks) {
        for (Future<?> task : tasks) {
            if (!task.isDone()) {
                task.cancel(true);
            }
        }
    }

    private static User loadUser(String userId) throws InterruptedException {
        // Replace with a service or database call with appropriate timeouts.
        Thread.sleep(200);
        return new User(userId);
    }

    private static Orders loadOrders(String userId) throws InterruptedException {
        Thread.sleep(300);
        return new Orders(4);
    }
}
```

The example uses a shared deadline and cancels remaining `Future` instances if an operation fails, times out, or the request thread is interrupted. In the `InterruptedException` catch block, code restores the interrupt status before propagating the error upward.

`try-with-resources` closes the executor when exiting the request scope. `ExecutorService.close()` performs an orderly shutdown and waits for tasks to finish. Therefore, child tasks must support interrupts and I/O calls must have appropriate timeouts; if a task refuses to finish, closing the executor can keep waiting.

## 7. Cancellation Is a Cooperative Request, Not Forcible Task Termination

Java uses interruption to tell a thread that it should stop or alter its processing. Certain blocking methods such as `Thread.sleep()` throw `InterruptedException` when interrupted. Task code must handle that signal properly.

```java
class CooperativeTask {
    static String pollUntilDone() throws InterruptedException {
        while (!Thread.currentThread().isInterrupted()) {
            if (checkRemoteJob()) {
                return "done";
            }

            Thread.sleep(100);
        }

        throw new InterruptedException("Task received cancellation request");
    }

    private static boolean checkRemoteJob() {
        // Check job status from a service.
        return false;
    }
}
```

When a task does not invoke interruptible blocking methods, it can actively check `Thread.currentThread().isInterrupted()` at safe checkpoints. If catching `InterruptedException` without being able to propagate it, restore the interrupt flag via `Thread.currentThread().interrupt()` before exiting or transitioning to another cancellation path.

Do not use mechanisms that forcibly kill threads. They can halt execution while holding locks or mutating data, leaving application state inconsistent. Design tasks for cooperative cancellation and release resources in `finally`.

## 8. Request Timeouts Must Accompany I/O Timeouts

Cancelling a `Future` does not replace I/O-layer timeouts. Each dependency needs its own time bound aligned with the overall deadline:

- HTTP client: configure connect timeout and request timeout; handle `InterruptedException` from blocking calls.
- Database: configure query timeout, connection acquisition timeout, and transaction timeout per driver/framework.
- Files or sockets: use APIs with timeouts or resource-closing mechanisms to wake waiting operations when appropriate.
- Queues and semaphores: bound wait times when acquiring permits or receiving tasks.

If a request has 300 ms remaining while a database call has a 30-second timeout, the request may finish while the database operation continues running. Deadlines should be passed down to dependent layers to bound actual execution time, not just `Future` wait time at the upper layer.

## 9. Shared Executors and Task Ownership

In server applications, executors are often created at the application or service level so many requests share them. In this setup, each request may cancel the `Future` instances it submitted, but it must never close the shared executor.

```java
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.TimeoutException;

class SharedExecutorService {
    private final ExecutorService executor =
            Executors.newVirtualThreadPerTaskExecutor();

    String handleRequest(String id) throws Exception {
        Future<String> task = executor.submit(() -> loadData(id));
        try {
            return task.get(1, TimeUnit.SECONDS);
        } catch (TimeoutException | InterruptedException e) {
            task.cancel(true);
            if (e instanceof InterruptedException) {
                Thread.currentThread().interrupt();
            }
            throw e;
        }
    }

    void closeAtApplicationShutdown() {
        executor.close();
    }

    private String loadData(String id) throws InterruptedException {
        Thread.sleep(200);
        return "Data of " + id;
    }
}
```

The example illustrates ownership: `handleRequest()` only cancels that request's task; the executor is closed when the service or application shuts down. In real applications, hook `closeAtApplicationShutdown()` into the framework's lifecycle hook or service manager. Do not call `executor.close()` inside every request, as that breaks task submission for other requests.

With a shared executor, closing it also requires an explicit shutdown policy: stop accepting new tasks, wait an appropriate period for running tasks, and request cancellation afterward if needed. Never let an individual request dictate the lifecycle of an application-level resource.

## 10. Distinguishing `shutdown()`, `shutdownNow()`, `awaitTermination()`, and `close()`

`ExecutorService` lifecycle APIs serve distinct purposes:

| API | Behavior |
|---|---|
| `shutdown()` | Stops accepting new tasks; already submitted tasks are allowed to complete |
| `shutdownNow()` | Attempts to stop running tasks via interrupt and returns waiting tasks that had not started; does not guarantee forced termination |
| `awaitTermination(timeout, unit)` | Waits for the executor to terminate within a time limit; returns `true` if terminated |
| `close()` | Orderly shutdown and waits for submitted tasks to finish; fits `try-with-resources` when the executor belongs to the current scope |

Example managing time-bounded shutdown at the application level:

```java
import java.util.concurrent.ExecutorService;
import java.util.concurrent.TimeUnit;

class ExecutorShutdown {
    static void stop(ExecutorService executor) throws InterruptedException {
        executor.shutdown();

        if (!executor.awaitTermination(5, TimeUnit.SECONDS)) {
            executor.shutdownNow();

            if (!executor.awaitTermination(5, TimeUnit.SECONDS)) {
                System.err.println("Some tasks have not terminated");
            }
        }
    }
}
```

This is a shutdown policy at the executor-owning component level. At request scope, there is no need to shut down a shared executor. For a request-owned executor, `try-with-resources` is clean, yet tasks must still be able to terminate so `close()` does not block forever.

## 11. Notes When Using `CompletableFuture`

`CompletableFuture` is useful for chaining asynchronous processing steps. However, do not assume `cancel(true)` on a `CompletableFuture` always interrupts the thread executing the background work. `CompletableFuture`'s cancellation contract differs from directly managing a `Future` returned by `ExecutorService.submit()`.

If you need tight control over cancelling a task running on an executor, keep the corresponding `Future` or explicitly design a cancellation mechanism checked by the executing task. When using `CompletableFuture`, also handle pipeline exceptions, apply appropriate timeouts, and ensure subtasks do not continue producing side effects once the request no longer cares about the result.

## 12. Common Design Mistakes

| Mistake | Consequence | Remedy |
|---|---|---|
| Calling `Future.get()` without a timeout | Request may wait forever | Use a deadline and `get(remaining, unit)` |
| Thinking timeout stops the task automatically | Task keeps running after the caller stops waiting | Call `cancel(true)` and make tasks respond to interrupts |
| Cancelling the `Future` while the task ignores interrupts | Resources may continue to be held | Use I/O timeouts, check interrupts, and release in `finally` |
| Closing a shared executor inside a request | One request disrupts other requests | Only the application-level owner may close the executor |
| Granting a separate timeout to each `Future` | Total request duration exceeds intended deadline | Use a shared deadline and compute remaining time |
| Using virtual-thread-per-task executor without load limits | May create too many tasks waiting on dependencies | Apply backpressure, semaphores, or connection pool limits |
| Letting tasks keep writing data after request timeout | Side effects occur outside expected business lifecycle | Check cancellation before write steps and use proper transactions/idempotency |

## 13. Request-Scoped Task Control Checklist

When reviewing a request that spawns child tasks, verify:

1. Does every task have a clear owner and a `Future` or corresponding cancellation mechanism?
2. Does the request have an overall deadline propagated to dependent steps?
3. On timeout, failure, or request interruption, are remaining tasks requested to cancel?
4. Do tasks respond to interrupts and release resources in `finally`?
5. Do HTTP, database, and other I/O calls have their own timeouts?
6. Is the executor created per request or shared at the application level, and who is responsible for closing it?
7. Does request-handling code avoid closing a shared executor?
8. Are concurrency and pending task counts bounded to protect dependencies?
9. Are potential side effects after request cancellation properly controlled?

## Conclusion

To prevent work from outliving a request scope, manage both tasks and executors according to clear ownership. Keep `Future` handles to wait for and cancel tasks; use a shared deadline rather than cumulative timeouts; call `cancel(true)` when the request no longer needs results and design tasks to respond to interrupts. `Future` timeouts must go hand-in-hand with I/O-layer timeouts and backpressure policies. Request-owned executors can be closed with `try-with-resources`; shared executors must be managed at the application lifecycle level. Virtual threads make I/O-waiting tasks lighter, but they do not automatically solve cancellation, dependency limits, or request lifecycles.
