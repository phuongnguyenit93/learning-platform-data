# InterruptedException and Handling Thread Interruption

## 1. Interruption Is a Cooperative Stop Request Mechanism

In a multithreaded program, a thread may have to wait for data, wait for a lock, sleep for a duration, or wait for a result from another thread. When the application needs to finish work, merely setting a flag variable is insufficient if the thread is stuck in a waiting operation. Java provides **interruption** as a mechanism for sending a signal to request a running thread to stop or change its behavior.

Since Java 5, interruption has been widely used alongside `Callable`, `Future`, and the Executor Framework. APIs such as `BlockingQueue`, `CountDownLatch`, `Lock`, and many methods in `java.util.concurrent` also integrate with the interrupt signal.

Three concepts need to be distinguished:

- **Interrupt request:** one thread calls `interrupt()` on another thread to send an interruption request.
- **Interrupt status:** the target thread's interrupt status flag, which is set when receiving a request under normal circumstances.
- **`InterruptedException`:** a checked exception that many waiting operations can throw when the thread is interrupted.

Interruption **is not a command to forcibly terminate a thread**. It is a cooperative signal: a blocking operation can respond with an exception; running code can check the flag and finish cleanly at a safe point.

This lesson belongs to the **Callable and Future** chapter of the **JAVA_VERSION_JAVA5** module. The content focuses on interrupt status semantics, how to handle `InterruptedException`, how to coordinate with `Future` and `ExecutorService`, and patterns for writing safely cancellable tasks that still apply in modern Java.

## 2. Interrupt Status: A Thread's Status Flag

Each thread has an interrupt status. Another thread can send a request via:

~~~java
worker.interrupt();
~~~

If the target thread is running normally, the request usually sets its interrupt status to `true`. Setting the flag does not automatically stop the thread and does not automatically make the current method throw an exception.

There are two commonly used methods to check it:

| Method | Checks which thread? | Clears the flag? |
|---|---|---|
| `Thread.currentThread().isInterrupted()` | Current thread | No |
| `worker.isInterrupted()` | Referenced thread | No |
| `Thread.interrupted()` | Current thread | **Yes**, reads and then clears the flag |

Example:

~~~java
Thread current = Thread.currentThread();

System.out.println(current.isInterrupted()); // Đọc, không xóa

if (Thread.interrupted()) {
    // Luồng hiện tại đã có tín hiệu ngắt.
    // Lời gọi này đồng thời xóa interrupt status.
}
~~~

**`isInterrupted()` does not alter the status.** This is the right choice when you only need to check whether the current thread has received a stop request.

**`Thread.interrupted()` is a static method and clears the status when it returns `true`.** If you call it only to check and then ignore the result, the program may accidentally swallow the interrupt signal.

Example showing the difference:

~~~java
Thread.currentThread().interrupt();

System.out.println(Thread.currentThread().isInterrupted()); // true
System.out.println(Thread.interrupted());                   // true
System.out.println(Thread.currentThread().isInterrupted()); // false
~~~

The second call read and cleared the flag. It does not mean the thread was never interrupted; only that the current status was consumed.

### Interrupt Status Can Be Reset

Some blocking operations respond to interruption by throwing `InterruptedException` and **clearing the interrupt status before throwing**. Therefore, inside a `catch` block, `isInterrupted()` may return `false` even though the thread itself was just interrupted.

This is an important reason to restore the flag with `Thread.currentThread().interrupt()` if the current layer cannot propagate the exception and still wants to preserve the signal for callers.

## 3. When Do Operations Throw InterruptedException?

Several common waiting methods can throw `InterruptedException`:

| API | Waiting situation | Response when interrupted |
|---|---|---|
| `Thread.sleep(...)` | Sleeping for a duration | Throws `InterruptedException` |
| `Thread.join(...)` | Waiting for another thread to finish | Throws `InterruptedException` |
| `Object.wait(...)` | Waiting on monitor/condition | Throws `InterruptedException` |
| `BlockingQueue.take()` | Waiting for an element when queue is empty | Throws `InterruptedException` |
| `BlockingQueue.put(...)` | Waiting for space when queue is full | Throws `InterruptedException` |
| `CountDownLatch.await()` | Waiting for latch to open | Throws `InterruptedException` |
| `Future.get()` | Waiting for future result | Throws `InterruptedException` if calling thread is interrupted while waiting |
| `Lock.lockInterruptibly()` | Waiting to acquire lock interruptibly | Throws `InterruptedException` |
| `Condition.await()` | Waiting on condition | Throws `InterruptedException` |

Example with `Thread.sleep`:

~~~java
try {
    Thread.sleep(1000);
} catch (InterruptedException e) {
    // Luồng bị ngắt trong lúc ngủ.
}
~~~

If the thread receives an interrupt while sleeping, it does not need to wait the full second to respond. The method throws `InterruptedException` so calling code can decide to finish or perform cleanup.

### Not Every Method Throws InterruptedException

A normal method call is not automatically interrupted just because the thread has its interrupt status set. If code is performing CPU-bound computation without checking the flag, it can keep running.

~~~java
while (true) {
    calculateNextValue();
}
~~~

This loop does not automatically respond to interruption. The task needs to check the flag at reasonable boundaries:

~~~java
while (!Thread.currentThread().isInterrupted()) {
    calculateNextValue();
}
~~~

Periodic checking is appropriate when a unit of computation can finish quickly and there is no blocking API to receive the signal.

## 4. Rules for Handling InterruptedException

`InterruptedException` is a checked exception. When a method can throw this exception, code must choose one of the following handling approaches:

1. **Propagate the exception to the caller** if the method signature permits.
2. **Restore the interrupt status and finish** if the current layer cannot propagate the exception.
3. **Translate to another cancellation mechanism** per the API contract, while still preserving the meaning of the interrupt request.

Never catch the exception and ignore it without an explicit decision.

### Approach 1: Propagating InterruptedException

If the method can declare the checked exception, let the caller decide:

~~~java
public void waitForSignal() throws InterruptedException {
    Thread.sleep(1000);
}
~~~

This is usually the clearest approach in helpers or internal APIs that can pass interruption up to the caller.

### Approach 2: Restoring the Flag and Finishing

In methods that cannot declare `throws InterruptedException`, such as `Runnable.run()`, restore the status and exit:

~~~java
Runnable task = new Runnable() {
    public void run() {
        try {
            Thread.sleep(1000);
            performWork();
        } catch (InterruptedException e) {
            Thread.currentThread().interrupt();
            return;
        }
    }
};
~~~

When `sleep` throws the exception, the interrupt status was already cleared per the method's contract. Calling `interrupt()` inside `catch` sets the flag again so management layers or subsequent code can recognize the stop request. `return` terminates the current task.

### Approach 3: Cleanup, Then Restore and Finish

If the task holds resources, release them before exiting:

~~~java
public void process() {
    Resource resource = openResource();

    try {
        doWork(resource);
    } catch (InterruptedException e) {
        cleanupPartialWork(resource);
        Thread.currentThread().interrupt();
        return;
    } finally {
        resource.close();
    }
}
~~~

This is a conceptual sketch; if `close()` can throw a checked exception, handle it per the actual resource contract. The key point is that cleanup must not lose the interrupt signal or mask the original error.

### Do Not Continue a Blocking Loop After Restoring the Flag

A common mistake is restoring the interrupt status yet continuing the loop:

~~~java
while (true) {
    try {
        queue.take();
    } catch (InterruptedException e) {
        Thread.currentThread().interrupt();
        // Sai nếu tiếp tục vòng lặp mà không xử lý tín hiệu.
    }
}
~~~

After restoring the flag, the next blocking call may immediately throw `InterruptedException` again. If the loop continues unconditionally, the task may spin rapidly and make no progress.

Exit, return control to the caller, or have a clearly defined interruption handling policy.

## 5. Why Does Catching InterruptedException Usually Require Calling interrupt()?

When a method like `sleep`, `wait`, or `BlockingQueue.take` responds to an interrupt request with `InterruptedException`, it clears the interrupt status before throwing. This allows calling code to **consume** the interrupt event via the exception.

If the current layer catches the exception without propagating it, upper layers will not see the interrupt status unless we restore it:

~~~java
try {
    blockingOperation();
} catch (InterruptedException e) {
    Thread.currentThread().interrupt();
    return;
}
~~~

It can be visualized as:

~~~text
Luồng khác
    |
    | worker.interrupt()
    v
Interrupt status = true
    |
    v
Worker đang ở thao tác blocking
    |
    v
Blocking method ném InterruptedException
và xóa interrupt status
    |
    v
catch InterruptedException
    |
    +---- truyền throws ----------------> caller quyết định
    |
    +---- không thể truyền
             |
             v
       Thread.currentThread().interrupt()
             |
             v
       kết thúc / trả quyền điều khiển
~~~

**Restoring the flag is not mandatory in every case.** If the method declares and propagates `InterruptedException`, there is no need to restore the flag before rethrowing. If the code actively consumed the interrupt under a custom protocol and completed the corresponding handling, it might not restore it. But for most methods that do not own the final cancellation policy, restoring the flag is the safe choice so the signal is not lost.

## 6. Handling Interruption in Runnable and Callable

The two task types have different exception-handling capabilities.

### Runnable.run Does Not Declare Checked Exceptions

`Runnable.run()` does not declare `throws InterruptedException`. Therefore, if the task calls a blocking method, it must catch or translate the exception:

~~~java
Runnable worker = new Runnable() {
    public void run() {
        try {
            while (true) {
                doOneUnitOfWork();
                Thread.sleep(100);
            }
        } catch (InterruptedException e) {
            Thread.currentThread().interrupt();
            // Kết thúc tác vụ.
        }
    }
};
~~~

The interrupt status can be checked at the top of the loop if the work is non-blocking:

~~~java
Runnable worker = new Runnable() {
    public void run() {
        while (!Thread.currentThread().isInterrupted()) {
            doOneUnitOfWork();
        }
    }
};
~~~

If `doOneUnitOfWork()` can block, that operation itself also needs a way to respond to interruption.

### Callable.call Can Declare Exceptions

`Callable<V>` declares:

~~~java
public interface Callable<V> {
    V call() throws Exception;
}
~~~

Therefore, `call()` can propagate `InterruptedException` up to the executor:

~~~java
Callable<String> task = new Callable<String>() {
    public String call() throws InterruptedException {
        Thread.sleep(5000);
        return "Hoàn tất";
    }
};
~~~

When submitted via `submit`, the executor returns `Future<String>`. If the callable ends itself by throwing `InterruptedException` and the future was not cancelled through a separate cancellation state, that error is kept in the task result; the caller receives `ExecutionException` when calling `get()` and can retrieve the original exception via `getCause()`.

This differs from the caller being interrupted while waiting in `future.get()`: in that case, the `get()` call itself throws `InterruptedException` to the caller.

## 7. Distinguishing Three Event Flows Related to Future

When using `Future`, distinguish **task failed**, **caller interrupted while waiting**, and **future cancelled**:

| Event | Outcome typically seen by caller |
|---|---|
| Callable throws an exception during execution | `Future.get()` throws `ExecutionException`; the cause is in `getCause()` |
| Caller is interrupted while waiting in `get()` | `Future.get()` throws `InterruptedException` |
| Future was cancelled | `Future.get()` throws `CancellationException` |

Handling example:

~~~java
Future<String> future = executor.submit(task);

try {
    String result = future.get();
    System.out.println(result);
} catch (InterruptedException e) {
    // Luồng caller bị ngắt trong khi chờ kết quả.
    future.cancel(true);
    Thread.currentThread().interrupt();
} catch (ExecutionException e) {
    // Tác vụ đã kết thúc do lỗi.
    Throwable cause = e.getCause();
    System.err.println("Tác vụ lỗi: " + cause);
} catch (CancellationException e) {
    // Future đã ở trạng thái cancelled.
    System.out.println("Tác vụ đã bị hủy");
}
~~~

In the branch where the caller is interrupted, the example requests task cancellation and restores the flag. Actual policy may differ if the caller is only borrowing the future or does not own the task's lifecycle; in that case, follow the component's cancellation contract.

**Do not confuse `InterruptedException` with `ExecutionException`.** The first reports that the calling thread was interrupted while waiting; the second wraps an error that occurred inside the executed task.

## 8. How Does Future.cancel(true) Send an Interrupt Request?

`Future.cancel(boolean mayInterruptIfRunning)` requests cancellation of a task:

- If the task has not started, it can be prevented from running.
- If the task is running and the parameter is `true`, the executor can send an interrupt to the thread executing the task.
- If the parameter is `false`, no interrupt is requested for the running thread; the task may continue until it finishes on its own.
- If the task has already completed, the cancellation request usually does not succeed.

Example:

~~~java
Future<?> future = executor.submit(new Runnable() {
    public void run() {
        try {
            while (!Thread.currentThread().isInterrupted()) {
                doOneUnitOfWork();
                Thread.sleep(100);
            }
        } catch (InterruptedException e) {
            Thread.currentThread().interrupt();
        } finally {
            releaseTaskResources();
        }
    }
});

// Khi không còn cần tác vụ:
boolean cancellationRequested = future.cancel(true);
~~~

`cancel(true)` does not guarantee task code has stopped at the moment the method returns. It requests cancellation and may interrupt the worker; the task must respond to the signal, complete cleanup, and exit.

A `Future` may report `isCancelled() == true` or `isDone() == true` while the task's cleanup code is still running after receiving the interrupt. Future status is not proof that all side effects or resources of the task have finished being handled.

### cancel(false) Does Not Mean Safe Stopping

If the task is running, `cancel(false)` does not request an interrupt. The task can continue performing side effects even though the future has been marked cancelled per the contract. Only use this option when application policy accepts that behavior or the task has another stopping mechanism.

## 9. shutdownNow and Worker Interruption

`ExecutorService.shutdownNow()` attempts to stop running tasks by interrupting workers, while returning tasks that had not started in the queue.

~~~java
ExecutorService executor = Executors.newFixedThreadPool(3);

// Gửi các tác vụ có khả năng phản hồi interrupt.
executor.submit(taskA);
executor.submit(taskB);

// Khi cần dừng khẩn cấp:
List<Runnable> notStarted = executor.shutdownNow();
~~~

This method cannot force a CPU-bound task that does not check the flag to stop immediately. Nor can it guarantee that a task holding resources will clean up properly if the task ignores the signal.

The lifecycle should usually be:

1. Call `shutdown()` to stop accepting new work and give already accepted tasks a chance to complete.
2. Call `awaitTermination(timeout, unit)` to wait for a bounded duration.
3. If the time expires and the pool has not terminated, call `shutdownNow()` to request interruption.
4. Wait further if needed and record cases where tasks do not respond.

`shutdown()` does not itself interrupt running tasks. `shutdownNow()` is a request to stop early, yet still depends on the cooperation of the task code.

## 10. BlockingQueue and Interruptible Waiting Operations

Structures in `java.util.concurrent` are designed to coordinate threads without writing manual polling loops. Many waiting methods can throw `InterruptedException`.

Producer-consumer example:

~~~java
import java.util.concurrent.BlockingQueue;

class Consumer implements Runnable {
    private final BlockingQueue<String> queue;

    Consumer(BlockingQueue<String> queue) {
        this.queue = queue;
    }

    public void run() {
        try {
            while (true) {
                String item = queue.take();
                process(item);
            }
        } catch (InterruptedException e) {
            Thread.currentThread().interrupt();
            // Dừng consumer; cleanup nếu có.
        }
    }
}
~~~

`take()` waits when the queue is empty. If the consumer receives an interrupt while waiting, the method throws `InterruptedException` so the consumer can exit.

If using `poll(timeout, unit)`, the task can wait for a bounded time and check other conditions between waits. However, do not use short timeouts continuously just to replace the interrupt mechanism if there is no business reason.

### Distinguishing Interruption from Poison Pill

Some systems send a special element (poison pill) into the queue to tell consumers to terminate. This is an **application data protocol**, different from interrupt:

- A poison pill is processed as a queue element; it must be ensured that each consumer receives the appropriate signal.
- Interrupt is a thread-control signal; blocking operations can throw an exception immediately.
- Both mechanisms can work together, but they should not be treated as equivalent.

Choose a stopping protocol based on whether you need to stop one worker, a group of consumers, or finish all already-queued data.

## 11. Lock and Condition Also Support Interruption

The `Lock` interface provides `lockInterruptibly()` so a thread waiting for a lock can respond to interrupts:

~~~java
import java.util.concurrent.locks.Lock;

void update(Lock lock) throws InterruptedException {
    lock.lockInterruptibly();

    try {
        updateSharedState();
    } finally {
        lock.unlock();
    }
}
~~~

Unlike `lock()`, which does not declare `InterruptedException`, `lockInterruptibly()` allows the thread to abandon waiting for the lock when interrupted.

`Condition.await()` can also throw `InterruptedException`:

~~~java
import java.util.concurrent.locks.Condition;
import java.util.concurrent.locks.Lock;

void awaitWork(Lock lock, Condition condition)
        throws InterruptedException {
    lock.lock();
    try {
        while (!hasWork()) {
            condition.await();
        }
        consumeWork();
    } finally {
        lock.unlock();
    }
}
~~~

A `while` loop is still needed to check the condition because the waiting operation can wake up before the condition is satisfied. When `await()` throws `InterruptedException`, the `Condition` contract handles lock state as specified; `finally` ensures releasing the lock if the thread still owns it when exiting.

Do not use interrupt to bypass protecting invariants. If a thread has entered a region updating shared state, ensure proper cleanup and unlock before exiting.

## 12. Pattern for Writing Cooperatively Cancellable Tasks

A good task should have these characteristics:

1. Divide work into completable units.
2. Check interrupt status between units if the task is CPU-bound.
3. Use blocking APIs that support interruption when waiting is needed.
4. Do not swallow `InterruptedException`.
5. Clean up resources in `finally`.
6. Do not keep creating new side effects after receiving a stop request, unless required by the cleanup contract.

Skeleton processing example:

~~~java
class ImportTask implements Runnable {
    public void run() {
        Resource resource = openResource();

        try {
            while (!Thread.currentThread().isInterrupted()) {
                Record record = readNextRecord(resource);

                if (record == null) {
                    break;
                }

                importRecord(record);
            }
        } catch (InterruptedException e) {
            Thread.currentThread().interrupt();
        } finally {
            resource.close();
        }
    }
}
~~~

The example assumes `readNextRecord` can throw `InterruptedException`. If `importRecord` has side effects that cannot be rolled back, business logic must define completion boundaries: an already-started record may be completed before exiting, or transactions/rollbacks must be supported. Interrupt does not automatically undo written data.

### Checking Interrupt at Meaningful Points

It is not necessary to check the flag after every tiny computation. Checking at work-unit boundaries balances cancellation latency against checking overhead.

If a single unit of work takes minutes without any blocking operation, checking only after the unit finishes can make the task respond slowly. Break the work down or add safe check points.

## 13. Common Interruption Handling Mistakes

| Mistake | Consequence | How to fix |
|---|---|---|
| Catching `InterruptedException` and ignoring it | Loses the stop signal | Propagate or restore the flag and finish |
| Calling `Thread.interrupted()` just to check | Accidentally clears the flag | Use `isInterrupted()` when only reading |
| Restoring the flag but continuing an unconditional blocking loop | Repeats exception or spins | Exit or handle the signal explicitly |
| Thinking `cancel(true)` definitely stops the task | Uncooperative task keeps running | Check interruption and clean up inside the task |
| Thinking `Future.get` timeout automatically cancels work | Task may still run | Explicitly cancel if policy requires |
| Using `shutdown()` to interrupt workers | Running tasks continue | Use shutdownNow when early stop requests are needed |
| Using a non-volatile boolean flag instead of interrupt | Other threads may not see updates promptly | Use interrupt or appropriate synchronization mechanisms |
| Swallowing interrupt in a shared helper | Caller cannot coordinate cancellation | Declare throws or restore the flag |
| Cleanup not placed in finally | Resources may remain held when exiting due to interrupt | Ensure resource release in finally |

### Do Not Use Forcible Stopping APIs

Do not use obsolete forcible thread-stopping mechanisms to handle cancellation. Forcible stopping can leave shared objects in an inconsistent state or skip cleanup. The modern approach is interruption, explicit cancellation state, locks, and appropriate synchronization abstractions.

## 14. Complete Example: Future, Interrupt, and Cleanup

The following example illustrates a task waiting for work from a `BlockingQueue`. The main thread sends an item, then requests cancellation via `Future.cancel(true)`. The worker responds to interruption, restores the flag, and runs cleanup:

~~~java
import java.util.concurrent.BlockingQueue;
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;

public class InterruptFutureDemo {

    static final class Consumer implements Runnable {
        private final BlockingQueue<String> queue;
        private final CountDownLatch firstItemProcessed;

        Consumer(BlockingQueue<String> queue,
                 CountDownLatch firstItemProcessed) {
            this.queue = queue;
            this.firstItemProcessed = firstItemProcessed;
        }

        public void run() {
            try {
                while (true) {
                    String item = queue.take();
                    System.out.println("Xử lý: " + item);
                    firstItemProcessed.countDown();
                }
            } catch (InterruptedException e) {
                Thread.currentThread().interrupt();
                System.out.println("Consumer nhận yêu cầu dừng");
            } finally {
                System.out.println("Consumer cleanup");
            }
        }
    }

    public static void main(String[] args) throws Exception {
        BlockingQueue<String> queue =
            new ArrayBlockingQueue<String>(10);
        CountDownLatch firstItemProcessed = new CountDownLatch(1);

        ExecutorService executor = Executors.newSingleThreadExecutor();

        try {
            Future<?> consumer = executor.submit(
                new Consumer(queue, firstItemProcessed)
            );

            queue.put("order-001");
            firstItemProcessed.await();
            consumer.cancel(true);
        } finally {
            executor.shutdown();
            try {
                if (!executor.awaitTermination(5, TimeUnit.SECONDS)) {
                    executor.shutdownNow();
                    if (!executor.awaitTermination(5, TimeUnit.SECONDS)) {
                        System.err.println("Consumer chưa kết thúc");
                    }
                }
            } catch (InterruptedException e) {
                executor.shutdownNow();
                Thread.currentThread().interrupt();
            }
        }
    }
}
~~~

Key points to understand:

- The consumer may be waiting at `queue.take()` after having processed the first item.
- `cancel(true)` requests interrupting the worker thread executing the consumer.
- `take()` responds with `InterruptedException`.
- The consumer restores the interrupt status and exits the loop via the exception branch.
- The `finally` block runs for cleanup.
- A cancelled Future does not mean the caller can use `get()` to wait for a normal result; that call will throw `CancellationException`.

`CountDownLatch` confirms the consumer processed the first item before the caller sends the cancellation request. Then the consumer loops back and may be waiting in `queue.take()`; if it has not yet entered the waiting operation, the interrupt status is still preserved so the next blocking operation responds. The executor termination wait section also handles interruption: requesting shutdownNow and restoring the main thread's interrupt status.

## 15. Self-Check Exercises

### Exercise 1 — isInterrupted and interrupted

The current thread has been interrupted. What is the output of the following three calls?

~~~java
System.out.println(Thread.currentThread().isInterrupted());
System.out.println(Thread.interrupted());
System.out.println(Thread.currentThread().isInterrupted());
~~~

**Answer:** `true`, `true`, `false` respectively. `isInterrupted()` only reads; `Thread.interrupted()` reads and clears the current thread's status.

### Exercise 2 — Why Is Restoring Interrupt Needed?

A `Runnable.run()` method calls `Thread.sleep()` and catches `InterruptedException`. Why is `Thread.currentThread().interrupt()` usually called inside `catch`?

**Answer:** the blocking operation cleared the interrupt status when throwing the exception. Runnable cannot declare checked exceptions to propagate; restoring the flag lets management layers or subsequent logic still observe the stop request. Then the task usually terminates instead of continuing an unconditional loop.

### Exercise 3 — Distinguishing Task Error from Interrupted Caller

A `Callable` throws `InterruptedException` in `call()`. The caller calls `future.get()`. Is this case the same as the caller being interrupted while waiting?

**Answer:** No. If the exception originates inside Callable and the Future has not been cancelled, `get()` typically throws `ExecutionException` with `InterruptedException` as its cause. If the caller thread itself is interrupted while waiting, `get()` throws `InterruptedException` directly.

### Exercise 4 — Does cancel(true) Guarantee the Task Stopped?

After `future.cancel(true)` returns `true`, can we conclude the task code and cleanup have completed?

**Answer:** No. The Future has transitioned to the cancelled state, but the worker may still be responding to the interrupt and running cleanup. A separate termination-confirmation mechanism is needed if the application must know for sure that the task has exited.

### Exercise 5 — Why Might a Loop Spin?

~~~java
while (true) {
    try {
        queue.take();
    } catch (InterruptedException e) {
        Thread.currentThread().interrupt();
    }
}
~~~

What can happen?

**Answer:** After restoring the interrupt status, the loop calls `take()` again. Because the thread still has the interrupt signal, the next waiting operation can throw an exception immediately, causing the loop to spin rapidly. Exit the loop or propagate the stop request to the caller.

### Exercise 6 — Choosing a Stop API

A worker is waiting for items using `BlockingQueue.take()`. The system needs to request the worker to stop. Which mechanism is appropriate?

**Suggested answer:** You can interrupt the worker or call `Future.cancel(true)` if there is a Future representing the task. `take()` responds with `InterruptedException`. If the application needs to finish all pending items before stopping, design a separate graceful shutdown protocol instead of cancelling immediately.

### Exercise 7 — Cleanup on Interruption

A task opens a file, processes many records, and may be interrupted while waiting for data. Where should the file closing operation be placed?

**Answer:** Place it in `finally` or use a resource management mechanism appropriate for the target Java version, so the file is closed on normal completion, error, or interruption. If an in-progress record needs to be rolled back, that is a separate transactional policy; interrupt does not automatically roll back.

## 16. Key Takeaways When Applying in Modern Java

**Interruption is a cooperative stop request, not a thread termination command.** Blocking operations such as `sleep`, `join`, `wait`, `BlockingQueue.take`, `Future.get`, and `lockInterruptibly` can respond with `InterruptedException`. Many of these operations clear the interrupt status before throwing; if the current layer does not propagate the exception, restore it with `Thread.currentThread().interrupt()` and then finish or transfer handling to the appropriate layer.

In `Runnable`, checked exceptions cannot be declared, so catching, cleanup, restoring the flag, and exiting are usually needed. `Callable.call()` can propagate `InterruptedException`; when an error occurs inside Callable, the caller typically receives `ExecutionException` via `Future.get()`. A caller interrupted while waiting in `get()` instead receives `InterruptedException` directly. `Future.cancel(true)` and `ExecutorService.shutdownNow()` only send interrupt requests; tasks must check signals and respond properly.

Design tasks with safe stopping points, always release resources, never swallow interrupt signals, and never rely on `sleep` for synchronization. These are the core rules for using `Callable`, `Future`, and the Executor Framework reliably in modern Java.
