# BlockingDeque and Producer–Consumer Coordination Needs

## 1. Two threads running at different speeds need a handoff point

In the producer–consumer model:

- **The producer** creates work items or messages.
- **The consumer** takes data and performs the work.
- A buffer in between keeps the two sides from having to run in exact lockstep.

Two situations commonly arise:

1. The consumer arrives before data is available: it should wait instead of repeatedly asking "is anything there yet?".
2. The producer generates items faster than they are processed: when the buffer is full, a policy is needed to wait, reject, or bound the wait time.

`BlockingDeque<E>` is a double-ended queue with operations that support waiting. It combines the ability to add/remove at both ends of a `Deque` with the coordination mechanism of a `BlockingQueue`.

"Blocking" means **the calling thread may have to wait**, not that every method on the object blocks. You must choose the right group of methods for your needs. The current contract is described in the [BlockingDeque API](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/BlockingDeque.html).

The examples in this article use Java 17 or later and `LinkedBlockingDeque` as the concrete implementation.

## 2. Where does a Deque differ from a Queue in this problem?

A queue typically expresses adding at the tail and taking from the head. A deque allows operations at both ends:

```text
First / head                                Last / tail
    [work A] [work B] [work C]
```

| Rule | Add | Take | Behavior |
| --- | --- | --- | --- |
| Standard FIFO | Last | First | Work added earlier is taken earlier |
| LIFO at head | First | First | Most recently added work is taken first |
| Prioritizing work to the front | First | First for consumer | An element inserted at the front can jump ahead of waiting elements |

With one producer adding via `putLast` and one consumer taking via `takeFirst`, we get clear FIFO behavior.

Do not arbitrarily swap insertion/removal ends and still promise global FIFO ordering. If new work is continuously pushed to the front, regular work at the back may wait for a very long time. A deque by itself is not a priority scheduler with full fairness rules.

If the requirement is strictly FIFO producer–consumer, an appropriate `BlockingQueue` may suffice. Choose `BlockingDeque` when having two ends genuinely helps express the processing rules.

## 3. Four method groups, not a single waiting behavior

For operations at the First end:

| When unable to proceed immediately | Add at head | Remove from head |
| --- | --- | --- |
| Throw an exception | `addFirst(e)` | `removeFirst()` |
| Return a special status immediately | `offerFirst(e)` returns false if full | `pollFirst()` returns null if empty |
| Wait until possible or interrupted | `putFirst(e)` | `takeFirst()` |
| Wait with a time limit | `offerFirst(e, timeout, unit)` | `pollFirst(timeout, unit)` |

The Last end has the corresponding group: addLast/offerLast/putLast and removeLast/pollLast/takeLast.

### 3.1. put and take for natural waiting conditions

- `putLast(e)`: if full, wait until space becomes available to add.
- `takeFirst()`: if empty, wait until an element becomes available to take.
- Both can throw `InterruptedException` when the thread is interrupted.

The application does not need to write its own polling loop with sleep for empty/full checks or manually wire wait/notify to achieve this.

### 3.2. Timed offer and poll for bounded waiting

- `offerLast(e, time, unit)`: returns true if added, false if it could not be added within the allowed wait time.
- `pollFirst(time, unit)`: returns the element, or null when the wait time expires without obtaining one.

The caller must handle failure results. `offer` returning false does not mean the data was saved to be resent automatically later.

A timeout is a limit on the waiting policy of the call, not a guarantee that the entire thread will finish its task at an exact wall-clock deadline regardless of OS scheduling.

### 3.3. Inherited short names have head/tail conventions

Methods inherited from `BlockingQueue` correspond to FIFO:

```text
put(e)             corresponds to putLast(e)
offer(e)           corresponds to offerLast(e)
take()             corresponds to takeFirst()
poll()             corresponds to pollFirst()
peek()             corresponds to peekFirst()
```

In code that uses both ends, spelling out First/Last explicitly often helps readers avoid confusing the rules.

Another pitfall: `push(e)` is a stack operation that inserts at the head, but **it is not `putFirst`**. On a bounded deque, `push` can throw `IllegalStateException` when full; it does not wait for space merely because the object is a `BlockingDeque`.

## 4. Bounded buffers and overload response

### 4.1. Choose capacity explicitly

```java
// Illustrative snippet.
BlockingDeque<Message> work = new LinkedBlockingDeque<>(2);
```

A capacity of 2 means at most two elements waiting in the deque. The constructor does not merely hint at an initial size; it is a capacity limit.

If you use `new LinkedBlockingDeque<>()`, the default limit is `Integer.MAX_VALUE`. Do not treat this as a small buffer that automatically protects the application from unbounded queue growth. `LinkedBlockingDeque` allocates nodes as data is added; the limit should reflect the application's resources and policy. See the [LinkedBlockingDeque API](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/LinkedBlockingDeque.html).

### 4.2. Waiting when full creates backpressure

With `putLast`, the producer cannot keep enqueuing indefinitely once the buffer is full. It only resumes after the consumer frees space, or when the wait is interrupted.

This mechanism creates **backpressure** at the handoff point. It does not automatically bound all system resources:

- Work already taken by the consumer for processing is no longer counted among waiting elements.
- The producer may have already created or retained data elsewhere before calling `put`.
- Capacity counts the number of elements, not directly the total number of bytes.

If you need to bound total in-flight plus waiting work, you must design an appropriate additional resource rule.

### 4.3. Do not check first and then add

Do not write:

```java
// Illustrative pattern that does not guarantee space is reserved.
if (work.remainingCapacity() > 0) {
    work.addLast(message);
}
```

Another producer could take the remaining slot between the two calls. Call the appropriate `put` or `offer` directly and handle the result; the add operation itself must decide whether it succeeds.

Similarly, calling `isEmpty()` followed by `remove` does not replace `take`/`poll` when multiple consumers are taking items.

## 5. Data transfer rules and consumer lifecycle

### 5.1. Do not use null as a message

`BlockingDeque` forbids null elements. `null` is used as the no-data return value of `poll`/`peek`, so it cannot simultaneously represent a valid work item in the deque.

In the example, the message is an immutable record:

```java
// Illustrative definition.
record Message(String text, boolean stop) { }
```

The `stop` flag distinguishes a termination message from real work. An empty string does not inherently mean termination; that rule is expressed via a separate field.

### 5.2. Temporarily empty does not mean finished

A consumer calling `takeFirst` when empty waits because the deque does not know whether the producer has finished or is simply producing slowly.

`BlockingDeque` has no general `close` operation to announce "no more data." One strategy is to send a termination message, often called a poison pill. This is an application protocol, not a special element understood by the deque itself. The contract around closing/termination is explained in the [BlockingQueue API](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/BlockingQueue.html).

In the program, the producer sends four jobs with `putLast` followed by one `stop` message also at the tail. A single consumer takes in FIFO order and therefore receives all four jobs before `stop`.

With multiple producers, only send the termination signal after ensuring every relevant producer has finished sending work. With multiple consumers, you need a protocol sufficient to wake and terminate all of them, such as one `stop` per consumer under an appropriate model. A single `stop` consumed by one consumer is not automatically broadcast to the remaining consumers.

If data can still be inserted at the head after `stop` has been enqueued, you must reconsider the ordering and shutdown rules; do not mechanically apply FIFO reasoning.

### 5.3. Thread interruption is another termination path

`put`/`take` and their waiting variants can be interrupted. If using a `Runnable` where you cannot propagate the checked exception, the standard pattern is to handle the stop request, restore the interrupt flag, and return:

```java
// Illustrative snippet inside a task method.
try {
    Message message = work.takeFirst();
    process(message);
} catch (InterruptedException ex) {
    Thread.currentThread().interrupt();
    return;
}
```

This snippet assumes `process` and `work` already exist. The key point is not swallowing the exception and continuing an infinite loop as if no stop request occurred.

The complete program uses `Callable`, letting `InterruptedException` propagate to the `Future`; `main` collects tasks in completion order using `CompletionService`, reads failures via `get`, and cleans up the executor in `finally`. Sending `stop` is the normal shutdown path, whereas interrupting is a separate cancellation or failure-handling signal.

## 6. Complete program

The program has three main parts:

1. Fill a capacity-1 deque, have a producer attempt an extra `put`, and then free space.
2. Have one producer and one consumer hand off four jobs through a capacity-2 deque.
3. Demonstrate front insertion and timed calls.

The first part uses `CountDownLatch` to know when the producer task has reached the point right before `put`. While the deque remains full and no one removes an item, the `put` call cannot complete; there is no need for `sleep` to guess how long the thread is blocked.

Save as **BlockingDequeDemo.java**:

```java
import java.util.ArrayList;
import java.util.List;
import java.util.Objects;
import java.util.concurrent.BlockingDeque;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorCompletionService;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.LinkedBlockingDeque;
import java.util.concurrent.TimeUnit;

public class BlockingDequeDemo {
    record Message(String text, boolean stop) {
        Message {
            Objects.requireNonNull(text);
        }
    }

    public static void main(String[] args) throws Exception {
        ExecutorService pool = Executors.newFixedThreadPool(2);
        try {
            BlockingDeque<String> probe = new LinkedBlockingDeque<>(1);
            probe.addLast("A");
            CountDownLatch attemptingPut = new CountDownLatch(1);
            Future<Void> waitingProducer = pool.submit(() -> {
                attemptingPut.countDown();
                probe.putLast("B");
                return null;
            });
            attemptingPut.await();
            System.out.println("Completed while full: " +
                    waitingProducer.isDone());
            System.out.println("Removed to free space: " + probe.takeFirst());
            waitingProducer.get();
            System.out.println("Next after put completes: " + probe.takeFirst());

            BlockingDeque<Message> work = new LinkedBlockingDeque<>(2);
            ExecutorCompletionService<List<String>> pipeline =
                    new ExecutorCompletionService<>(pool);
            Future<List<String>> consumer = pipeline.submit(() -> {
                List<String> processed = new ArrayList<>();
                while (true) {
                    Message message = work.takeFirst();
                    if (message.stop()) break;
                    processed.add(message.text());
                }
                return processed;
            });
            pipeline.submit(() -> {
                for (int number = 1; number <= 4; number++) {
                    work.putLast(new Message("job-" + number, false));
                }
                work.putLast(new Message("", true));
                return List.of();
            });
            for (int completed = 0; completed < 2; completed++) {
                pipeline.take().get();
            }
            List<String> processed = consumer.get();
            System.out.println("Processed FIFO: " + processed);
            System.out.println("Remaining after stop: " + work.size());

            BlockingDeque<String> ends = new LinkedBlockingDeque<>(3);
            ends.putLast("normal-1");
            ends.putLast("normal-2");
            ends.putFirst("urgent");
            System.out.println("Front insertion: " + ends.takeFirst());
            System.out.println("Next normal item: " + ends.takeFirst());

            BlockingDeque<String> timed = new LinkedBlockingDeque<>(1);
            timed.putLast("occupied");
            System.out.println("Timed offer while full: " +
                    timed.offerLast("extra", 20, TimeUnit.MILLISECONDS));
            timed.takeFirst();
            System.out.println("Timed poll while empty: " +
                    timed.pollFirst(20, TimeUnit.MILLISECONDS));
        } finally {
            pool.shutdownNow();
        }
    }
}
```

Compile and run with JDK 17 or later:

```bash
javac -encoding UTF-8 BlockingDequeDemo.java
java BlockingDequeDemo
```

Expected output:

```text
Completed while full: false
Removed to free space: A
Next after put completes: B
Processed FIFO: [job-1, job-2, job-3, job-4]
Remaining after stop: 0
Front insertion: urgent
Next normal item: normal-1
Timed offer while full: false
Timed poll while empty: null
```

### 6.1. Why is the FIFO result deterministic?

Only one producer adds `job-1` through `job-4` using `putLast` in that exact order, and one consumer takes them using `takeFirst`. Whichever thread gets CPU time first does not reverse the handoff order inside the deque.

`main` retrieves both completion results via `CompletionService` and `Future.get` before printing. The `processed` list is modified only by the consumer and then returned to `main` upon completion, so multiple threads never concurrently write to that `ArrayList`.

If multiple consumers process work of varying durations, external completion order may differ from removal order. Do not generalize stdout from a single-consumer model into a FIFO completion guarantee for multiple consumers.

### 6.2. What do the timeouts verify?

The `timed` deque already holds one element and has capacity 1. No thread removes from it while the timed `offer` runs, so adding fails. Next, `main` removes the existing element; no thread adds to it while the timed `poll` runs, so `poll` returns `null`.

The program only promises boolean/`null` outcomes. It neither prints nor requires the measured elapsed duration to be an exact 20 milliseconds.

### 6.3. Why does the executor have two threads?

The producer may wait when full, and the consumer may wait when empty; both must be able to run.

If you use a single-threaded pool and the first task occupies that thread waiting on a condition that only the second task in the same pool can satisfy, the program can fail to make progress. Putting a `BlockingDeque` into a program does not guarantee that every task-scheduling arrangement avoids deadlock.

## 7. Guarantees present and absent

### 7.1. Publishing data between two threads

Actions occurring before a producer places an object into the deque happen-before actions following a consumer accessing/taking that object from the deque, as specified by the contract.

This supports handing off prepared data. It does not automatically protect any modifications made **after sending** to the same mutable object.

For example, if a producer sends an `ArrayList` and keeps mutating it while the consumer reads it, you still need a sharing/synchronization policy. In the example, immutable `Message` and `String` make ownership clear.

### 7.2. Removing an element does not mean processing succeeded

`takeFirst` removes the element from the deque and returns it to the consumer. If `process` fails afterward, the deque does not restore the element, retry automatically, or persist it across process restarts.

If business requirements demand completion acknowledgment, retries, or durability against failure, additional design is required. `BlockingDeque` solves in-memory handoff and waiting, not the full job-processing lifecycle.

### 7.3. Waiting does not mean the whole program always makes progress

Do not hold an application lock while calling `take`/`put` that can wait indefinitely if the party responsible for satisfying the condition needs that same lock. Deque operations have internal synchronization, but external locks and other resources can still form wait cycles.

At the same time, if the consumer fails and nobody else is taking items, the producer can get stuck in `put`. You need to collect task errors and provide an appropriate cancellation path. The program retrieves results in task completion order and calls `Future.get` to receive exceptions; if the consumer fails first, `main` can receive that error without waiting on a producer stuck in `put`. The `finally` block requests interruption of remaining tasks when `main` exits. This is still in-memory handling, not a durable job-recovery mechanism.

## 8. When to choose and not choose BlockingDeque

| Need | Consideration |
| --- | --- |
| FIFO producer–consumer | `BlockingQueue` is usually enough; use a deque if both ends are needed |
| Need to place some items at the front | `BlockingDeque` expresses this directly, but you must define ordering and starvation risk for other items |
| Need to wait when empty or full | Use `take`/`put` or timed variants |
| Only need to try taking immediately and do other work | Non-timed `poll` |
| Do not want to hold a waiting thread | Reconsider the processing model or choose appropriate non-blocking operations |
| Need numeric priority ordering | Head/tail insertion does not replace a structure with full priority rules |
| Need work persisted across restarts | An in-memory deque does not meet this requirement |

For `LinkedBlockingDeque`, operations at either end generally have constant cost excluding wait time. Value-based search/removal, `contains`, and bulk operations can be linear in the number of elements. Waiting time due to full/empty states is a major part of actual latency; you cannot look only at structural complexity.

## 9. Common pitfalls and practice

| Mistake | Fix |
| --- | --- |
| Assuming every method on `BlockingDeque` waits | Choose the right `add`/`offer`/`put` and `remove`/`poll`/`take` |
| Using `push` to wait for space | Use `putFirst` or timed `offerFirst` |
| Using `null` to signal completion | Use a valid, non-null termination message |
| Assuming empty means the producer is done | Design a shutdown protocol |
| Checking `remainingCapacity` before `add` | Call `put`/`offer` directly and handle the result |
| Ignoring `false` from `offer` | Decide whether to retry, reject, or reroute the data |
| Swallowing `InterruptedException` | Handle the stop request and preserve the interrupt policy |
| Assuming deque capacity equals all work in the system | Account for in-flight work or items in other buffers |
| Assuming multiple consumers finish in removal order | Distinguish handoff order from completion order |
| Assuming one `stop` terminates every consumer | Account for consumer count and signal timing |

Exercises:

1. Change the capacity of `work` from 2 to 1. The four-job output remains FIFO; explain where the producer may have to wait.
2. Remove the `stop` message in a variant that has a controlled cancellation mechanism. Explain why the consumer cannot tell data is finished solely from the deque being temporarily empty.
3. Use non-timed `offerLast` on an already full deque. The result must be `false` and the new element must not be added.
4. Add a message at the front before the consumer takes. Predict the order and explain clearly why it is no longer FIFO with respect to total insertion order.
5. Design a shutdown protocol for two consumers after two producers have finished. Specify who sends the stop signals and how many signals are sent.
6. Make the consumer process slowly, then explain which part of memory and work the deque capacity limits, and which parts remain unbounded.

When using `BlockingDeque` for producer–consumer coordination, settle the insertion/removal ends, buffer capacity, waiting policy, and termination protocol. One right method call does not replace those four lifecycle decisions for threads and data.
