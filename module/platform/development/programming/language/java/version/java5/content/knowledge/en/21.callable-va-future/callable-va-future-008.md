# Limitations of Cooperative Task Cancellation via Interruption

## 1. The Problem: Why Can't Tasks Be Safely Stopped Arbitrarily?

In a Java application, a task may be running in a dedicated thread or a worker managed by an `ExecutorService`. When a user cancels a request, a processing deadline expires, or the system begins shutting down, the application needs to request the task to stop.

A common misconception is thinking that calling `Future.cancel(true)` will immediately terminate the running code. In reality, **interrupt is a signal requesting the thread to stop cooperatively**. The JVM does not forcibly terminate an arbitrary Java task just because another thread calls `interrupt()`.

This mechanism is called **cooperative cancellation**:

1. A component sends an interrupt request to the executing thread.
2. The target thread receives the signal via interrupt status or an interruptible blocking operation.
3. The task code checks the signal, exits the processing loop at a safe point, and cleans up resources.
4. The coordinating component waits for confirmation that the task actually finished if business logic needs to know the completion time.

Java 5 introduced `Callable`, `Future`, and executor APIs, providing a way to manage tasks and request cancellation in a controlled manner. Interruption principles remain foundational in modern Java.

After this lesson, you can:

- Distinguish a Future's cancelled status from the executing thread having finished.
- Understand `cancel(true)` and `cancel(false)`.
- Properly handle `InterruptedException` and interrupt status.
- Write tasks that check cancellation requests at safe points.
- Identify blocking APIs capable of responding to interrupts.
- Distinguish cancelling one task, shutting down an executor, and waiting result timeouts.
- Avoid swallowing interrupt signals or using unsafe thread-stopping mechanisms.

## 2. Interrupt Is a Signal, Not a Forcible Stop Command

A thread has an interrupt status. Another thread can call:

```java
Thread worker = ...;
worker.interrupt();
```

This call **requests interrupting** the target thread. It does not directly terminate the thread and does not automatically roll back changes the task has made.

If the thread is executing normal computation code, interrupt usually only sets the interrupt status. The task must actively check it:

```java
while (!Thread.currentThread().isInterrupted()) {
    doOneUnitOfWork();
}
```

When noticing the signal, the task should stop at a safe boundary, release resources, and return control.

If the thread is waiting in an interruptible operation such as `Thread.sleep()` or `BlockingQueue.take()`, the operation can throw `InterruptedException` to report that waiting was interrupted.

### 2.1. Interrupt Status and Two Checking Methods

Java provides two common ways to check:

| API | Meaning | Clears interrupt status? |
| --- | --- | --- |
| `Thread.currentThread().isInterrupted()` | Checks the current thread's status | No |
| `Thread.interrupted()` | Checks the current thread's status | Yes, clears status after reading |

Example:

```java
Thread.currentThread().interrupt();

System.out.println(Thread.currentThread().isInterrupted()); // true
System.out.println(Thread.interrupted());                   // true
System.out.println(Thread.currentThread().isInterrupted()); // false
```

`Thread.interrupted()` is a static method that checks **the current thread**, while clearing the status. If you only want to know whether the task should stop, `isInterrupted()` is usually better because it does not consume the signal.

Do not call `Thread.interrupted()` arbitrarily inside a library or loop if you do not intend to handle the signal. Clearing the flag can prevent upper calling layers from knowing the task was asked to stop.

### 2.2. When Is Interrupt Status Cleared?

Some blocking operations can throw `InterruptedException` upon receiving an interrupt. When the exception is thrown, the thread's interrupt status is usually **cleared** per the contract of these APIs.

Example:

```java
try {
    Thread.sleep(10_000);
} catch (InterruptedException interrupted) {
    System.out.println(Thread.currentThread().isInterrupted()); // false
}
```

Therefore, if you catch the exception without propagating it, exiting the task, or restoring the interrupt status, the interrupt signal can be lost.

This is one of the common reasons applications fail to shut down on time.

## 3. Future.cancel(true) and cancel(false)

`Future<V>` represents the future result of a task. The method:

```java
boolean cancel(boolean mayInterruptIfRunning);
```

requests cancelling the task and accepts a parameter indicating whether it is permitted to **attempt to interrupt the thread running the task**.

| Call | Task not yet started | Task running | Future |
| --- | --- | --- | --- |
| `cancel(false)` | If cancelled successfully, task is not started | Does not request interrupting thread; running code may continue | Can transition to cancelled state |
| `cancel(true)` | If cancelled successfully, task is not started | Executor/Future attempts to interrupt the thread running the task | Can transition to cancelled state |

Points to remember:

- `true` means **permitted to try interrupting**, not a guarantee the task will stop.
- `false` does not request interrupting the running thread.
- When cancellation succeeds, `isCancelled()` returns `true` and `get()` throws `CancellationException`.
- The Future may report finished in its API state while task code is still running cleanup if the task does not respond to interrupts immediately.
- If the task has already completed or cannot be cancelled in its current state, `cancel` may return `false`.

### 3.1. Future State Is Not Identical to Thread Lifecycle

Example of a task ignoring interrupts:

```java
Callable<Void> task = () -> {
    long end = System.nanoTime() + 5_000_000_000L;

    while (System.nanoTime() < end) {
        // Tính toán và cố tình không kiểm tra interrupt.
    }
    return null;
};

Future<Void> future = executor.submit(task);
future.cancel(true);
```

The Future can transition to the cancelled state, yet a computation loop without interrupt check points can keep running until it finishes naturally.

Therefore:

```text
future.isCancelled() == true
không chứng minh thread đã ngừng chạy.
```

If business logic needs to know cleanup is done or resources have been released, use a separate completion signal such as `CountDownLatch`, task state, or an explicitly designed shutdown protocol.

## 4. Handling InterruptedException Properly

`InterruptedException` typically appears when a thread is waiting in an interruptible API. Handling depends on the method's responsibility.

### 4.1. Can Propagate the Exception to the Caller

If the method already declares `throws InterruptedException`, the simple approach is usually letting the exception propagate up:

```java
void waitForWork() throws InterruptedException {
    queue.take();
}
```

The caller is responsible for deciding to stop, clean up, or propagate further. When propagating the exception as-is, there is no need to call `interrupt()` again just to restore the flag; the API already uses the exception as a control signal.

### 4.2. Cannot Propagate Checked Exceptions: Restore Interrupt Status

`Runnable.run()` does not declare `throws InterruptedException`. If a Runnable catches the exception and cannot propagate it per its signature, the standard practice is restoring the interrupt status and then exiting or forwarding the signal per a dedicated contract.

```java
Runnable task = () -> {
    try {
        performBlockingWork();
    } catch (InterruptedException interrupted) {
        Thread.currentThread().interrupt();
        return;
    }
};
```

Calling `Thread.currentThread().interrupt()` sets the signal again after the blocking operation cleared it. The coordinating layer or enclosing code can detect that the thread was interrupted.

Do not catch and merely log:

```java
try {
    queue.take();
} catch (InterruptedException ignored) {
    // Sai: nuốt tín hiệu, task tiếp tục như bình thường.
}
```

### 4.3. Cleanup Then Propagate

If the task owns resources, clean up in `finally` and propagate the exception:

```java
Callable<Integer> task = () -> {
    Resource resource = openResource();

    try {
        return process(resource);
    } finally {
        resource.close();
    }
};
```

If `process` calls an API that throws `InterruptedException`, the `finally` block still runs as the stack unwinds. The `call()` method of `Callable` can declare `throws Exception`, so the exception can pass through `FutureTask` and be observed via `Future.get()` if the Future was not cancelled earlier.

In practice, cleanup itself can also fail or be interrupted. Clearly define primary errors, cleanup errors, and resource release policies; do not let cleanup accidentally swallow the stop signal.

## 5. Writing Tasks That Cooperatively Stop at Safe Points

A long task should be divided into units of work where cancellation can be checked. It is not necessary to check after every instruction; pick points where state is consistent and resources can be released.

Batch processing example:

```java
final class ImportTask implements Callable<Integer> {
    private final List<Record> records;

    ImportTask(List<Record> records) {
        this.records = records;
    }

    @Override
    public Integer call() throws InterruptedException {
        int imported = 0;

        for (Record record : records) {
            if (Thread.currentThread().isInterrupted()) {
                throw new InterruptedException("Import cancelled");
            }

            validate(record);
            persist(record);
            imported++;
        }

        return imported;
    }
}
```

Here each record is a check boundary. If an interrupt arrives after starting to write a record, the task finishes the ongoing update and then checks before the next record.

However, if `persist(record)` has side effects that cannot be rolled back, transactions/idempotency or progress state must be added. Interrupt does not automatically undo already-saved records.

### 5.1. Checking Before and After Long Operations

For tasks with several waiting steps:

```java
void processBatch() throws InterruptedException {
    checkInterrupted();

    loadInput();

    checkInterrupted();

    transformData();

    checkInterrupted();

    writeOutput();
}

private static void checkInterrupted() throws InterruptedException {
    if (Thread.currentThread().isInterrupted()) {
        throw new InterruptedException("Cancellation requested");
    }
}
```

Checking after each step helps the task respond faster. However, place checks at **consistent boundaries**: for instance, do not abort halfway through a multi-step update without transactions or a recovery mechanism.

### 5.2. Non-Blocking Computation Loops

If a task only performs CPU computation without calling blocking APIs, it must check manually:

```java
long calculate(long limit) throws InterruptedException {
    long result = 0;

    for (long i = 0; i < limit; i++) {
        if ((i & 0x3FFF) == 0
                && Thread.currentThread().isInterrupted()) {
            throw new InterruptedException("Calculation cancelled");
        }

        result += i;
    }

    return result;
}
```

Checking in batches of steps reduces overhead in hot loops. The check interval should be chosen according to latency requirements and computation cost.

## 6. Common Interruptible APIs

Many standard APIs can respond to interrupts with `InterruptedException` or a corresponding mechanism:

| API | Behavior when interrupted |
| --- | --- |
| `Thread.sleep(...)` | Throws `InterruptedException` |
| `Object.wait(...)` | Throws `InterruptedException` |
| `Thread.join(...)` | Throws `InterruptedException` |
| `BlockingQueue.take()/put()` | Throws `InterruptedException` when having to wait |
| `CountDownLatch.await()` | Throws `InterruptedException` while waiting |
| `Semaphore.acquire()` | Throws `InterruptedException` while waiting for a permit |
| `ReentrantLock.lockInterruptibly()` | Allows abandoning waiting for a lock when interrupted |
| `Condition.await()` | Throws `InterruptedException` while waiting |
| `Future.get()` | Thread waiting for result can be interrupted |
| `ExecutorService.awaitTermination()` | Thread waiting for executor termination can be interrupted |

Not every method has an interruptible variant. For instance, `ReentrantLock.lock()` does not provide the same interruptible waiting contract as `lockInterruptibly()`.

Example:

```java
Lock lock = new ReentrantLock();

try {
    lock.lockInterruptibly();
    try {
        updateSharedState();
    } finally {
        lock.unlock();
    }
} catch (InterruptedException interrupted) {
    Thread.currentThread().interrupt();
}
```

If the method can propagate the exception up, consider declaring `throws InterruptedException` instead of restoring status right here. The example above illustrates a case where the current layer must keep a signature without checked exceptions.

### 6.1. LockSupport.park Behaves Differently

`LockSupport.park()` can return when the thread is interrupted, yet it **does not clear interrupt status** the way APIs throwing `InterruptedException` do. It can also return for other reasons, so callers must check the condition and thread state.

Do not use `park()` as a direct substitute for `sleep()` if you do not yet understand permit rules, spurious returns, and interrupt status.

### 6.2. I/O Does Not Always Stop with Just an Interrupt

You cannot assume every I/O operation responds to interrupts like `Thread.sleep()`. Behavior depends on the API and resource type.

With channels implementing `InterruptibleChannel` in Java NIO, interrupting while a thread is blocked can close the channel and throw `ClosedByInterruptException`, while setting interrupt status. Some other I/O APIs may require timeouts or closing the resource from a management thread.

Practical designs should:

- Use timeouts for network/database operations when the API supports them.
- Retain resource handles so a management component can close them when needed.
- Read the interrupt contract of the exact API in use.
- Not assume a single `interrupt()` call will wake up every kind of blocking I/O.
- Ensure safe closing of resources while the task is using them.

## 7. Complete Example: Cancelling a Callable with Future.cancel(true)

The following example simulates a data-import task. The task waits between steps using `sleep()`, so it responds to interrupts via `InterruptedException`. It has a `finally` block to announce that cleanup ran.

Save in `CallableCancellationDemo.java`:

```java
import java.util.concurrent.Callable;
import java.util.concurrent.CancellationException;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;

public final class CallableCancellationDemo {

    static final class ImportTask implements Callable<Integer> {
        private final CountDownLatch cleanupDone;

        ImportTask(CountDownLatch cleanupDone) {
            this.cleanupDone = cleanupDone;
        }

        @Override
        public Integer call() throws InterruptedException {
            int imported = 0;

            try {
                while (imported < 100) {
                    if (Thread.currentThread().isInterrupted()) {
                        throw new InterruptedException("Cancellation requested");
                    }

                    // Đại diện cho một bước xử lý có thể chờ.
                    TimeUnit.MILLISECONDS.sleep(100);
                    imported++;

                    System.out.println("Imported row " + imported);
                }

                return imported;
            } finally {
                // Đóng tài nguyên/ghi nhận trạng thái dừng trong ứng dụng thật.
                System.out.println("Task cleanup completed");
                cleanupDone.countDown();
            }
        }
    }

    public static void main(String[] args) {
        ExecutorService executor = Executors.newSingleThreadExecutor();
        CountDownLatch cleanupDone = new CountDownLatch(1);
        Future<Integer> future =
                executor.submit(new ImportTask(cleanupDone));

        try {
            TimeUnit.MILLISECONDS.sleep(350);

            boolean accepted = future.cancel(true);
            System.out.println("Cancellation accepted: " + accepted);

            try {
                Integer result = future.get();
                System.out.println("Result: " + result);
            } catch (CancellationException cancelled) {
                System.out.println("Future is cancelled");
            }

            // Future có thể đã cancelled trước khi finally của task hoàn tất.
            if (!cleanupDone.await(2, TimeUnit.SECONDS)) {
                System.out.println("Cleanup did not finish in time");
            }
        } catch (InterruptedException interrupted) {
            future.cancel(true);
            Thread.currentThread().interrupt();
        } finally {
            executor.shutdown();

            try {
                if (!executor.awaitTermination(2, TimeUnit.SECONDS)) {
                    executor.shutdownNow();
                }
            } catch (InterruptedException interrupted) {
                executor.shutdownNow();
                Thread.currentThread().interrupt();
            }
        }
    }
}
```

Compile and run:

```text
javac CallableCancellationDemo.java
java CallableCancellationDemo
```

Illustrative output:

```text
Imported row 1
Imported row 2
Imported row 3
Cancellation accepted: true
Future is cancelled
Task cleanup completed
```

The number of imported rows before cancellation may vary depending on scheduling. Points to observe:

1. Main submits the task via `submit()` and receives a `Future<Integer>`.
2. `cancel(true)` requests cancellation and allows interrupting the worker.
3. The sleeping worker receives the interrupt; `sleep` throws `InterruptedException`.
4. The `finally` block runs for cleanup.
5. `Future.get()` throws `CancellationException` because the Future was cancelled.
6. `CountDownLatch` gives the example a separate signal to wait for cleanup to finish.

`Future.get()` reports Future status, whereas the latch signals a task cleanup milestone. These two milestones can occur at different times.

The example uses a latch solely for illustration. In real applications, define completion states, cleanup timeouts, and actions when cleanup does not finish.

## 8. Timeout Does Not Automatically Cancel the Task

A common design mistake is thinking that calling `future.get(timeout, unit)` will automatically stop the task when time runs out.

Not true. `get(timeout, unit)` only limits **how long the calling thread waits for the result**. When expired, it throws `TimeoutException`; the task may continue running.

Example:

```java
Future<Result> future = executor.submit(task);

try {
    Result result = future.get(2, TimeUnit.SECONDS);
    use(result);
} catch (TimeoutException timeout) {
    // Chỉ hết thời gian chờ; task chưa tự động bị hủy.
    future.cancel(true); // Nếu chính sách yêu cầu dừng task.
}
```

Distinguish:

| API / situation | Meaning |
| --- | --- |
| `get(timeout, unit)` expires | Stops waiting and throws `TimeoutException` |
| `cancel(true)` | Requests cancellation; may interrupt the thread running the task |
| `cancel(false)` | Requests cancellation without interrupting a running task |
| `shutdown()` | Stops accepting new tasks; lets already-accepted tasks continue |
| `shutdownNow()` | Attempts to interrupt workers and returns tasks that have not started |

Timeout and cancellation are two separate policies. When the deadline expires, the application must decide whether to cancel the task, let it continue running in the background, retry, or record an overdue status.

## 9. Executor Shutdown and Cancelling a Future

`Future.cancel(true)` targets a specific task. `ExecutorService.shutdownNow()` affects the executor and the workers it manages.

### 9.1. shutdown()

`shutdown()`:

- Stops accepting new tasks.
- Lets already-accepted tasks continue running.
- Does not itself send interrupts to stop running tasks.
- The executor transitions to terminated only after relevant tasks finish.

### 9.2. shutdownNow()

`shutdownNow()`:

- Attempts to stop running tasks by interrupting workers.
- Prevents waiting tasks from starting and returns a list of tasks that have not started.
- Is a **best effort** request; tasks ignoring interrupts may continue.
- Does not automatically roll back side effects already performed.

Timed shutdown example:

```java
executor.shutdown();

try {
    if (!executor.awaitTermination(10, TimeUnit.SECONDS)) {
        List<Runnable> notStarted = executor.shutdownNow();
        System.out.println("Not started: " + notStarted.size());
    }
} catch (InterruptedException interrupted) {
    executor.shutdownNow();
    Thread.currentThread().interrupt();
}
```

If the thread calling `awaitTermination()` is interrupted, it must handle that signal as a stop request or propagate it to the caller. Restoring interrupt status is necessary if the current method cannot propagate checked exceptions.

**Do not treat `shutdownNow()` as a guarantee that all tasks have stopped.** Wait for termination, observe still-running tasks, and have recovery policies for unfinished work.

## 10. Situations Requiring Dedicated Design

### 10.1. Tasks Not Responding to Interrupts

If a task is:

- In a computation loop without checking interrupts.
- Waiting in an API that does not support interrupts.
- Stuck in a native call or external library without a timeout/close mechanism.
- Catching `InterruptedException` and continuing work.

then the cancellation request may fail to bring the task to a finished state within the desired deadline.

The solution is designing check points, timeouts, resource closing, or cancellable APIs appropriately. There is no safe Java command to forcibly stop arbitrary code.

### 10.2. Tasks with Side Effects

An interrupt may arrive after the task has already:

- Written part of the data.
- Sent a request to another service.
- Debited funds or created a transaction.
- Updated several records without finishing the batch.

Stopping a thread does not automatically undo these actions. Transactions, idempotency keys, checkpoints, progress states, or a business compensation workflow are needed.

A good design chooses cancellation boundaries where data can remain consistent. If operations are inside a transaction, let the transaction roll back per contract when an exception exits; do not assume every library automatically rolls back just because the thread was interrupted.

### 10.3. Child Tasks and Cancellation Propagation

A task may launch multiple child tasks. Cancelling the parent task's Future does not automatically guarantee all detached work stops.

If the parent task owns the Futures of child tasks, it needs to define a cancellation policy and propagate signals to them:

```java
for (Future<?> child : children) {
    child.cancel(true);
}
```

Do not orphan resources or child tasks when the parent task exits. With multiple branches of work, higher-level coordination APIs appropriate for the target JDK may be considered, while still understanding the cancellation contract of each task and library.

## 11. Common Mistakes and How to Fix Them

| Wrong practice | Consequence | Appropriate practice |
| --- | --- | --- |
| Thinking `cancel(true)` forcibly terminates the thread | Tasks ignoring interrupts keep running | Design tasks to stop cooperatively |
| Catching `InterruptedException` and ignoring it | Loses the stop signal | Propagate exception, exit, or restore status |
| Using `Thread.interrupted()` to check without knowing it clears the flag | Other layers do not receive the signal | Use `isInterrupted()` when only checking |
| Using `get(timeout)` and thinking the task stopped | Only the waiting thread timed out | Call `cancel` if policy requires |
| Thinking `Future.isDone()` proves cleanup finished | Future may be cancelled before task cleanup finishes | Use a separate cleanup completion signal if needed |
| Using `shutdown()` to interrupt running tasks | Running tasks continue | Use `shutdownNow()` when early stop requests are needed; manage cancellation explicitly |
| Calling `shutdownNow()` and assuming everything stopped | Uncooperative tasks may continue | Wait for termination and monitor workers/tasks |
| Checking interrupt inside an inconsistent transaction | Data may remain in a half-done state | Choose cancellation points and transaction boundaries |
| Sending interrupt without timeouts for uninterruptible I/O | Task may get stuck | Use timeouts/close or I/O APIs with an interrupt contract |
| Using Thread.stop for a quick stop | Can break invariants and leave data inconsistent | Use cooperative cancellation |
| Interrupting pool workers directly by name | May interrupt the wrong task or disrupt reused workers | Cancel the Future owning the task or shut down the executor |

## 12. Do Not Use Obsolete Forcible Thread-Stopping Mechanisms

`Thread.stop()` is an unsafe API and has been deprecated for a long time. It can stop a thread in the middle of an update operation, release monitors while objects are in an inconsistent state, and cause other threads to observe corrupted data.

Old forcible thread-stopping/suspending APIs are not solutions for modern cancellation. Do not use them to replace interrupts, timeouts, resource closing, or transactions.

The modern model is:

1. The task owner issues a cancellation request.
2. The task receives the signal at a stoppable point.
3. The task cleans up and finishes.
4. The owner observes the result or termination state.
5. If it does not stop within the deadline, the system applies a defined operational policy.

## 13. Self-Assessment Exercises

### Exercise 1. Does cancel(true) Definitely Stop?

A Callable runs a 10-minute CPU loop without checking interrupts. Main calls `future.cancel(true)`. Can we conclude the worker has stopped?

**Answer:** No. The Future may transition to the cancelled state, yet loop code not checking interrupts can keep running. Check points or an appropriate stopping mechanism must be added.

### Exercise 2. Why Is Restoring Interrupt Status Needed?

A Runnable calls `queue.take()`, catches `InterruptedException`, and continues the loop. What is the risk?

**Answer:** The blocking operation cleared the interrupt status when throwing the exception. If the Runnable swallows the exception, it ignores the stop request. It should terminate the task or restore the status with `Thread.currentThread().interrupt()` and return control.

### Exercise 3. cancel(false) and cancel(true)

A task is running. How does calling `cancel(false)` differ from `cancel(true)`?

**Answer:** Both can cancel the Future if cancellation succeeds; `cancel(false)` does not request interrupting the running thread, whereas `cancel(true)` allows attempting to interrupt that thread. Neither guarantees the task stops if the code does not cooperate.

### Exercise 4. Does get(timeout) Cancel the Task?

Main calls `future.get(1, SECONDS)` and receives `TimeoutException`. Does the task automatically stop?

**Answer:** No. Only the caller's waiting operation timed out. To cancel the task, `future.cancel(true)` must be called or another cancellation policy applied.

### Exercise 5. Future Cancelled Yet Cleanup Unfinished

`future.cancel(true)` returns true and `future.get()` throws `CancellationException`. Why might resources still be in the process of being released?

**Answer:** The Future reflects the computation's cancellation state per the API, yet the task may still be running cleanup after receiving the interrupt. If knowing cleanup completed is necessary, a separate signal/lifecycle is needed.

### Exercise 6. shutdown or shutdownNow?

When the application begins a normal stop and wants running tasks to finish within 10 seconds, which API should be started with?

**Answer:** Call `shutdown()` to stop accepting new tasks and wait with `awaitTermination(10, ...)`. If time expires without finishing, `shutdownNow()` can be called to attempt interrupting workers; unresponsive tasks still must be handled.

## 14. Cancellation Design Checklist

Before releasing a long-running task:

1. What interrupt check points does the task have?
2. Do the blocking APIs used support interrupts?
3. If interrupted, does the task release resources in `finally`?
4. Is `InterruptedException` properly propagated, exited on, or status-restored?
5. Is `Thread.interrupted()` called anywhere that accidentally clears the signal?
6. Is the Future retained by the task's owning component to call `cancel`?
7. Could the task be performing partial side effects? How are transactions/idempotency/checkpoints designed?
8. Is waiting timeout for results distinguished from a task cancellation request?
9. Does executor shutdown have a deadline and handling path for unstarted tasks?
10. Is there a separate signal to confirm cleanup/termination if business logic requires it?
11. Do child tasks receive cancellation when the parent task is cancelled?
12. Are blocking tasks, CPU-bound tasks, interrupt-ignoring tasks, and tasks in cleanup tested?

## 15. References

- [Java SE 25 API — `Thread`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/Thread.html): interrupt status, `interrupt()`, `isInterrupted()`, and `interrupted()`.
- [Java SE 25 API — `Future`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/Future.html): `cancel(boolean)`, `isCancelled()`, and `get()` contracts.
- [Java SE 25 API — `Callable`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/Callable.html): task returning a result and capable of throwing exceptions.
- [Java SE 25 API — `ExecutorService`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/ExecutorService.html): `shutdown`, `shutdownNow`, `awaitTermination`, and executor lifecycle.
- [Java SE 25 API — `BlockingQueue`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/BlockingQueue.html): interruptible waiting operations.
- [Java SE 25 API — `InterruptibleChannel`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/nio/channels/InterruptibleChannel.html): behavior when a thread is interrupted while waiting for I/O on an interruptible channel.
- [Java Language Specification `17 — Threads and Locks](https://docs.oracle.com/javase/specs/jls/se25/html/jls-17.html): Java's memory model and synchronization semantics.

**Key takeaway:** Interrupt is a **cooperative stop request**, not a command to forcibly terminate a thread. `Future.cancel(true)` can send an interrupt signal to the worker, but the task must respond, clean up, and finish at a safe point. Distinguish Future cancelled, task termination, and cleanup completion; handle `InterruptedException` responsibly and use timeout/shutdown according to the API contract.
