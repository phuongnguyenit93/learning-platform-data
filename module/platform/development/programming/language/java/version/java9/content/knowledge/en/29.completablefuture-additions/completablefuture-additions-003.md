# delayedExecutor and Scheduling the Start of Work

Since Java 9, `CompletableFuture` provides `delayedExecutor` to delay the moment a task is forwarded to an executing Executor. This API is useful when you want to start a processing step after a waiting period, such as delaying a retry attempt or an asynchronous continuation.

The key point is that `delayedExecutor` delays **the submission of the task to the target executor**. It does not guarantee that the task starts at the exact moment the delay expires, does not repeat tasks periodically, and does not provide a schedule handle for cancellation like `ScheduledExecutorService`.

## 1. The Two Overloads of delayedExecutor

Java 9 adds two static methods:

~~~java
static Executor delayedExecutor(long delay, TimeUnit unit)
static Executor delayedExecutor(
        long delay,
        TimeUnit unit,
        Executor executor
)
~~~

- The two-parameter overload uses the default asynchronous execution facility of `CompletableFuture`.
- The three-parameter overload forwards the command to the application-provided executor after the delay elapses.
- `delay` is the delay duration; `unit` specifies the unit such as `MILLISECONDS`, `SECONDS`, or `MINUTES`.

The method returns an `Executor`. Each time `execute(command)` is called, the command is held for the delay period and then submitted to the target executor. If the delay is zero or negative, there is no positive waiting interval; the command is still forwarded according to the target executor's execution mechanism.

With the default overload, CompletableFuture uses the default asynchronous execution facility. In typical configurations, this facility is `ForkJoinPool.commonPool()`. If you need control over the thread pool, use the overload that accepts an executor.

## 2. A Delay Is Not an Exact Start Time

Example:

~~~java
Executor delayed = CompletableFuture.delayedExecutor(
        500,
        TimeUnit.MILLISECONDS
);
~~~

The delay is applied to each command when the executor receives it. After that duration, the command is forwarded to the target executor. The task may start later if the target executor is busy or the system lacks resources.

Distinguish between:

- The delay is the waiting period before submitting the command.
- The command's execution time begins after the target executor receives and runs it.
- There is no real-time guarantee that code starts running after exactly 500 ms.
- Multiple commands with the same delay have no guaranteed start order simply because they share a delayed executor.

Do not use this API for precise timing measurements, thread synchronization, or strict deadlines.

## 3. Combining with CompletableFuture

Use `supplyAsync` when the task returns a result:

~~~java
Executor delayed = CompletableFuture.delayedExecutor(
        300,
        TimeUnit.MILLISECONDS
);

CompletableFuture<String> future =
        CompletableFuture.supplyAsync(
                () -> "work completed",
                delayed
        );
~~~

Use `runAsync` when the task does not return a result:

~~~java
CompletableFuture<Void> future =
        CompletableFuture.runAsync(
                () -> sendNotification(),
                CompletableFuture.delayedExecutor(
                        1,
                        TimeUnit.SECONDS
                )
        );
~~~

The call creating the CompletableFuture returns immediately; the command is submitted after the delay. The calling thread does not need to sleep via `Thread.sleep`.

You can use a delayed executor for an asynchronous continuation:

~~~java
CompletableFuture<String> result = loadData()
        .thenApplyAsync(
                data -> transform(data),
                CompletableFuture.delayedExecutor(
                        200,
                        TimeUnit.MILLISECONDS
                )
        );
~~~

The continuation is only submitted after the previous stage completes and the delay has elapsed. If the previous stage completes abnormally, continuation behavior follows the contract of the chosen continuation type.

## 4. Specifying the Target Executor

The three-parameter overload lets you control where the command actually runs:

~~~java
ExecutorService workers = Executors.newFixedThreadPool(2);

Executor delayed = CompletableFuture.delayedExecutor(
        500,
        TimeUnit.MILLISECONDS,
        workers
);
~~~

After the delay, the command is submitted to `workers`. This is useful when you need to bound the number of threads, isolate task groups, or apply a custom execution policy.

The application still owns the custom executor. `delayedExecutor` does not automatically shut down the passed executor. Shut it down only after the required tasks have completed or been handled according to the shutdown policy.

## 5. Comparing with ScheduledExecutorService

| Need | delayedExecutor | ScheduledExecutorService |
|---|---|---|
| Delay a one-time submission | Yes | Yes, via `schedule` |
| Use directly as an Executor for CompletableFuture | Yes | The scheduler's executor can be used |
| Obtain a handle to cancel the schedule | Not directly | Yes, `ScheduledFuture` |
| Periodic recurring scheduling | No | Yes, `scheduleAtFixedRate` or `scheduleWithFixedDelay` |
| Choose a separate target executor | Has an overload taking Executor | The scheduler executes its own tasks |

If you only need a delayed Executor for CompletableFuture, `delayedExecutor` is usually more concise. If you need to cancel the schedule, inspect schedule status, or run periodically, use `ScheduledExecutorService`.

~~~java
ScheduledExecutorService scheduler =
        Executors.newSingleThreadScheduledExecutor();

ScheduledFuture<?> scheduled = scheduler.schedule(
        () -> sendNotification(),
        500,
        TimeUnit.MILLISECONDS
);

// Can request cancelling the schedule before the task starts:
scheduled.cancel(false);
~~~

A scheduler also provides recurring scheduling methods that delayedExecutor does not have.

## 6. Retries and Delayed Processing Steps

A retry attempt can be submitted after a waiting interval:

~~~java
Executor retryExecutor = CompletableFuture.delayedExecutor(
        2,
        TimeUnit.SECONDS
);

CompletableFuture<String> retry =
        CompletableFuture.supplyAsync(
                () -> callRemoteService(),
                retryExecutor
        );
~~~

This is only a single delayed submission. If multiple retries are needed, the application must explicitly define the attempt count, retry condition, backoff, jitter, timeout, and termination condition. Do not create an infinite retry loop just by repeatedly calling delayedExecutor.

For remote services, also consider rate limits, idempotency, and the possibility that an earlier request is still running when the retry starts.

## 7. Task Cancellation and CompletableFuture Limitations

`delayedExecutor` returns an Executor, not a `ScheduledFuture`. The caller has no separate schedule handle to cancel a pending command.

You can call `cancel` on the CompletableFuture:

~~~java
future.cancel(false);
~~~

This transitions the future to the cancelled state if it has not yet completed. However, CompletableFuture cancellation is not a general guarantee that a task that has already started will be interrupted or stopped immediately. Nor does it replace closing sockets, streams, or resources that the task is using.

If you need to cancel the schedule before the command is submitted, use `ScheduledExecutorService.schedule` and keep the `ScheduledFuture`. If you need to stop a running task, design a cooperative cancellation mechanism such as checking an interrupt flag, using a cancellation token, or closing the appropriate resources.

## 8. Exceptions in Asynchronous Tasks

An exception thrown inside a supplier or runnable is stored in the abnormal completion state of the CompletableFuture. When calling `join()`, the error is typically thrown as a `CompletionException`, whose root cause can be retrieved via `getCause()`.

You can handle it with `exceptionally`, `handle`, or `whenComplete`:

~~~java
CompletableFuture<String> result =
        CompletableFuture.supplyAsync(
                () -> loadValue(),
                CompletableFuture.delayedExecutor(
                        300,
                        TimeUnit.MILLISECONDS
                )
        ).exceptionally(exception -> "fallback");
~~~

The delay does not change CompletableFuture's exception-handling contract. Observe the future or attach an error-handling callback instead of dropping asynchronous task errors.

## 9. Complete Example with Java 17+

Create the file **DelayedExecutorDemo.java**:

~~~java
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.Executor;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.TimeUnit;

public class DelayedExecutorDemo {
    public static void main(String[] args) {
        Executor defaultDelayed = CompletableFuture.delayedExecutor(
                200,
                TimeUnit.MILLISECONDS
        );

        CompletableFuture<String> defaultTask =
                CompletableFuture.supplyAsync(
                        () -> "default executor",
                        defaultDelayed
                );

        ExecutorService workers = Executors.newFixedThreadPool(2);

        try {
            Executor customDelayed = CompletableFuture.delayedExecutor(
                    200,
                    TimeUnit.MILLISECONDS,
                    workers
            );

            CompletableFuture<String> customTask =
                    CompletableFuture.supplyAsync(
                            () -> "custom executor",
                            customDelayed
                    );

            System.out.println(defaultTask.join());
            System.out.println(customTask.join());
        } finally {
            workers.shutdown();
        }
    }
}
~~~

Compile and run:

~~~bash
javac DelayedExecutorDemo.java
java DelayedExecutorDemo
~~~

Stdout output:

~~~text
default executor
custom executor
~~~

The example illustrates both overloads. The first task uses the default asynchronous execution facility; the second task is submitted to a thread pool created by the application. `join()` waits for the result, while `shutdown()` releases the custom thread pool after the tasks complete.

The output does not depend on which thread runs first because the program prints in the order of the `join()` calls, without assuming exact start times.

## 10. Common Mistakes

**Confusing delayedExecutor with a sleeping thread:** the executor delays submitting the command; it does not put the thread calling `execute` to sleep for the duration of the delay.

**Assuming the task starts at the exact moment the delay ends:** the command is only forwarded to the target executor after the delay; queuing and system load may cause it to start later.

**Using delayedExecutor for recurring execution:** each submission is a single delay. To run periodically, use ScheduledExecutorService.

**Assuming you can cancel a schedule via Executor:** Executor does not provide a ScheduledFuture. Use a scheduler if schedule cancellation is needed.

**Forgetting to shut down a custom executor:** the passed executor remains managed by the application.

**Assuming cancel always interrupts the task:** CompletableFuture cancellation does not guarantee stopping a running computation. Use cooperative cancellation and separate resource management.

**Ignoring future exceptions:** asynchronous tasks may complete abnormally; observe the result with join/get or an error-handling callback.

## 11. Selection Checklist

- Need to delay submitting a CompletableFuture task: use `CompletableFuture.delayedExecutor`.
- Use the two-parameter overload when the default async facility is acceptable.
- Use the three-parameter overload when you need to specify the target executor.
- Do not assume the task starts at the exact moment the delay ends.
- Need schedule cancellation, a ScheduledFuture, or periodic execution: use ScheduledExecutorService.
- Manage custom executors and resources according to proper ownership.
- Handle CompletableFuture cancellation and exceptions explicitly.

`CompletableFuture.delayedExecutor` is the standard API since Java 9 for delaying the forwarding of a command to an executing executor. Choose it when you need a delayed Executor for asynchronous tasks; choose ScheduledExecutorService when you need schedule management, schedule cancellation, or periodic execution.