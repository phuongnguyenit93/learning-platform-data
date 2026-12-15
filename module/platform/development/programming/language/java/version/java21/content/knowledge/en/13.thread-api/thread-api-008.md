# Join, Interrupt, and Coordinating Completion Between Threads

In Java 21, `Thread.join()` lets one thread wait for another thread to terminate; `Thread.interrupt()` sends a signal requesting that a thread stop or alter its execution flow. These two APIs are commonly used together to coordinate work lifecycles: one thread asks a worker to stop, the worker handles the interrupt signal and releases resources, and the coordinating thread uses `join()` to wait for the worker to finish.

`join()` does not stop the target thread, and `interrupt()` does not forcibly terminate it either. Java uses cooperative cancellation: the thread receiving the signal must respond by checking its interrupt status or exiting an interruptible waiting operation. This coordination pattern applies to both platform threads and virtual threads in Java 21.

## 1. `Thread.join()` Waits for a Thread to Terminate

`join()` is called on the `Thread` object you want to wait for:

```java
public class JoinExample {
    public static void main(String[] args) throws InterruptedException {
        Thread worker = new Thread(() -> {
            System.out.println("Worker started");
            // Perform work...
            System.out.println("Worker finished");
        });

        worker.start();
        worker.join();
        System.out.println("Main continues after worker terminates");
    }
}
```

The execution of the thread calling `join()` blocks until `worker` terminates. When `join()` returns normally, the worker has finished; if the worker has not yet been started, `join()` returns immediately because the thread is not alive. Therefore, you must call `start()` before waiting if the goal is to wait for the work to be executed.

Important overloads in Java 21:

| Method | Behavior |
| --- | --- |
| `join()` | Waits until the thread terminates. |
| `join(long millis)` | Waits at most the specified number of milliseconds; `0` means wait indefinitely. |
| `join(long millis, int nanos)` | Waits at most the combined milliseconds and nanoseconds duration; `0, 0` means wait indefinitely. |

The timeout overloads return `void`. When the timeout expires, they do not return a boolean indicating whether the thread has terminated. Check `isAlive()` after the call:

```java
worker.join(1_000);

if (worker.isAlive()) {
    System.out.println("Worker is still running");
} else {
    System.out.println("Worker has terminated");
}
```

The value `1_000` is the maximum wait time in milliseconds. A timeout does not stop the worker on its own; it only bounds how long the thread calling `join()` waits before continuing. If you need to ask the worker to stop upon timeout, send `interrupt()` separately.

Negative milliseconds, negative nanoseconds, or nanoseconds greater than `999_999` throw `IllegalArgumentException`. `isAlive()` returns `false` both when a thread has not been started and when it has terminated; if you need to distinguish the two cases, track work state in the application rather than relying solely on `isAlive()`.

## 2. Happens-Before Relationship After `join()`

`join()` also has significance for cross-thread data visibility. Under the Java Memory Model, every action performed by a thread before it terminates *happens-before* another thread detects that the thread has terminated, such as by `join()` returning normally.

For example, the worker thread writes a result to a field before terminating; the main thread reads the result after `join()` returns:

```java
public class JoinVisibility {
    static final class ResultHolder {
        int result;
    }

    public static void main(String[] args) throws InterruptedException {
        ResultHolder holder = new ResultHolder();

        Thread worker = new Thread(() -> {
            holder.result = 42;
        });

        worker.start();
        worker.join();

        System.out.println(holder.result); // 42
    }
}
```

The write to `holder.result` in the worker is guaranteed to be visible to the main thread after `join()` confirms the worker has terminated. In this example, there is no need to declare `result` as `volatile` solely to pass the value across the `start()`/`join()` boundary.

This guarantee does not replace synchronization if both threads still access the data concurrently while the worker is running. `join()` only establishes a coordination point when the target thread terminates; it does not make concurrent reads/writes prior to that point thread-safe.

## 3. `interrupt()` Sends a Request, Not a Forced Termination

Calling `worker.interrupt()` acts on the worker:

```java
worker.interrupt();
```

The behavior depends on the worker's state:

- If the worker is not in an interruptible waiting operation, the worker's interrupt status is set to `true`.
- If the worker is waiting in `wait()`, `join()`, or `sleep()`, the waiting operation terminates with `InterruptedException` and the interrupt status is cleared.
- If the worker is waiting on an `InterruptibleChannel`, the channel is closed and the interrupt status is set. With a `Selector`, the select operation wakes up and the interrupt status is set.
- If the target thread has not been started or has already terminated, calling `interrupt()` has no effect.

`interrupt()` does not force a computation loop to stop. A CPU-active worker must proactively check its interrupt status or another cancellation flag per the application design.

### Checking Interrupt Status

Java provides two common ways to check:

```java
Thread.currentThread().isInterrupted();
Thread.interrupted();
```

- `isInterrupted()` checks the interrupt status of the target thread object without clearing the status.
- `Thread.interrupted()` is a static method that checks the interrupt status of the current thread and **clears the status** after reading it.

When you only need to check whether to exit a loop, prefer `isInterrupted()` so you do not accidentally clear the signal:

```java
while (!Thread.currentThread().isInterrupted()) {
    processOneUnit();
}
```

Only use `Thread.interrupted()` when you intentionally want to consume and clear a received interrupt status. Do not call it as an ordinary check if the rest of the program needs to know the thread was interrupted.

## 4. `InterruptedException` While a Thread Is Waiting

Methods such as `Thread.sleep()`, `Object.wait()`, and `Thread.join()` can throw `InterruptedException`. When the exception is thrown due to an interrupt, the interrupt status of the thread performing the wait is cleared. Consequently, after catching the exception, `Thread.currentThread().isInterrupted()` normally returns `false`, unless a new interrupt was sent.

For example, a sleeping worker can respond to a stop request:

```java
Thread worker = new Thread(() -> {
    try {
        while (!Thread.currentThread().isInterrupted()) {
            System.out.println("Working...");
            Thread.sleep(500);
        }
    } catch (InterruptedException e) {
        // sleep cleared the interrupt status when throwing the exception.
        Thread.currentThread().interrupt();
    } finally {
        System.out.println("Release worker resources");
    }
});

worker.start();
```

When `sleep()` is interrupted, the worker jumps to `catch`, restores the interrupt status, and enters `finally` to clean up. After the `finally` block, `Runnable` finishes and the worker terminates.

## 5. Two Distinct Interrupt Scenarios When Coordinating with `join()`

You must distinguish interrupting the target thread from interrupting the thread calling `join()`.

### Sending an Interrupt to a Running Worker

```java
worker.interrupt();
worker.join();
```

The first statement asks the worker to stop. The second makes the current thread wait for the worker to terminate. If the worker responds to the interrupt and exits, `join()` returns once the worker completes. If the worker ignores the signal or is running code that never checks for interrupts, `join()` may wait for a very long time or indefinitely.

### Sending an Interrupt to the Thread Waiting in `join()`

If another thread calls `interrupt()` on the thread blocked inside `worker.join()`, the `join()` call itself throws `InterruptedException`:

```java
try {
    worker.join();
} catch (InterruptedException e) {
    // Current thread was interrupted while waiting for worker.
    worker.interrupt(); // Policy-dependent: forward stop request to worker.
    Thread.currentThread().interrupt(); // Restore signal for caller.
}
```

`worker.interrupt()` does not cause `join()` to throw an exception; it signals the target thread. To wake up the thread waiting in `join()`, that waiting thread itself must be interrupted. In the example, after catching the exception, the code sends a stop request to the worker and then restores the coordinating thread's interrupt status.

If the current method can declare `throws InterruptedException`, the simplest approach is usually to let the exception propagate to the caller. Only catch the exception when you need to perform cleanup or translate cancellation policy; if you do not rethrow the exception, you must generally restore the interrupt status with `Thread.currentThread().interrupt()`.

## 6. Coordination Pattern: Worker Responds to Interrupt, Main Waits for Completion

The following example shows a worker performing interruptible work while main waits with `join()`. If main itself is interrupted while waiting, main forwards the stop request to the worker and restores its own interrupt status.

```java
public class WorkerCoordination {
    public static void main(String[] args) {
        Thread worker = new Thread(() -> {
            try {
                for (int i = 1; i <= 10; i++) {
                    if (Thread.currentThread().isInterrupted()) {
                        break;
                    }

                    System.out.println("Processing item " + i);
                    Thread.sleep(300);
                }
            } catch (InterruptedException e) {
                // Do not continue work after receiving stop request.
                Thread.currentThread().interrupt();
            } finally {
                System.out.println("Worker cleanup completed");
            }
        }, "worker-1");

        worker.start();

        try {
            worker.join();
            System.out.println("Worker terminated normally");
        } catch (InterruptedException e) {
            worker.interrupt();
            Thread.currentThread().interrupt();
            System.out.println("Main was interrupted while waiting");
        }
    }
}
```

In this example, the `catch` branch requests the worker to stop, but main does not continue waiting after being interrupted itself. Therefore, this branch does not guarantee that the worker has finished cleanup. If the caller needs confirmation that the worker has terminated, propagate `InterruptedException` so the caller can decide how to continue waiting, or apply a bounded wait policy as shown in the next example. In real applications, cancellation signals may also come from timeouts, shutdown operations, or another business condition.

## 7. Bounded Waiting, Requesting Stop, and Checking the Result

When waiting indefinitely is not acceptable, use timed join. After the timeout, check `isAlive()` before deciding on the next step:

```java
static void stopWithinDeadline(Thread worker) throws InterruptedException {
    worker.join(1_000);

    if (worker.isAlive()) {
        worker.interrupt();
        worker.join(500);
    }

    if (worker.isAlive()) {
        System.out.println("Worker did not terminate within the wait period");
    } else {
        System.out.println("Worker has terminated");
    }
}
```

The procedure consists of three steps: wait for an initial duration, send an interrupt if the worker is still running, then wait for a brief additional period. If the worker is still alive after the second wait, the program must decide how to proceed (log, report an error, or let another management mechanism monitor it). There is no safe interrupt API that guarantees forcibly stopping an arbitrary thread immediately.

If the coordinating thread is interrupted during either `join()`, `InterruptedException` is thrown and its interrupt status is cleared. Because the method above declares `throws InterruptedException`, the caller takes responsibility for propagating or restoring the status.

## 8. Virtual Threads in Java 21

Java 21 standardized virtual threads. They are still `Thread` objects, so `start()`, `interrupt()`, `isAlive()`, and `join()` can be used under the same lifecycle coordination model:

```java
public class VirtualJoinExample {
    public static void main(String[] args) throws InterruptedException {
        Thread virtualWorker = Thread.ofVirtual().start(() -> {
            try {
                Thread.sleep(200);
                System.out.println("Virtual worker completed");
            } catch (InterruptedException e) {
                Thread.currentThread().interrupt();
            }
        });

        virtualWorker.join();
    }
}
```

`join()` still waits for the virtual thread to terminate and can throw `InterruptedException` if the thread calling `join()` is interrupted. Virtual threads do not change the meaning of interrupts: it remains a cooperative signal, not a forced termination command. Neither a thread pool nor preview APIs are needed to demonstrate `join()` and `interrupt()`.

## 9. Deadlocks and Common Coordination Mistakes

`join()` can cause deadlocks if threads wait on each other or if the coordinating thread holds a lock that the worker needs to finish.

Example of self-join:

```java
Thread.currentThread().join(); // Waiting for itself to terminate: cannot make progress.
```

A thread cannot terminate while it is waiting on its own `join()`. Avoid self-join and avoid cycles where A waits for B and B waits for A.

Do not hold a monitor or lock needed by the worker while calling `join()`. If main holds a lock and the worker needs that same lock to finish, main waits for the worker while the worker waits for the lock, preventing either from making progress.

| Common Mistake | Cause | Remedy |
| --- | --- | --- |
| Calling `join()` before `start()` and assuming the worker finished | The thread is not yet alive, so `join()` returns immediately. | Call `start()` before waiting. |
| Thinking `join()` timeout stops the worker automatically | Timeout only bounds how long the calling thread waits. | Check `isAlive()` and send `interrupt()` if a stop request is needed. |
| Worker does not stop after `interrupt()` | Worker ignores interrupt status or does not use interruptible waits. | Check `isInterrupted()` in loops and handle `InterruptedException`. |
| Catching `InterruptedException` and ignoring it | Interrupt status was cleared when the exception was thrown. | Propagate the exception or restore status with `Thread.currentThread().interrupt()`. |
| Interrupting the worker and expecting the joining thread to wake up | `interrupt()` affects the target thread it is called on, not threads waiting on it. | To cancel the wait, interrupt the thread calling `join()`. |
| Continuing as if the worker finished after `InterruptedException` | `join()` was interrupted before confirming worker termination. | Do not assume the worker completed; send a cancellation signal and handle waiting/cleanup per policy. |
| Deadlock when calling `join()` inside a synchronized block | Worker needs a monitor held by the thread calling join. | Do not hold locks needed by the worker while waiting for that thread to terminate. |

## 10. Practical Workflow

1. Create the thread and identify where work can be interrupted.
2. Call `start()` to launch the worker.
3. Use `join()` if you must ensure the worker has terminated before reading results or releasing dependent resources.
4. Use timed `join()` when wait time must be bounded; after timeout, check `isAlive()`.
5. When cancellation is needed, send `interrupt()` to the worker and ensure the worker checks status or exits waiting operations.
6. Handle `InterruptedException` by propagating it or restoring interrupt status; do not silently swallow the signal.
7. Avoid self-joins, wait cycles, and holding locks needed by the worker while calling `join()`.

## 11. Official References

- [Java SE 21 API — `Thread`](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/lang/Thread.html): `start`, `join`, `interrupt`, interrupt status, platform threads, and virtual threads.
- [Java SE 21 API — `InterruptedException`](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/lang/InterruptedException.html): exception thrown when a thread is interrupted during a waiting operation.
- [Java Language Specification, Java SE 21 — §17.4.5 Happens-before Order](https://docs.oracle.com/javase/specs/jls/se21/html/jls-17.html#jls-17.4.5): happens-before relationship between thread termination and another thread detecting termination via `join()`.
- [Java SE 21 API — `Object.wait()`](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/lang/Object.html#wait()): interrupt behavior for waiting threads.
- [JEP 444 — Virtual Threads](https://openjdk.org/jeps/444): virtual threads standardized in Java 21.
