# InterruptedException and Cooperative Task Cancellation with BlockingDeque

## 1. Problem: how to stop a waiting task?

A task taking work from a `BlockingDeque` can wait for a very long time when the queue is empty. Conversely, a work creator can wait when a bounded deque is full. When an application needs to stop a task, simply flipping a `running` variable to `false` is not enough: a thread blocked inside a waiting call has not returned to the loop to read that variable.

Cooperative cancellation is the pattern where the manager sends a stop request, and the task responds at appropriate points, finishes its work, and releases resources. In Java, thread interruption is the standard signal used for this purpose.

Three actions must be distinguished:

- **Sending the request:** calling `interrupt()` on the thread running the task.
- **Recognizing the request:** observing the interrupt status or catching `InterruptedException` from an interruptible waiting operation.
- **Completing shutdown:** exiting the task's control flow after handling necessary resources and business state.

Sending the request does not mean the task has stopped. How quickly it stops depends on what code the task is executing.

This article focuses on current APIs with examples running on Java 17 or later. Its connection to Java 6 is that `BlockingDeque` has existed since that release; the mechanisms below remain useful when writing modern Java programs.

## 2. Two paths to receive an interrupt signal

### 2.1. While waiting on the deque

The following operations allow the thread to wait and declare `throws InterruptedException`:

| Need | Methods at head/tail of deque | Normal outcome |
| --- | --- | --- |
| Remove element, wait if empty | `takeFirst()`, `takeLast()` | Retrieved element |
| Insert element, wait if full | `putFirst(e)`, `putLast(e)` | Insertion completed |
| Remove with bounded wait time | `pollFirst(t, unit)`, `pollLast(t, unit)` | Element, or `null` on timeout |
| Insert with bounded wait time | `offerFirst(e, t, unit)`, `offerLast(e, t, unit)` | `true` if inserted, `false` on timeout |

`take()` corresponds to `takeFirst()`; `put(e)` corresponds to `putLast(e)`. Timed variants can still be interrupted rather than only having success and timeout outcomes. See the [BlockingDeque contract](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/BlockingDeque.html).

When using `LinkedBlockingDeque`, throwing `InterruptedException` from a waiting operation clears the current thread's interrupt status. Therefore, inside `catch`, do not expect `isInterrupted()` to still be `true`. The exception itself carries the information "the operation was interrupted."

Do not rely on an assumption like "the deque already has an element so this call definitely won't respond to an interrupt." Interrupt timing and operation execution can interleave; handle the method's full contract.

### 2.2. While computing

A normal computation loop does not throw `InterruptedException` on its own. The task must actively check interrupt status at sufficiently small work boundaries:

```java
// Illustrative snippet inside a task, not a standalone program.
for (int chunk = 0; chunk < chunkCount; chunk++) {
    if (Thread.currentThread().isInterrupted()) {
        return;
    }
    calculateChunk(chunk);
}
```

`chunkCount` and `calculateChunk` belong to the application. Splitting into chunks prevents a very long computation from delaying cancellation responsiveness.

## 3. Interrupt status: reading, clearing, and restoring

| API | Meaning in control flow |
| --- | --- |
| `worker.interrupt()` | Sends signal to the `worker` thread |
| `Thread.currentThread().isInterrupted()` | Reads current thread's status without clearing it |
| `Thread.interrupted()` | Reads and clears current thread's status |
| `Thread.currentThread().interrupt()` in `catch` | Re-sets status for the current thread handling the exception |

Do not use `Thread.interrupted()` just to check a loop condition unless you intend to consume the signal. A single read with that method can prevent downstream code from seeing the cancellation request.

Restoring the flag also does not exit a loop by itself. After restoring, control flow must reach `return`, `break`, or exit the method according to the task's policy. Interrupt status APIs are described in the [Thread documentation](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/Thread.html).

## 4. Choosing one of two exception-handling approaches

### 4.1. Propagating the exception to whoever has authority to decide

If your method is permitted to declare `throws InterruptedException`, it is usually best to let the exception propagate upward:

```java
import java.util.concurrent.BlockingDeque;

// A utility method; the caller decides how to handle cancellation.
static <E> E receive(BlockingDeque<E> deque)
        throws InterruptedException {
    return deque.takeFirst();
}
```

The snippet above is a class member, not a standalone executable file. The method neither hides the interrupt request nor turns it into a "no work available" result.

There is no need to catch merely to restore the flag and then rethrow the same `InterruptedException`: here the exception already conveys cancellation to the caller. If resource cleanup is needed, you can use `finally` while still letting the exception propagate.

### 4.2. Restoring status and exiting at a Runnable boundary

`Runnable.run()` does not declare checked exceptions. At this boundary, the standard pattern is:

```java
// Illustrative snippet in Runnable; process is an application method.
try {
    while (!Thread.currentThread().isInterrupted()) {
        String job = deque.takeFirst();
        process(job);
    }
} catch (InterruptedException e) {
    Thread.currentThread().interrupt();
    // Exit task after catch; do not re-enter the loop.
} finally {
    // Release resources owned by this task.
}
```

Placing `catch` outside the loop makes the intent explicit: a single interrupt terminates the whole task. `finally` releases only resources owned by the task; do not automatically close resources shared across multiple tasks.

A top-level task endpoint may have its own interrupt-handling policy. What matters is that the policy is explicit; do not let a helper silently swallow the signal that the management layer expects.

## 5. Complete runnable example: cancelling receiver and sender

The program creates two separate situations:

1. Empty deque: the receiver has no element to take.
2. Capacity-1 full deque: the sender has no space to insert.

`CountDownLatch` indicates that the worker thread has reached right before the deque operation. It does not prove the worker thread has actually entered a waiting state. This is intentional: the program remains correct whether the interrupt arrives just before the operation begins or while it is waiting.

Save file **DequeCancellationDemo.java**:

```java
import java.util.concurrent.BlockingDeque;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.LinkedBlockingDeque;

public class DequeCancellationDemo {
    private static void cancelConsumer() throws InterruptedException {
        BlockingDeque<String> deque = new LinkedBlockingDeque<>(1);
        CountDownLatch ready = new CountDownLatch(1);

        Thread consumer = new Thread(() -> {
            try {
                ready.countDown();
                deque.takeFirst();
                throw new AssertionError("No item should be available");
            } catch (InterruptedException e) {
                System.out.println("consumer caught: "
                        + Thread.currentThread().isInterrupted());
                Thread.currentThread().interrupt();
                System.out.println("consumer restored: "
                        + Thread.currentThread().isInterrupted());
            } finally {
                System.out.println("consumer cleanup");
            }
        }, "consumer");

        consumer.start();
        ready.await();
        consumer.interrupt();
        consumer.join();

        System.out.println("consumer alive: " + consumer.isAlive());
        System.out.println("consumer deque size: " + deque.size());
    }

    private static void cancelProducer() throws InterruptedException {
        BlockingDeque<String> deque = new LinkedBlockingDeque<>(1);
        deque.putLast("existing");
        CountDownLatch ready = new CountDownLatch(1);

        Thread producer = new Thread(() -> {
            try {
                ready.countDown();
                deque.putLast("new");
                throw new AssertionError("No space should be available");
            } catch (InterruptedException e) {
                System.out.println("producer caught: "
                        + Thread.currentThread().isInterrupted());
                Thread.currentThread().interrupt();
                System.out.println("producer restored: "
                        + Thread.currentThread().isInterrupted());
            } finally {
                System.out.println("producer cleanup");
            }
        }, "producer");

        producer.start();
        ready.await();
        producer.interrupt();
        producer.join();

        System.out.println("producer alive: " + producer.isAlive());
        System.out.println("producer deque: " + deque);
    }

    public static void main(String[] args) throws InterruptedException {
        cancelConsumer();
        cancelProducer();
    }
}
```

Compile and run with JDK 17 or later:

```shell
javac DequeCancellationDemo.java
java DequeCancellationDemo
```

Stdout:

```text
consumer caught: false
consumer restored: true
consumer cleanup
consumer alive: false
consumer deque size: 0
producer caught: false
producer restored: true
producer cleanup
producer alive: false
producer deque: [existing]
```

Explanation of observed points:

- `caught: false` shows that the interrupt status was cleared when the exception was thrown in these two operations.
- `restored: true` verifies that the `catch` block preserved the signal before exiting.
- `cleanup` appears because `finally` still runs when the task leaves the waiting operation.
- `join()` makes the main thread wait for the worker thread to terminate before printing `alive` and deque state. Stdout ordering does not depend on timing guesses using `sleep`.
- The receiver obtained no element; the sender did not add `"new"`. The `"existing"` element remains intact in the sender's deque.

The example does not use an unbounded deque for the sender scenario: you must create a small bounded deque and fill it beforehand to guarantee no space is available. See [LinkedBlockingDeque](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/LinkedBlockingDeque.html).

## 6. Timing out differs from being cancelled

With `pollFirst(timeout, unit)`, `null` only says this wait did not retrieve an element within the allowed time. It does not by itself define "the task must stop." Conversely, `InterruptedException` tells control flow to handle an interrupt.

Example of a timed receive loop:

```java
import java.util.concurrent.BlockingDeque;
import java.util.concurrent.TimeUnit;

// Illustrative member method, not a standalone program.
static void receiveUntilInterrupted(BlockingDeque<String> deque) {
    try {
        while (!Thread.currentThread().isInterrupted()) {
            String job = deque.pollFirst(1, TimeUnit.SECONDS);
            if (job == null) {
                continue; // No job yet; does not mean stop.
            }
            System.out.println("received: " + job);
        }
    } catch (InterruptedException e) {
        Thread.currentThread().interrupt();
    }
}
```

In a real application, a timeout can serve as an opportunity to check a deadline or another stop condition. If using a flag mutated by another thread, you need a visibility mechanism such as `volatile` or `AtomicBoolean`. Such a flag still will not wake an infinitely waiting `takeFirst()`; pair it with interruption or an explicit wakeup protocol.

Do not replace `takeFirst()` with a non-timed `pollFirst()` spinning continuously in a loop. Busy-waiting when the deque is empty burns CPU without adding any useful cancellation policy.

## 7. Task already took an element: the deque does not manage in-flight work

Consider this sequence:

```text
takeFirst() returns job
        ↓
job is no longer in the deque
        ↓
task begins processing job
        ↓
interrupt request arrives
```

Once `takeFirst()` has succeeded, a subsequent interrupt does not put the element back automatically. Nor does the deque undo database updates, file writes, or HTTP requests the processing code already performed.

Therefore, two separate policies must be explicitly designed:

- **Shutdown policy:** stop before the next item, or allow the current item to finish?
- **In-flight work policy:** intentionally discard, record for reprocessing, or move to durable storage with completion acknowledgments?

For processing with side effects, safe re-execution (idempotency) and transaction boundaries must be decided at the business layer. An in-memory deque does not provide "exactly-once processing" guarantees.

If you want to check interruption right after taking an item and before processing it, you must simultaneously address ownership of the retrieved item. Adding `if (isInterrupted()) return;` right there without handling the in-flight item can lose work.

Also do not automatically call an unbounded `putFirst(job)` in `finally`: the deque might already be filled by another sender, all receivers might be shutting down, or the interrupt flag might still be set. The result can be waiting indefinitely or throwing again. Any handoff of unfinished work must be bounded and have a pre-designed failure path.

## 8. Cancelling one thread does not close the entire deque

`interrupt()` targets a specific thread. When there are multiple senders and multiple receivers, interrupting one side does not automatically interrupt the others and does not put the `BlockingDeque` into a "closed" state.

Two common shutdown goals require different protocols:

| Goal | Design direction |
| --- | --- |
| Quickly stop waiting tasks | Send interrupts to tasks owned by the manager; handle in-flight work |
| Drain accepted work then stop | Stop accepting new work; coordinate senders/receivers to consume remaining items; confirm completion |
| Wait for tasks to stop within a time limit | Send request then wait with a bound; report clearly if tasks have not stopped on timeout |

Do not use `isEmpty()` at a point in time as proof that all work is finished: a receiver may still be processing an element already taken, or a sender may still be able to add new work.

If choosing termination markers instead of interrupts for an orderly stop, you must explicitly design stopping senders, receiver counts, and removal ordering at both ends. This is an application protocol, not a built-in closed state of the deque.

## 9. When tasks run inside an ExecutorService

When submitting tasks to an executor, retain each task's `Future` so you can request cancellation at the task level. Avoid grabbing and interrupting an arbitrary thread from the executor: that thread belongs to the executor and may have already moved on to another task.

`future.cancel(true)` may attempt to interrupt the running thread if the implementation supports it and knows the thread. For ordinary tasks submitted via `ExecutorService.submit`, task code must still handle interruption cooperatively. Do not overgeneralize that every `Future` implementation shares identical interrupt behavior.

A cancelled `Future` also does not prove the task's code has finished cleaning up resources. If you need confirmation that cleanup finished, use a dedicated completion signal or manage executor termination according to ownership scope. See [Future.cancel](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/Future.html#cancel(boolean)).

## 10. Mistakes that break cancellation

### Catching the exception and keeping waiting

```java
// Incorrect pattern: illustrates losing the stop request.
while (true) {
    try {
        deque.takeFirst();
    } catch (InterruptedException e) {
        System.out.println("interrupted");
    }
}
```

Logging does not replace a shutdown decision. After `catch`, the loop goes right back to waiting and the task stays alive.

### Restoring status while still looping indefinitely

If `catch` sits inside `while (true)`, restoring the flag and immediately calling an interruptible waiting operation again can cause the exception to repeat rapidly. Control flow must change so the task exits; merely resetting the flag is not enough.

### Catching Exception too broadly

A single `catch (Exception e)` shared between business errors and interrupts easily leads to "log and retry" for every failure. If you need a broad catch, handle `InterruptedException` separately first, then apply policy to other errors. Do not turn a cancellation request into an automatic infinite retry.

### Checking the flag once before a huge chunk of work

A single check at the top of a loop does not make everything inside stoppable. If `process(job)` computes for a very long time or calls uninterruptible APIs, you need checkpoints, deadlines, or resource-specific cancellation mechanisms.

### Treating interruption as rollback or completion confirmation

An interrupt request does not retract an element already successfully inserted and does not automatically roll back processed work. The manager must distinguish "request sent" from "task terminated."

## 11. Practice exercises

1. In the full example, replace `takeFirst()` with `takeLast()`: does the cancellation mechanism change? Explain why the two ends of a deque do not create two different interrupt policies.
2. Replace `putLast("new")` with `putFirst("new")` while the deque is still full. Predict and verify what element remains after cancellation.
3. Remove the flag-restoration line in one `catch` branch. Observe the `restored` output; explain why the task still terminates yet fails to preserve the interrupt status.
4. Design in words a policy for handling a job that has already left the deque and partially updated data. Specify when it may be retried and how to prevent duplicate side effects.

When applying this, simultaneously determine where interrupts are received, where exit is decided, which resources the task owns, and what happens to in-flight work. Those four decisions turn an interrupt signal into a controllable cancellation mechanism.
