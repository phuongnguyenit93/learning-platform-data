# Bounded Waits to Prevent Indefinite Blocking

## 1. Why does task coordination need time bounds?

In a multithreaded application, one task often has to wait for another task, a resource, or an event to happen. For example:

- The startup thread waits for service components to report ready.
- A request waits for the result from a `Future`.
- A worker waits to obtain resource access via a `Semaphore`.
- A producer waits for queue space and a consumer waits for an item.
- Workers wait for each other at a `CyclicBarrier`.
- The application waits for an executor to finish during shutdown.

If every wait operation is unbounded, a hung component can hold threads and resources indefinitely. A small failure in one worker can cascade into stalling the entire pipeline.

Concurrency APIs since Java 5 provide several bounded wait operations such as `Future.get(timeout, unit)`, `CountDownLatch.await(timeout, unit)`, `Semaphore.tryAcquire(timeout, unit)`, `BlockingQueue.poll(timeout, unit)`, and `ExecutorService.awaitTermination(timeout, unit)`.

Timeouts let an application bound how long it waits and choose a fallback option. However, **a timeout only ends the caller's wait under the API contract; it does not implicitly stop running work**. To cancel a task, the caller must request cancellation and the task must cooperate with interruption or an explicit cancellation mechanism.

This lesson belongs to the **Task Coordination** chapter of the `JAVA_VERSION_JAVA5` module. The focus is using timeouts in the right places, sharing a single deadline across multiple wait steps, distinguishing timeout from interruption and cancellation, and ensuring the application has a handling path when time runs out.

## 2. Coordination APIs that support timeouts

Not every wait operation in Java uses the same return convention. Read each API's contract carefully.

| API | Bounded wait method | Result on expiration |
| --- | --- | --- |
| `CountDownLatch` | `await(timeout, unit)` | Returns `false` if the latch has not reached zero |
| `Future` | `get(timeout, unit)` | Throws `TimeoutException` if the result is not yet ready |
| `CyclicBarrier` | `await(timeout, unit)` | Throws `TimeoutException`; the barrier transitions to the broken state |
| `Semaphore` | `tryAcquire(timeout, unit)` | Returns `false` if no permit was obtained |
| `BlockingQueue` | `offer(e, timeout, unit)` | Returns `false` if the item could not be added |
| `BlockingQueue` | `poll(timeout, unit)` | Returns `null` if no item could be taken |
| `Condition` | `awaitNanos(nanos)` or timed await overloads | Returns remaining time or boolean depending on overload |
| `ExecutorService` | `awaitTermination(timeout, unit)` | Returns `false` if the executor has not terminated |

Interruptible wait methods can typically throw `InterruptedException`. That is a separate signal, not a form of timeout.

### 2.1. Choosing the API by the condition being waited on

- Need to wait for a group of tasks to finish: use `CountDownLatch`.
- Need to retrieve the result of an asynchronous task: use `Future.get`.
- Need multiple workers to reach a synchronization point together: use `CyclicBarrier`.
- Need to wait for bounded resource access rights: use `Semaphore`.
- Need to wait for an item or space in a pipeline: use timed `poll` or `offer` on `BlockingQueue`.
- Need to wait for a predicate guarded by a lock: use timed wait on `Condition`.
- Need to wait for workers to finish after shutdown: use `awaitTermination`.

Do not choose an API merely because it has a timeout overload. Choose the primitive that accurately reflects the coordination condition and resource ownership.

## 3. Distinguishing timeout, interruption, and cancellation

These three concepts serve different purposes:

| Concept | Meaning | Example |
| --- | --- | --- |
| Timeout | The caller has waited for the allowed time without the condition completing | `Future.get(2, SECONDS)` throws `TimeoutException` |
| Interruption | A thread receives an external request to stop or change direction | `worker.interrupt()` causes `queue.take()` to throw `InterruptedException` |
| Cancellation | A task is requested not to continue executing | `future.cancel(true)` requests cancelling the Future and may interrupt its running thread |

A timeout can lead to a cancellation decision, but the two are not automatically linked. For instance, if `Future.get(timeout, unit)` throws `TimeoutException`, the Future may still be running.

Similarly, calling `Future.cancel(true)` does not guarantee business code stopped immediately. It requests an interrupt if the task is running; the task must respond to interrupts or use APIs with their own timeouts.

### 3.1. Timeout does not automatically stop a task

Example:

```java
Future<String> future = executor.submit(task);

try {
    return future.get(2, TimeUnit.SECONDS);
} catch (TimeoutException ex) {
    // Caller đã hết thời gian chờ.
    // Task có thể vẫn đang chạy.
}
```

If you ignore the Future after timeout, the task can keep consuming CPU, holding connections, or occupying a worker. When policy requires stopping, call `future.cancel(true)` and ensure the task responds to interruption.

### 3.2. Cancellation is not rollback either

If a task has already written data, sent an external request, or caused side effects before being interrupted, cancellation does not undo those actions automatically. Task design must determine:

- Where interruption is checked.
- Which resources must be closed in `finally`.
- Which side effects may already have occurred.
- Whether idempotency or compensation is needed.
- Under which policy partial results are saved, retried, or discarded.

For network or database I/O, configure timeouts directly on the client/driver. Interrupting a thread does not always stop every external I/O API immediately.

## 4. Using one shared deadline across multiple steps

A common mistake is applying the full timeout to each sequential step.

Suppose a request has a total budget of 3 seconds:

1. Wait 3 seconds for service startup.
2. Wait 3 seconds for a Future.
3. Wait 3 seconds for a queue.

If each step consumes nearly its full timeout, total elapsed time can approach 9 seconds. This violates the request's 3-second deadline.

The right approach is computing the **total deadline once**, then giving each step only the remaining time.

```text
Bắt đầu request
      |
      | tạo deadline = start + budget
      v
Chờ latch với remaining
      |
      v
Chờ Future với remaining mới
      |
      v
Poll queue với remaining mới
      |
      v
Hoàn tất hoặc hết deadline
```

A slow step consumes budget from subsequent steps. When remaining becomes zero or negative, the flow must switch to timeout/fallback rather than starting a fresh timeout.

## 5. Measuring elapsed time with System.nanoTime()

`System.currentTimeMillis()` represents wall-clock calendar time. The system clock can be adjusted by time synchronization or administrative changes. Therefore, it should not be used to measure elapsed time in relative timeouts.

`System.nanoTime()` is designed to measure elapsed time. Its return value is not a calendar timestamp and has no meaning for displaying date/time.

Pattern for computing remaining time:

```java
long budgetNanos = TimeUnit.SECONDS.toNanos(3);
long startedAt = System.nanoTime();

// ... thực hiện một bước ...

long elapsed = System.nanoTime() - startedAt;
long remaining = budgetNanos - elapsed;

if (remaining <= 0L) {
    // Deadline đã hết.
}
```

Use subtraction `System.nanoTime() - startedAt` to measure elapsed time. Never compare `nanoTime()` directly against `currentTimeMillis()`.

### 5.1. A small Deadline class to reuse budget

You can encapsulate the calculation in a simple class:

```java
import java.util.concurrent.TimeUnit;

final class Deadline {
    private final long startedAt;
    private final long budgetNanos;

    Deadline(long timeout, TimeUnit unit) {
        if (unit == null) {
            throw new NullPointerException("unit");
        }

        this.startedAt = System.nanoTime();
        this.budgetNanos = unit.toNanos(timeout);
    }

    long remainingNanos() {
        long elapsed = System.nanoTime() - startedAt;
        long remaining = budgetNanos - elapsed;
        return remaining > 0L ? remaining : 0L;
    }

    boolean isExpired() {
        return remainingNanos() == 0L;
    }
}
```

Usage example:

```java
Deadline deadline = new Deadline(3, TimeUnit.SECONDS);

long remaining = deadline.remainingNanos();
if (remaining == 0L) {
    throw new TimeoutException("request deadline expired");
}

boolean ready = latch.await(
        remaining,
        TimeUnit.NANOSECONDS
);
```

For practical timeout durations smaller than roughly half the `long` nanosecond range, computing elapsed time via the difference of two `nanoTime()` readings handles counter wraparound. Do not use a `nanoTime` value as a timestamp to send to another process or machine; its origin is only valid for measuring durations within the same JVM.

### 5.2. Passing remaining to each API

Suppose a coordinator thread must wait on a latch, get a Future result, and then take a message:

```java
Deadline deadline = new Deadline(5, TimeUnit.SECONDS);

long remaining = deadline.remainingNanos();
if (remaining == 0L ||
        !readyLatch.await(remaining, TimeUnit.NANOSECONDS)) {
    throw new TimeoutException("startup timed out");
}

remaining = deadline.remainingNanos();
if (remaining == 0L) {
    throw new TimeoutException("request timed out");
}

String result = future.get(
        remaining,
        TimeUnit.NANOSECONDS
);

remaining = deadline.remainingNanos();
if (remaining == 0L) {
    throw new TimeoutException("queue wait timed out");
}

Message message = queue.poll(
        remaining,
        TimeUnit.NANOSECONDS
);

if (message == null) {
    throw new TimeoutException("message not available");
}
```

This pattern illustrates a shared time budget. In production code, handle `InterruptedException`, `ExecutionException`, and cancellation according to each step's contract. Do not catch those exceptions and turn all of them into timeouts because they represent different situations.

### 5.3. Do not pass nanoTime across services

`System.nanoTime()` has an arbitrary origin. Do not send a `nanoTime()` value from service A to service B and expect B to compare it against its own `System.nanoTime()`.

If a deadline crosses network boundaries:

- Pass the remaining time budget in metadata/request if the protocol supports it.
- Or pass a wall-clock deadline under an agreed protocol and account for clock skew.
- Each service converts the received budget into a local monotonic deadline.
- Subtract processing and network transit time from the budget before calling downstream.

This avoids each tier resetting a full timeout and letting total latency exceed the request target.

## 6. Waiting on a group of tasks with CountDownLatch

`CountDownLatch.await(timeout, unit)` returns a boolean:

- `true`: the latch reached zero before timeout.
- `false`: the wait duration expired while the latch was still non-zero.
- `InterruptedException`: the coordinator thread was interrupted while waiting.

Example waiting for three components to start up:

```java
final CountDownLatch started = new CountDownLatch(3);

// Mỗi thành phần gọi started.countDown() sau khi sẵn sàng.

boolean allStarted = started.await(5, TimeUnit.SECONDS);

if (!allStarted) {
    // Một hoặc nhiều thành phần chưa sẵn sàng.
    // Ghi nhận lỗi và bắt đầu fallback/shutdown.
}
```

`countDown()` does not wait and can be called from the thread completing the component. `await(timeout)` bounds how long the coordinator thread waits.

### 6.1. Timeout does not identify which component has not finished

A latch only tells you whether the counter reached zero. If you need to know which specific component is not yet ready, store status or results per component separately, such as via `Future`, a status map, or a synchronized result object.

Do not carelessly infer a list of failures from `getCount()` while multiple components are still updating state.

### 6.2. Latch does not automatically cancel remaining tasks

If `await` returns `false`, startup tasks may still be running. The coordinator must hold their Futures or another cancellation mechanism to request stopping according to policy. The latch only coordinates waiting; it does not own task lifecycles.

## 7. Bounded waiting for a Future result

`Future.get(timeout, unit)` waits at most the specified time for a result.

It can:

- Return the result if the task finished.
- Throw `TimeoutException` if time expired before a result was available.
- Throw `ExecutionException` if the task ended with an exception.
- Throw `CancellationException` if the Future was cancelled.
- Throw `InterruptedException` if the waiting thread was interrupted.

Example:

```java
Future<Integer> future = executor.submit(new Callable<Integer>() {
    @Override
    public Integer call() throws Exception {
        return Integer.valueOf(calculate());
    }
});

try {
    Integer result = future.get(2, TimeUnit.SECONDS);
    use(result.intValue());
} catch (TimeoutException ex) {
    future.cancel(true);
    handleSlowTask();
} catch (ExecutionException ex) {
    handleTaskFailure(ex.getCause());
} catch (InterruptedException ex) {
    future.cancel(true);
    Thread.currentThread().interrupt();
}
```

In this example, timeout leads to a cancellation request. If the task does not respond to interrupts, it may still keep running; the executor must be managed and monitored separately.

### 7.1. Do not turn every error into TimeoutException

`ExecutionException` indicates the task finished with an error. `CancellationException` indicates the Future was cancelled. `InterruptedException` indicates the calling thread was interrupted. Only `TimeoutException` represents the caller running out of wait time for `get`.

Keeping these outcome types separate makes logging, retries, and fallback policies accurate.

## 8. Waiting for multiple workers at CyclicBarrier

`CyclicBarrier.await(timeout, unit)` lets workers wait for each other at a synchronization point with a deadline.

Example:

```java
final CyclicBarrier barrier = new CyclicBarrier(3);

Runnable worker = new Runnable() {
    @Override
    public void run() {
        try {
            prepareData();
            barrier.await(5, TimeUnit.SECONDS);
            startParallelPhase();
        } catch (InterruptedException ex) {
            Thread.currentThread().interrupt();
        } catch (BrokenBarrierException ex) {
            handleBarrierFailure(ex);
        } catch (TimeoutException ex) {
            handleBarrierTimeout(ex);
        }
    }
};
```

If one thread times out or is interrupted while waiting, the barrier can transition to the broken state and other waiting threads receive `BrokenBarrierException`.

This differs from `CountDownLatch`: `CyclicBarrier` is a rendezvous point for a group of threads and can be reused after being reset under a proper protocol. Timeout in a generation must be handled as a group-wide coordination failure.

### 8.1. Not only the timed-out thread needs handling

When one worker breaks the barrier, the remaining workers must know the current work phase cannot proceed normally. Do not let a group of threads keep assuming all members reached the synchronization point.

If using `reset()`, explicitly coordinate the new generation and ensure old workers no longer affect data from the previous generation.

## 9. Waiting for permits with Semaphore.tryAcquire

`Semaphore.tryAcquire(timeout, unit)` waits up to a duration to acquire a permit:

```java
Semaphore connections = new Semaphore(20, true);

boolean acquired = connections.tryAcquire(
        500,
        TimeUnit.MILLISECONDS
);

if (!acquired) {
    rejectOrDeferRequest();
    return;
}

try {
    useConnection();
} finally {
    connections.release();
}
```

If time expires without obtaining a permit, the method returns `false`. If interrupted while waiting, it throws `InterruptedException`.

### 9.1. Release only after acquiring succeeds

Do not call `release()` unconditionally if `tryAcquire` returns `false`. Doing so increments permits and breaks the resource limit.

If acquiring succeeded, place resource usage inside `try/finally` so the permit is returned even when an exception occurs.

### 9.2. Fairness and timeout

A semaphore can be created with fairness. Fairness affects permit-granting order under contention, but does not guarantee a request receives a permit within a maximum duration. Timeout is what bounds the caller's wait duration.

If the actual resource is a connection pool, consider timeouts and wait policies provided by the connection pool itself rather than creating a second semaphore out of sync with actual connection counts.

## 10. Waiting for items or space in BlockingQueue

`BlockingQueue` has two common timed operations:

- `offer(e, timeout, unit)`: waits for space to add an item; returns `false` on timeout.
- `poll(timeout, unit)`: waits for an item to take; returns `null` on timeout.

Producer example:

```java
boolean accepted = queue.offer(
        job,
        300,
        TimeUnit.MILLISECONDS
);

if (!accepted) {
    recordBackpressure();
    rejectOrPersist(job);
}
```

Consumer example:

```java
Job job = queue.poll(1, TimeUnit.SECONDS);

if (job == null) {
    checkIdleOrShutdownState();
} else {
    process(job);
}
```

Timed operations fit when an application needs to bound backpressure or periodically check other state. If a consumer only needs to wait indefinitely for work until an item arrives and is managed via interruption/shutdown, `take()` can be simpler.

Do not call `isEmpty()` followed by `take()` assuming an item is guaranteed to exist. Queue state can change between the two operations; use the waiting operation directly.

## 11. Bounded predicate waiting with Condition

When the awaited state is guarded by a `Lock`, use `Condition.awaitNanos` or timed wait overloads.

Pattern using remaining budget:

```java
long nanos = TimeUnit.SECONDS.toNanos(2);

lock.lockInterruptibly();
try {
    while (!ready) {
        if (nanos <= 0L) {
            return false;
        }

        nanos = readyCondition.awaitNanos(nanos);
    }

    useReadyState();
    return true;
} finally {
    lock.unlock();
}
```

`awaitNanos` releases the lock while waiting and reacquires it before returning. It can wake up due to signal, interruption, timeout, or spurious wakeup. Thus the `ready` predicate must still be checked inside a `while` loop.

If multiple steps in a workflow share a deadline, use one shared `Deadline` and pass `remainingNanos()` to `awaitNanos`, without resetting the initial budget after each wakeup.

## 12. Waiting for an executor to finish properly

`ExecutorService.awaitTermination(timeout, unit)` is meaningful only after calling `shutdown()` or `shutdownNow()`.

Graceful shutdown sequence:

```java
executor.shutdown();

if (!executor.awaitTermination(5, TimeUnit.SECONDS)) {
    executor.shutdownNow();

    if (!executor.awaitTermination(5, TimeUnit.SECONDS)) {
        recordWorkersStillRunning();
    }
}
```

- `shutdown()` stops accepting new tasks while giving submitted tasks a chance to finish.
- `awaitTermination` waits for the executor to terminate within the deadline.
- If time expires, `shutdownNow()` attempts to interrupt workers and returns unstarted tasks.
- The second `awaitTermination` checks whether workers actually terminated.

`shutdownNow()` is a best-effort stop request. If tasks ignore interruption or are stuck in an API unresponsive to interrupts, the executor may still not terminate after the second timeout.

### 12.1. Handling interruption while waiting on the executor

If the coordinator thread is interrupted during `awaitTermination`, the method throws `InterruptedException`. Handling pattern:

```java
executor.shutdown();

try {
    if (!executor.awaitTermination(5, TimeUnit.SECONDS)) {
        executor.shutdownNow();
    }
} catch (InterruptedException ex) {
    executor.shutdownNow();
    Thread.currentThread().interrupt();
}
```

After catching interruption, restore the flag if the method does not propagate the exception upward. If further waiting is needed after restoring the flag, redesign the cleanup sequence so you do not inadvertently call an interruptible operation and immediately get interrupted again.

## 13. Full example: Future timeout and stopping the executor

The following example illustrates the caller waiting only two seconds. The task can run longer, so on timeout the caller requests Future cancellation. The executor is then shut down and awaited for a bounded duration.

Create `TimedFutureDemo.java`:

```java
import java.util.concurrent.Callable;
import java.util.concurrent.ExecutionException;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.TimeoutException;

public class TimedFutureDemo {

    private static String performWork() throws InterruptedException {
        Thread.sleep(5000);
        return "completed";
    }

    private static void shutdownAndAwait(ExecutorService executor) {
        executor.shutdown();

        try {
            if (!executor.awaitTermination(2, TimeUnit.SECONDS)) {
                executor.shutdownNow();

                if (!executor.awaitTermination(2, TimeUnit.SECONDS)) {
                    System.err.println("executor did not terminate");
                }
            }
        } catch (InterruptedException ex) {
            executor.shutdownNow();
            Thread.currentThread().interrupt();
        }
    }

    public static void main(String[] args) {
        ExecutorService executor = Executors.newSingleThreadExecutor();

        Future<String> future = executor.submit(new Callable<String>() {
            @Override
            public String call() throws Exception {
                return performWork();
            }
        });

        try {
            String result = future.get(2, TimeUnit.SECONDS);
            System.out.println("result=" + result);
        } catch (TimeoutException ex) {
            System.out.println("request timed out; cancellation requested");
            future.cancel(true);
        } catch (ExecutionException ex) {
            System.err.println("task failed: " + ex.getCause());
        } catch (InterruptedException ex) {
            future.cancel(true);
            Thread.currentThread().interrupt();
        } finally {
            shutdownAndAwait(executor);
        }
    }
}
```

Compile and run:

```bash
javac TimedFutureDemo.java
java TimedFutureDemo
```

Given the task does not finish after two seconds, the caller times out and calls `cancel(true)`. `Thread.sleep` responds to interruption so the example task can exit early. If `performWork` is replaced with an I/O call or computation that does not check interrupts, cancellation may not stop the task immediately.

The example also shows that `Future.get`'s timeout and the executor termination wait timeout are two separate limits. Total shutdown time can add the executor wait time; if a single end-to-end deadline is required, compute remaining time from the same `Deadline` for both phases.

## 14. Propagating deadlines across multiple tiers

In multi-tier systems, each tier typically calls another tier. If every tier sets its own timeout equal to the full initial budget, total time can multiply by the number of tiers.

Suppose a request has a 2-second budget:

```text
API Gateway       Service A       Service B       Database
    |                 |               |               |
    |---- 2s -------->|               |               |
    |                 |---- 2s ------>|               |
    |                 |               |---- 2s ------>|
    |                 |               |               |
    |<----------- tổng thời gian có thể vượt 2s -------|
```

Better coordination:

1. The gateway defines the total budget.
2. Each service receives the remaining budget.
3. A service subtracts local processing time before calling downstream.
4. If remaining is exhausted, the service does not start a new call.
5. Each I/O client sets a timeout fitting the remaining budget.
6. On timeout, the service chooses retry, fallback, or returning an error per policy.

Retries must consume the same budget as well. Do not restart a full timeout on each retry; doing so can stretch one request out for a very long time even though every individual call has a timeout.

### 14.1. Downstream timeout must be less than or equal to remaining

If a service has 400 ms left in its deadline, it should not call the database with a 2-second timeout. Pass the remaining budget to the driver/client and keep a small margin for response processing, cleanup, and returning results if the architecture requires it.

An application-layer timeout does not automatically close a socket or query. Configure proper timeouts on the HTTP client, JDBC driver, RPC framework, or I/O library performing the work.

### 14.2. Retry only when budget remains and the error is retryable

Before each retry:

- Check remaining time.
- Determine whether the error is transient or a business error.
- Ensure the operation is safely retryable or idempotent.
- Apply suitable backoff without exceeding the deadline.
- Limit retry attempts to avoid cascading load.

Infinite retries or retries with reset timeouts can turn a localized glitch into system-wide overload.

## 15. Common mistakes and fixes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Using unbounded waits for dependencies that can hang | Threads and resources are held indefinitely | Choose an appropriate timeout |
| Resetting the full timeout at every step | Total duration exceeds request deadline | Use a shared deadline and remaining time |
| Thinking `Future.get(timeout)` stops the task | Task can keep running in the executor | Call cancel per policy and design cooperative tasks |
| Thinking `cancel(true)` always stops immediately | Tasks ignoring interrupts keep running | Check interruption and set timeouts on I/O APIs |
| Converting all exceptions to timeout | Loses task error, cancellation, and interruption info | Keep each exception type separate |
| Ignoring the boolean from `CountDownLatch.await` | Proceeding even though components are not ready | Handle the `false` branch |
| Ignoring `false` from `Semaphore.tryAcquire` | Using resource without a permit | Reject, defer, or fall back |
| Releasing semaphore when acquire failed | Incorrectly increases permits and breaks limit | Release only after successful acquire |
| Treating `null` from timed queue poll as interruption | Confusing timeout with a stop signal | Distinguish `null` from `InterruptedException` |
| Forgetting `shutdown()` before `awaitTermination` | Executor never enters termination wait state | Shut down first, then await |
| Using nanoTime as cross-service timestamp | Clock origins across processes are incompatible | Pass remaining duration or agreed wall-clock deadline |
| Retrying with a fresh full timeout | A single request can run unboundedly | Retry within the shared budget |
| Dropping Future on timeout and forgetting cleanup | Task can hold workers/connections | Cancel, close resources, and monitor executor |
| Setting timeout only on caller, not on I/O | Thread can hang in I/O unresponsive to interrupts | Configure timeouts in client/driver |
| Using one shared timeout for all dependencies | Resources with different latencies are mismanaged | Choose budgets by each dependency's SLA and behavior |

## 16. Timeout design checklist

Before deploying a coordination flow to production, answer:

1. Which condition is being awaited?
2. Is there a fitting timed API or must the calling layer build a deadline?
3. Is the timeout budgeted for one operation or the whole request?
4. Does every step use remaining time from the same deadline?
5. On timeout, do we return an error, fall back, retry, or drop the request?
6. Does the running task need cancellation?
7. Does the task respond to interruption?
8. Which resources must be closed in `finally`?
9. Do external I/O APIs have their own timeouts?
10. Is interruption propagated or restored properly?
11. Is the executor shut down and checked for termination?
12. Are retries bounded and safe with respect to side effects?
13. Which metrics are recorded: timeout count, latency, cancellation, tasks still running after timeout?
14. Are deadlines propagated across tiers without resetting the budget?

Timeouts should be part of the operational contract: callers know how long they wait, the system knows what to do on expiration, and resources are released in a deterministic sequence.

## 17. Self-check exercises

1. What does `CountDownLatch.await(2, SECONDS)` return if the latch has not reached zero after two seconds?
2. Which exception does `Future.get(2, SECONDS)` throw when the task has not finished?
3. After `TimeoutException` from `Future.get`, does the task automatically stop?
4. What does `Future.cancel(true)` request for the thread running the task?
5. Why is cancellation not rollback?
6. How can `CyclicBarrier.await(timeout, unit)` affect other waiting threads?
7. In what situation does `Semaphore.tryAcquire(timeout, unit)` return `false`?
8. Why must permits be released only after a successful acquire?
9. What does `BlockingQueue.poll(timeout, unit)` return when time expires?
10. After which operations should `ExecutorService.awaitTermination` be called?
11. Why use `System.nanoTime()` for relative timeouts?
12. Why should you not send a `nanoTime` value from one service to another?
13. A request has three steps, each with a 3-second timeout. Can total duration exceed 3 seconds?
14. When is it necessary to configure timeouts directly in the HTTP client or JDBC driver?
15. Why must retries use remaining time from the overall deadline?

**Suggested answers:**

1. Returns `false`.
2. `TimeoutException`.
3. No. The Future may continue running.
4. Requests cancellation and can interrupt the executing thread if the task is running.
5. Side effects that already happened are not automatically undone.
6. The barrier can transition to broken and other waiters receive `BrokenBarrierException`.
7. Time expired before obtaining a permit.
8. Releasing without acquiring inflates permits erroneously.
9. Returns `null`.
10. After `shutdown()` or `shutdownNow()`.
11. Because it measures elapsed time and does not depend on wall-clock adjustments.
12. Because `nanoTime`'s origin is not a shared timestamp across processes.
13. It can reach nearly 9 seconds if each step waits out its own timeout.
14. When work inside the client/driver can keep running despite caller timeout or thread interruption.
15. So total request duration stays within the committed budget.

## 18. References

- [Java SE API — Future](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/Future.html): timed `get`, cancellation, and task state.
- [Java SE API — CountDownLatch](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/CountDownLatch.html): waiting on a group of tasks with a deadline.
- [Java SE API — CyclicBarrier](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/CyclicBarrier.html): rendezvous and barrier timeout.
- [Java SE API — Semaphore](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/Semaphore.html): timed permit acquisition.
- [Java SE API — BlockingQueue](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/BlockingQueue.html): timed offer/poll and producer/consumer coordination.
- [Java SE API — Condition](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/locks/Condition.html): timed await and interruption.
- [Java SE API — ExecutorService](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/ExecutorService.html): shutdown and awaitTermination.
- [Java SE API — System.nanoTime](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/System.html#nanoTime()): measuring elapsed time with a monotonic clock.

**Takeaway:** Timeout bounds how long the caller waits; interruption is a signal asking a thread to stop cooperatively; cancellation is a request to cancel a task. Choose the timed API matching the awaited condition, share one `System.nanoTime()` deadline for the whole request, pass remaining time through each step, and set timeouts on external I/O APIs too. When time expires, explicitly decide fallback, cancellation, cleanup, and retry policies; never assume timeout automatically stops running work.
