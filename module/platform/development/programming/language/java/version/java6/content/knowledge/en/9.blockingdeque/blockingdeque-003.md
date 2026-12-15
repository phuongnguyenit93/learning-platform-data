# putFirst, putLast, and Waiting When the Queue Is Full

## 1. Which end to add to and how to handle fullness are two decisions

Suppose a work buffer has a capacity of two elements and currently holds `[A,B]`, with the front end on the left.

A new job `X` may need to be:

- Placed ahead of existing jobs: use `putFirst(X)`.
- Placed behind existing jobs: use `putLast(X)`.

However, both ends share **the same deque capacity**. Once two elements are present, inserting at the front does not grant permission to exceed the limit just because the new job has higher priority.

`BlockingDeque<E>` combines double-ended operations with methods that can wait. `putFirst` and `putLast` wait until space becomes available before adding the element, or until interrupted while waiting. See [BlockingDeque](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/BlockingDeque.html).

This article uses APIs still applicable in modern Java; examples run on Java 17 or later. The model to follow is **capacity → insertion end → space-available condition → action that frees space → completion or interruption**.

## 2. Creating a clearly bounded deque

Illustrative snippet inside a method:

```java
BlockingDeque<String> jobs = new LinkedBlockingDeque<>(2);
```

You need to import both types from `java.util.concurrent`. The argument `2` is the fixed maximum capacity of this structure.

If no capacity is passed, `LinkedBlockingDeque` uses a limit of `Integer.MAX_VALUE`. That very large limit is not an appropriate throttling mechanism for every application and does not mean physical memory is infinite. The capacity constructor must receive a positive number. See [LinkedBlockingDeque](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/LinkedBlockingDeque.html).

Do not confuse this with a self-expanding array structure whose parameter is an "initial capacity." In `LinkedBlockingDeque<>(2)`, the third element actually has to wait or get rejected depending on the chosen method.

## 3. Contract of putFirst and putLast

| Method | When space is available | When full | Upon normal completion |
| --- | --- | --- | --- |
| `putFirst(e)` | Inserts at front | Waits for space | Element has been added |
| `putLast(e)` | Inserts at back | Waits for space | Element has been added |

Both return `void` and can throw `InterruptedException`. There is no `false` return value to report fullness and no timeout parameter on `put` itself.

`put(e)`, inherited from standard queue usage, is equivalent to `putLast(e)`. This relationship is specified in [BlockingDeque](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/BlockingDeque.html).

With current contents `[A,B]`:

```text
putFirst(X) waiting:
[A, B] -- takeLast() removes B --> [A] -- inserts X --> [X, A]

putLast(X) waiting:
[A, B] -- takeFirst() removes A --> [B] -- inserts X --> [B, X]
```

Removal does not have to happen at the same end where the producer wants to insert. Taking from either end frees one slot in the shared capacity.

If multiple producers are contending, a newly freed slot is not a guarantee that a particular producer will run first. Do not infer thread service order solely from the names `putFirst`/`putLast`; those names specify where the element is placed when the operation succeeds.

## 4. Waiting does not create extra processing capacity

When the deque is full, a producer calling `put` slows down to match the consumer's ability to free space. This is one way to create `backpressure` between work creation and work processing.

This mechanism helps bound the number of queued elements, but it does not by itself:

- Make the consumer process faster.
- Limit the byte size of each job.
- Limit the total number of jobs currently being processed outside the queue.
- Complete the operation if no thread remains that can create free space.

If there is no consumer and no one removes elements, a `put` can wait indefinitely. Waiting time is a major part of latency, even though linking a node at either end has small cost once space is available.

Do not place `put` on the only thread that will execute the subsequent removal statement:

```java
// Incorrect example if jobs is full and there is no other consumer:
jobs.putLast("X");
jobs.takeFirst(); // Cannot reach here to free space for itself.
```

This illustrates a design error, not a standalone program.

## 5. Java program: freeing space and interrupting a producer

The example includes two space-freeing cases and one interruption case. The `aboutToPut` signal indicates the producer has arrived right before the `put` call; it does not assert that the JVM has placed the thread into any specific physical wait state.

In the first two cases, before the consumer removes an element, the deque remains full and there is no other path to free space. Therefore, the `put` call cannot complete normally yet.

Save file `BlockingPutDemo.java`:

```java
import java.util.concurrent.BlockingDeque;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.FutureTask;
import java.util.concurrent.LinkedBlockingDeque;
import java.util.concurrent.TimeUnit;

public class BlockingPutDemo {
    static void insertionCase(boolean atFirst) throws Exception {
        String label = atFirst ? "putFirst" : "putLast";
        BlockingDeque<String> deque = new LinkedBlockingDeque<>(2);
        deque.putLast("A");
        deque.putLast("B");

        CountDownLatch aboutToPut = new CountDownLatch(1);
        FutureTask<Void> insertion = new FutureTask<>(() -> {
            aboutToPut.countDown();
            if (atFirst) {
                deque.putFirst("X");
            } else {
                deque.putLast("X");
            }
            return null;
        });

        Thread producer = new Thread(insertion, label + "-producer");
        producer.start();
        try {
            if (!aboutToPut.await(5, TimeUnit.SECONDS)) {
                throw new AssertionError("Producer did not reach put");
            }

            System.out.println(label + ".full=" + deque);
            System.out.println(label + ".unfinished.before.take="
                    + !insertion.isDone());

            String removed = atFirst
                    ? deque.takeLast()
                    : deque.takeFirst();

            insertion.get(5, TimeUnit.SECONDS);
            producer.join();

            System.out.println(label + ".removed=" + removed);
            System.out.println(label + ".after=" + deque);
        } finally {
            producer.interrupt();
        }
    }

    static void interruptionCase() throws Exception {
        BlockingDeque<String> deque = new LinkedBlockingDeque<>(1);
        deque.putLast("A");
        CountDownLatch aboutToPut = new CountDownLatch(1);

        FutureTask<String> insertion = new FutureTask<>(() -> {
            aboutToPut.countDown();
            try {
                deque.putLast("X");
                return "inserted";
            } catch (InterruptedException ex) {
                Thread.currentThread().interrupt();
                return "interrupted";
            }
        });

        Thread producer = new Thread(insertion, "interrupted-producer");
        producer.start();
        try {
            if (!aboutToPut.await(5, TimeUnit.SECONDS)) {
                throw new AssertionError("Producer did not reach put");
            }

            producer.interrupt();
            String result = insertion.get(5, TimeUnit.SECONDS);
            producer.join();

            System.out.println("interrupt.result=" + result);
            System.out.println("interrupt.after=" + deque);
        } finally {
            producer.interrupt();
        }
    }

    public static void main(String[] args) throws Exception {
        insertionCase(true);
        insertionCase(false);
        interruptionCase();
    }
}
```

Compile and run with JDK 17 or later:

```shell
javac --release 17 BlockingPutDemo.java
java BlockingPutDemo
```

Stdout when threads complete under the example's coordination:

```text
putFirst.full=[A, B]
putFirst.unfinished.before.take=true
putFirst.removed=B
putFirst.after=[X, A]
putLast.full=[A, B]
putLast.unfinished.before.take=true
putLast.removed=A
putLast.after=[B, X]
interrupt.result=interrupted
interrupt.after=[A]
```

Reading the output:

1. Both initial deques are full; `X` cannot be inserted before an element is removed.
2. The first case removes `B` from the tail to make space for `X` at the head.
3. The second case removes `A` from the head to make space for `X` at the tail.
4. In the interruption case, no consumer creates space; `X` is not inserted and `A` remains.
5. `FutureTask.get` delivers any error from the producer task back to the main thread; the timeout in the test detects a task that fails to finish rather than placing a timeout on `put` itself. See [FutureTask](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/FutureTask.html).

The program does not use `sleep` to guess ordering. The `unfinished.before.take` line confirms the task has not completed at the moment of inspection; it is not used to claim the OS placed the producer into a specific wait state.

## 6. InterruptedException is part of the waiting contract

If a thread is interrupted while waiting to insert, the call can terminate with `InterruptedException`. The application must decide whether to stop the work, propagate the error to the caller, or handle cancellation appropriately.

Two common ways to structure this:

- Your method can declare `throws InterruptedException`: declare it and let the coordinator handle it.
- You are at a task boundary that needs to exit: catch the error, restore the interrupt flag via `Thread.currentThread().interrupt()`, and leave the task.

The example uses the second approach in `interruptionCase`: the producer returns `"interrupted"` and does not retry insertion.

Do not catch the exception and keep looping `put` indefinitely while ignoring the interrupt request. Likewise, do not restore the flag and immediately retry forever without a policy, because the next waiting call may immediately encounter the interrupt signal again.

If an interruption races with space just becoming available, do not write business logic assuming interruption always wins. The example intentionally keeps the deque full until the end so that race does not occur.

## 7. When you do not want to wait indefinitely

Comparison of insertion options:

| Goal when full | Front end | Back end |
| --- | --- | --- |
| Throw immediately when insertion fails due to capacity | `addFirst(e)` | `addLast(e)` |
| Return `false` if insertion cannot proceed right now | `offerFirst(e)` | `offerLast(e)` |
| Wait for space, with no time limit | `putFirst(e)` | `putLast(e)` |
| Wait up to a time limit | `offerFirst(e,t,unit)` | `offerLast(e,t,unit)` |

With timed `offer`, check the boolean result: `false` means the element was not inserted because space did not become available within the timeout. Catching `InterruptedException` is still necessary for the timed waiting variant.

Do not write "if `remainingCapacity` is greater than 0 then inserting is guaranteed not to wait." Between the check and the insert call, another producer can take the space. Use the appropriate `put`/`offer` operation itself to express the desired condition.

Do not build your own loop continuously checking fullness when the waiting API already satisfies the requirement. Such a loop wastes CPU and makes cancellation policies harder to control.

## 8. Processing order depends on both insertion and removal ends

`putLast` combined with `takeFirst` creates a standard FIFO queue model: elements inserted earlier are taken earlier.

`putFirst` combined with taking from the front can move new work ahead of waiting work. That is useful when business logic allows prioritization, but it no longer preserves the same FIFO order across all work.

If new work is continuously pushed to the front, older work can be delayed. The wait order among producers and the element order inside the deque are also two different concepts.

Before choosing methods, state all four answers clearly:

```text
Which end does the producer add to?
Which end does the consumer take from?
When full, should it wait, reject, or wait with a timeout?
When stopping, who interrupts the producer or terminates the consumer?
```

## 9. Avoid removing the ability to free space

Certain designs prevent `put` from making progress even when the structure behaves correctly:

- Holding an application lock during `put`, while the consumer needs that very lock before taking an element.
- Using a fixed thread pool where every thread is acting as a producer waiting on a full deque, while consumer tasks are still queued waiting to run.
- Stopping all consumers first while leaving producers inserting indefinitely.
- Using the same thread for `put` on a full deque when the removal operation only appears on a later statement.

You must organize resources and shutdown order so someone can still free space, or provide an appropriate cancellation/timeout path.

According to [BlockingQueue](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/BlockingQueue.html), the interface does not provide a built-in close/shutdown operation to signal that no more work remains. If your design uses a termination marker, you must maintain proper ordering and consumer counts; if it uses interruption, tasks must respect that signal.

The deque also rejects `null`. Do not use `null` as a termination marker; choose an explicit representative object or a separate coordination mechanism.

## 10. Self-check

1. A deque of capacity 2 holds `[A,B]`; can `putFirst(X)` exceed capacity because `X` is placed at the front?
2. Does a consumer taking from the tail free space for a producer trying to call `putFirst`?
3. To wait at most 200 ms at the back end, should you use `putLast` or which method?
4. Why is checking `remainingCapacity` and then calling `put` not an atomic operation?
5. If there is only one thread and the deque is full, why can "put then take" fail to reach `take`?
6. After catching `InterruptedException` to cancel a task, why should you not silently retry inserting forever?

Guidance: (1) no; (2) yes, capacity is shared; (3) `offerLast(e,200,TimeUnit.MILLISECONDS)` and check the result; (4) another thread can interleave; (5) `put` waits for the very space that `take` has not yet been able to free; (6) it defeats the coordinator's cancellation policy.

Understanding `putFirst`/`putLast` means understanding both element placement and the progress conditions of the inserting thread. Choosing the right capacity, operation ends, and cancellation path lets the queue apply backpressure as designed.
