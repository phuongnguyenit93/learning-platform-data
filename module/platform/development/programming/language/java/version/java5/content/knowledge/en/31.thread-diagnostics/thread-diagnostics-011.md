# Testing Task Shutdown via Interruption

## 1. Interruption is a cooperative stop request

In Java, interrupt is a mechanism for sending a signal to a thread requesting it to pay attention and consider stopping its work. Calling `thread.interrupt()` does not forcibly terminate the thread, does not roll back side effects, and does not automatically release resources the thread is using.

A task must actively respond to the signal:

- A task waiting in an interruptible API may receive `InterruptedException`.
- A CPU-bound task must periodically check its interrupt status.
- A multi-step task should check at work boundaries to stop cleanly.
- A task must clean up resources before exiting.
- The component managing the task must verify the task actually finished, not just verify that the cancel command was sent.

This is the foundational cancellation mechanism introduced in Java 5 and still applicable in modern Java. It is used with direct threads, `ExecutorService`, `Future`, and standard concurrency APIs.

This lesson belongs to the **Thread Diagnostics** chapter of the `JAVA_VERSION_JAVA5` module. The module systematizes Java 5 foundations that remain practical, including concurrency APIs and the Java Memory Model.

After this lesson, you will be able to:

1. Explain the interrupt flag and the meaning of a cooperative stop request.
2. Distinguish `isInterrupted()` from `Thread.interrupted()`.
3. Identify waiting APIs that can throw `InterruptedException`.
4. Handle the exception without accidentally swallowing the interrupt signal.
5. Design CPU-bound loops that check for cancellation.
6. Test task shutdown using latches, timeouts, and interrupt signals.
7. Distinguish `Future.cancel(true)` from actual task termination.
8. Test executor shutdown and verify cleanup.

## 2. The interrupt flag is a state, not a counter

Every thread has an interrupt status. When calling `interrupt()` on a live thread, this status is set and certain wait operations may be woken up.

Example:

```java
Thread worker = new Thread(() -> doWork());
worker.start();

worker.interrupt();
```

The call above sends a request to the worker. If the worker neither checks the status nor calls an interruptible API, it may continue running as before.

Interrupt is not a counter of request count. Calling interrupt multiple times does not create multiple queued cancellation events to handle one by one; the state primarily represents whether the thread is marked interrupted.

### 2.1. isInterrupted() does not clear the status

`thread.isInterrupted()` checks the interrupt status of the target thread and does not clear the flag:

```java
if (Thread.currentThread().isInterrupted()) {
    return;
}
```

This is usually the right choice inside loops because checking preserves the signal for callers or higher layers.

### 2.2. Thread.interrupted() checks and clears the current status

`Thread.interrupted()` is a static method that checks the current thread's interrupt status and **clears that status** when returning true:

```java
if (Thread.interrupted()) {
    throw new InterruptedException();
}
```

Use it when actively consuming the signal and converting it into another control flow, such as throwing `InterruptedException`. Do not call it repeatedly at random because subsequent checks may see false since the flag was cleared.

| API | Which thread is checked | Clears interrupt status? |
| --- | --- | --- |
| `thread.isInterrupted()` | Referenced thread | No |
| `Thread.currentThread().isInterrupted()` | Current thread | No |
| `Thread.interrupted()` | Current thread | Yes, if status was true |

## 3. Common interruptible APIs

Many standard concurrency APIs and wait operations respond to interrupts by throwing `InterruptedException`. When this exception is thrown, the interrupt status is usually cleared per the operation's contract.

| API | When interrupted |
| --- | --- |
| `Thread.sleep(...)` | Throws `InterruptedException` |
| `Object.wait(...)` | Throws `InterruptedException` |
| `Thread.join(...)` | Throws `InterruptedException` |
| `BlockingQueue.take()/put()` | Throws `InterruptedException` |
| `CountDownLatch.await()` | Throws `InterruptedException` |
| `Semaphore.acquire()` | Throws `InterruptedException` |
| `Lock.lockInterruptibly()` | Throws `InterruptedException` |
| `Condition.await()` | Throws `InterruptedException` |
| `Future.get()` | The thread waiting for the result receives `InterruptedException` |

Distinguish interrupting a thread from cancelling a task. For example, interrupting the thread calling `Future.get()` can make the waiting thread itself stop waiting for the result; it does not automatically cancel the computation that the Future represents. To request cancelling the task, use Future's cancellation mechanism.

### 3.1. APIs that do not wait on interrupts the same way

`Lock.lock()` has no contract to throw `InterruptedException` to cancel waiting for the lock. If interruptible lock acquisition is needed, use `lockInterruptibly()` or timed `tryLock(...)`.

`LockSupport.park()` returns when the thread is interrupted, without throwing `InterruptedException` and without clearing the interrupt status. Loops using park must check status and predicates.

Some I/O APIs have their own contracts. For example, operations on `InterruptibleChannel` may close the channel and throw `ClosedByInterruptException` when the thread is interrupted. Do not infer that every I/O call stops automatically just because the interrupt flag is set; read the specific API contract.

## 4. Handling InterruptedException properly

When a method declares `throws InterruptedException`, it is usually best to propagate the exception upward so the caller decides the stop policy:

```java
void waitForWork() throws InterruptedException {
    Item item = queue.take();
    process(item);
}
```

If the method cannot propagate the exception due to its contract, restore the interrupt status after handling cleanup:

```java
void runWorker() {
    try {
        runLoop();
    } catch (InterruptedException interrupted) {
        // Ghi nhận yêu cầu dừng hoặc hoàn tất cleanup cần thiết.
        Thread.currentThread().interrupt();
    } finally {
        closeResources();
    }
}
```

In the example, the flag is restored so the thread management layer or subsequent code can recognize the stop request. Cleanup in `finally` should have a clear contract; if cleanup also needs interruptible operations, design separately how cleanup completes rather than accidentally letting the interrupt skip it.

### 4.1. Do not swallow interrupts

Wrong pattern:

```java
try {
    queue.take();
} catch (InterruptedException ignored) {
    // Tiếp tục như chưa có gì xảy ra.
}
```

If the exception is ignored, the interrupt status has been cleared and the task continues running. Calling components may believe the task has stopped while in reality it keeps processing work.

Two common approaches:

- Propagate `InterruptedException` upward if the method signature allows.
- If it must be handled locally, complete necessary cleanup and call `Thread.currentThread().interrupt()` before returning or exiting.

Do not restore the flag and then immediately call another interruptible API in a loop without handling the state. That API may immediately throw the exception again, causing the task to spin.

### 4.2. Do not use broad catch to mask the signal

If catching `Exception` or `Throwable` at the task layer, ensure `InterruptedException` is not turned into a regular business error. Handle the interruption branch first, preserve cancellation semantics, and only then handle remaining exceptions.

## 5. Stopping CPU-bound tasks by checking interrupt

A CPU-bound task might not call any waiting API. In that case, the interrupt flag does not automatically terminate the loop. Code must check the flag periodically:

```java
void calculate() {
    while (!Thread.currentThread().isInterrupted()) {
        processOneChunk();
    }
}
```

Each chunk should have a bounded duration so the task responds to cancellation in reasonable time. If a chunk runs for several minutes without checking, interrupting cannot make the task stop promptly.

If interruption needs to be propagated via signature:

```java
void calculate() throws InterruptedException {
    while (true) {
        if (Thread.interrupted()) {
            throw new InterruptedException();
        }

        processOneChunk();
    }
}
```

Here `Thread.interrupted()` consumes the flag and turns the signal into an exception. Choose one consistent policy; do not both clear the flag and expect outer layers to re-read the same flag without an exception or another cancellation state.

### 5.1. Checking at work boundaries

There is no need to check interrupt on every tiny operation. You can check after each batch, each page of data, each encoding chunk, or before starting a time-consuming step.

What matters is that the time between two check points suits the application's shutdown requirement. If there are side effects, identify safe stopping points and which data needs commit/rollback.

### 5.2. Interrupt does not roll back side effects

If a task has already sent a request to an external service or written data to a database, interrupt does not automatically undo that operation. Cancellation must coordinate with transactions, idempotency, timeouts, and business protocols at the corresponding layer.

## 6. Example worker waiting on BlockingQueue and stopping via interrupt

Workers often wait for work in `BlockingQueue.take()`. When interrupted, take throws an exception; the worker can exit the loop and clean up:

```java
import java.util.concurrent.BlockingQueue;

final class QueueWorker implements Runnable {
    private final BlockingQueue<String> queue;

    QueueWorker(BlockingQueue<String> queue) {
        this.queue = queue;
    }

    @Override
    public void run() {
        try {
            while (!Thread.currentThread().isInterrupted()) {
                String item = queue.take();
                process(item);
            }
        } catch (InterruptedException interrupted) {
            Thread.currentThread().interrupt();
        } finally {
            cleanup();
        }
    }

    private void process(String item) {
        // Xử lý một phần tử.
    }

    private void cleanup() {
        // Đóng tài nguyên do worker sở hữu.
    }
}
```

The worker can be interrupted while waiting on an empty queue or while inside an interruptible API in `process`. If process swallows interruption, the worker may fail to stop as desired; all processing layers must obey the same contract.

If the queue still holds unprocessed work, explicitly decide whether other workers continue, unprocessed items are re-queued, or work is discarded per policy. Interrupt only stops the thread; it does not manage the backlog itself.

## 7. Directly testing that a thread responds to interrupt

A good test must prove two things:

1. The worker has entered the wait protocol or registered readiness.
2. After sending an interrupt, the worker observes the signal and reaches termination within a deadline.

Use `CountDownLatch` to synchronize tests instead of relying on `Thread.sleep()`:

```java
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicBoolean;

final class InterruptTest {
    static void verifyBlockingWorkerStops() throws InterruptedException {
        CountDownLatch started = new CountDownLatch(1);
        CountDownLatch finished = new CountDownLatch(1);
        AtomicBoolean interruptionObserved = new AtomicBoolean();

        Thread worker = new Thread(() -> {
            started.countDown();

            try {
                new CountDownLatch(1).await();
            } catch (InterruptedException interrupted) {
                interruptionObserved.set(true);
                Thread.currentThread().interrupt();
            } finally {
                finished.countDown();
            }
        }, "interrupt-test-worker");

        worker.start();

        try {
            if (!started.await(2, TimeUnit.SECONDS)) {
                throw new AssertionError("Worker did not start");
            }

            worker.interrupt();

            if (!finished.await(2, TimeUnit.SECONDS)) {
                throw new AssertionError("Worker did not finish after interrupt");
            }

            worker.join(1000);

            if (worker.isAlive()) {
                throw new AssertionError("Worker is still alive");
            }

            if (!interruptionObserved.get()) {
                throw new AssertionError("Worker did not observe interruption");
            }
        } finally {
            worker.interrupt();
            worker.join(1000);
        }
    }
}
```

The worker waits on a latch with count one so it will not complete on its own. The test sends an interrupt, confirms the worker enters `finally` via the `finished` latch, and checks that the thread has terminated.

There is a small race between `started.countDown()` and when the worker actually calls `await()`. That does not break the test: if the interrupt arrives before await, the interrupt status is already set and the next await call still receives the interruption. The test verifies the interrupt-response contract without depending on observing `Thread.State` at a fragile moment.

## 8. Testing cancellation with Future.cancel(true)

For tasks running in an executor, `Future.cancel(true)` requests cancelling the task and permits interrupting the thread executing the task. The cancel return value is not proof that the task has stopped.

Example:

```java
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;

final class FutureCancellationTest {
    static void verifyCancellationStopsTask() throws Exception {
        ExecutorService executor = Executors.newSingleThreadExecutor();
        CountDownLatch started = new CountDownLatch(1);
        CountDownLatch finished = new CountDownLatch(1);

        Future<?> future = executor.submit(() -> {
            started.countDown();
            try {
                new CountDownLatch(1).await();
            } catch (InterruptedException interrupted) {
                Thread.currentThread().interrupt();
            } finally {
                finished.countDown();
            }
        });

        try {
            if (!started.await(2, TimeUnit.SECONDS)) {
                throw new AssertionError("Task did not start");
            }

            if (!future.cancel(true)) {
                throw new AssertionError("Cancellation was not accepted");
            }

            if (!finished.await(2, TimeUnit.SECONDS)) {
                throw new AssertionError("Task ignored cancellation");
            }
        } finally {
            executor.shutdownNow();

            if (!executor.awaitTermination(2, TimeUnit.SECONDS)) {
                throw new AssertionError("Executor did not terminate");
            }
        }
    }
}
```

The test uses the `started` latch to be sure the task has run before cancelling. The `finished` latch confirms the task code actually reached `finally`.

`future.isCancelled()` only reflects the Future's state. A task may ignore interrupts and keep running even though the Future is marked cancelled. Therefore, if confirming resources have been released is needed, wait for a separate completion signal or confirm the executor has terminated.

### 8.1. cancel(false) and cancel(true)

- `cancel(false)` requests cancellation without requesting to interrupt the running thread.
- `cancel(true)` permits interrupting the thread executing the task if the executor knows that thread.
- If the task has not started yet, the Future can be cancelled before the task runs.
- If the task is running and ignores interrupts, it can continue executing.

Do not design tests that only check the boolean returned by cancel and conclude the task has ended.

## 9. Testing ExecutorService shutdown and shutdownNow

`shutdown()` stops accepting new tasks and allows already submitted tasks to continue to completion. It does not interrupt running tasks.

`shutdownNow()` attempts to stop running tasks by sending interrupts and returns the list of unstarted tasks in the queue. This is a best-effort attempt; the executor cannot force an uncooperative task to stop.

Bounded shutdown pattern:

```java
void stopExecutor(ExecutorService executor)
        throws InterruptedException {

    executor.shutdown();

    if (!executor.awaitTermination(2, TimeUnit.SECONDS)) {
        executor.shutdownNow();

        if (!executor.awaitTermination(2, TimeUnit.SECONDS)) {
            throw new IllegalStateException(
                    "Executor did not terminate");
        }
    }
}
```

This approach gives tasks a window to finish naturally. If that expires, request a stronger stop via interrupts with `shutdownNow`, then wait another bounded duration.

Do not call `awaitTermination` indefinitely in tests or shutdown paths if the system has deadlines. Record that the executor has not stopped and identify which tasks are unresponsive.

### 9.1. Shutdown does not replace task cleanup

The executor manages worker threads and task scheduling. Resources owned by tasks such as streams, sockets, files, or transactions still need to be closed/completed in `finally` or a separate cleanup mechanism.

If a task is interrupted mid-processing, code must stop safely before returning the thread to the pool.

## 10. Distinguishing interrupting the result-waiting thread from interrupting the task

A common mistake is confusing the two targets:

```java
Future<Result> future = executor.submit(this::compute);

// Thread hiện tại chờ kết quả:
Result result = future.get();
```

If the thread calling `get()` is interrupted, the waiting thread itself receives `InterruptedException`. The `compute` task is not automatically interrupted just because the waiter stopped waiting for the result.

To request cancelling the computation, call:

```java
future.cancel(true);
```

In an application, a request-receiving thread may be interrupted while the background task keeps running. Explicitly decide whether cancellation propagates from request to Future; do not assume cancelling waiting for a result also cancels the underlying work.

### 10.1. CompletionStage and cancellation

Asynchronous abstractions such as `CompletableFuture` have their own semantics. Cancelling a stage is not always equivalent to interrupting a thread executing an arbitrary computation. Check the executor and stage contract; if physical cancellation of the task is needed, keep an appropriate handle to the task/executor and design explicit propagation.

## 11. Testing CPU-bound tasks

CPU-bound tasks must check interrupts themselves. You can test using one latch reporting task start and one latch reporting completion:

```java
CountDownLatch started = new CountDownLatch(1);
CountDownLatch finished = new CountDownLatch(1);

Thread worker = new Thread(() -> {
    started.countDown();
    try {
        while (!Thread.currentThread().isInterrupted()) {
            performBoundedCpuChunk();
        }
    } finally {
        finished.countDown();
    }
});

worker.start();

if (!started.await(2, TimeUnit.SECONDS)) {
    throw new AssertionError("Worker did not start");
}

worker.interrupt();

if (!finished.await(2, TimeUnit.SECONDS)) {
    throw new AssertionError("CPU task did not stop");
}
```

`performBoundedCpuChunk()` must finish in a bounded amount of time. If it can run long or call a non-interruptible blocking API, the outer loop is not enough to guarantee prompt responsiveness.

Do not use an infinite busy loop just to test interrupts; it can consume CPU if the test fails. Use deadlines for assertions and clean up threads in `finally`.

## 12. Thread.sleep is not a test synchronization mechanism

Do not write tests like:

```java
worker.start();
Thread.sleep(100);
worker.interrupt();
Thread.sleep(100);
assertFalse(worker.isAlive());
```

Sleep durations do not prove the worker has started, entered the wait region, or finished cleanup. The test may pass on a fast machine and fail under heavy CI load.

Use:

- `CountDownLatch` to signal started/finished.
- `CyclicBarrier` or `Phaser` to synchronize multiple threads starting together.
- Finite timeouts for all wait operations in tests.
- `join(timeout)` and `awaitTermination(timeout, unit)` to verify termination.
- An atomic flag or test outcome to record that interruption was handled.

Do not test by waiting for a period and then inferring the thread is in `WAITING` or `TIMED_WAITING`. Thread states can change immediately after observation and do not prove the cancellation protocol is correct.

## 13. Cleanup and resources when interrupted

A task can be interrupted at any interruptible wait point. Therefore, resources must be protected with `try/finally` or try-with-resources:

```java
void processFile(Path path) throws IOException, InterruptedException {
    try (InputStream input = Files.newInputStream(path)) {
        while (true) {
            if (Thread.currentThread().isInterrupted()) {
                throw new InterruptedException();
            }

            int value = input.read();
            if (value < 0) {
                break;
            }

            processByte(value);
        }
    }
}
```

When interruption is converted into an exception, try-with-resources closes the stream before the exception escapes. However, interrupt does not guarantee all blocking I/O APIs are released in the same way; check the contract of the specific channel/stream.

### 13.1. Cleanup should not accidentally swallow the signal

If catching interruption for cleanup and then returning normally, the caller might not know the task was asked to stop. Propagate the exception upward or restore interrupt status after cleanup.

If cleanup involves an interruptible wait step, decide whether it must complete despite interrupts or can be cancelled. Do not use an empty catch just to make tests green while resources remain unreleased.

## 14. Interruption and locks

Not all ways of acquiring locks respond to interrupts:

```java
lock.lock(); // Chờ không interruptible theo contract Lock.
```

If waiting needs to be cancellable:

```java
lock.lockInterruptibly();
try {
    updateSharedState();
} finally {
    lock.unlock();
}
```

Timed `tryLock(timeout, unit)` can also throw `InterruptedException`. If acquisition does not succeed, the thread does not own the lock and must not call unlock.

With `synchronized` monitors, there is no interruptible monitor-acquisition overload. If a thread is waiting for a monitor, calling interrupt does not make it exit waiting for the monitor as an interruptible operation.

Design should consider lock contention, lock ordering, and lock hold times; interrupt is not a substitute for lock hierarchy or short critical sections.

## 15. Limitations of interruption

Interruption is a cooperative signal, so it has limitations:

- A task can ignore interrupts if it neither checks nor calls interruptible APIs.
- Native code or third-party libraries might not respond to interrupts the way the application expects.
- Interrupt does not roll back database transactions or side effects already sent externally.
- Interrupt does not automatically close all resources; cleanup must be programmed.
- `Future.cancel(true)` does not prove the task has finished.
- `shutdownNow()` does not guarantee all tasks stop.
- Interrupt sent to a terminated or not-yet-alive thread is not a stored signal for a future start.

If a task must stop by a deadline, design I/O timeouts, cancellation tokens or library-specific APIs, and a completion verification step as well. Do not rely on interrupt alone to forcibly halt an uncooperative task.

## 16. Common testing mistakes

| Mistake | Why it is wrong | Right approach |
| --- | --- | --- |
| Calling interrupt then asserting the thread is dead | Interrupt only sends a request | Wait for finished latch or join with timeout |
| Checking only `Future.isCancelled()` | Future can be cancelled while task keeps running | Wait for task cleanup/completion separately |
| Swallowing `InterruptedException` | Flag is cleared and task continues | Propagate or restore interrupt |
| Using `Thread.interrupted()` for polling without intending to clear | Loses the signal before calling layer | Use `isInterrupted()` when only checking |
| Using sleep to guess when task started | Races and scheduler-dependent | Handshake with latch/barrier |
| Assuming all I/O stops on interrupt | I/O contracts vary | Read contract and use appropriate timeout/close |
| Assuming `shutdownNow()` forces tasks to stop | It is best-effort interrupt | Tasks must cooperate and executor must be awaited |
| Cleanup outside finally | Exceptions/interruption bypass cleanup | try/finally or try-with-resources |
| Restoring interrupt then continuing loop normally | Interruptible APIs may throw repeatedly | Stop, propagate exception, or transition state |
| Testing only blocking tasks | Misses non-polling CPU-bound tasks | Test both blocking and CPU-bound |
| Relying on `Thread.State` at a point in time | State is unstable and does not prove contract | Use explicit synchronization signals |
| Using infinite timeouts in tests | Tests can hang CI | Set finite timeouts and clean up in finally |

## 17. Task shutdown testing checklist

1. Does the task define clear cancellation reception points?
2. Are blocking operations interruptible?
3. Do CPU-bound loops check interrupt periodically?
4. Is `InterruptedException` propagated or status restored properly?
5. Is `isInterrupted()` distinguished from `Thread.interrupted()`?
6. Are all resources closed in finally/try-with-resources?
7. Do side effects have clear commit/rollback boundaries?
8. Do tests have latches signaling started and finished?
9. Do tests have finite timeouts for latches, join, and executor termination?
10. Do tests confirm the task actually finished after cancel(true)?
11. Is interrupting the waiter distinguished from cancelling the task?
12. Are blocking tasks, CPU-bound tasks, and cleanup on exception all tested?
13. Are executor shutdown and shutdownNow tested?
14. Are sleep and polling Thread.State avoided for test synchronization?
15. Are tasks unresponsive to interrupts flagged rather than assumed stopped?

## 18. References

- [Java SE 25 API — Thread](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/Thread.html): interrupt, interrupt status, isInterrupted, and interrupted.
- [Java SE 25 API — InterruptedException](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/InterruptedException.html): exception contract when an operation is interrupted.
- [Java SE 25 API — ExecutorService](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/ExecutorService.html): shutdown, shutdownNow, and awaitTermination.
- [Java SE 25 API — Future](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/Future.html): cancel, isCancelled, isDone, and get.
- [Java SE 25 API — CountDownLatch](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/CountDownLatch.html): coordinating started/finished in tests.
- [Java SE 25 API — BlockingQueue](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/BlockingQueue.html): interruptible queue wait operations.
- [Java SE 25 API — Lock](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/locks/Lock.html): difference between lock and lockInterruptibly.

**Key takeaway:** Interrupt is a cooperative stop request. Tasks must check status or use interruptible APIs, clean up resources, and terminate per contract. Tests should use latches to verify the task started and actually completed after interrupt/cancel; the boolean returned from `cancel(true)` or calling `interrupt()` is not proof the task has stopped.
